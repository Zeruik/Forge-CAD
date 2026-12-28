"""Exercise real OCCT modelling, export gates and readback in private directories."""

import json
import math
import struct
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from forge import catalog, kernel


def _design(kind, **params):
    return catalog.plan(catalog.design(kind, params))


def _normal(a, b, c):
    u = [y - x for x, y in zip(a, b)]
    v = [y - x for x, y in zip(a, c)]
    return [u[i-2] * v[i-1] - u[i-1] * v[i-2] for i in range(3)]


class KernelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {}
        for kind in ("bracket", "enclosure", "fixture"):
            plan = _design(kind)
            with TemporaryDirectory(prefix="private-part 试件 ") as scratch:
                directory = Path(scratch)
                result = kernel.build(plan, directory)
                cls.results[kind] = (
                    plan,
                    result,
                    (directory / "model.step").read_bytes(),
                    (directory / "model.stl").read_bytes(),
                )

    def test_solid_and_exports(self):
        references = {"bracket": 64457.628421, "enclosure": 75738.442149, "fixture": 160187.557911}
        for kind, (plan, result, _, stl) in self.results.items():
            with self.subTest(kind=kind):
                json.dumps(result, allow_nan=False)
                m = result["metrics"]
                for key in ("valid", "closed", "step_valid", "stl_valid"):
                    self.assertIs(m[key], True)
                self.assertEqual(m["solids"], 1)
                self.assertAlmostEqual(m["volume"], references[kind], delta=1e-5)
                self.assertAlmostEqual(m["step_volume"], plan["volume"], delta=1e-5)
                self.assertAlmostEqual(m["step_area"], m["area"], delta=1e-5)
                self.assertAlmostEqual(m["centroid"][0], plan["bounds"][3] / 2, delta=1e-6)
                self.assertLess(math.dist(m["step_centroid"], m["centroid"]), 1e-5)
                for key in ("bounds", "step_bounds", "stl_bounds"):
                    self.assertLess(math.dist(m[key], plan["bounds"]), 1e-5)
                self.assertLess(abs(m["stl_volume"] / m["volume"] - 1), 1e-4)
                count, = struct.unpack_from("<I", stl, 80)
                self.assertEqual(count, len(result["mesh"]["triangles"]))
                self.assertEqual(len(stl), 84 + 50 * count)

    def test_no_machine_or_request_metadata(self):
        for kind, (_, _, step, stl) in self.results.items():
            with self.subTest(kind=kind):
                self.assertTrue(step.startswith(b"ISO-10303-21;"))
                self.assertIn(b"FILE_NAME('model.step'", step)
                self.assertIn(b"MANIFOLD_SOLID_BREP(", step)
                self.assertIn(b"CYLINDRICAL_SURFACE(", step)
                self.assertIn(b"SI_UNIT(.MILLI.,.METRE.)", step)
                for stream in (step, stl[:80]):
                    self.assertIn(b"Forge", stream)
                    self.assertNotIn(b"private-part", stream)
                    self.assertNotIn(b"Author", stream)
                    self.assertNotRegex(stream, rb"[A-Za-z]:[\\/]")

    def test_face_origins_and_edge_sampling(self):
        for kind, (plan, result, _, _) in self.results.items():
            with self.subTest(kind=kind):
                mesh = result["mesh"]
                faces = mesh["faces"]
                keys = {op["id"] for op in plan["ops"]}
                self.assertEqual(keys, {key for f in faces for key in f["ops"]})
                self.assertTrue(all(f["op"] in f["ops"] and f["area"] > 0 for f in faces))
                self.assertAlmostEqual(sum(f["area"] for f in faces), result["metrics"]["area"])
                vertices = set(map(tuple, mesh["vertices"]))
                self.assertEqual(len(vertices), len(mesh["vertices"]))
                for edge in mesh["edges"]:
                    self.assertGreaterEqual(len(edge), 2)
                    self.assertTrue(all(tuple(p) in vertices for p in edge))
                bores = [f for f in faces if f.get("inward")]
                self.assertEqual(len(bores), {"bracket": 4, "enclosure": 4, "fixture": 6}[kind])
                if kind == "fixture":
                    self.assertEqual(sum(f["op"] == "pin_bore" for f in bores), 2)
                if kind == "bracket":
                    self.assertTrue(any(set(f["ops"]) == {"foot", "upright"} for f in faces))
                    self.assertEqual(len(mesh["edges"]), 26)  # No cylinder seams.

    def test_welded_outward_faces(self):
        for kind, (_, result, _, _) in self.results.items():
            with self.subTest(kind=kind):
                mesh = result["mesh"]
                directed = Counter()
                used_faces = set()
                for i, j, k, face_id in mesh["triangles"]:
                    directed.update(((i, j), (j, k), (k, i)))
                    used_faces.add(face_id)
                    a, b, c = (mesh["vertices"][x] for x in (i, j, k))
                    normal = _normal(a, b, c)
                    face = mesh["faces"][face_id]
                    if face["type"] == "plane":
                        self.assertGreater(math.sumprod(normal, face["normal"]), 0)
                    else:
                        self.assertEqual(face["type"], "cylinder")
                        d = [p - o for p, o in zip(a, face["origin"])]
                        axis = face["axis"]
                        projection = math.sumprod(d, axis)
                        radial = [p - projection * t for p, t in zip(d, axis)]
                        self.assertAlmostEqual(math.hypot(*radial), face["radius"], places=6)
                        sign = -1 if face["inward"] else 1
                        self.assertGreater(sign * math.sumprod(normal, radial), 0)
                self.assertEqual(used_faces, set(range(len(mesh["faces"]))))
                self.assertTrue(all(n == 1 and directed[j, i] == 1
                                    for (i, j), n in directed.items()))


    def test_measured_centers_depths_and_material(self):
        for kind, bores, samples in (("bracket", 4, 44), ("enclosure", 4, 76), ("fixture", 6, 66)):
            with self.subTest(kind=kind):
                _, result, _, _ = self.results[kind]
                metrics = result["metrics"]
                self.assertIs(metrics["probes_valid"], True)
                for prefix in ("", "step_"):
                    self.assertEqual(metrics[prefix + "bore_count"], bores)
                    self.assertEqual(metrics[prefix + "probe_count"], samples)
                circles = [f for f in result["mesh"]["faces"] if f["type"] == "cylinder"]
                self.assertTrue(all(f["through"] for f in circles if f["inward"]))
                if kind == "fixture":
                    pin = [f for f in circles if f["op"] == "pin_bore"]
                    self.assertEqual(sorted(f["center"] for f in pin), [[34, 38, 26], [106, 38, 26]])
                    self.assertEqual([f["depth"] for f in pin], [16, 16])
                if kind == "enclosure":
                    self.assertTrue(all(f["depth"] == (13 if f["inward"] else 10) for f in circles))

    def test_blind_hole_with_matching_volume_fails_end_probe(self):
        plan = _design("bracket")
        tool = next(op for op in plan["ops"] if op["id"] == "foot_bore_1")
        tool["origin"][2] = 1
        plan["volume"] += math.pi * tool["radius"] ** 2
        with TemporaryDirectory() as scratch:
            with self.assertRaisesRegex(ValueError, "material at a bore"):
                kernel.build(plan, Path(scratch))

    def test_shifted_step_bores_fail_even_when_aggregate_measures_match(self):
        original, source, _, _ = self.results["bracket"]
        circles = [f for f in source["mesh"]["faces"] if f["type"] == "cylinder"]
        with TemporaryDirectory() as scratch:
            where = Path(scratch)
            other = kernel.build(_design("bracket", spacing=60), where)
            for field in ("area", "volume"):
                self.assertAlmostEqual(source["metrics"][field], other["metrics"][field])
            with self.assertRaisesRegex(ValueError, "STEP circular feature changed"):
                kernel._read_step((where / "model.step").read_bytes(), original,
                                  source["metrics"], circles)


    def test_extreme_material_ratios_and_decimals(self):
        cases = [
            _design("bracket", length=35, width=19, height=19, thickness=1, hole=16, spacing=17),
            _design("enclosure", length=600, width=400, height=300, thickness=0.8,
                    hole=1, offset=4, boss=3, boss_height=120),
            _design("fixture", length=159.137, width=58.161, height=30.553, thickness=7.002,
                    hole=9.457, gap=48.329, jaw=8.077),
        ]
        for i, plan in enumerate(cases):
            with self.subTest(case=i), TemporaryDirectory() as scratch:
                metrics = kernel.build(plan, Path(scratch))["metrics"]
                if i == 0:
                    self.assertGreater(metrics["mesh_quality"], 1)
                self.assertLessEqual(metrics["stl_relative_error"], 0.0005)
                self.assertLess(metrics["stl_max_error_mm"], 0.0001)
                self.assertAlmostEqual(metrics["volume"], plan["volume"], delta=1e-4)

    def test_repeatable_exports_in_separate_directories(self):
        plan, _, step, stl = self.results["bracket"]
        with TemporaryDirectory() as scratch:
            where = Path(scratch)
            kernel.build(plan, where)
            self.assertEqual((where / "model.step").read_bytes(), step)
            self.assertEqual((where / "model.stl").read_bytes(), stl)
        self.assertIn(b"1970-01-01T00:00:00+00:00", step)
        self.assertIn(b"PRODUCT('Forge','Forge solid',", step)

    def test_reject_invalid_primitives_before_modelling(self):
        for change in (
            {"action": "cut"}, {"shape": "unknown"}, {"id": "../escape"},
            {"size": [1, False, 2]}, {"origin": [0, 0, math.nan]},
            {"size": [1, 0, 2]}, {"size": [1, 2, math.inf]},
        ):
            with self.subTest(change=change), TemporaryDirectory() as scratch:
                request = _design("bracket")
                request["ops"][0].update(change)
                with self.assertRaises(ValueError):
                    kernel.build(request, Path(scratch))
                self.assertEqual(list(Path(scratch).iterdir()), [])

    def test_reject_wrong_analytic_reference_and_detached_features(self):
        plan = _design("bracket")
        bad_ops = [plan["ops"][0], dict(plan["ops"][1], origin=[0, 0, 200])]
        no_effect = [plan["ops"][0], dict(plan["ops"][2], origin=[300, 0, 0])]
        for change, message in (
            ({"ops": bad_ops}, "connected solid"),
            ({"ops": no_effect}, "material effect"),
            ({"volume": plan["volume"] + 1}, "volume"),
            ({"bounds": [0, 0, 0, 100, 56, 64]}, "bounds"),
        ):
            with self.subTest(message=message), TemporaryDirectory() as scratch:
                with self.assertRaisesRegex(ValueError, message):
                    kernel.build(plan | change, Path(scratch))
                self.assertEqual(list(Path(scratch).iterdir()), [])

    def test_never_overwrite_or_disclose_existing_file(self):
        with TemporaryDirectory(prefix="private-part ") as scratch:
            directory = Path(scratch)
            prior = directory / "model.step"
            prior.write_bytes(b"original")
            with self.assertRaises(ValueError) as raised:
                kernel.build(_design("bracket"), directory)
            self.assertNotIn("private-part", str(raised.exception))
            self.assertEqual(prior.read_bytes(), b"original")
            self.assertEqual(list(directory.iterdir()), [prior])

    def test_changed_bytes_block_publication(self):
        with TemporaryDirectory() as scratch, patch.object(Path, "read_bytes", return_value=b"x"):
            with self.assertRaisesRegex(ValueError, "changed"):
                kernel.build(_design("bracket"), Path(scratch))

    def test_reject_corrupt_binary_mesh(self):
        _, result, _, stl = self.results["bracket"]
        metrics = result["metrics"]
        count, = struct.unpack_from("<I", stl, 80)
        missing_facet = stl[:80] + struct.pack("<I", count - 1) + stl[134:]
        repeated_facet = stl[:134] + stl[84:134] + stl[184:]
        for broken in (
            b"", stl[:-1], stl + b"x", missing_facet, repeated_facet,
            stl[:84] + bytes(12) + stl[96:],
            stl[:96] + struct.pack("<f", math.nan) + stl[100:],
        ):
            with self.assertRaises(ValueError):
                kernel._read_stl(broken, metrics)

    def test_native_errors_are_sanitized(self):
        with TemporaryDirectory() as scratch, patch.object(
            kernel, "_construct", side_effect=RuntimeError("private-part path")
        ):
            with self.assertRaisesRegex(ValueError, "^Solid construction failed[.]$"):
                kernel.build(_design("bracket"), Path(scratch))


