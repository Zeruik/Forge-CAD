"""Ordinary version copies. Use synthetic trays with identical visible dimensions."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from forge import __version__, catalog, graph, projects, switching


class VersionCopies(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.profiles = switching.Profiles(self.root / "profile")
        self.legacy = self.profiles.legacy
        self.legacy.mkdir(parents=True)
        self.source = self.legacy / "session.forge"
        self.dest = self.root / "tray.forge"
        start = projects.Timeline.first(catalog.design("enclosure", {"length": 156, "width": 102}))
        linked = start.change(graph.edit(start.document, {"width": "=length - 54 mm"}))
        self.old = linked.change(graph.edit(linked.document, {"length": 170})).move(1)
        self.other = linked.change(graph.edit(linked.document, {"length": 184})).move(1)
        self.source.write_bytes(b" \n" + self.old.pack())
        self.record = dict(self.profiles.review())["current"]

    def test_separate_prefix_and_no_implicit_migration(self):
        self.assertEqual(self.profiles.current.name, "project-v2-f1912-s1")
        self.assertNotIn(__version__, self.profiles.current.name)
        self.assertNotEqual(self.legacy, self.profiles.current)
        self.assertFalse(self.profiles.current.exists())
        missing = switching.Profiles(self.root / "empty")
        self.assertEqual(missing.review(), [])
        self.assertFalse(missing.base.exists())
        self.assertEqual(list(self.legacy.iterdir()), [self.source])

    def test_copy_all_three_exact_including_pending(self):
        pending = self.legacy / "previous-pending-v1.forge"
        previous = self.legacy / "previous.forge"
        previous.write_bytes(self.other.pack())
        pending.write_bytes(b"\n" + self.other.move(2).pack())
        before = {p: p.read_bytes() for p in self.legacy.iterdir()}
        rows = dict(self.profiles.review())
        self.assertEqual(set(rows), {"current", "previous", "pending"})
        for slot, path in (("current", self.source), ("previous", previous), ("pending", pending)):
            dest = self.root / (slot + ".forge")
            self.assertEqual(self.profiles.save_copy(rows[slot], dest), projects.sha(before[path]))
            self.assertEqual(dest.read_bytes(), before[path])
            self.assertEqual(projects.Timeline.open(dest), rows[slot].timeline)
        self.assertEqual({p: p.read_bytes() for p in self.legacy.iterdir()}, before)

    def test_unchanged_visible_geometry_cannot_hide_replaced_redo(self):
        self.assertEqual(self.old.fingerprint, self.other.fingerprint)
        self.assertNotEqual(self.old.move(2).current, self.other.move(2).current)
        self.source.write_bytes(self.other.pack())
        with self.assertRaises(switching.SelectionChanged):
            self.profiles.save_copy(self.record, self.dest)
        self.assertFalse(self.dest.exists())
        self.assertEqual(self.source.read_bytes(), self.other.pack())

    def test_lock_added_during_review_preserved_and_active_still_saveable(self):
        lock = self.legacy / "session.lock"
        lock.write_bytes(b"older session")
        with self.assertRaises(switching.OlderSessionBusy):
            self.profiles.review()
        with self.assertRaises(switching.OlderSessionBusy):
            self.profiles.save_copy(self.record, self.dest)
        self.assertFalse(self.dest.exists())
        self.profiles.save_copy(switching.Record.active(self.other), self.dest)
        self.assertEqual(self.dest.read_bytes(), self.other.pack())
        self.assertEqual(lock.read_bytes(), b"older session")

    def test_unverified_data_does_not_mask_other_valid_record(self):
        (self.legacy / "previous.forge").write_bytes(self.other.pack())
        future = projects.decode(self.old.pack())
        del future["sha256"]
        future["revisions"][-1]["schema"] = 99
        future["sha256"] = projects.sha(projects.encode(future))
        for data in (projects.encode(future), b"{", b"", projects.encode(self.old.current)):
            with self.subTest(sample=projects.sha(data)[:8]):
                self.source.write_bytes(data)
                rows = dict(self.profiles.review())
                self.assertIsInstance(rows["current"], switching.Unavailable)
                if data == projects.encode(future):
                    self.assertIn("3/3 (redo)", rows["current"].en)
                    self.assertIn("3/3（重做）", rows["current"].zh)
                self.assertEqual(rows["previous"].timeline, self.other)
                self.assertEqual(self.source.read_bytes(), data)

    def test_diagnostic_is_based_on_checked_history_and_cursor(self):
        for cursor in (1, 2):
            obj = projects.decode(self.old.move(cursor).pack())
            obj["revisions"][2]["schema"] = 99
            with self.assertRaises(catalog.DesignError) as bad:
                projects.Timeline.unpack(projects.encode(obj))
            self.assertNotIsInstance(bad.exception, projects.UnsupportedRevision)
            del obj["sha256"]
            obj["sha256"] = projects.sha(projects.encode(obj))
            with self.assertRaises(projects.UnsupportedRevision) as failure:
                projects.Timeline.unpack(projects.encode(obj))
            error = failure.exception
            self.assertEqual("(redo)" in error.en, cursor == 1)
            self.assertEqual("（重做）" in error.zh, cursor == 1)
            self.assertIn("3/3", error.en)
            self.assertIn("另存", error.zh)
            self.assertNotIn("version 1", error.en)

    def test_occupied_and_directory_targets_are_never_replaced(self):
        self.dest.write_bytes(b"keep")
        directory = self.root / "directory.forge"
        directory.mkdir()
        for dest in (self.dest, directory):
            with self.assertRaises(FileExistsError):
                self.profiles.save_copy(self.record, dest)
        self.assertEqual(self.dest.read_bytes(), b"keep")
        self.assertTrue(directory.is_dir())

    def test_wrong_extension_and_all_profile_roots_are_reserved(self):
        for name in ("project-v2", self.profiles.current.name, "project-v2-0.2.0.dev20"):
            target = self.profiles.base / name / "other.forge"
            with self.assertRaises(ValueError):
                self.profiles.save_copy(self.record, target)
            self.assertFalse(target.exists())
        with self.assertRaises(ValueError):
            self.profiles.save_copy(self.record, self.dest.with_suffix(".json"))
        self.assertFalse(self.profiles.reserved(self.root / "elsewhere/project-v2/tray.forge"))

    def test_linked_roots_and_slots_are_not_used(self):
        try:
            self.profiles.current.symlink_to(self.legacy, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symbolic link not available")
        with self.assertRaises(projects.ProtectedSnapshot):
            self.profiles.check_current()
        alias = self.root / "alias"
        alias.symlink_to(self.legacy, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.profiles.save_copy(self.record, alias / "copy.forge")
        (self.legacy / "previous.forge").symlink_to(self.source)
        self.assertIsInstance(dict(self.profiles.review())["previous"], switching.Unavailable)
        other = switching.Profiles(self.root / "linked")
        other.base.mkdir()
        other.legacy.symlink_to(self.legacy, target_is_directory=True)
        with self.assertRaises(projects.ProtectedSnapshot):
            other.review()

    def test_published_copy_needs_final_readback_and_stable_source(self):
        publish = switching.atomic_write

        def change_source(path, raw):
            publish(path, raw)
            self.source.write_bytes(self.other.pack())

        with patch.object(switching, "atomic_write", change_source), self.assertRaises(switching.CopyUnconfirmed):
            self.profiles.save_copy(self.record, self.dest)
        self.assertEqual(self.dest.read_bytes(), self.record.raw)
        self.assertEqual(self.source.read_bytes(), self.other.pack())

    def test_directory_sync_failure_does_not_acknowledge_an_older_record(self):
        pending = self.legacy / "previous-pending-v1.forge"
        pending.write_bytes(self.old.pack())
        record = dict(self.profiles.review())["pending"]
        with patch.object(switching, "_sync_directory", side_effect=OSError("directory flush")):
            with self.assertRaises(switching.CopyUnconfirmed):
                self.profiles.save_copy(record, self.dest)
        self.assertEqual(self.dest.read_bytes(), pending.read_bytes())
        self.assertEqual(self.old.pack(), pending.read_bytes())
        with self.assertRaises(FileExistsError):
            self.profiles.save_copy(record, self.dest)
