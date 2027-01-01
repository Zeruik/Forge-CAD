"""Cross-version copies, without Qt, native geometry or a real user profile."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from forge import catalog, feature_handoff as copies, feature_history as h
from forge.projects import decode, encode, sha
from forge.switching import CopyUnconfirmed, OlderSessionBusy, Profiles, SelectionChanged, Unavailable


class FeatureCopies(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.profiles = Profiles(self.root / "profile")
        self.source = self.profiles.legacy / "features.v13.0.2.0rc12.current.json"
        self.previous = self.source.with_name("features.v13.0.2.0rc12.previous.json")
        self.dest = self.root / "desk.json"
        self.first = h.History.first(h.derived_case())
        self.a = self.first.change(h.edit(self.first.current, {"thickness": 4})).move(-1)
        self.b = self.first.change(h.edit(self.first.current, {"thickness": 5})).move(-1)

    def put(self):
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(self.a.pack())
        return copies.review(self.profiles, "rc12")["current"]

    def test_only_selected_slots_and_no_automatic_migration(self):
        for key in copies.SOURCES:
            self.assertEqual(copies.review(self.profiles, key), {})
        self.assertFalse(self.profiles.base.exists())
        self.put()
        self.assertEqual(copies.review(self.profiles, "dev16"), {})
        self.assertFalse(self.profiles.current.exists())
        self.previous.write_bytes(b" \n" + self.b.pack())
        rows = copies.review(self.profiles, "rc12")
        self.assertEqual(rows["previous"].report["redo"], 1)
        self.assertEqual(copies.save_copy(self.profiles, rows["previous"], self.dest),
                         sha(self.previous.read_bytes()))
        self.assertEqual(self.dest.read_bytes(), b" \n" + self.b.pack())
        with self.assertRaises(FileExistsError):
            copies.save_copy(self.profiles, rows["current"], self.dest)
        self.assertEqual(self.dest.read_bytes(), self.previous.read_bytes())
        self.assertEqual(self.source.read_bytes(), self.a.pack())

    def test_lock_and_change_in_redo_between_selection_and_save(self):
        held = self.put()
        lock = self.profiles.legacy / "session.lock"
        lock.write_bytes(b"older")
        for key in ("rc12", "dev16"):
            with self.assertRaises(OlderSessionBusy):
                copies.review(self.profiles, key)
        with self.assertRaises(OlderSessionBusy):
            copies.save_copy(self.profiles, held, self.dest)
        self.assertEqual(lock.read_bytes(), b"older")
        lock.unlink()
        self.source.write_bytes(self.b.pack())
        self.assertEqual(self.a.current, self.b.current)
        with self.assertRaises(SelectionChanged):
            copies.save_copy(self.profiles, held, self.dest)
        self.assertFalse(self.dest.exists())

    def test_new_entry_not_confirmed_if_source_switches_at_publication(self):
        record = self.put()
        writer = h.write_checked_copy

        def changed(path, data):
            writer(path, data)
            self.source.write_bytes(self.b.pack())

        with patch.object(h, "write_checked_copy", changed), self.assertRaises(CopyUnconfirmed):
            copies.save_copy(self.profiles, record, self.dest)
        self.assertEqual(self.source.read_bytes(), self.b.pack())
        self.assertEqual(self.dest.read_bytes(), self.a.pack())

    def test_reserved_names_and_directories(self):
        record = self.put()
        for name in (self.profiles.legacy / "copy.json", self.profiles.current / "other.json",
                     self.root / "features.v16.old.previous.json", self.root / "data.forge"):
            with self.assertRaises(ValueError):
                copies.save_copy(self.profiles, record, name)
            self.assertFalse(name.exists())

    def test_wrong_slot_and_standalone_are_not_recovery(self):
        self.put()
        pair = Path(__file__).resolve().parents[1] / "examples/tray-pair.features.json"
        self.source.write_bytes(pair.read_bytes())
        self.previous.write_bytes(self.a.revisions[0])
        rows = copies.review(self.profiles, "rc12")
        self.assertIsInstance(rows["current"], Unavailable)
        self.assertIn("RC12", rows["current"].en)
        self.assertIsInstance(rows["previous"], Unavailable)
        self.assertIn("Single design", rows["previous"].en)

    def test_distinct_pending_slots_preserve_redo_across_families(self):
        # Same active enclosure, different redo values. Never infer identity from geometry.
        self.assertEqual(self.a.current, self.b.current)
        self.assertNotEqual(self.a.move(1).current, self.b.move(1).current)
        old = self.profiles.base / "project-v2-0.2.0.dev17+f198.2"
        old.mkdir(parents=True)
        self.profiles.current.mkdir()
        paths = {"dev17": old / "features.v16.0.2.0.dev17+f198.2.pending.json",
                 "f1912": self.profiles.current / "features.v16.f1912-s1.pending.json"}
        expected = {"dev17": self.a.pack(), "f1912": self.b.pack()}
        for key, path in paths.items():
            path.write_bytes(expected[key])
        for key in ("f1912", "dev17"):
            rows = copies.review(self.profiles, key)
            self.assertEqual(set(rows), {"pending"})
            target = self.root / (key + ".json")
            copies.save_copy(self.profiles, rows["pending"], target)
            self.assertEqual(target.read_bytes(), expected[key])
            with self.assertRaises(FileExistsError):
                copies.save_copy(self.profiles, rows["pending"], target)
            self.assertEqual(target.read_bytes(), expected[key])
        self.assertEqual({key: path.read_bytes() for key, path in paths.items()}, expected)

    def test_unreadable_formula_in_redo_blocks_rotation_but_not_sibling_copy(self):
        data = decode(self.a.pack())
        del data["sha256"]
        data["revisions"][1]["driver"]["relations"]["height"] = "height"
        invalid = encode(dict(data, sha256=sha(encode(data))))
        self.profiles.current.mkdir(parents=True)
        store = h.Checkpoints(self.profiles.current)
        store.latest.write_bytes(self.b.pack())
        store.previous.write_bytes(invalid)
        self.assertEqual(copies.review(self.profiles, "dev17"), {})
        rows = copies.review(self.profiles, "f1912")
        self.assertIsInstance(rows["previous"], Unavailable)
        self.assertIn("2/2 (redo)", rows["previous"].en)
        copies.save_copy(self.profiles, rows["current"], self.dest)
        self.assertEqual(self.dest.read_bytes(), self.b.pack())
        with self.assertRaisesRegex(catalog.DesignError, "Previous.*redo"):
            store.update(self.b.move(1))
        self.assertEqual(store.previous.read_bytes(), invalid)
        self.assertEqual(store.latest.read_bytes(), self.b.pack())

    def test_structured_checksum_failure_and_original_wire_rotation(self):
        store = h.Checkpoints(self.root)
        padded = b" \n" + self.a.pack()
        store.latest.write_bytes(padded)
        damaged = encode(dict(decode(self.b.pack()), sha256="0"*64))
        store.previous.write_bytes(damaged)
        with self.assertRaisesRegex(catalog.DesignError, "Previous.*checksum"):
            store.update(self.b)
        self.assertEqual(store.latest.read_bytes(), padded)
        self.assertEqual(store.previous.read_bytes(), damaged)
        store.previous.write_bytes(self.first.pack())
        store.update(self.b)
        self.assertEqual(store.previous.read_bytes(), padded)
        self.assertEqual(store.latest.read_bytes(), self.b.pack())

    def test_auto_recovery_preserves_fragments_and_ambiguous_cursor(self):
        store = h.Checkpoints(self.root)
        for broken in (self.a.pack()[:-23], b'{"cursor":1,' + self.a.pack()[1:], b'\xff', b''):
            for slot in (store.latest, store.previous):
                with self.subTest(slot=slot.name, size=len(broken)):
                    store.latest.write_bytes(self.a.pack())
                    store.previous.write_bytes(self.first.pack())
                    slot.write_bytes(broken)
                    files = (store.latest, store.previous)
                    before = [p.read_bytes() for p in files]
                    with self.assertRaisesRegex(catalog.DesignError, "Current|Previous"):
                        store.update(self.b, automatic=True)
                    self.assertEqual(before, [p.read_bytes() for p in files])

    def test_misfiled_single_design_is_never_a_recovered_history(self):
        store = h.Checkpoints(self.root)
        single = self.first.revisions[0]
        store.latest.write_bytes(single)
        store.previous.write_bytes(self.a.pack())
        self.assertEqual(store.read(), (self.a, True))
        self.assertIn("Single design", store.read_reason[0])
        with self.assertRaisesRegex(catalog.DesignError, "Current.*Single design"):
            store.update(self.b, automatic=True)
        self.assertEqual(store.latest.read_bytes(), single)
        self.assertEqual(store.previous.read_bytes(), self.a.pack())
        self.assertEqual(h.History.unpack(single), self.first)
