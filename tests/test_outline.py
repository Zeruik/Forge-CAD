"""Orthogonal plate boundaries, version negotiation and immutable revisions."""
import json
from pathlib import Path
import unittest

from forge import catalog, feature_history as h, features as f, outline


class OutlineTests(unittest.TestCase):
    def setUp(self):
        folder = Path(__file__).resolve().parents[1] / "examples"
        self.original = f.loads((folder / "clearance.features.json").read_bytes())
        self.points = json.loads((folder / "clearance.side.json").read_bytes())["points_mm"]

    def test_close_winding_and_numeric_domain(self):
        for bad in (self.points[:-1], self.points[::-1], self.points*2, [self.points[0]] + self.points,
                    [[0, 0], [8, 0], [5, 8], [0, 8], [0, 0]],
                    [[0, 0], [8, 0], [3, 0], [3, 8], [0, 8], [0, 0]]):
            with self.assertRaises(outline.OutlineError):
                outline.analyze(bad)
        for number in (False, None, "0", float("nan"), float("inf"), -1, 601):
            with self.assertRaises(outline.OutlineError):
                outline.analyze([[number, 0]] + self.points[1:])

    def test_touch_cross_and_web(self):
        for x in (95, 96, 96.99, 97):
            self.points[3][0] = self.points[4][0] = x
            if x == 97:
                h.set_outline(self.original, self.points)
            else:
                with self.assertRaises(outline.OutlineError) as caught:
                    h.set_outline(self.original, self.points)
                self.assertEqual(len(caught.exception.edges), 2)
        for y in (53, 52.999):
            self.points[8][1] = self.points[9][1] = y
            if y == 53:
                h.set_outline(self.original, self.points)
            else:
                with self.assertRaisesRegex(outline.OutlineError, "E9 .*cut3"):
                    h.set_outline(self.original, self.points)

    def test_notch_between_pocket_corners(self):
        notch = [[0, 0], [144, 0], [144, 90], [30, 90], [30, 70], [20, 70], [20, 90], [0, 90], [0, 0]]
        for x in (10, 40):
            for y in (12, 78):
                self.assertGreater(outline.clearance(notch, x, y)[0], 1)
        with self.assertRaisesRegex(outline.OutlineError, "cut1"):
            h.set_outline(self.original, notch)

    def test_revisions_and_detachment(self):
        design = h.set_outline(self.original, self.points)
        spec = f.compile_design(design)
        self.points[0][0] = 1
        spec["plan"]["ops"][0]["points"][1][0] = 0
        self.assertEqual(spec["design"], design)
        self.assertEqual(design["features"][0]["points"][:2], [[0, 0], [144, 0]])
        old = h.History.first(self.original)
        new = old.change(design)
        back = new.move(-1)
        self.assertEqual(json.loads(back.pack())["format"], h.V6)
        self.assertEqual(h.History.unpack(back.pack()).move(1), new)
        self.assertEqual(back.current, old.current)
        self.assertEqual(h.edit(design, {"cut4_x": "=right 21"})["format"], f.V6)
        for copy in (new.rc2_copy, new.rc3_copy):
            with self.assertRaises(catalog.DesignError):
                copy()
        with self.assertRaises(catalog.DesignError):
            f.compile_design(dict(design, format=f.V5))

    def test_stale_number_cannot_target_a_different_edge(self):
        doc = h.set_outline(self.original, self.points)
        table = outline.edge_table(f.compile_design(doc))
        ref = table[3]["ref"]
        moved = h.move_edge(doc, (ref, "11.8 cm"))
        self.assertEqual(moved["features"][0]["points"][3:5], [[118, 30], [118, 60]])
        for stale in (ref, "E4", ref + "0"):
            with self.assertRaisesRegex(catalog.DesignError, "Stale"):
                h.move_edge(moved, (stale, "110"))
        top = h.set_outline(doc, self.points[:2]+self.points[6:])
        with self.assertRaisesRegex(catalog.DesignError, "Stale"):
            h.move_edge(top, (ref, "110"))
        restored = h.History.first(doc).change(moved).move(-1)
        self.assertEqual(h.move_edge(restored.current, (ref, "118")), moved)
        with self.assertRaises(outline.OutlineError):
            h.move_edge(doc, (ref, "95"))

    def test_no_implicit_detach(self):
        for doc in (h.derived_case(), h.taper(f.plate(), [10]*4)):
            before = f.dumps(doc)
            with self.assertRaises(catalog.DesignError):
                h.set_outline(doc, self.points)
            self.assertEqual(f.dumps(doc), before)
