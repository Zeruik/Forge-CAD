"""Ordinary .forge sessions. Every path is a new synthetic test slot."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from forge import catalog, projects


class SnapshotSafety(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.r = projects.Recovery(self.root)
        self.first = projects.Timeline.first(catalog.design("bracket"))
        self.second = self.first.change(catalog.design("fixture"))
        self.third = self.second.change(catalog.design("enclosure"))

    def changed(self, *, hidden=False):
        doc = projects.decode(self.second.move(0).pack())
        del doc["sha256"]
        if hidden:
            doc["revisions"][1]["schema"] = 99
        else:
            doc["format"] = "forge.project/99"
        return projects.encode({**doc, "sha256": projects.sha(projects.encode(doc))})

    def test_unknown_current_or_previous_and_hidden_redo(self):
        for which in ("latest", "backup"):
            for payload in (self.changed(), self.changed(hidden=True), b'{"format":"foreign"}',
                            self.second.pack().replace(b'"cursor": 1', b'"cursor": 0'),
                            b" " * (projects.GRAPH_PROJECT_LIMIT + 1)):
                with self.subTest(slot=which, size=len(payload)):
                    self.r.latest.write_bytes(self.second.pack())
                    self.r.backup.write_bytes(self.first.pack())
                    getattr(self.r, which).write_bytes(payload)
                    expected = self.first if which == "latest" else self.second
                    self.assertEqual(self.r.read(), (expected, which == "latest"))
                    before = {f.name:f.read_bytes() for f in self.root.iterdir()}
                    with self.assertRaises(projects.ProtectedSnapshot):
                        self.r.update(self.third)
                    self.assertEqual(before, {f.name:f.read_bytes() for f in self.root.iterdir()})

    def test_unreadable_previous_aborts_before_writes(self):
        self.r.update(self.first)
        self.r.update(self.second)
        read = projects.read_limited

        def unavailable(path, limit):
            if path == self.r.backup:
                raise PermissionError()
            return read(path, limit)

        with patch.object(projects, "read_limited", unavailable), self.assertRaises(PermissionError):
            self.r.update(self.third)
        self.assertEqual(self.r.latest.read_bytes(), self.second.pack())
        self.assertEqual(self.r.backup.read_bytes(), self.first.pack())

    def test_truncation_fallback_and_valid_undo(self):
        self.r.update(self.first)
        self.r.update(self.second)
        self.r.latest.write_bytes(b'{"format":')
        self.assertEqual(self.r.read(), (self.first, True))
        self.r.update(self.third.move(1))
        self.assertEqual(self.r.read(), (self.third.move(1), False))
        self.assertEqual(self.r.backup.read_bytes(), self.first.pack())
        self.r.update(self.third)
        self.assertEqual(self.r.backup.read_bytes(), self.third.move(1).pack())

    @unittest.skipIf(os.name == "nt", "No link privileges required on Windows")
    def test_neither_reads_nor_replaces_link(self):
        real = self.root / "elsewhere.forge"
        real.write_bytes(self.third.pack())
        self.r.backup.write_bytes(self.first.pack())
        self.r.latest.symlink_to(real)
        self.assertEqual(self.r.read(), (self.first, True))
        with self.assertRaises(projects.ProtectedSnapshot):
            self.r.update(self.second)
        self.assertTrue(self.r.latest.is_symlink())
        self.assertEqual(real.read_bytes(), self.third.pack())
        self.assertEqual(self.r.backup.read_bytes(), self.first.pack())

    def test_pending_rejects_unknown_history_hidden_redo_and_nonregular_location(self):
        self.r.update(self.first)
        self.r.update(self.second)
        pending = self.r.pending
        for raw in (self.changed(), self.changed(hidden=True), b" " * (projects.GRAPH_PROJECT_LIMIT + 1)):
            with self.subTest(size=len(raw)):
                pending.write_bytes(raw)
                fresh = projects.Recovery(self.root)
                self.assertFalse(fresh.has_previous_copy)
                with self.assertRaises(projects.ProtectedSnapshot):
                    fresh.update(self.third)
                with self.assertRaises(projects.ProtectedSnapshot):
                    fresh.clear()
                self.assertEqual(pending.read_bytes(), raw)
        pending.unlink()
        pending.mkdir()
        with self.assertRaises(projects.ProtectedSnapshot):
            self.r.update(self.third)
        self.assertEqual(self.r.latest.read_bytes(), self.second.pack())
        self.assertEqual(self.r.backup.read_bytes(), self.first.pack())
        self.assertTrue(pending.is_dir())
