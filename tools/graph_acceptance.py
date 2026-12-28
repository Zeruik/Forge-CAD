"""Isolated native Qt interactions, one OCCT worker at a time."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--lang", choices=("zh", "en"), default="zh")
parser.add_argument("--installed", type=Path)
args = parser.parse_args()
out = args.out.resolve()
out.mkdir(parents=True)
base = args.installed.resolve() if args.installed else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(base))
if args.installed:
    import forge
    assert Path(forge.__file__).resolve() == base / "forge/__init__.py"
    print("Installed Forge", forge.__version__, flush=True)
os.chdir(out)
for key in ("HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "XDG_DATA_HOME", "XDG_CONFIG_HOME",
            "XDG_CACHE_HOME", "TEMP", "TMP", "TMPDIR"):
    os.environ[key] = str(out)
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton
from forge.app import Workbench
from forge.theme import prepare_fonts
from forge.delivery import check_bundle, export
from forge.projects import Timeline
from forge import graph

app = QApplication(["Forge"])
app.setQuitOnLastWindowClosed(False)
app.setStyle("Fusion")
prepare_fonts(app)
state = out / "state"


def wait(condition):
    deadline = time.monotonic() + 180
    while not condition():
        if time.monotonic() > deadline:
            raise TimeoutError("UI step exceeded 180 s")
        QTest.qWait(35)
    app.processEvents()


def click(widget):
    assert widget and widget.isVisible() and widget.isEnabled()
    QTest.mouseClick(widget, Qt.LeftButton)
    app.processEvents()


def edit(key, text):
    field = window.inspector.fields[key]
    click(field)
    QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
    if text:
        QTest.keyClicks(field, text)
    else:
        QTest.keyClick(field, Qt.Key_Backspace)


def preview(keep, capture=False):
    click(window.inspector.action)
    wait(lambda: app.activeModalWidget() is not None or not window.runner.busy)
    dialog = app.activeModalWidget()
    assert dialog and dialog.objectName() == "graphPreview"
    if capture:
        QTest.qWait(180)
        assert dialog.grab().save(str(out / "preview.png"))
    click(dialog.findChild(QPushButton, "commitGraph" if keep else "discardGraph"))
    wait(lambda: app.activeModalWidget() is None)


def start():
    w = Workbench(args.lang, state=state)
    w.show()
    wait(lambda: not w.runner.busy)
    assert w.product and w.recovery
    return w


window = start()
try:
    initial = window.timeline
    edit("width", "=height")
    edit("height", "=width")
    click(window.inspector.action)
    assert window.inspector.failure.isVisible() and window.timeline == initial
    click(window.inspector.reset)
    edit("width", "=hole*length")
    click(window.inspector.action)
    assert window.inspector.failure.isVisible() and window.timeline == initial
    click(window.inspector.reset)
    print("PASS cycle and units", flush=True)
    edit("spacing", "=length-4*hole")
    preview(False)
    assert window.timeline == initial and window.inspector.dirty
    assert Timeline.open(state / "session.forge") == initial
    preview(True)
    linked = window.timeline
    assert linked != initial and linked.fingerprint == initial.fingerprint
    assert linked.document["relations"]["spacing"]
    print("PASS cancelled draft and same-size binding", flush=True)
    edit("length", "11 cm")
    preview(True, True)
    changed = window.timeline
    assert changed.current["params"]["spacing"] == 78
    assert window.grab().save(str(out / "linked.png"))
    export(out / "model.zip", changed, window.product)
    saved, receipt = check_bundle((out / "model.zip").read_bytes())
    assert saved == changed and receipt["graph_sha256"] == graph.fingerprint(changed.document)
    assert receipt["previous_revision_sha256"] == graph.fingerprint(linked.document)
    print("PASS rebuild, receipt and bundle", flush=True)
    click(window.undo)
    wait(lambda: not window.runner.busy)
    assert window.timeline.document == linked.document
    click(window.redo)
    wait(lambda: not window.runner.busy)
    assert window.timeline == changed
    window.close()
    window = start()
    assert window.timeline == changed and window.inspector.fields["spacing"].text().startswith("=")
    edit("spacing", "")
    preview(True)
    assert not window.timeline.document["relations"] and window.timeline.current == changed.current
    print("PASS undo, redo, reopen and freeze", flush=True)
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
finally:
    window.inspector.reset_fields()
    window.close()
