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
