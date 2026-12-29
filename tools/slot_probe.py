"""Exercise a pinned synthetic v15 history and its sidecar in separate offscreen processes."""
import os
from pathlib import Path
import sys

from tools.slot_bridge import Bridge, history, read_limited


def run(source, folder, resume):
    data = read_limited(source, history.LIMIT)
    if not resume:
        folder.mkdir(exist_ok=False)
    for name in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
        os.environ[name] = str(folder.resolve())
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from tools.slot_panel import QApplication, Panel, prepare_fonts
    app = QApplication([])
    prepare_fonts(app)
    saved = folder/"pending.json"
    state = Bridge.open(data, saved.read_bytes() if resume else None)
    panel = Panel(state, folder/"final.json" if resume else saved)
    panel.show()
    app.processEvents()

    def click(button):
        assert button.isEnabled(), panel.notice.text()
        QTest.mouseClick(button, Qt.LeftButton)
        app.processEvents()

    def enter(field, value):
        field.selectAll()
        QTest.keyClicks(field, value)

    if not resume:
        QTest.keyClick(panel.mode, Qt.Key_Down)
        enter(panel.right, "50")
        click(panel.review)
        assert not panel.keep.isEnabled() and "port_right" in panel.notice.text()
        enter(panel.right, "31")
        click(panel.review)
        assert "X=169" in panel.notice.text() and "X=31" in panel.notice.text()
        click(panel.cancel)
        assert panel.state.pack() == state.pack() and not saved.exists()
        QTest.keyClick(panel.mode, Qt.Key_Down)
        enter(panel.right, "31")
        click(panel.review)
        click(panel.keep)
        QTest.keyClick(panel.mode, Qt.Key_Down)
        assert panel.left.text() == "31"
        enter(panel.left, "34")
        click(panel.review)
        assert "X=34" in panel.notice.text()
        assert panel.grab().save(str(folder/"slot-preview.png"))
        click(panel.keep)
        click(panel.undo)
        assert "X=31" in panel.notice.text()
        click(panel.save)
        assert saved.read_bytes() == panel.state.pack()
    else:
        click(panel.redo)
        assert "X=34" in panel.notice.text()
        enter(panel.right, "32")
        click(panel.review)
        assert "X=168" in panel.notice.text() and "X=34" in panel.notice.text()
        click(panel.keep)
        click(panel.save)
        original = panel.target.read_bytes()
        assert panel.state.pack() == original
        click(panel.undo)
        click(panel.save)
        assert panel.target.read_bytes() == original and "未写入" in panel.notice.text()
    assert data == source.read_bytes()
    print("PASS", panel.notice.text().encode("ascii", "replace"))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:] == ["--resume"])
