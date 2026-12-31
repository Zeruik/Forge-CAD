"""Exercise both installed editors with QTest, never an import from the checkout."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time


packages = Path(sys.argv[1]).resolve(strict=True)
phase, version = sys.argv[2:4]
work = Path.cwd()
state = work / "state"
old = version == "0.2.0rc12"
assert old == (phase in {"origin", "rollback"})
assert sys.flags.isolated and sys.flags.optimize == 0
sys.path.insert(0, str(packages))

import forge
from forge.app import Workbench
from forge.feature_editor import Editor
from forge.theme import prepare_fonts
from PySide6 import QtCore
from PySide6.QtCore import QSettings, QTimer, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication, QDialogButtonBox, QFileDialog, QFileSystemModel, QLineEdit, QMessageBox, QPushButton,
)

assert forge.__version__ == version
assert Path(forge.__file__).resolve() == packages / "forge/__init__.py"
assert Path(QtCore.__file__).resolve().is_relative_to(packages.parent)
QApplication.setAttribute(Qt.AA_DontUseNativeDialogs)
QSettings.setDefaultFormat(QSettings.IniFormat)
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(work))
app = QApplication(["Forge"])
app.setStyle("Fusion")
prepare_fonts(app)
errors = []


def note(key, **fields):
    print("EDITOR", json.dumps(dict(phase=phase, stage=key, **fields), sort_keys=True), flush=True)


def catch(kind, err, trace):
    sys.__excepthook__(kind, err, trace)
    errors.append(err)


sys.excepthook = catch


def wait(condition, seconds=145):
    deadline = time.monotonic() + seconds
    while not condition() and not errors:
        if time.monotonic() > deadline:
            raise TimeoutError("Dialog or model")
        QTest.qWait(35)
    app.processEvents()
    if errors:
        raise errors[0]


def click(control):
    assert control and control.isVisible() and control.isEnabled()
    QTest.mouseClick(control, Qt.LeftButton)
    app.processEvents()
    if errors:
        raise errors[0]


def enter(control, value):
    click(control)
    QTest.keyClick(control, Qt.Key_A, Qt.ControlModifier)
    QTest.keyClicks(control, value)


def modal(control, action):
    failures = []

    def drive():
        dialog = app.activeModalWidget()
        try:
            assert dialog and dialog is not editor
            action(dialog)
        except Exception as exc:
            failures.append(exc)
            if dialog and dialog is not editor and dialog.isVisible():
                dialog.reject()

    QTimer.singleShot(230, drive)
    click(control)
    if failures:
        raise failures[0]


def snapshots():
    return {p.name: p.read_bytes() for p in state.iterdir()
            if p.name.endswith(".forge") or p.name.startswith("features.v")}


def observe(view):
    return view.timeline.pack(), id(view.product), snapshots()


def choose(view, operation, name, *, refuse=False):
    path = work / name
    load = operation == "load"
    main = view is window
    exists = path.exists()
    assert exists == (load or refuse)
    before = observe(view)
    original = path.read_bytes() if exists else None
    declined = []
    note(operation, file=name, refusal=refuse)

    def no_replace():
        question = app.activeModalWidget()
        assert isinstance(question, QMessageBox)
        assert question.defaultButton() == question.button(QMessageBox.No)
        declined.append(True)
        click(question.button(QMessageBox.No))

    def drive(dialog):
        assert isinstance(dialog, QFileDialog)
        dialog.setDirectory(str(work))
        wait(lambda: Path(dialog.directory().absolutePath()).resolve() == work, 10)
        if load:
            model = dialog.findChild(QFileSystemModel)
            if model:
                wait(lambda: model.index(str(path)).isValid(), 10)
        field = dialog.findChild(QLineEdit, "fileNameEdit")
        buttons = dialog.findChild(QDialogButtonBox)
        ok = buttons.button(QDialogButtonBox.Open if load else QDialogButtonBox.Save)
        enter(field, name)
        deadline = time.monotonic() + 9
        while (not ok.isEnabled() or field.text() != name) and time.monotonic() < deadline:
            QTest.qWait(80)
            if field.text() != name:
                enter(field, name)
        assert ok.isEnabled() and field.text() == name
        if main and refuse and not load:
            QTimer.singleShot(200, no_replace)
        click(ok)

    control = (window.open_button if load else window.save_button) if main else view.tools[operation]
    modal(control, drive)
    wait(lambda: not window.runner.busy and not view.pending)
    if exists:
        assert path.read_bytes() == original
    if refuse:
        assert observe(view) == before
        if main and not load:
            assert declined == [True]
        elif main:
            assert view.notice.isVisible() and "Could not open" in view.notice_title.text()
            view.escape()
        else:
            reason = "Unsupported history version" if load else "new file"
            assert reason in view.notice.text()
    elif load:
        if name not in {"legacy.json", "box.json"}:
            assert view.timeline.pack() == original
        if not main and not old:
            assert snapshots() == before[2]
    elif operation == "save":
        assert view.timeline.pack() == path.read_bytes() and observe(view) == before
        note("history", file=name, sha256=sha256(path.read_bytes()).hexdigest(),
             revisions=len(view.timeline.revisions), cursor=view.timeline.cursor)
    else:
        assert path.stat().st_size > 100 and observe(view) == before


def move(view, which):
    position = view.timeline.cursor
    click(getattr(view, which) if view is window else view.tools[which])
    wait(lambda: not window.runner.busy and not view.pending)
    assert view.timeline.cursor == position + (1 if which == "redo" else -1)
    assert view.recovery.latest.read_bytes() == view.timeline.pack()


def change(keep):
    before = observe(window)
    click(window.inspector.action)
    wait(lambda: app.activeModalWidget() or not window.runner.busy)
    dialog = app.activeModalWidget()
    assert dialog and dialog.objectName() == "graphPreview" and before == observe(window)
    click(dialog.findChild(QPushButton, "commitGraph" if keep else "discardGraph"))
    wait(lambda: app.activeModalWidget() is None)
    if keep:
        assert window.timeline.pack() != before[0]
        assert window.recovery.latest.read_bytes() == window.timeline.pack()
    else:
        assert window.inspector.dirty and observe(window) == before


def ordinary():
    fields = lambda: window.inspector.fields
    raw = lambda name: (work / name).read_bytes()
    if phase == "origin":
        choose(window, "load", "legacy.json")
        assert window.timeline.current == json.loads(raw("legacy.json"))
        choose(window, "save", "plain.forge")
        enter(fields()["spacing"], "=length-2*thickness-3*hole")
        change(True)
        assert window.timeline.current["params"]["spacing"] == 60
        enter(fields()["length"], "10.4 cm")
        change(True)
        assert window.timeline.current["params"]["spacing"] == 68
        choose(window, "save", "old-full.forge")
        move(window, "undo")
        choose(window, "save", "old-pending.forge")
    elif phase == "upgrade":
        assert window.timeline.pack() == raw("old-pending.forge")
        choose(window, "save", "shared-first.forge")
        choose(window, "load", "old-pending.forge")
        move(window, "redo")
        assert window.timeline.pack() == raw("old-full.forge")
        enter(fields()["length"], "12 cm")
        enter(fields()["thickness"], "7 mm")
        change(False)
        change(True)
        p = window.timeline.current["params"]
        assert (p["length"], p["thickness"], p["spacing"]) == (120, 7, 82)
        choose(window, "save", "old-full.forge", refuse=True)
        choose(window, "save", "new.forge")
        move(window, "undo")
        choose(window, "save", "new-pending.forge")
        move(window, "redo")
    else:
        assert window.timeline.pack() == raw("new.forge")
        choose(window, "save", phase + "-session.forge")
        choose(window, "load", "bad-redo.forge", refuse=True)
        choose(window, "load", "new-pending.forge")
        move(window, "redo")
        assert window.timeline.pack() == raw("new.forge")
        assert fields()["spacing"].text().startswith("=")
        choose(window, "save", phase + ".forge")
    assert window.recovery.latest.read_bytes() == window.timeline.pack()
    note("ordinary-ready", spacing=window.timeline.current["params"]["spacing"])


def revision(action, keep=True):
    note("preview", action=action, keep=keep)
    tree = editor.tree
    item = tree.item(0)
    tree.scrollToItem(item)
    QTest.mouseClick(tree.viewport(), Qt.LeftButton, Qt.NoModifier, tree.visualItemRect(item).center())
    wait(lambda: tree.currentRow() == 0 and editor.route_button is not None)
    control = editor.dimension_button if action == "extend" else editor.route_button
    editor.scroll.ensureWidgetVisible(control)
    before = observe(editor)

    def drive(box):
        if action == "extend":
            enter(box.table.cellWidget(1, 0), "E2 = 212")
        elif action == "single":
            QTest.keyClick(box.axis, Qt.Key_Down)
            assert not box.apply.isEnabled()
            QTest.keyClick(box.datum, Qt.Key_Down)
            assert box.datum.currentText().startswith("E2 ")
            for field, value in zip(("offset", "center_y", "length", "width", "depth"),
                                    ("24", "109", "54", "8", "6"), strict=True):
                enter(box.fields["channel." + field], value)
        elif action == "deepen":
            assert box.datum.currentText().startswith("E2 ")
            enter(box.fields["channel.depth"], "24")
            assert not box.apply.isEnabled() and "depth" in box.notice.text()
            enter(box.fields["channel.depth"], "8")
        else:
            assert action == "pair" and box.axis.currentIndex() == 1
            QTest.keyClick(box.axis, Qt.Key_End)
            enter(box.angle, "-52")
            enter(box.fields["channel.offset"], "76")
            assert not box.apply.isEnabled() and "port_right" in box.notice.text()
            enter(box.fields["channel.offset"], "24")
            bar = box.tabs.tabBar()
            QTest.mouseClick(bar, Qt.LeftButton, Qt.NoModifier, bar.tabRect(1).center())
            QTest.qWait(60)
            assert box.tabs.currentIndex() == 1
            QTest.keyClick(box.mode, Qt.Key_Down)
            assert not box.apply.isEnabled()
            QTest.keyClick(box.second, Qt.Key_End)
            assert box.second.currentText().startswith("E4 ")
        assert box.apply.isEnabled()
        click(box.apply)

    modal(control, drive)
    wait(lambda: not editor.pending)
    assert editor.preview and not editor.tools["zip"].isEnabled() and observe(editor) == before
    click(editor.commit if keep else editor.cancel)
    assert not editor.preview
    if keep:
        assert editor.timeline.pack() == editor.recovery.latest.read_bytes() != before[0]
    else:
        assert observe(editor) == before


def features():
    raw = lambda key: (work / (key + ".json")).read_bytes()
    save = lambda key: choose(editor, "save", key + ".json")
    load = lambda key: choose(editor, "load", key + ".json")
    export = lambda key: choose(editor, "zip", key + ".zip")
    packed = lambda: editor.timeline.pack()
    slot = editor.recovery.latest
    assert slot.name == f"features.v{13 if old else 16}.{version}.current.json"
    if phase == "origin":
        assert not slot.exists()
        load("box")
        assert editor.timeline.current == json.loads(raw("box"))
        assert slot.read_bytes() == packed()
        revision("single")
        save("single")
        export("single")
        move(editor, "undo")
        save("old-pending")
    elif phase == "upgrade":
        assert not slot.exists()
        load("old-pending")
        assert not slot.exists()
        move(editor, "redo")
        assert packed() == raw("single")
        revision("extend")
        revision("deepen")
        save("compatible")
        export("compatible")
        revision("pair", False)
        revision("pair")
        choose(editor, "save", "single.json", refuse=True)
        save("pair")
        export("pair")
        move(editor, "undo")
        assert editor.timeline.current["format"] == "forge.features/13"
        assert "v16" in editor.history_hint.text()
        save("hidden")
    elif phase == "rollback":
        assert packed() == raw("old-pending") == slot.read_bytes()
        save("restored-old")
        for key in ("pair.json", "hidden.json"):
            choose(editor, "load", key, refuse=True)
        load("compatible")
        assert slot.read_bytes() == raw("compatible")
        move(editor, "undo")
        move(editor, "redo")
        save("rollback")
        assert raw("rollback") == raw("compatible")
        export("rollback")
    else:
        assert phase == "reinstall"
        assert packed() == raw("hidden") == slot.read_bytes()
        move(editor, "redo")
        assert packed() == raw("pair")
        save("recovered")
        load("hidden")
        move(editor, "redo")
        save("reopened")
        assert raw("pair") == raw("recovered") == raw("reopened")
        export("reopened")
    assert packed() == slot.read_bytes() and editor.recovery.previous.is_file()
    note("feature-ready", slot=slot.name, active=editor.timeline.current["format"],
         format=json.loads(packed())["format"], cursor=editor.timeline.cursor)


def exposed(view):
    if app.platformName() != "offscreen":
        assert QTest.qWaitForWindowExposed(view, 10000)
    assert app.platformName() == os.environ["QT_QPA_PLATFORM"]
    note("shown", type=type(view).__name__, backend=app.platformName(), version=version,
         exposed=view.windowHandle().isExposed())


editor = None
window = Workbench("en", state=state)
window.show()
try:
    wait(lambda: not window.runner.busy)
    assert window.product and window.recovery and window.lock.isLocked()
    exposed(window)
    ordinary()
    baseline = window.timeline.pack()
    original = {p.name: p.read_bytes() for p in state.glob("*.forge")}
    click(window.feature_button)
    editor = app.activeModalWidget()
    assert isinstance(editor, Editor)
    wait(lambda: not editor.pending)
    assert editor.product and editor.recovery
    exposed(editor)
    features()
    editor.reject()
    wait(lambda: not editor.isVisible())
    assert window.timeline.pack() == baseline
    assert original == {p.name: p.read_bytes() for p in state.glob("*.forge")}
    assert window.close() and not window.lock.isLocked()
    note("closed")
finally:
    window.runner.close()
