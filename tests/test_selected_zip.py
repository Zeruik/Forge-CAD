"""Marker payloads exercise packaging only."""
import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from forge import catalog
from forge.delivery import check_bundle, export
from forge.jobs import Product
from forge.projects import Timeline


class SelectedZip(unittest.TestCase):
    def test_scope_and_integrity(self):
        history = Timeline.first(catalog.design("bracket"))
        for length in (103, 119, 131):
            history = history.change(catalog.design("bracket", {"length": length}))
        history = history.move(2)
        original = history.pack()
        product = Product(history.fingerprint, {}, {}, b"step-marker", b"stl-marker", {})
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "share.zip"
            single = history.selected_only()
            self.assertEqual(single.revisions, (history.revisions[2],))
            self.assertEqual(single.cursor, 0)
            export(path, single, product)
            data = path.read_bytes()
            self.assertEqual(check_bundle(data)[0], single)
            with zipfile.ZipFile(path) as z:
                doc = json.loads(z.read("design.forge"))
                self.assertEqual(doc["revisions"], [history.current])
                self.assertEqual(doc["cursor"], 0)
                self.assertEqual(z.read("model.step"), product.step)
                self.assertEqual(z.read("model.stl"), product.stl)
                info = json.loads(z.read("receipt.json"))
                self.assertEqual(info["design_sha256"], history.fingerprint)
                for name in ("design.forge", "model.step", "model.stl"):
                    self.assertEqual(info["sha256"][name], hashlib.sha256(z.read(name)).hexdigest())
            with self.assertRaises(FileExistsError):
                export(path, history, product)
            self.assertEqual(path.read_bytes(), data)
            full = path.with_name("full.zip")
            with self.assertRaises(ValueError):
                export(full, history.move(3).selected_only(), product)
            self.assertFalse(full.exists())
            export(full, history, product)
            with zipfile.ZipFile(full) as z:
                self.assertEqual(z.read("design.forge"), original)
            self.assertEqual(history.pack(), original)
