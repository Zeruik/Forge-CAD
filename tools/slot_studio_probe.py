"""Synthetic candidate UI probe. Never access a user's application profile."""
import json
import math
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch
from zipfile import ZipFile

from tools.slot_workspace import Journal, Work
from tools.wall_readback import measure, check_cuts, inclined_wall


def readback(root, name, left, right, depth):
    # Fixture dimensions are independent of the worker, graph and receipt.
    volume = 720000-184*56*20-24*(34*12+225*math.pi)-(6+depth)*(500+25*math.pi)
    with ZipFile(root/(name+".zip")) as package:
        record = json.loads(package.read("receipt.json"))
        assert abs(record["volume_mm3"]-volume) < 1e-5 and record["step_caps"] == 4
        assert b"SI_UNIT(.MILLI.,.METRE.)" in package.read("tray.step")
        with ZipFile(root/(name+"-mesh.zip"), "x") as raw:
            raw.writestr("model.stl", package.read("tray.stl"))
    edges = measure(root, name+"-mesh", (200, 150, 24), [(70, 104, 12, 24), (130, 104, 9, 24)], volume, 15)
    check_cuts(edges, [(8, 8, 4, 184, 56), (83, 71, 0, 34, 12)], 24)
    for expected_x, expected_angle, expected_d in ((left, 35.5, depth), (right, -35.5, 6)):
        half = {(a, b) for a, b in edges if (a[0] < 100) == (b[0] < 100) == (expected_x < 100)}
        x, y, u, v, r, d, length = inclined_wall(half)
        found = x, y, math.degrees(math.atan2(v, u)), r, d, length
        print("Slot measurement", name, found, flush=True)
        assert math.dist(found, (expected_x, 108, expected_angle, 5, expected_d, 60)) < .0001
    return record


def exercise(root, resume):
    for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
        os.environ[key] = str(root)
    native = (sys.platform == "win32" and os.getenv("GITHUB_ACTIONS") == "true"
              and os.getenv("GITHUB_REPOSITORY") == "Zeruik/Forge-CAD"
              and os.getenv("RUNNER_OS") == "Windows")
    os.environ["QT_QPA_PLATFORM"] = "windows" if native else "offscreen"
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from tools.slot_studio import QApplication, Studio, prepare_fonts
    app = QApplication([])
    prepare_fonts(app)
    source = root/"original.json"
    original = source.read_bytes()
    folder = root/"workspace"
    session = Journal.resume(folder) if resume else Journal.start(folder, Work.load(source))
    editor = Studio(session)
    editor.show()
    app.processEvents()
    if native:
        assert app.platformName() == "windows" and QTest.qWaitForWindowExposed(editor, 5000)
    print("Slot platform", app.platformName(), "exposed", editor.windowHandle().isExposed(), flush=True)

    def click(button):
        assert button.isEnabled(), editor.notice.text()
        QTest.mouseClick(button, Qt.LeftButton)
        app.processEvents()

    def enter(field, text):
        assert field.isEnabled()
        field.selectAll()
        QTest.keyClicks(field, text)

    def job(button, dest, ok=True):
        with patch.object(editor, "choose", return_value=root/dest):
            click(button)
        deadline = time.monotonic()+50
        while editor.worker and time.monotonic() < deadline:
            QTest.qWait(40)
        assert editor.worker is None
        assert ("Verified for this revision" in editor.notice.text()) == ok, editor.notice.text()
        print("Slot job", dest, "verified" if ok else "rejected", flush=True)

    if not resume:
        QTest.keyClick(editor.mode, Qt.Key_Down)
        enter(editor.right, "50")
        click(editor.preview)
        assert "port_right" in editor.notice.text() and not editor.keep.isEnabled()
        enter(editor.right, "31")
        click(editor.preview)
        click(editor.cancel)
        assert session.sequence == 0 and len(list(folder.iterdir())) == 1
        QTest.keyClick(editor.mode, Qt.Key_Down)
        enter(editor.right, "31")
        click(editor.preview)
        click(editor.keep)
        job(editor.export, "mirror.zip")
        assert readback(root, "mirror", 31, 169, 6)["revision"] == session.state.fingerprint()
        QTest.keyClick(editor.mode, Qt.Key_Down)
        click(editor.preview)
        assert "Link only" in editor.impact.text()
        click(editor.keep)
        assert "Unverified" in editor.revision.text()
        job(editor.check, "mirror.zip", False)
        click(editor.undo)
        assert "Verified" in editor.revision.text()
        click(editor.redo)
        QTest.keyClick(editor.mode, Qt.Key_Down)
        assert editor.offset.text() == "169"
        click(editor.preview)
        assert "Link only" in editor.impact.text()
        assert editor.grab().save(str(root/"reference.png"))
        click(editor.keep)
        enter(editor.offset, "166")
        enter(editor.right, "32")
        enter(editor.depth, "8")
        click(editor.preview)
        click(editor.keep)
        click(editor.undo)
        assert session.sequence == 7
    else:
        assert session.state.current.inset == "169"
        click(editor.redo)
        assert editor.depth.text() == "8" and editor.offset.text() == "166"
        with patch.object(editor, "choose", return_value=source):
            click(editor.save)
        assert "Save failed" in editor.notice.text()
        with patch.object(editor, "choose", return_value=root/"copy.json"):
            click(editor.save)
        assert Work.load(root/"copy.json") == session.state
        job(editor.export, "mixed.zip")
        assert readback(root, "mixed", 34, 168, 8)["revision"] == session.state.fingerprint()
        job(editor.check, "mixed.zip")
        assert editor.grab().save(str(root/"mixed.png"))
    assert original == source.read_bytes()
    editor.close()


if __name__ == "__main__":
    exercise(Path(sys.argv[1]).resolve(), sys.argv[2] == "resume")
