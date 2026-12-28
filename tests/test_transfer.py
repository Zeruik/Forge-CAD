"""Replace a fixture seat while preserving the original drilling pattern."""
from pathlib import Path
import unittest

from forge import catalog, feature_history as h, features as f


def recut(doc, **changes):
    dimensions = dict(x=8, y=16, length=98, width=64, depth=4)
    return h.append(doc, "pocket", None, {**dimensions, **changes}, adopt=True)


def bores(doc):
    return f.compile_design(doc)["reference"]["bores"]


class PocketTransfer(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[1] / "examples/nest.features.json"
        centered = h.center_hole(f.loads(path.read_bytes()), "lift")
        self.seat = h.edit(centered, {"seat_length": 90, "seat_width": 60}, resize=(4, 3, 2, {}))
        self.flat = h.release_pocket(self.seat, "seat")

    def test_replace_and_restore(self):
        original = h.History.first(self.seat)
        with self.assertRaisesRegex(catalog.DesignError, "mount, lift"):
            h.remove(self.seat, 3)
        flat = h.release_pocket(self.seat, "seat")
        self.assertEqual(self.seat, original.current)
        self.assertFalse(any(k.startswith("seat_") for k in flat["fields"]))
        for key, value in (("lift_x", 57), ("lift_y", 50), ("mount_pitch_x", 37), ("mount_pitch_y", 44)):
            self.assertEqual(flat["fields"][key], {"mm": value, "source": "manual"})
        new, tag = recut(flat, length="9.8 cm")
        deep = h.edit(new, {tag + "_depth": 7})
        old = bores(self.seat)
        self.assertEqual(len(old), 8)
        for doc, target, depth in ((flat, "base", 10), (new, tag, 6), (deep, tag, 3)):
            current = bores(doc)
            self.assertEqual(current.keys(), old.keys())
            self.assertEqual(current["datum"], old["datum"])
            for key in old.keys() - {"datum"}:
                self.assertEqual(current[key], dict(old[key], target=target, depth=depth,
                                 center=[*old[key]["center"][:2], depth / 2]))
        chain = original.change(flat).change(new).change(deep)
        restored = h.History.unpack(chain.move(-1).pack())
        self.assertEqual(restored.move(-2).current, self.seat)
        self.assertEqual(restored.move(1), chain)
        self.assertEqual(bores(h.release_pocket(deep, tag)), bores(flat))

    def test_reject_split_or_interference_without_editing(self):
        before = f.dumps(self.flat)
        for changes, reason in ((dict(length=60), "mount.*4/6"), (dict(x=17.001), "mount.*4/6"),
                                (dict(length=118.001), "datum"), (dict(depth=9.001), "floor"),
                                (dict(length=5), "No complete")):
            with self.subTest(changes=changes), self.assertRaisesRegex(catalog.DesignError, reason):
                recut(self.flat, **changes)
            self.assertEqual(f.dumps(self.flat), before)
        with self.assertRaisesRegex(f.Conflict, "mount__r1c1"):
            h.append(self.flat, "pocket", None, dict(x=8, y=16, length=98, width=64, depth=4))
        with self.assertRaises(catalog.DesignError):
            h.append(self.flat, "hole", "base", {}, adopt=True)
        for key in ("base", "mount", "unknown"):
            with self.assertRaises(catalog.DesignError):
                h.release_pocket(self.seat, key)
        empty, tag = h.append(self.flat, "pocket", None, dict(x=8, y=16, length=5, width=64, depth=4))
        with self.assertRaisesRegex(catalog.DesignError, "No complete"):
            h.release_pocket(empty, tag)

    def test_exact_clearances_inside_outside_and_floor(self):
        new, tag = recut(self.flat, x=17, length=109, depth=9)
        self.assertEqual(bores(new)["mount__r1c1"]["target"], tag)
        self.assertEqual(bores(new)["lift"]["depth"], 1)
        self.assertEqual(bores(new)["datum"], bores(self.flat)["datum"])

    def test_other_host_and_binding_are_untouched(self):
        doc, second = h.append(self.seat, "pocket", None, dict(x=110, y=10, length=24, width=20, depth=2))
        doc, hole = h.append(doc, "hole", second, dict(x=122, y=20, diameter=4))
        doc = h.center_hole(doc, hole)
        flat = h.release_pocket(doc, "seat")
        replacement, _ = recut(flat)
        self.assertEqual(bores(replacement)[hole], bores(doc)[hole])
        self.assertEqual(replacement["fields"][hole + "_x"], {"layout": "center"})
        shifted = h.edit(replacement, {second + "_length": 26})
        self.assertEqual(bores(shifted)[hole]["center"][0], 123)
        self.assertEqual(bores(shifted)["lift"]["center"][:2], [57, 50])

    def test_shared_driver_still_controls_released_holes(self):
        case = h.edit(h.derived_case(), {"pitch_x": "=symmetric"})
        flat = h.release_pocket(case, "well")
        self.assertEqual(flat["driver"], case["driver"])
        self.assertEqual(flat["fields"]["offset"], {"driver": "offset"})
        self.assertNotIn("layout", flat["fields"]["pitch_x"])
        self.assertNotIn("thickness", flat["fields"])
        driven = h.edit(flat, {"length": 140})
        self.assertEqual(bores(driven), bores(flat))
        self.assertFalse(h.indirect_inputs(case))
        self.assertEqual(h.indirect_inputs(driven), ["thickness"])
        self.assertFalse(h.indirect_inputs(driven, driven["features"][0]))
        before = f.dumps(driven)
        for changes in ({"offset": "15 mm"}, {"driver.boss": 12}, {"driver.height": None},
                        {"driver.thickness": "=height"}):
            with self.assertRaises(catalog.DesignError):
                h.edit(driven, changes)
            self.assertEqual(f.dumps(driven), before)
        moved = h.edit(driven, {"driver.thickness": "0.4 cm"})
        self.assertEqual(bores(moved)["mount__r1c1"]["center"], [16, 16, 25])
        self.assertEqual(moved["driver"]["relations"], case["driver"]["relations"])
        nested = h.edit(driven, {"driver.thickness": "=boss / 4"})
        self.assertEqual(h.indirect_inputs(nested), ["boss", "thickness"])
        self.assertEqual(bores(h.edit(nested, {"driver.boss": 16})), bores(moved))
