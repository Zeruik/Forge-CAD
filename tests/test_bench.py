"""Directed sketch stop identity and rollback."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from forge import catalog, features as f, feature_history as h, outline


class Bench(unittest.TestCase):
    def setUp(self):
        self.raw = (Path(__file__).resolve().parents[1] / "examples/bench.features.json").read_bytes()
        self.base = f.loads(self.raw)
        self.ref = outline.edge_table(f.compile_design(self.base))[4]["ref"]
        self.marked = h.mark_stop(self.base, self.ref)
        self.key = self.marked["stop"]["id"]

    def test_local_dimensions_and_array(self):
        doc = h.edit(self.marked, {"height": 12}, resize=(2, 4, 1, {}))
        moved = h.move_edge(doc, (self.key, "7.4 cm"))
        self.assertEqual(moved["stop"]["start"], [120, 74])
        self.assertEqual(moved["stop"]["end"], [60, 74])
        self.assertEqual(moved["stop"]["id"], self.key)
        self.assertEqual(len(f.compile_design(moved)["reference"]["bores"]), 4)
        with self.assertRaises(catalog.DesignError):
            h.move_edge(moved, (self.ref, 82))
        with self.assertRaises(outline.OutlineError):
            h.move_edge(moved, (self.key, "22"))
        self.assertEqual(moved["stop"]["start"], [120, 74])

    def test_rebind_and_history(self):
        new = outline.edge_table(f.compile_design(self.marked))[3]["ref"]
        other = h.mark_stop(self.marked, new)
        self.assertNotEqual(other["stop"]["id"], self.key)
        with self.assertRaises(catalog.DesignError):
            h.move_edge(other, (self.key, 88))
        with self.assertRaises(catalog.DesignError):
            h.set_outline(self.marked, self.base["features"][0]["points"])
        trail = h.History.first(self.base).change(self.marked).change(other)
        self.assertEqual(h.History.unpack(trail.move(-2).pack()).move(2), trail)
        for copy in (trail.rc2_copy, trail.rc3_copy):
            with self.assertRaises(catalog.DesignError):
                copy()
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            old = path / "features.v6.0.2.0rc8.current.json"  # Historical layout at 7ea54be.
            old.write_bytes(h.History.first(self.base).pack())
            saved = old.read_bytes()
            store = h.Checkpoints(path)
            self.assertEqual(store.read(), (None, False))
            store.update(trail.move(-1))
            store.update(trail)
            store.latest.write_bytes(b"{")
            recovered, damaged = store.read()
            self.assertTrue(damaged)
            self.assertEqual(recovered.move(1), trail)
            store.clear()
            self.assertEqual(old.read_bytes(), saved)

    def test_invalid_witness_and_versions(self):
        for patch in ({"profile": "wrong"}, {"id": "E5"}, {"end": [61, 82]},
                      {"start": [60, 82], "end": [120, 82]}, {"extra": True}):
            with self.assertRaises(outline.OutlineError):
                f.compile_design(dict(self.marked, stop={**self.marked["stop"], **patch}))
        with self.assertRaises(catalog.DesignError):
            f.compile_design(dict(self.marked, format=f.V6))
        with self.assertRaises(catalog.DesignError):
            f.compile_design(dict(self.base, format=f.V7))
        self.assertEqual(f.dumps(self.base), self.raw)
