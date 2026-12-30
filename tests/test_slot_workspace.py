"""Isolated candidate. Keep all outputs in ephemeral synthetic sessions."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from tools.slot_bridge import Bridge, Edit, fixture, history
from tools.slot_workspace import Draft, Journal, LEFT, RIGHT, MIRROR, Work, changes
from tools.slot_review import Review


class Workspace(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root/"original.json"
        self.source.write_bytes(fixture())
        self.work = Work.load(self.source)
        self.linked = self.work.preview(Draft("31", MIRROR))
        self.free = self.linked.preview(Draft("31", LEFT, "31", "6"))
        self.flipped = self.free.preview(Draft("31", RIGHT, "169", "6"))

    def test_same_shape_three_bindings(self):
        solids = [w.solved() for w in (self.linked, self.free, self.flipped)]
        self.assertEqual(solids[0][0], solids[1][0])
        self.assertEqual(solids[1][0], solids[2][0])
        self.assertEqual(len({w.fingerprint() for w in (self.linked, self.free, self.flipped)}), 3)
        for first, second in zip(solids, solids[1:]):
            self.assertEqual(changes(first[1], second[1])["companion"], ["driver"])
        self.assertEqual(self.flipped.move(-1).fingerprint(), self.free.fingerprint())
        self.assertEqual(self.flipped.move(-1).move(1), self.flipped)
        for bad in (Draft("31", "lost"), Draft("31", MIRROR, "31", "6"),
                    Draft("31", RIGHT, "169", "24"), Draft("31", RIGHT, "150", "6")):
            with self.assertRaises(ValueError):
                self.flipped.preview(bad)

    def test_old_copy_and_redo(self):
        original = self.source.read_bytes()
        before = Bridge.open(original).preview(Edit("31", "mirror")).preview(Edit("32", "34")).move(-1)
        path = self.root/"copy.json"
        Review(original, before.pack(), before).save_new(path)
        state = Work.load(path)
        self.assertEqual(state.move(1).solved()[0]["ops"], before.move(1).plan()[0]["ops"])
        self.assertEqual(Work.unpack(state.pack()), state)
        with self.assertRaises(ValueError):
            history.History.unpack(state.pack())
        invalid = replace(state, rows=state.rows[:-1]+(Draft("32", RIGHT, "150", "7"),))
        with self.assertRaisesRegex(ValueError, "port_left"):
            Work.unpack(invalid.pack())
        self.assertEqual(original, self.source.read_bytes())

    def test_recovery_and_competing_editor(self):
        folder = self.root/"isolated"
        one = Journal.start(folder, self.work)
        two = Journal.resume(folder)
        one.advance(self.linked)
        with self.assertRaises(FileExistsError):
            two.advance(self.free)
        self.assertEqual(two.state, self.work)
        with patch("tools.slot_workspace.atomic_write", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                one.advance(self.free)
        self.assertEqual(one.state, self.linked)
        self.assertEqual(Journal.resume(folder).state, self.linked)
        one.advance(self.free)
        (folder/"000002.work").write_bytes(b"{")
        with self.assertRaisesRegex(ValueError, "Checkpoint changed"):
            one.advance(self.flipped)
        fallback = Journal.resume(folder)
        self.assertTrue(fallback.warning)
        self.assertEqual(fallback.state, self.linked)
        with self.assertRaises(ValueError):
            fallback.advance(self.free)
        (folder/"000001.work").write_bytes(b"bad")
        with self.assertRaises(ValueError):
            Journal.resume(folder)

    def test_editor_worker(self):
        for option in ("start", "resume"):
            subprocess.run([sys.executable, "-B", "-m", "tools.slot_studio_probe", self.root, option],
                           timeout=150, check=True)
