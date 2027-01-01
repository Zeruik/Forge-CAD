"""Failure boundaries for ordinary workbench history. Synthetic projects in a fresh profile."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from forge import catalog, projects


class RotationTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.slots = projects.Recovery(self.root)
        first = projects.Timeline.first(catalog.design("fixture"))
        self.current = projects.Timeline.first(catalog.design("bracket"))
        self.candidate = self.current.change(catalog.design("bracket", {"length": 122}))
        self.slots.update(first)
        self.slots.update(self.current)
        # Use a valid noncanonical representation to detect lossy round trips.
        self.slots.backup.write_bytes(b" \n" + first.pack())
        self.previous = self.slots.backup.read_bytes()
        self.references = self.contents()

    def contents(self):
        return {p.name: p.read_bytes() for p in self.root.iterdir()}

    def assert_retry(self):
        self.assertEqual(self.contents(), self.references)
        self.assertEqual(projects.Recovery(self.root).read(), (self.current, False))
        self.slots.update(self.candidate)
        self.assertEqual(self.slots.backup.read_bytes(), self.current.pack())
        self.assertEqual(self.slots.latest.read_bytes(), self.candidate.pack())
        self.assertEqual(projects.Recovery(self.root).read(), (self.candidate, False))
        self.assertEqual(set(self.contents()), set(self.references))

    def test_new_data_is_flushed_before_rotation(self):
        with patch("os.fsync", side_effect=[None, OSError("second flush")]), self.assertRaises(OSError):
            self.slots.update(self.candidate)
        self.assert_retry()

    def test_backup_publish_failure_does_not_change_either_generation(self):
        real = os.replace

        def fail(src, dest):
            if dest == self.slots.backup:
                raise OSError("backup publication")
            return real(src, dest)

        with patch("os.replace", fail), self.assertRaisesRegex(OSError, "backup publication"):
            self.slots.update(self.candidate)
        self.assert_retry()

    def test_final_replace_rejection_restores_previous_exactly(self):
        real = os.replace

        def fail(src, dest):
            if dest == self.slots.latest:
                self.assertEqual(self.slots.backup.read_bytes(), self.current.pack())
                raise PermissionError("cannot replace active file")
            return real(src, dest)

        with patch("os.replace", fail), self.assertRaises(PermissionError):
            self.slots.update(self.candidate)
        self.assert_retry()

    def test_invalid_proposal_in_redo_does_not_enter_recovery(self):
        invalid = projects.Timeline((self.current.revisions[0], b'{"schema":99}'), 0)
        with self.assertRaises(OSError):
            self.slots.update(invalid)
        self.assert_retry()

    def test_replacement_during_fault_is_not_overwritten(self):
        real = os.replace
        other = projects.Timeline.first(catalog.design("enclosure")).pack()

        def fail(src, dest):
            if dest == self.slots.latest:
                self.slots.backup.write_bytes(other)
                raise OSError("conflicting operation")
            return real(src, dest)

        with patch("os.replace", fail), self.assertRaises(projects.RotationUncertain):
            self.slots.update(self.candidate)
        with self.assertRaises(projects.RotationUncertain):
            self.slots.update(self.candidate)
        self.assertEqual(self.slots.backup.read_bytes(), other)
        self.assertEqual(self.slots.latest.read_bytes(), self.current.pack())
        self.assertEqual(set(self.contents()), set(self.references) | {self.slots.pending.name})
        self.assertEqual(self.slots.pending.read_bytes(), self.previous)
        self.assertTrue(projects.Recovery(self.root).has_previous_copy)

    def test_second_failure_is_distinct_from_clean_rollback(self):
        real = os.replace
        attempts = []

        def fail(src, dest):
            attempts.append(dest.name)
            if len(attempts) == 1:
                return real(src, dest)
            raise OSError("device unavailable")

        with patch("os.replace", fail), self.assertRaises(projects.RotationUncertain):
            self.slots.update(self.candidate)
        self.assertEqual(attempts, ["previous.forge", "session.forge", "previous.forge"])
        self.assertEqual(self.slots.latest.read_bytes(), self.current.pack())
        self.assertEqual(self.slots.backup.read_bytes(), self.current.pack())
        self.assertEqual(set(self.contents()), set(self.references) | {self.slots.pending.name})
        self.assertEqual(self.slots.pending.read_bytes(), self.previous)
        self.assertTrue(projects.Recovery(self.root).has_previous_copy)

    def test_first_rotation_failure_leaves_a_safe_duplicate(self):
        root = self.root / "fresh"
        slots = projects.Recovery(root)
        slots.update(self.current)
        real = os.replace

        def fail(src, dest):
            if dest == slots.latest:
                raise OSError("final publication")
            return real(src, dest)

        with patch("os.replace", fail), self.assertRaisesRegex(OSError, "final publication"):
            slots.update(self.candidate)
        self.assertEqual(slots.latest.read_bytes(), self.current.pack())
        self.assertEqual(slots.backup.read_bytes(), self.current.pack())
        slots.update(self.candidate)
        self.assertEqual(slots.read(), (self.candidate, False))

    def fail_both(self):
        real = os.replace
        first = True

        def fail(src, dest):
            nonlocal first
            if first:
                first = False
                return real(src, dest)
            raise OSError("lost write access")

        with patch("os.replace", fail), self.assertRaises(projects.RotationUncertain):
            self.slots.update(self.candidate)

    def test_explicit_previous_copy_is_verified_and_never_overwrites(self):
        self.fail_both()
        self.assertTrue(self.slots.has_previous_copy)
        before = self.contents()
        with TemporaryDirectory(dir=self.root.parent) as tmp:
            folder = Path(tmp)
            existing = folder / "current.forge"
            existing.write_bytes(self.candidate.pack())
            for destination in (self.slots.latest, self.root/"new.forge", folder/"bad.json", existing):
                with self.assertRaises(OSError):
                    self.slots.save_previous_copy(destination)
                self.assertTrue(self.slots.has_previous_copy)
            self.assertEqual(existing.read_bytes(), self.candidate.pack())
            with self.assertRaises(projects.RotationUncertain):
                self.slots.clear()
            self.assertEqual(before, self.contents())
            saved = folder / "rescue.forge"
            read = projects.read_limited

            def wrong_copy(path, limit):
                return b"changed" if path == saved else read(path, limit)

            with patch.object(projects, "read_limited", wrong_copy), self.assertRaises(OSError):
                self.slots.save_previous_copy(saved)
            self.assertEqual(self.slots.pending.read_bytes(), self.previous)
            self.assertTrue(self.slots.has_previous_copy)
            self.assertEqual(saved.read_bytes(), self.previous)
            separate = folder/"checked.forge"
            self.slots.save_previous_copy(separate)
            self.assertEqual(separate.read_bytes(), self.previous)
            self.assertFalse(self.slots.has_previous_copy)
            self.assertEqual(projects.Timeline.open(separate).current["kind"], "fixture")
            with self.assertRaises(OSError):
                self.slots.save_previous_copy(folder/"again.forge")
            with self.assertRaises(projects.RotationUncertain):
                self.slots.update(self.candidate)
        self.assertEqual(before.pop(self.slots.pending.name), self.previous)
        self.assertEqual(before, self.contents())

    def test_incomplete_previous_record_is_not_offered_as_a_verified_project(self):
        self.slots.backup.write_bytes(b'{"format":')
        self.fail_both()
        self.assertFalse(self.slots.has_previous_copy)
        with self.assertRaises(projects.RotationUncertain):
            self.slots.update(self.candidate)

    def test_interrupted_writer_is_recoverable_after_process_exit(self):
        # No finally blocks or in-memory rescue survive the writer.
        script = """
