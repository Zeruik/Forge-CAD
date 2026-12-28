"""Small synthetic meshes and Forge bundle transport. No CAD or GUI runtime."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import math
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import zipfile

from forge import catalog, delivery
from forge.jobs import Product
from forge.plugins import compile_design
from forge.projects import Timeline
from tools import compare_exports as tool


def cube(*, diagonal=False, offset=(0, 0, 0), tilt=0):
    """Unit cube with optional shear, translation or changed top-face diagonal."""
    dx, dy, dz = offset
    corners = [(x + dx, y + dy, z + dz + tilt*x) for z in (0, 1)
               for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    if diagonal:
        faces[1] = (5, 6, 7, 4)
    result = []
    for indices in faces:
        a, b, c, d = (corners[i] for i in indices)
        result.extend(((a, b, c), (a, c, d)))
    return result


def binary(faces):
    data = bytearray(tool._HEADER + struct.pack("<I", len(faces)))
    for a, b, c in faces:
        u, v, w = (b[i] - a[i] for i in range(3))
        x, y, z = (c[i] - a[i] for i in range(3))
        n = (v*z - w*y, w*x - u*z, u*y - v*x)
        scale = math.hypot(*n) or 1
        data.extend(struct.pack("<12fH", *(k/scale for k in n), *a, *b, *c, 0))
    return bytes(data)


class MeshTests(TestCase):
    def test_cyclic_start_preserves_orientation_but_reversal_does_not(self):
        a, b, c = cube()[0]
        self.assertEqual(tool._oriented(a, b, c), tool._oriented(b, c, a))
        self.assertNotEqual(tool._oriented(a, b, c), tool._oriented(c, b, a))

    def test_oriented_plane_boundaries_cancel_only_interior_edges(self):
        a = tool._mesh(binary(cube()))
        b = tool._mesh(binary(cube(diagonal=True)))
        self.assertEqual(a.topology, {"vertices": 8, "edges": 18, "facets": 12,
                                      "euler": 2, "genus": 0, "closed_components": 1})
        self.assertEqual(a.volume, 1)
        self.assertEqual(a.boundaries.total(), 24)
        self.assertEqual(a.boundaries, b.boundaries)
        self.assertEqual(a.vertices, b.vertices)
        self.assertEqual(tool._difference(a.triangles, b.triangles), {"left_only": 2, "right_only": 2})
        self.assertEqual({key for key, _, _ in a.boundaries},
                         {(i, side, float(side > 0)) for i in range(3) for side in (-1, 1)})
        shifted = tool._mesh(binary(cube(offset=(0, 0, 1))))
        self.assertNotEqual(a.boundaries, shifted.boundaries)
        self.assertNotEqual(a.vertices, shifted.vertices)

    def test_tilted_quads_are_not_reduced_to_boundaries(self):
        a = tool._mesh(binary(cube(tilt=0.25)))
        b = tool._mesh(binary(cube(tilt=0.25, diagonal=True)))
        self.assertEqual(a.vertices, b.vertices)
        self.assertEqual(a.boundaries, b.boundaries)
        self.assertNotEqual(a.non_axis, b.non_axis)
        self.assertEqual(a.volume, b.volume)

    def test_open_repeated_inverted_disconnected_pinched_and_degenerate(self):
        faces = cube()
        for case, code in [
            (faces[:-1], "open_edge"),
            (faces + faces[:1], "repeated_directed_edge"),
            ([(a, c, b) for a, b, c in faces], "inverted_or_empty"),
            (faces + cube(offset=(2, 2, 2)), "disconnected_mesh"),
            (faces + cube(offset=(1, 1, 1)), "invalid_vertex_fan"),
            ([(faces[0][0],) * 3], "degenerate_or_bad_normal"),
        ]:
            with self.subTest(code=code), self.assertRaisesRegex(tool.Invalid, code):
                tool._mesh(binary(case))

    def test_binary_size_normal_attribute_and_coordinates(self):
        valid = binary(cube())
        bad = [valid[:-1], valid + b"!", b"?" + valid[1:], valid[:80] + struct.pack("<I", 60_001)]
        for offset, fmt, value in [(84, "<f", 1), (96, "<f", math.nan),
                                   (96, "<f", 10001), (132, "<H", 1)]:
            row = bytearray(valid)
            struct.pack_into(fmt, row, offset, value)
            bad.append(row)
        for sample in bad:
            with self.assertRaises(tool.Invalid):
                tool._mesh(sample)


class CommandTests(TestCase):
    # Patch only the catalogue dimensions for the transport fixture. The unit
    # cube and STEP marker below serve as test data, never as CAD evidence.
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.left = Path(folder.name) / "synthetic-a.zip"
        self.right = Path(folder.name) / "synthetic-b.zip"
        self.timeline = Timeline.first(catalog.design("bracket"))
        self.spec = compile_design(self.timeline.current)
        self.spec["plan"].update(volume=1, bounds=[0, 0, 0, 1, 1, 1])
        self.enterContext(mock.patch.object(tool, "compile_design", return_value=self.spec))
        self.enterContext(mock.patch.object(delivery, "compile_design", return_value=self.spec))
        self.write(self.left)

    def write(self, path, *, faces=None, timeline=None, step_tag=b"STUB", metrics=None):
        timeline = timeline or self.timeline
        bounds = self.spec["plan"]["bounds"]
        m = dict(solids=1, volume=1, step_volume=1, stl_volume=1, bounds=bounds,
                 step_bounds=bounds, stl_bounds=bounds, stl_facets=12, valid=True,
                 closed=True, probes_valid=True, step_valid=True, stl_valid=True)
        m.update(metrics or {})
        step = (b"ISO-10303-21;\n" + step_tag + b"\nMANIFOLD_SOLID_BREP("
                b") SI_UNIT(.MILLI.,.METRE.)\nEND-ISO-10303-21;")
        product = Product(timeline.fingerprint, m, {}, step, binary(faces or cube()), {})
        path.write_bytes(delivery.bundle(timeline, product))

    def run_cli(self, expected=0, *flags):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            result = tool.main([str(self.left), str(self.right), *flags])
        self.assertEqual(result, expected, err.getvalue())
        for path in (self.left, self.right):
            self.assertNotIn(path.name, out.getvalue() + err.getvalue())
        if result == 2:
            self.assertEqual(out.getvalue(), "")
            return json.loads(err.getvalue())
        self.assertEqual(err.getvalue(), "")
        return json.loads(out.getvalue())

    def test_classification_and_strict_byte_mode(self):
        for faces, tag in (
            (cube(), "identical_bytes"),
            (cube()[::-1], "record_order_only"),
            ([(b, c, a) for a, b, c in cube()], "same_oriented_multiset"),
            (cube(diagonal=True), "axis_planes_same_boundary"),
        ):
            with self.subTest(tag=tag):
                self.write(self.right, faces=faces)
                report = self.run_cli()
                self.assertEqual(report["stl_comparison"], tag)
                self.assertTrue(report["matches"])
                self.run_cli(int(tag != "identical_bytes"), "--strict")

    def test_non_axis_change_is_a_mismatch_even_with_identical_volume(self):
        self.spec["plan"]["bounds"][-1] = 1.25
        self.write(self.left, faces=cube(tilt=0.25))
        self.write(self.right, faces=cube(tilt=0.25, diagonal=True))
        report = self.run_cli(1)
        self.assertFalse(report["same"]["non_axis_triangles"])
        self.assertTrue(report["same"]["stl_volume"])
        self.assertFalse(report["matches"])

    def test_history_active_revision_and_step_bytes_are_separate(self):
        trial = self.timeline.change(catalog.design("bracket", {"length": 110}))
        self.write(self.right, timeline=trial.move(0))
        same = self.run_cli()["same"]
        self.assertFalse(same["project_bytes"])
        self.assertTrue(same["active_design"])
        self.write(self.right, timeline=trial)
        self.assertFalse(self.run_cli(1)["same"]["active_design"])
        self.write(self.right, step_tag=b"OTHER")
        self.assertFalse(self.run_cli(1)["same"]["step_bytes"])

    def test_corrupt_truncated_and_excessive_zip_rejected(self):
        self.run_cli(2)  # missing input
        raw = self.left.read_bytes()
        self.right.write_bytes(raw[:-5])
        self.assertEqual(self.run_cli(2)["error"], "zip_directory")
        with mock.patch.object(tool, "_MAX_ZIP", len(raw) - 1):
            self.run_cli(2)
        with zipfile.ZipFile(self.left) as source, zipfile.ZipFile(self.right, "w") as changed:
            for key in source.namelist():
                changed.writestr(key, source.read(key) + (b"!" if key == "model.stl" else b""))
        self.assertEqual(self.run_cli(2)["error"], "invalid_or_unreadable_bundle")

    def test_integrity_alone_cannot_certify_facet_or_receipt_validity(self):
        self.write(self.right, faces=cube()[:-1])
        delivery.check_bundle(self.right.read_bytes())
        self.assertEqual(self.run_cli(2)["error"], "open_edge")
        self.write(self.right, metrics={"stl_volume": 2})
        self.assertEqual(self.run_cli(2)["error"], "receipt_mesh")
        self.write(self.right, metrics={"step_valid": False})
        self.assertEqual(self.run_cli(2)["error"], "receipt_solid")
