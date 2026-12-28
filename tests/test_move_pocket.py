"""Rigid translations of a locating nest with a fixed plate datum."""
from pathlib import Path
import unittest

from forge import catalog, features, feature_history as history, graph


class PocketMove(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / "examples/nest.features.json"
        self.doc = features.loads(path.read_bytes())
        self.original = features.dumps(self.doc)

    def tearDown(self):
        self.assertEqual(features.dumps(self.doc), self.original)

    def test_default_and_linked_are_distinct(self):
        absolute = history.edit(self.doc, {"seat_x": 14})
        moved = history.move_pocket(self.doc, "seat", {"x": "1.4 cm"})
        self.assertEqual(absolute["fields"]["lift_x"]["mm"], 37)
        self.assertEqual(moved["fields"]["lift_x"]["mm"], 39)
        self.assertEqual(moved["fields"]["mount_pitch_x"], {"layout": "symmetric"})

    def test_repeated_moves_and_reverse(self):
        first = history.History.first(self.doc)
        timeline = first
        reference = features.compile_design(self.doc)["reference"]
        for x, y in [(60, 30), (76, 24), (12, 20)]:
            doc = history.move_pocket(timeline.current, "seat", {"x": x, "y": y})
            timeline = timeline.change(doc)
            current = features.compile_design(doc)["reference"]
            self.assertEqual(current["owners"], reference["owners"])
            for name, old in reference["bores"].items():
                a, b, z = old["center"]
                expected = [a+x-12, b+y-20, z] if old["target"] == "seat" else old["center"]
                self.assertEqual(current["bores"][name], dict(old, center=expected))
        self.assertEqual(timeline.current, first.current)
        self.assertEqual(history.History.unpack(timeline.move(-1).pack()).move(1), timeline)

    def test_web_threshold_no_partial_move(self):
        history.move_pocket(self.doc, "seat", {"x": 76})
        with self.assertRaises(features.Conflict) as ctx:
            history.move_pocket(self.doc, "seat", {"x": 76.001})
        self.assertEqual(ctx.exception.conflicts, ("datum", "seat"))
        for target, coords in [("base", {"x": 2}), ("seat", {"y": 50}), ("seat", {"x": "nan"}),
                               ("seat", {"x": 12, "length": 50}), ("missing", {"x": 4})]:
            with self.assertRaises(catalog.DesignError):
                history.move_pocket(self.doc, target, coords)

    def test_shared_and_driven_coordinates_remain_bound(self):
        doc = features.loads(self.original)
        doc["features"][-1]["y"] = "lift_y"
        del doc["fields"]["datum_y"]
        features.compile_design(doc)
        with self.assertRaisesRegex(catalog.DesignError, "lift_y"):
            history.move_pocket(doc, "seat", {"y": 30})
        doc = features.loads(self.original)
        doc["driver"] = graph.upgrade(catalog.design("enclosure"), source="default")
        doc["fields"]["lift_y"] = {"driver": "height"}
        features.compile_design(doc)
        with self.assertRaisesRegex(catalog.DesignError, "lift_y"):
            history.move_pocket(doc, "seat", {"y": 30})
        with self.assertRaises(catalog.DesignError):
            history.move_pocket(history.derived_case(), "well", {"x": 12})

    def test_fit_with_two_invalid_intermediate_poses(self):
        linked = history.center_hole(self.doc, "lift")
        doc = history.edit(linked, dict(seat_length=90, seat_width=60), resize=(4, 3, 2, {}))
        start = history.History.first(doc)
        with self.assertRaisesRegex(features.Conflict, "datum"):
            history.move_pocket(doc, "seat", {"x": 48, "y": 8})
        with self.assertRaisesRegex(features.Conflict, "wall"):
            history.edit(doc, {"seat_length": 74, "seat_width": 72})
        fit = history.fit_pocket(doc, "seat", dict(x="4.8 cm", y=8, length=74, width=72))
        # The only old route tested here needs three valid edits in a specific order.
        shorter = history.edit(doc, {"seat_length": 74})
        moved = history.move_pocket(shorter, "seat", {"x": 48, "y": 8})
        self.assertEqual(fit, history.edit(moved, {"seat_width": 72}))
        ref = features.compile_design(fit)["reference"]
        before = features.compile_design(doc)["reference"]
        self.assertEqual(ref["owners"], before["owners"])
        self.assertEqual(ref["bores"]["datum"], before["bores"]["datum"])
        self.assertEqual(ref["bores"]["lift"]["center"], [85, 44, 2])
        for row, y in enumerate((16, 72), 1):
            for col, x in enumerate((56, 85, 114), 1):
                self.assertEqual(ref["bores"][f"mount__r{row}c{col}"]["center"], [x, y, 2])
        second = history.fit_pocket(fit, "seat", dict(x=42, y=12, length=80, width=60))
        restored = history.fit_pocket(second, "seat", dict(x=12, y=20, length=90, width=60))
        self.assertEqual(restored, start.current)
        chain = start.change(fit).change(second)
        self.assertEqual(history.History.unpack(chain.move(-2).pack()).move(2), chain)
        self.assertEqual(doc, start.current)

    def test_fit_keeps_mixed_layout_and_other_host(self):
        doc = history.edit(self.doc, {"lift_x": "=center", "mount_pitch_y": 24})
        doc, tag = history.append(doc, "pocket", None, dict(x=104, y=10, length=16, width=16, depth=2))
        doc, other = history.append(doc, "hole", tag, dict(x=112, y=18, diameter=3))
        doc = history.center_hole(doc, other)
        result = history.fit_pocket(doc, "seat", dict(x=16, length=70, width=60, y=12))
        after = features.compile_design(result)["reference"]["bores"]
        self.assertEqual(after["lift"]["center"], [51, 32, 2])
        self.assertEqual(after["mount__r2c2"]["center"], [78, 44, 2])
        self.assertEqual(after[other], features.compile_design(doc)["reference"]["bores"][other])
        self.assertEqual(result["fields"]["mount_pitch_y"], doc["fields"]["mount_pitch_y"])

    def test_invalid_fit_is_atomic(self):
        for pose in (dict(x=52.001, y=8, length=74, width=72), dict(x=14, width=2),
                     dict(y=10, length="nan"), dict(x=12, depth=4), {}):
            with self.subTest(pose=pose), self.assertRaises(catalog.DesignError):
                history.fit_pocket(self.doc, "seat", pose)
            self.assertEqual(features.dumps(self.doc), self.original)
        shared = features.loads(self.original)
        shared["features"][-1]["y"] = "seat_width"
        del shared["fields"]["datum_y"]
        driven = features.loads(self.original)
        driven["driver"] = graph.upgrade(catalog.design("enclosure"), source="default")
        driven["fields"]["seat_width"] = {"driver": "height"}
        for doc in (shared, driven):
            before = features.dumps(doc)
            with self.assertRaisesRegex(catalog.DesignError, "seat_width"):
                history.fit_pocket(doc, "seat", dict(x=16, width=42))
            self.assertEqual(features.dumps(doc), before)
