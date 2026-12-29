"""Two separate Qt processes. Use only synthetic experiment files."""
import os
from pathlib import Path
import sys

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from tools.tray_bench import Bench, encode


def run(folder, resume):
    if resume:
        data = (folder/"pending.json").read_bytes()
    else:
        folder.mkdir(exist_ok=False)
        data = None
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    for key in ("HOME", "APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
        os.environ[key] = str(folder.resolve())
    app = QApplication([])
    bench = Bench(folder/("restored.json" if resume else "pending.json"), data)
    bench.show()
    app.processEvents()

    def click(button):
        assert button.isEnabled()
        QTest.mouseClick(button, Qt.LeftButton, pos=QPoint(9, button.height()//2))
        app.processEvents()

    def change(key, text):
        field = bench.fields[key]
        assert field.isEnabled()
        field.selectAll()
        QTest.keyClicks(field, text)

    if resume:
        assert encode(bench.items, bench.index) == data
        click(bench.redo)
        assert bench.current.pencil.inset == 45
        click(bench.save)
        saved = (folder/"restored.json").read_bytes()
        click(bench.undo)
        click(bench.save)
        assert "未保存" in bench.notice.text()
        assert (folder/"restored.json").read_bytes() == saved
    else:
        before = encode(bench.items, bench.index)
        change("pen", "100")
        click(bench.review)
        assert not bench.keep.isEnabled() and "clearance" in bench.notice.text()
        change("pen", "52")
        change("width", "216")
        click(bench.review)
        assert "164 / 52" in bench.notice.text()
        click(bench.cancel)
        assert encode(bench.items, bench.index) == before
        change("pen", "52")
        change("width", "216")
        click(bench.review)
        click(bench.keep)
        click(bench.link)
        assert bench.fields["pencil"].isEnabled()
        change("pencil", "45")
        click(bench.review)
        assert "164 / 45" in bench.notice.text()
        assert bench.grab().save(str(folder/"preview.png"))
        click(bench.keep)
        click(bench.undo)
        click(bench.save)
    print("PASS restored" if resume else "PASS linked")


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2:] == ["--resume"])