# Full boundary sweep for release qualification. This stays opt-in so a quick
# unittest run need not rebuild every variant. Keep field order explicit.
_SWEEP = {
    "bracket": (
        ("length", "width", "height", "thickness", "hole", "spacing"),
        [
            (24, 12, 12, 1, 1, 3),
            (500, 300, 300, 40, 50, 440),
            (103, 53, 53, 1, 50, 51),
            (59, 31, 31, 1, 28, 29),
            (35, 19, 19, 1, 16, 17),
            (500, 300, 300, 1, 1, 440),
            (151.107, 112.532, 51.004, 3.503, 3.002, 7.337),
        ],
    ),
    "enclosure": (
        ("length", "width", "height", "thickness", "hole", "offset", "boss", "boss_height"),
        [
            (25, 25, 8, 0.8, 1, 4, 3, 1),
            (600, 400, 300, 25, 26, 115, 60, 120),
            (600, 400, 300, 0.8, 1, 4, 3, 120),
            (61, 61, 123, 0.8, 26, 15.8, 28, 120),
            (25, 25, 123, 0.8, 7.6, 6.6, 9.6, 120),
            (100, 100, 46, 23, 1, 37, 25, 5),
            (180.001, 79.125, 127.11, 2.161, 6.33, 18.577, 23.121, 21.726),
        ],
    ),
    "fixture": (
        ("length", "width", "height", "thickness", "hole", "gap", "jaw"),
        [
            (40, 16, 12, 2, 1.5, 4, 2),
            (600, 300, 240, 60, 40, 300, 100),
            (92, 84, 44, 2, 40, 4, 2),
            (600, 300, 240, 2, 1.5, 400, 2),
            (159.137, 58.161, 30.553, 7.002, 9.457, 48.329, 8.077),
        ],
    ),
}


