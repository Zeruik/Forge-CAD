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

    def test_mixed_history_and_rc2_snapshot(self):
        linked = h.edit(self.a.current, {"pitch_x": "=symmetric"})
        current = self.a.change(linked)
        previous = current.move(-1)
        self.assertEqual(decode(self.a.pack())["format"], h.FORMAT)
        self.assertEqual(decode(previous.pack())["format"], h.V2)
        self.assertEqual(h.History.unpack(previous.pack()).move(1), current)
        frozen = features.loads(current.rc2_copy())
        self.assertEqual(frozen["format"], features.FORMAT)
        self.assertEqual(frozen["fields"]["pitch_x"]["mm"], 92)
        self.assertEqual(current.current["format"], features.V2)
        self.assertEqual(current.current["fields"]["pitch_x"], {"layout": "symmetric"})
        self.assertEqual(features.loads(features.dumps(linked))["format"], features.V2)
        self.assertEqual(h.History.unpack(encode({**linked, "format": features.FORMAT})).current, linked)
        forged = decode(current.pack())
        forged.pop("sha256")
        forged["format"] = h.FORMAT
        with self.assertRaisesRegex(catalog.DesignError, "versions disagree"):
            h.History.unpack(encode({**forged, "sha256": sha(encode(forged))}))
        for version in ("forge.features/99", "forge.feature-history/99"):
            with self.assertRaisesRegex(catalog.DesignError, "Unsupported"):
                h.History.unpack(encode({"format": version}))

    def test_width_boundary_preserves_checkpoint_and_legacy(self):
        old = self.store.latest.with_name("features.current.json")
        old.write_bytes(self.a.pack())
        linked = self.a.change(h.edit(self.a.current, {"pitch_y": "=symmetric"}))
        self.store.update(linked)
        for width in ("0 mm", "-4 cm", "4 kg", "2 cm", "1e999 mm"):
            with self.assertRaises(catalog.DesignError):
                h.edit(linked.current, {"width": width})
        valid = h.edit(linked.current, {"width": "7 cm"})
        self.assertEqual(features.compile_design(valid)["solved"]["pitch_y"]["mm"], 42)
        self.assertEqual(self.store.read(), (linked, False))
        self.store.clear()
        self.assertEqual(old.read_bytes(), self.a.pack())

    def test_future_checkpoint_is_not_overwritten(self):
        self.store.update(self.a)
        future = encode({"format": "forge.feature-history/99"})
        self.store.previous.write_bytes(future)
        with self.assertRaises(catalog.DesignError):
            self.store.update(self.b)
        self.assertEqual(self.store.previous.read_bytes(), future)
        self.assertEqual(self.store.latest.read_bytes(), self.a.pack())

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