import os, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from forge import projects
slots = projects.Recovery(Path(sys.argv[2]))
real = os.replace
def interrupt(src, dst):
    real(src, dst)
    if dst == slots.backup:
        os._exit(72)
os.replace = interrupt
slots.update(projects.Timeline.open(Path(sys.argv[3])))
"""
        with TemporaryDirectory(dir=self.root.parent) as tmp:
            folder = Path(tmp)
            change = folder / "candidate.forge"
            change.write_bytes(self.candidate.pack())
            result = subprocess.run([sys.executable, "-IBS", "-c", script,
                                     str(Path(__file__).resolve().parents[1]), str(self.root), str(change)],
                                    timeout=30)
            self.assertEqual(result.returncode, 72)
            fresh = projects.Recovery(self.root)
            self.assertEqual(fresh.read(), (self.current, False))
            self.assertTrue(fresh.has_previous_copy)
            self.assertEqual(fresh.pending.read_bytes(), self.previous)
            with self.assertRaises(projects.RotationUncertain):
                fresh.update(self.current)  # startup commit
            with self.assertRaises(projects.RotationUncertain):
                fresh.update(self.candidate)
            with self.assertRaises(projects.RotationUncertain):
                fresh.clear()
            saved = folder / "verified.forge"
            fresh.save_previous_copy(saved)
            self.assertEqual(saved.read_bytes(), self.previous)
            self.assertFalse(fresh.pending.exists())
            with self.assertRaises(projects.RotationUncertain):
                fresh.update(self.candidate)
            restarted = projects.Recovery(self.root)
            restarted.update(self.candidate)
            self.assertEqual(restarted.read(), (self.candidate, False))
            self.assertEqual(saved.read_bytes(), self.previous)

    def test_reserved_pending_path_is_never_reused_or_cleared(self):
        pending = self.slots.pending
        for raw in (b"", b'{"format":', b'{"format":"foreign"}', self.previous):
            with self.subTest(size=len(raw)):
                pending.write_bytes(raw)
                before = self.contents()
                fresh = projects.Recovery(self.root)
                self.assertEqual(fresh.has_previous_copy, raw == self.previous)
                self.assertTrue(fresh.pending_protected)
                with self.assertRaises(OSError):
                    fresh.update(self.candidate)
                with self.assertRaises(OSError):
                    fresh.clear()
                self.assertEqual(before, self.contents())

    def test_failed_external_flush_keeps_pending_and_new_file(self):
        self.fail_both()
        fresh = projects.Recovery(self.root)
        with TemporaryDirectory(dir=self.root.parent) as tmp:
            dest = Path(tmp) / "other.forge"
            with patch.object(projects, "_sync_directory", side_effect=OSError), self.assertRaises(OSError):
                fresh.save_previous_copy(dest)
            self.assertEqual(dest.read_bytes(), self.previous)
            self.assertEqual(fresh.pending.read_bytes(), self.previous)
            self.assertTrue(projects.Recovery(self.root).has_previous_copy)

    def test_cleanup_error_is_distinct_from_a_failed_external_copy(self):
        self.fail_both()
        with TemporaryDirectory(dir=self.root.parent) as tmp:
            dest = Path(tmp) / "elsewhere.forge"
            with (patch.object(self.slots, "_discard_pending", side_effect=PermissionError),
                  self.assertRaises(projects.CopyRetained)):
                self.slots.save_previous_copy(dest)
            self.assertEqual(dest.read_bytes(), self.previous)
            self.assertEqual(self.slots.pending.read_bytes(), self.previous)
            self.assertTrue(projects.Recovery(self.root).has_previous_copy)

    def test_changed_pending_record_is_not_retired(self):
        self.fail_both()
        changed = self.candidate.pack()
        with TemporaryDirectory(dir=self.root.parent) as tmp:
            dest = Path(tmp) / "saved.forge"
            with patch.object(projects, "_sync_directory",
                              side_effect=lambda _: self.slots.pending.write_bytes(changed)):
                with self.assertRaises(projects.CopyRetained):
                    self.slots.save_previous_copy(dest)
            self.assertEqual(dest.read_bytes(), self.previous)
            self.assertEqual(self.slots.pending.read_bytes(), changed)
            with self.assertRaises(projects.ProtectedSnapshot):
                self.slots.save_previous_copy(Path(tmp) / "should-not-exist.forge")
            self.assertFalse((Path(tmp) / "should-not-exist.forge").exists())

    def test_changed_post_commit_file_does_not_discard_previous(self):
        real = os.replace
        other = projects.Timeline.first(catalog.design("enclosure")).pack()

        def intervene(src, dest):
            real(src, dest)
            if dest == self.slots.latest:
                self.slots.latest.write_bytes(other)

        with patch("os.replace", intervene), self.assertRaises(projects.RotationUncertain):
            self.slots.update(self.candidate)
        self.assertEqual(self.slots.pending.read_bytes(), self.previous)
        self.assertEqual(self.slots.latest.read_bytes(), other)
        self.assertEqual(self.slots.backup.read_bytes(), self.current.pack())

    def test_verify_after_directory_flush_before_each_handoff(self):
        def alter(path):
            raw = path.read_bytes()
            path.write_bytes(raw[:-2] + b"!\n")  # same size, different bytes

        def change_guard(_):
            alter(self.slots.pending)

        with (patch.object(projects, "_sync_directory", change_guard),
              self.assertRaises(projects.ProtectedSnapshot)):
            self.slots.update(self.candidate)
        self.assertEqual(self.slots.latest.read_bytes(), self.current.pack())
        self.assertEqual(self.slots.backup.read_bytes(), self.previous)

        root = self.root / "another"
        slots = projects.Recovery(root)
        slots.latest.write_bytes(self.current.pack())
        slots.backup.write_bytes(self.previous)

        def change_latest(_):
            if slots.latest.read_bytes() == self.candidate.pack():
                alter(slots.latest)

        with (patch.object(projects, "_sync_directory", change_latest),
              self.assertRaises(projects.RotationUncertain)):
            slots.update(self.candidate)
        self.assertEqual(slots.pending.read_bytes(), self.previous)
        self.assertEqual(slots.read(), (self.current, True))
        with TemporaryDirectory(dir=self.root.parent) as tmp:
            dest = Path(tmp) / "copy.forge"
            with (patch.object(projects, "_sync_directory", lambda _: alter(dest)),
                  self.assertRaises(projects.ProtectedSnapshot)):
                slots.save_previous_copy(dest)
            self.assertEqual(slots.pending.read_bytes(), self.previous)
            self.assertTrue(projects.Recovery(root).has_previous_copy)

    def test_same_active_design_different_redo_is_preserved(self):
        first = projects.Timeline.first(catalog.design("fixture", {"gap": 56}))
        a = first.change(catalog.design("fixture", {"gap": 72})).move(0)
        b = first.change(catalog.design("fixture", {"gap": 64})).move(0)
        self.assertEqual(a.fingerprint, b.fingerprint)
        self.assertNotEqual(a.pack(), b.pack())
        self.slots.latest.write_bytes(a.pack())
        self.slots.backup.write_bytes(b.pack())
        self.candidate = a.move(1)
        self.fail_both()
        fresh = projects.Recovery(self.root)
        self.assertEqual(fresh.read(), (a, False))
        with TemporaryDirectory(dir=self.root.parent) as tmp:
            target = Path(tmp) / "independent.forge"
            fresh.save_previous_copy(target)
            self.assertEqual(projects.Timeline.open(target), b)
            self.assertEqual(fresh.latest.read_bytes(), a.pack())

    def test_check_both_slots_before_releasing_the_current_name(self):
        real = os.replace
        for which in ("latest", "backup"):
            for prior in (None, self.current.pack(), self.previous):
                with self.subTest(which=which, distinct=prior == self.previous):
                    with TemporaryDirectory(dir=self.root) as tmp:
                        slots = projects.Recovery(Path(tmp))
                        slots.latest.write_bytes(self.current.pack())
                        if prior is not None:
                            slots.backup.write_bytes(prior)
                        changed = b'{"format":"forge.project/99"}'
                        published = []

                        def intervene(src, dst):
                            real(src, dst)
                            published.append(dst)
                            if dst == slots.backup:
                                getattr(slots, which).write_bytes(changed)

                        with patch("os.replace", intervene), self.assertRaises(OSError):
                            slots.update(self.candidate)
                        self.assertEqual(published, [slots.backup])
                        self.assertEqual(getattr(slots, which).read_bytes(), changed)
                        fresh = projects.Recovery(slots.root)
                        self.assertEqual(fresh.read(), (self.current, which == "latest"))
                        self.assertEqual(fresh.has_previous_copy, prior == self.previous)
                        if fresh.has_previous_copy:
                            self.assertEqual(fresh.pending.read_bytes(), self.previous)
