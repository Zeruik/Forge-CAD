"""Native controls, synthetic files and a single serial CAD worker."""
import argparse
import os
from pathlib import Path
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
parser = argparse.ArgumentParser()
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--lang", choices=["zh", "en"], default="en")
args = parser.parse_args()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
out = args.out.resolve()
out.mkdir(parents=True)
os.chdir(out)
for key in ("HOME", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "TMPDIR", "TMP", "TEMP",
            "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
    os.environ[key] = str(out)
os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import Qt, QTimer, QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QLineEdit, QDialogButtonBox
from forge.app import Workbench
from forge.feature_editor import Editor
from forge.feature_history import History
from forge.delivery import check_bundle
from forge.theme import prepare_fonts
from forge.features import receipt

QApplication.setAttribute(Qt.AA_DontUseNativeDialogs)
QSettings.setDefaultFormat(QSettings.IniFormat)
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(out))
app = QApplication(["Forge"])
app.setStyle("Fusion")
prepare_fonts(app)
errors = []


def hook(kind, err, trace):
    sys.__excepthook__(kind, err, trace)
    errors.append(err)


sys.excepthook = hook


def wait(condition):
    deadline = time.monotonic() + 180
    while not condition() and not errors:
        if time.monotonic() > deadline:
            raise TimeoutError("CAD or UI timeout")
        QTest.qWait(40)
    app.processEvents()
    if errors:
        raise errors[0]


def click(control):
    assert control.isVisible() and control.isEnabled(), control.objectName()
    QTest.mouseClick(control, Qt.LeftButton)
    app.processEvents()
    if errors:
        raise errors[0]


def type_into(field, text):
    click(field)
    QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
    QTest.keyClicks(field, text)


def select(row):
    tree = editor.tree
    item = tree.item(row)
    tree.scrollToItem(item)
    QTest.mouseClick(tree.viewport(), Qt.LeftButton, Qt.NoModifier, tree.visualItemRect(item).center())
    wait(lambda: all(e.isVisible() for e, _ in editor.inputs.values()))
    assert tree.currentRow() == row


def command(control):
    click(control)
    wait(lambda: not editor.pending)


def preview(keep):
    command(editor.build)
    assert editor.preview and not editor.tools["zip"].isEnabled(), editor.notice.text()
    click(editor.commit if keep else editor.cancel)
    QTest.qWait(80)


def file_action(key, name):
    def respond():
        modal = app.activeModalWidget()
        assert isinstance(modal, QFileDialog)
        modal.setDirectory(str(out))
        field = modal.findChild(QLineEdit, "fileNameEdit")
        type_into(field, name)
        box = modal.findChild(QDialogButtonBox)
        click(box.button(QDialogButtonBox.Open if key == "load" else QDialogButtonBox.Save))

    def abort():
        modal = app.activeModalWidget()
        if isinstance(modal, QFileDialog) and modal.property("probe") == name:
            modal.reject()

    def drive():
        modal = app.activeModalWidget()
        if modal:
            modal.setProperty("probe", name)
        QTimer.singleShot(10000, abort)
        respond()

    QTimer.singleShot(220, drive)
    command(editor.tools[key])
    assert (out / name).is_file(), editor.notice.text()


window = Workbench(args.lang, state=out / "state")
window.show()
try:
    wait(lambda: not window.runner.busy)
    before = window.timeline
    click(window.feature_button)
    editor = app.activeModalWidget()
    assert isinstance(editor, Editor)
    wait(lambda: not editor.pending)
    assert editor.product, editor.notice.text()
    original = editor.timeline
    click(editor.views["top"])
    QTest.mouseClick(editor.viewer, Qt.LeftButton, Qt.NoModifier, editor.viewer.rect().center())
    QTest.qWait(80)
    assert editor.selected()["id"] == "well", editor.selected()
    click(editor.views["interior"])
    select(4)
    assert len(editor.viewer._selection) >= 4
    select(2)
    field = editor.inputs["thickness"][0]
    for invalid in ("=height", "4 kg"):
        type_into(field, invalid)
        command(editor.build)
        assert not editor.preview and editor.timeline == original
        print("REJECT", editor.notice.text(), flush=True)
    type_into(field, "0.4 cm")
    preview(False)
    assert editor.timeline == original
    select(2)
    type_into(editor.inputs["thickness"][0], "0.4 cm")
    preview(True)
    modified = editor.timeline
    assert modified.current["driver"]["params"]["height"] == 50
    print("PASS graph driver and preview cancellation", flush=True)
    select(3)
    click(editor.remove)
    assert not editor.pending and not editor.preview and editor.timeline == modified
    click(editor.adds[1])
    assert editor.target.currentText() == "well"
    preview(True)
    drilled = editor.timeline
    assert editor.product.metrics["bore_count"] == 5
    click(editor.adds[1])
    command(editor.build)
    assert editor.timeline == drilled and not editor.preview and not editor.pending
    print("REJECT", editor.notice.text(), flush=True)
    click(editor.cancel)
    command(editor.tools["undo"])
    assert editor.timeline.current == modified.current
    command(editor.tools["redo"])
    assert editor.timeline == drilled
    select(4)
    QTest.qWait(100)
    assert editor.grab().save(str(out / "feature-editor.png"))
    file_action("save", "case.json")
    assert History.unpack((out / "case.json").read_bytes()) == drilled
    command(editor.tools["plate"])
    assert editor.timeline.current != drilled.current
    plate = editor.timeline
    for operation in (editor.adds[0], editor.adds[2]):
        click(operation)
        preview(True)
    assert editor.product.metrics["bore_count"] == 4
    command(editor.tools["undo"])
    command(editor.tools["undo"])
    assert editor.timeline.current == plate.current
    file_action("save", "plate-history.json")
    file_action("load", "case.json")
    assert editor.timeline == drilled
    file_action("zip", "case.zip")
    doc, evidence = check_bundle((out / "case.zip").read_bytes(), features_only=True)
    assert doc == drilled.current and evidence == receipt(doc, editor.product)
    print("PASS undo, redo, reopen and ZIP", evidence["metrics"]["volume"], flush=True)
    editor.reject()
    assert window.timeline == before and not window.runner.busy
finally:
    window.runner.close()
    window.close()
