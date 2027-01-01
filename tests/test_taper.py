"""Six-sided extrusions, sloping-wall clearance and v5 history isolation."""
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from forge import catalog, diameters, features as f, feature_handoff, feature_history as h


class TaperTests(TestCase):
    def setUp(self):
        self.original = f.loads((Path(__file__).resolve().parents[1] / "examples/saddle.features.json").read_bytes())
        self.design = h.taper(self.original, [32, 24, 20, 30])

    def test_measurements_and_datum(self):
        spec = f.compile_design(self.design)
        self.assertAlmostEqual(spec["plan"]["volume"], 98760 - 428*math.pi)
        grown = h.edit(self.design, {"length": 156, "width": 92, "cut4_x": "=right 20"})
        self.assertEqual(grown["format"], f.V5)
        holes = f.compile_design(grown)["reference"]["bores"]
        self.assertEqual(holes["cut4"]["center"], [136, 72, 5])
        self.assertEqual(holes["cut2__r1c1"]["center"], [30, 24, 3])
        self.assertEqual(h.center_hole(grown, "cut4")["format"], f.V5)

    def test_clearance_tangent_to_inset_line(self):
        # For a 3:4:5 slope the signed distance is exactly 5 mm here.
        doc, key = h.append(f.plate(), "hole", "base", dict(x=100, y=21.25, diameter=8))
        shape = h.taper(doc, [40, 30, 10, 10])
        spec = f.compile_design(shape)
        self.assertEqual(diameters.limit(spec, [key]), (8, "cut1 / lower"))
        with self.assertRaises(f.Conflict) as ctx:
            h.edit(shape, {"cut1_y": "21.249"})
        self.assertEqual(ctx.exception.code, "slope")
        self.assertIn("lower_y", ctx.exception.conflicts)
        self.assertEqual(spec["design"], shape)

    def test_rectangle_corner_and_bore_collisions(self):
        blank, _ = h.append(f.plate(), "pocket", None, dict(x=90, y=5, length=20, width=25, depth=4))
        with self.assertRaises(f.Conflict) as ctx:
            h.taper(blank, [30, 30, 8, 8])
        self.assertEqual(ctx.exception.code, "slope")
        for trims, tag in (([42, 30, 26, 26], "cut3"), ([10, 10, 42, 30], "cut4")):
            with self.assertRaises(f.Conflict) as ctx:
                h.taper(self.design, trims)
            self.assertIn(tag, ctx.exception.conflicts)

    def test_collapsed_profile_and_aliases(self):
        for values in ([1, 44, 1, 40], [0, 2, 1, 3], [140, 1, 1, 2], [1, 2, 3, "2 kg"]):
            with self.assertRaises(catalog.DesignError):
                h.taper(self.original, values)
        bad = f.loads(f.dumps(self.design))
        bad["features"][0]["upper_y"] = "lower_x"
        with self.assertRaises(f.Conflict) as error:
            f.compile_design(bad)
        self.assertEqual(error.exception.code, "trim_ref")
        with self.assertRaises(f.Conflict):
            f.compile_design(dict(self.design, format=f.V4))

    def test_restore_with_legacy_and_other_version_slots(self):
        before = h.History.first(self.original)
        current = before.change(self.design)
        for copy in (current.rc2_copy, current.rc3_copy):
            with self.assertRaises(catalog.DesignError):
                copy()
        with TemporaryDirectory() as d:
            path = Path(d)
            legacy = path / "features.v4.current.json"
            legacy.write_bytes(before.pack())
            store = h.Checkpoints(path)
            self.assertEqual(store.read(), (None, False))
            store.update(current.move(-1))
            store.update(current)
            # Compatible builds share the storage family even when the package version changes.
            with mock.patch("forge.__version__", "0.2.0.dev18+f1912.3"):
                compatible = h.Checkpoints(path)
                self.assertEqual(compatible.latest, path / "features.v16.f1912-s1.current.json")
                self.assertEqual(compatible.read(), (current, False))
            # Exercise a different v16 namespace in the same directory, including clear().
            with mock.patch.object(h, "FEATURE_PREFIX", feature_handoff.SOURCES["dev17"][1]):
                other = h.Checkpoints(path)
                self.assertNotEqual(store.latest, other.latest)
                self.assertEqual(other.read(), (None, False))
                other.update(before)
                self.assertEqual(other.read(), (before, False))
                other.clear()
                self.assertFalse(other.latest.exists())
            self.assertEqual(store.read(), (current, False))
            store.latest.write_bytes(b"{")
            recovered, damaged = store.read()
            self.assertTrue(damaged)
            self.assertEqual(recovered.move(1), current)
            store.clear()
            self.assertEqual(legacy.read_bytes(), before.pack())