def sweep():
    """Run with python -m tests.test_kernel --sweep from a source checkout."""
    import hashlib
    import statistics
    import sys
    import time

    import OCP
    from forge import __version__

    runs = []
    for kind, (keys, cases) in _SWEEP.items():
        reference = None
        for values in [None, *cases, None]:
            params = dict(zip(keys, values, strict=True)) if values else {}
            design = catalog.design(kind, params)
            plan = catalog.plan(design)
            with TemporaryDirectory() as scratch:
                directory = Path(scratch)
                start = time.perf_counter()
                m = kernel.build(plan, directory)["metrics"]
                elapsed = time.perf_counter() - start
                hashes = {
                    fmt: hashlib.sha256((directory / f"model.{fmt}").read_bytes()).hexdigest()
                    for fmt in ("step", "stl")
                }
            if not all(m[k] for k in ("valid", "step_valid", "stl_valid", "probes_valid")):
                raise AssertionError("An export check failed.")
            if values is None:
                if reference is not None and hashes != reference:
                    raise AssertionError("Default exports changed on repetition.")
                reference = hashes
            runs.append({
                "design": design, "sha256": hashes, "build_seconds": elapsed,
                "mesh_quality": m["mesh_quality"], "bores": m["bore_count"],
                "material_probes": m["probe_count"], "step_probes": m["step_probe_count"],
                "volume_mm3": m["volume"], "step_volume_mm3": m["step_volume"],
                "stl_relative_error": m["stl_relative_error"],
                "stl_bounds_error_mm": m["stl_max_error_mm"],
            })

    times = [r["build_seconds"] for r in runs]
    return {
        "forge": __version__, "platform": sys.platform, "ocp": OCP.__version__,
        "count": len(runs), "defaults_repeated_identically": True,
        "build_seconds_excluding_imports": {
            "min": min(times), "median": statistics.median(times), "max": max(times),
        },
        "max_stl_relative_error": max(r["stl_relative_error"] for r in runs),
        "max_stl_bounds_error_mm": max(r["stl_bounds_error_mm"] for r in runs),
        "refinements": sum(r["mesh_quality"] > 1 for r in runs),
        "runs": runs,
    }


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["--sweep"]:
        print(json.dumps(sweep(), indent=2, allow_nan=False))
    else:
        unittest.main()
