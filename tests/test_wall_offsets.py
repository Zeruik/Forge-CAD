"""Wall constraints bind feature IDs, not transient face positions."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from forge import features as f, feature_history as h


class Walls(TestCase):
    def setUp(self):
        self.source, _ = h.append(f.plate(), "array", "base",
                                  dict(x=70, y=10, diameter=4, pitch_x=40), 2, 1)
        self.linked = h.edit(self.source, {"cut1_x": "=right 1 cm", "cut1_y": "=bottom 10"})

    def test_equal_geometry_different_intent(self):
        old, new = [f.compile_design(doc) for doc in (self.source, self.linked)]
        self.assertEqual(old["plan"], new["plan"])
        self.assertNotEqual(old["fingerprint"], new["fingerprint"])
        modified = h.edit(self.linked, {"length": 140, "cut1_pitch_x": 30}, resize=(2, 3, 1, {}))
        spec = f.compile_design(modified)
        self.assertEqual([b["center"][0] for b in spec["reference"]["bores"].values()], [70, 100, 130])
        self.assertEqual(f.center_bindings(spec)["wall_offsets"]["cut1_x"]["mm"], 70)
        frozen = f.loads(h.History.first(modified).rc3_copy())
        self.assertEqual(f.compile_design(frozen)["plan"], spec["plan"])
        self.assertEqual(h.edit(frozen, {"length": 150})["fields"]["cut1_x"]["mm"], 70)

    def test_stale_host_owner_wrong_axis_and_version(self):
        for change in (dict(owner="gone"), dict(target="missing"), dict(layout="top"),
                       dict(offset=True), dict(offset=0), dict(offset=float("inf"))):
            doc = deepcopy(self.linked)
            doc["fields"]["cut1_x"].update(change)
            with self.assertRaises(f.Conflict) as err:
                f.compile_design(doc)
            self.assertEqual(err.exception.code, "datum")
        with self.assertRaises(f.Conflict):
            f.compile_design(dict(self.linked, format=f.V3))
        with self.assertRaises(f.Conflict) as err:
            h.edit(self.linked, {"cut1_pitch_x": "=symmetric"})
        self.assertEqual(err.exception.code, "edge_pitch")

    def test_translation_does_not_move_a_bound_coordinate_twice(self):
        doc, host = h.append(f.plate(), "pocket", None, dict(x=10, y=10, length=80, width=60, depth=4))
        doc, _ = h.append(doc, "hole", host, dict(x=80, y=20, diameter=6))
        doc = h.edit(doc, {"cut2_x": "=right 10", "cut2_y": "=bottom 10"})
        moved = h.fit_pocket(doc, host, dict(x=20, y=12, length=70))
        self.assertEqual(f.compile_design(moved)["reference"]["bores"]["cut2"]["center"], [80, 22, 2])
        released = h.release_pocket(moved, host)
        self.assertEqual(released["fields"]["cut2_x"], {"source": "manual", "mm": 80})
        self.assertEqual(released["features"][-1]["target"], "base")

    def test_v4_redo_survives_damaged_current_and_leaves_v3_alone(self):
        current = h.History.first(self.source).change(self.linked)
        with TemporaryDirectory() as d:
            old = Path(d, "features.v3.current.json")
            old.write_bytes(b"older session")
            store = h.Checkpoints(Path(d))
            store.update(current.move(-1))
            store.update(current)
            store.latest.write_bytes(b"{")
            restored, damaged = store.read()
            self.assertTrue(damaged)
            self.assertEqual(restored.move(1), current)
            self.assertEqual(h.history_format([restored.move(1).current]), h.V4)
            store.clear()
            self.assertEqual(old.read_bytes(), b"older session")
