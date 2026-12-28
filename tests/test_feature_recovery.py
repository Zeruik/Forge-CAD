"""Exact array transitions and durable, validated revisions."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from forge import catalog, features
from forge import feature_history as h
from forge.projects import decode, encode, sha


class Arrays(TestCase):
    def setUp(self):
        self.doc = h.derived_case()
        self.base = h.History.first(self.doc)

    def test_resize_and_pitch_are_one_transaction(self):
        more = h.edit(self.doc, {"pitch_x": "4 cm"}, resize=(4, 3, 2, {}))
        self.assertEqual(more["features"][4]["id"], "mount")
        self.assertEqual(len(features.compile_design(more)["reference"]["bores"]), 6)
        line = h.edit(more, {}, resize=(4, 1, 2, {}))
        self.assertNotIn("pitch_x", line["fields"])
        self.assertNotIn("pitch_x", line["features"][4])
        with self.assertRaises(catalog.DesignError):
            h.edit(line, {}, resize=(4, 3, 2, {}))
        grid = h.edit(line, {}, resize=(4, 3, 2, {"pitch_x": "40 mm"}))
        self.assertEqual(features.compile_design(grid)["plan"], features.compile_design(more)["plan"])
        self.assertEqual(self.base.current, self.doc)

    def test_rejection_is_atomic(self):
        for nx, ny, changes, code in (
            (3, 2, {}, "edge"), (2, 2, {"pitch_x": 3}, "pitch"),
            (1, 1, {}, "count"), (6, 3, {}, "count"), (True, 3, {}, "count"),
        ):
            with self.subTest(code=code), self.assertRaises(features.Conflict) as found:
                h.edit(self.doc, changes, resize=(4, nx, ny, {}))
            self.assertEqual(found.exception.code, code)
            self.assertEqual(self.doc, self.base.current)
        with self.assertRaises(catalog.DesignError):
            h.edit(self.doc, {"offset": "=offset + 1 mm"}, resize=(4, 1, 2, {}))

    def test_shared_pitch_survives(self):
        doc = h.edit(self.doc, {"pitch_x": 32})
        doc["features"][-1]["pitch_y"] = "pitch_x"
        del doc["fields"]["pitch_y"]
        line = h.edit(doc, {}, resize=(4, 1, 2, {}))
        self.assertEqual(line["fields"]["pitch_x"]["mm"], 32)
        self.assertEqual(line["features"][-1]["pitch_y"], "pitch_x")


class Recovery(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = h.Checkpoints(Path(tmp.name))
        self.a = h.History.first(h.derived_case())
        self.b = self.a.change(h.edit(self.a.current, {"thickness": 4}))

    def test_fallback_keeps_redo_and_clear(self):
        s = self.store
        s.update(self.b.move(-1))
        s.update(self.b)
        s.update(self.b)
        s.latest.write_bytes(b"{")
        recovered, damaged = s.read()
        self.assertTrue(damaged)
        self.assertEqual(recovered.move(1), self.b)
        s.update(self.b)
        self.assertEqual(s.read(), (self.b, False))
        self.assertEqual(h.History.unpack(s.previous.read_bytes()), recovered)
        s.clear()
        self.assertEqual(s.read(), (None, False))

    def test_storage_failure(self):
        s = self.store
        s.update(self.a)
        with patch.object(h, "atomic_write", side_effect=OSError("no space")):
            with self.assertRaises(OSError):
                s.update(self.b)
        self.assertEqual(s.read(), (self.a, False))

    def test_reject_invalid_formula_even_with_fresh_digest(self):
        s = self.store
        s.update(self.a)
        s.update(self.b)
        data = decode(s.latest.read_bytes())
        data.pop("sha256")
        data["revisions"][0]["driver"]["relations"]["height"] = "height"
        s.latest.write_bytes(encode({**data, "sha256": sha(encode(data))}))
        self.assertEqual(s.read(), (self.a, True))
