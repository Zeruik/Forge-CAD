"""Read-only inspector tests with the synthetic v15 desk tray only."""
from dataclasses import replace
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from tools.slot_bridge import A, B, Bridge, Edit, fixture, history
from tools.slot_review import Review


def probe(folder):
    for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
        os.environ[key] = str(folder.resolve())
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton
    from forge.theme import prepare_fonts
    from tools.slot_review import window

    app = QApplication([])
    prepare_fonts(app)
    source, edits = folder/"source.json", folder/"edits.json"
    before = source.read_bytes(), edits.read_bytes()
    original = window(Review.load(source))
    original.show()
    app.processEvents()
    assert original.selector.count() == 1
    assert "X 170" in original.detail.text()
    assert "+35.5°" not in original.dimensions.text()
    original.close()
    model = Review.load(source, edits)
    dialog = window(model)
    dialog.show()
    app.processEvents()
    assert not dialog.findChildren(QLineEdit) and not dialog.findChildren(QPushButton)
    assert dialog.selector.currentIndex() == 1
    assert "+35.5°" in dialog.dimensions.text()
    QTest.keyClick(dialog.previous, Qt.Key_Space)
    QTest.keyClick(dialog.selector, Qt.Key_Down)
    app.processEvents()
    assert "Link only" in dialog.detail.text() and "Redo" in dialog.selector.currentText()
    assert dialog.grab().save(str(folder/"review.png"))
    QTest.keyClick(dialog.selector, Qt.Key_Down)
    assert "A   位置" in dialog.detail.text() and "B   不变" in dialog.detail.text()
    QTest.keyClick(dialog.selector, Qt.Key_Home)
    assert "X 170" in dialog.detail.text()
    dialog.close()
    assert model.graph.cursor == 1
    assert before == (source.read_bytes(), edits.read_bytes())
    print("PASS read-only source, redo inspection, link-only change and rollback")


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.source, self.edits = self.folder/"source.json", self.folder/"edits.json"
        self.original = fixture()
        self.source.write_bytes(self.original)
        linked = Bridge.open(self.original).preview(Edit("31", "mirror"))
        detached = linked.preview(Edit("31", "31")).preview(Edit("32", "31"))
        self.graph = detached.move(-1).move(-1)
        self.edits.write_bytes(self.graph.pack())

    def test_drivers(self):
        report = Review.load(self.source, self.edits)
        self.assertEqual(report.view(1)[0], report.view(2)[0])
        a, b = report.compare(1, 2)["rows"]
        self.assertEqual((a["id"], b["id"]), (A, B))
        self.assertEqual((a["changes"], b["changes"]), ([], ["reference"]))
        self.assertEqual(b["before"]["follows"], A)
        self.assertIsNone(b["after"]["follows"])
        self.assertEqual(report.compare(0, 1)["rows"][1]["changes"], ["added"])
        self.assertEqual(report.compare(1, 0)["rows"][1]["changes"], ["removed"])
        self.assertEqual(report.compare(2, 3)["rows"][1]["changes"], [])
        self.assertEqual(report.compare(1, 3)["cursor"], 1)
        both = self.graph.preview(Edit("32", "34"))
        self.edits.write_bytes(both.pack())
        flags = Review.load(self.source, self.edits).compare(1, 2)["rows"][1]["changes"]
        self.assertEqual(flags, ["reference", "geometry"])

    def test_copy(self):
        single = Review.load(self.source)
        single_path = self.folder/"single.lab.json"
        single.save_new(single_path)
        self.assertEqual(Review.load(single_path), single)
        report = Review.load(self.source, self.edits)
        for path in self.source, self.edits:
            with self.assertRaises(FileExistsError):
                report.save_new(path)
        self.assertEqual(self.source.read_bytes(), self.original)
        self.assertEqual(self.edits.read_bytes(), self.graph.pack())
        copy = self.folder/"new.lab.json"
        report.save_new(copy)
        with self.assertRaises(ValueError):
            Review.load(copy, self.edits)
        with self.assertRaises(ValueError):
            history.History.unpack(copy.read_bytes())
        self.source.rename(self.folder/"archived.json")
        self.edits.rename(self.folder/"archived-edits.json")
        self.assertEqual(Review.load(copy), report)
        copy.write_bytes(copy.read_bytes().replace(b"31", b"32", 1))
        with self.assertRaises(ValueError):
            Review.load(copy)

    def test_invalid_redo_and_foreign_source(self):
        invalid = replace(self.graph, rows=self.graph.rows[:-1]+(Edit("32", "50"),))
        self.edits.write_bytes(invalid.pack())
        with self.assertRaisesRegex(ValueError, "port_left"):
            Review.load(self.source, self.edits)
        self.edits.write_bytes(self.graph.pack())
        self.source.write_bytes(history.History.first(history.History.unpack(self.original).current).pack())
        with self.assertRaisesRegex(ValueError, "Wrong source"):
            Review.load(self.source, self.edits)

    def test_panel(self):
        subprocess.run([sys.executable, "-B", "-m", "tests.test_slot_review", str(self.folder)],
                       timeout=60, check=True)


if __name__ == "__main__":
    probe(Path(sys.argv[1]))
