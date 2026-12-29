"""Dimensioned topology edits across all directions and the loop seam."""
from pathlib import Path
import unittest

from forge import catalog, features, feature_history as history, outline, sketch_linear as sk
from forge.splice import splice


def ref(doc, index):
    return outline.edge_table(features.compile_design(doc))[index]["ref"]


def cut(doc, i=6, side="last", **values):
    params = dict(offset="6", width="8", depth="4")
    params.update(values)
    return splice(doc, dict(ref=ref(doc, i), mode="split", keep=side, **params))


def merge(doc, i=6, side="last"):
    return splice(doc, dict(ref=ref(doc, i), mode="merge", keep=side))


class Notch(unittest.TestCase):
    def setUp(self):
        sample = Path(__file__).resolve().parents[1] / "examples/symmetric-seat.solved.json"
        self.doc = features.loads(sample.read_bytes())

    def test_round_trip_all_edges_and_sides(self):
        for i in range(12):
            for side in ("first", "last"):
                with self.subTest(i=i, side=side):
                    change = cut(self.doc, i, side)
                    self.assertEqual(len(change["sketch"]["rules"]), 16)
                    self.assertEqual(merge(change, i, side), self.doc)

    def test_atomic_reject(self):
        original = features.dumps(self.doc)
        # 95 mm at X=122..130 still leaves a valid 5 mm web and misses all bores.
        self.assertEqual(merge(cut(self.doc, depth="95")), self.doc)
        for patch in (dict(width="0"), dict(offset="65"), dict(depth="101"),
                      dict(offset="3 cm", width="12", depth="8 cm"), dict(depth=True)):
            with self.subTest(patch=patch), self.assertRaises(catalog.DesignError):
                cut(self.doc, **patch)
        with self.assertRaises(catalog.DesignError):
            cut(self.doc, side="")
        with self.assertRaises(catalog.DesignError):
            splice(cut(self.doc), dict(ref=ref(self.doc, 6), mode="merge", keep="last"))
        self.assertEqual(features.dumps(self.doc), original)

    def test_reject_other_dependencies_and_wrong_choice(self):
        split = cut(self.doc)
        with self.assertRaises(sk.ConstraintError) as ctx:
            merge(split, side="first")
        self.assertEqual(ctx.exception.rows, (4, 12, 15))
        # Same shape, but the upper left rim now depends on a shoulder to be deleted.
        rules = split["sketch"]["rules"][:]
        rules[5] = "E15 = E7"
        dependent = sk.apply(split, rules)
        self.assertEqual(dependent["features"], split["features"])
        with self.assertRaises(sk.ConstraintError) as ctx:
            merge(dependent)
        self.assertIn(5, ctx.exception.rows)
        with self.assertRaises(catalog.DesignError):
            merge(split, i=7)

    def test_locator_reselection_and_history(self):
        raw = features.loads((Path(__file__).resolve().parents[1] /
                              "examples/symmetric-seat.features.json").read_bytes())
        a = history.mark_stop(raw, ref(raw, 6))
        b = history.mark_guide(a, ref(a, 9))
        old = history.History.first(b)
        constrained = sk.apply(b, self.doc["sketch"]["rules"])
        split = cut(constrained)
        self.assertNotEqual(split["stop"]["id"], b["stop"]["id"])
        self.assertEqual(split["guide"], b["guide"])
        self.assertEqual(split["stop"]["start"], [122, 100])
        self.assertEqual(split["stop"]["end"], [64, 100])
        merged = merge(split)
        self.assertEqual(merged["guide"], b["guide"])
        self.assertNotIn(merged["stop"]["id"], (b["stop"]["id"], split["stop"]["id"]))
        timeline = old.change(constrained).change(split).change(merged)
        redo = history.History.unpack(timeline.move(-3).pack())
        self.assertEqual(redo.current, b)
        self.assertEqual(redo.move(2).current, split)
        self.assertEqual(redo.move(3), timeline)

    def test_nested_and_order(self):
        first = cut(self.doc, 6)
        second = cut(first, 1, "first")
        with self.assertRaises(catalog.DesignError):
            cut(second)
        self.assertEqual(merge(merge(second, 10), 1, "first"), self.doc)
        self.assertEqual(merge(merge(second, 1, "first"), 6), self.doc)
        reordered = sk.apply(first, first["sketch"]["rules"][::-1])
        self.assertEqual(merge(reordered)["sketch"]["rules"], self.doc["sketch"]["rules"][::-1])
