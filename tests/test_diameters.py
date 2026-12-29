"""Shared hole dimensions across hosts, history and independent clearances."""
from pathlib import Path
from unittest import TestCase

from forge import catalog, diameters as d, features as f, feature_history as h


class DiameterTests(TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / "examples/organizer.features.json"
        self.base = f.loads(path.read_bytes())
        self.linked = d.change(self.base, "cut4", "share", "cut3")

    def test_equal_value_is_not_a_constraint(self):
        equal = d.change(self.base, "cut4", "size", "4 mm")
        self.assertEqual(f.compile_design(equal)["plan"], f.compile_design(self.linked)["plan"])
        self.assertEqual(d.members(equal, "cut3"), ["cut3"])
        self.assertEqual(d.members(self.linked, "cut3"), ["cut3", "cut4"])
        self.assertNotEqual(f.compile_design(equal)["fingerprint"], f.compile_design(self.linked)["fingerprint"])

    def test_limit_and_rollback(self):
        original = f.dumps(self.linked)
        with self.assertRaises(d.DiameterLimit) as err:
            d.change(self.linked, "cut3", "size", "9.001")
        self.assertEqual(err.exception.targets, ["cut4__r1c1", "cut4__r1c2"])
        self.assertEqual(original, f.dumps(self.linked))
        a = d.change(self.linked, "cut3", "size", "0.9 cm")
        self.assertEqual(a, d.change(self.linked, "cut4", "size", "9"))
        holes = f.compile_design(a)["reference"]["bores"]
        self.assertEqual(sorted(b["radius"] for b in holes.values()), [3]+[4.5]*7)

    def test_detach_and_remove_donor(self):
        triple = d.change(self.linked, "cut5", "share", "cut4")
        separate = d.change(triple, "cut4", "detach")
        self.assertEqual(d.members(separate, "cut5"), ["cut3", "cut5"])
        self.assertEqual(d.members(separate, "cut4"), ["cut4"])
        removed = h.remove(triple, 6)
        added, key = h.append(removed, "hole", "cut1", dict(x=30, y=30, diameter=4))
        self.assertNotEqual(key, "cut3")
        self.assertEqual(d.members(added, key), [key])
        self.assertEqual(d.members(added, "cut5"), ["cut4", "cut5"])

    def test_wall_history(self):
        wall = h.edit(self.base, {"cut5_x": "=right 10 mm"})
        shared = d.change(wall, "cut5", "share", "cut3")
        after = d.change(shared, "cut3", "size", "8 mm")
        history = h.History.first(wall).change(shared).change(after).move(-1)
        saved = h.History.unpack(history.pack())
        self.assertEqual(saved.move(-1).current, wall)
        self.assertEqual(saved.move(1).current, after)
        self.assertEqual(after["format"], f.V4)
        self.assertEqual(after["fields"]["cut5_x"], wall["fields"]["cut5_x"])

    def test_independent_neighbors_and_pockets(self):
        doc, a = h.append(f.plate(), "hole", "base", dict(x=25, y=25, diameter=4))
        doc, b = h.append(doc, "hole", "base", dict(x=35, y=25, diameter=6))
        self.assertEqual(d.limit(f.compile_design(doc), [a])[0], 12)
        self.assertEqual(d.limit(f.compile_design(doc), [a, b])[0], 9)
        self.assertEqual(d.limit(f.compile_design(self.base), ["cut5"])[0], 18)
        doc, key = h.append(self.base, "hole", "base", dict(x=5, y=40, diameter=3))
        self.assertEqual(d.limit(f.compile_design(doc), [key])[0], 8)

    def test_reject_ambiguous_dimensions(self):
        self.assertFalse(d.groups(h.derived_case()))
        mixed = f.loads(f.dumps(self.base))
        mixed["features"][-1]["diameter"] = "cut4_pitch_x"
        h.prune(mixed)
        self.assertNotIn("cut5", d.groups(f.compile_design(mixed)["design"]))
        for key, action, value in (("cut3", "share", "cut4"), ("cut5", "detach", None),
                                   ("cut1", "share", "cut4"), ("cut3", "share", "unknown")):
            with self.assertRaises(catalog.DesignError):
                d.change(self.linked, key, action, value)


class JoinTests(TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / "examples/alignment.features.json"
        self.doc = f.loads(path.read_bytes())

    def test_recompute_both_sides_and_preserve_source_peers(self):
        spec = f.compile_design(self.doc)
        self.assertEqual(d.limit(spec, ["cut2", "cut3"])[0], 6)
        report = d.inspect_link(spec, "cut2", "cut1")
        self.assertEqual(report["maximum_mm"], 9)
        self.assertEqual(report["stays"], ["cut3"])
        self.assertEqual(report["conflicts"], [[f"cut1__r{i}c1", f"cut2__r{i}c1"] for i in (1, 2)])
        self.assertEqual(len(report["holes"]), 4)
        self.assertFalse(d.inspect_link(spec, "cut2", "cut1", "9")["conflicts"])

    def test_atomic_resize_and_replay(self):
        before = h.History.first(self.doc)
        for bad in ("9.001", "0", "10 cm", "1 kg"):
            with self.assertRaises(catalog.DesignError):
                d.change(self.doc, "cut2", "join_at", "cut1", bad)
        self.assertEqual(before.current, self.doc)
        after = d.change(self.doc, "cut2", "join_at", "cut1", "9 mm")
        saved = h.History.unpack(before.change(after).pack())
        self.assertEqual(saved.cursor, 1)
        self.assertEqual(saved.move(-1).current, self.doc)
        self.assertEqual(saved.current["fields"]["cut3_x"], self.doc["fields"]["cut3_x"])
        self.assertEqual(d.members(saved.current, "cut3"), ["cut3"])
        self.assertEqual(d.members(saved.current, "cut2"), ["cut1", "cut2"])

    def test_relocate_after_tree_reorder_and_resize(self):
        self.doc["features"][2:] = self.doc["features"][2:][::-1]
        changed = d.change(self.doc, "cut2", "join_at", "cut1", "8")
        moved = h.edit(changed, {"length": "144 mm", "width": "80 mm"})
        bores = f.compile_design(moved)["reference"]["bores"]
        self.assertEqual(bores["cut3"]["center"], [126, 36, 6])
        self.assertEqual(bores["cut1__r2c1"]["center"], [32, 62, 6])
        self.assertEqual(bores["cut3"]["radius"], 2)
        self.assertEqual(bores["cut2__r1c1"]["radius"], 4)
        self.assertEqual(bores["cut1__r1c1"]["radius"], 4)
