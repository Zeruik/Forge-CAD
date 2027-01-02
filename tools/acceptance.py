"""Real Qt entry-point acceptance. All dialogs and edits use an isolated synthetic workspace."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import faulthandler
import time
import traceback

options = argparse.ArgumentParser()
options.add_argument("--out", type=Path, required=True, help="new directory for synthetic files and captures")
options.add_argument("--installed", action="store_true", help="require an installed copy of Forge")
options.add_argument("--faults", action="store_true", help="also interrupt this test's own isolated CAD worker")
options.add_argument("--lang", choices=("en", "zh"), default="en")
options.add_argument("--qpa", choices=("offscreen", "xcb", "wayland"), default="offscreen",
                     help="use xcb or wayland only on a dedicated test display")
args = options.parse_args()
if not args.installed:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=False)
state = out / "state"
state.mkdir()
if args.qpa == "xcb" and "XAUTHORITY" in os.environ:
    os.environ["XAUTHORITY"] = str(Path(os.environ["XAUTHORITY"]).resolve())
os.chdir(out)
os.environ.update(
    HOME=str(state), APPDATA=str(state), LOCALAPPDATA=str(state), USERPROFILE=str(state),
    XDG_DATA_HOME=str(state), XDG_CONFIG_HOME=str(state), XDG_CACHE_HOME=str(state),
    QT_QPA_PLATFORM=args.qpa, TEMP=str(state), TMP=str(state), TMPDIR=str(state),
)
from PySide6.QtCore import Qt, QPoint, QTimer, QSettings
from PySide6.QtGui import QInputMethodEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication, QDialogButtonBox, QFileDialog, QLineEdit, QMenu, QMessageBox, QPushButton,
)
import forge
from forge.__main__ import main
from forge.app import Workbench
from forge.delivery import check_bundle
from forge.projects import Timeline, sha

if args.installed and Path(forge.__file__).resolve().parent == Path(__file__).resolve().parents[1] / "forge":
    raise RuntimeError("A source checkout was loaded instead of the installed copy")

QSettings.setDefaultFormat(QSettings.IniFormat)
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(state))
QApplication.setAttribute(Qt.AA_DontUseNativeDialogs)
app = QApplication(["Forge"])
records = []
errors = []
builds = []
started = time.monotonic()
failed = True
faulthandler.dump_traceback_later(200, repeat=True)


def passed(name):
    records.append(name)
    print("PASS", name, flush=True)


def wait_for(condition, timeout=15):
    until = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > until:
            raise TimeoutError("UI step timed out")
        QTest.qWait(35)
    app.processEvents()


def click(widget, pos=None):
    assert widget is not None and widget.isVisible() and widget.isEnabled(), (
        widget.objectName() if widget else "missing", "unavailable")
    QTest.mouseClick(widget, Qt.LeftButton, Qt.NoModifier, pos or widget.rect().center())


def type_into(edit, text):
    click(edit)
    QTest.keyClick(edit, Qt.Key_A, Qt.ControlModifier)
    if text.isascii():
        QTest.keyClicks(edit, text)
    else:
        event = QInputMethodEvent()
        event.setCommitString(text)
        QApplication.sendEvent(edit, event)
    assert edit.text() == text, (edit.objectName(), edit.text(), text)


def capture(widget, name):
    QTest.qWait(150)
    assert widget.grab().save(str(out / (name + ".png")))


def choose_menu(index):
    wait_for(lambda: isinstance(app.activePopupWidget(), QMenu))
    menu = app.activePopupWidget()
    act = [a for a in menu.actions() if not a.isSeparator()][index]
    click(menu, menu.actionGeometry(act).center())


def respond_file(filename, *, cancel=False, decline_replace=False, discard=False):
    """Drive Qt's file dialog, including its validation and confirmation code."""
    deadline = time.monotonic() + 25
    request_id = str(time.monotonic_ns())
    print("DIALOG", filename, flush=True)

    def respond():
        modal = app.activeModalWidget()
        if modal is None or not modal.isVisible():
            modal = next((x for x in app.topLevelWidgets()
                          if isinstance(x, (QMessageBox, QFileDialog)) and x.isVisible()), None)
        if not modal and time.monotonic() < deadline:
            QTimer.singleShot(80, respond)
            return
        try:
            print("MODAL", type(modal).__name__, flush=True)
            if isinstance(modal, QMessageBox):
                if discard:
                    QTimer.singleShot(80, respond)
                    click(modal.button(QMessageBox.Discard))
                elif decline_replace:
                    click(modal.button(QMessageBox.No))
                else:
                    raise AssertionError("Unexpected message " + modal.text())
                return
            assert isinstance(modal, QFileDialog), type(modal)
            modal.setProperty("acceptance-request", request_id)
            box = modal.findChild(QDialogButtonBox)
            if cancel:
                click(box.button(QDialogButtonBox.Cancel))
                return
            field = modal.findChild(QLineEdit, "fileNameEdit")
            # Synthetic working directory is already current. Selecting the
            # base name keeps the dialog inside the test's workspace.
            if Path(modal.directory().absolutePath()).resolve() != out:
                modal.setDirectory(str(out))
                QTest.qWait(100)
            assert Path(modal.directory().absolutePath()).resolve() == out, "unexpected dialog directory"
            type_into(field, filename)
            action = box.button(QDialogButtonBox.Save) or box.button(QDialogButtonBox.Open)
            # The filesystem model resolves a previously saved file asynchronously.
            wait_for(lambda: action.isVisible() and action.isEnabled() and field.text() == filename, timeout=6)
            if decline_replace:
                QTimer.singleShot(125, respond)
            click(action)
            QTimer.singleShot(6000, check_done)
        except BaseException:
            errors.append(traceback.format_exc())
            print(errors[-1], flush=True)
            if modal:
                modal.reject()
    def check_done():
        modal = app.activeModalWidget()
        if isinstance(modal, QFileDialog) and modal.isVisible() and modal.property("acceptance-request") == request_id:
            capture(modal, "dialog-failure")
            errors.append("The file dialog did not accept its file name")
            modal.reject()
    QTimer.singleShot(150, respond)


def run():
    global failed
    w = next(i for i in app.topLevelWidgets() if isinstance(i, Workbench))

    def done(kind):
        wait_for(lambda: not w.runner.busy, timeout=180)
        assert w.product and w.timeline.current["kind"] == kind, w.notice_body.text()
        assert w.product.fingerprint == w.timeline.fingerprint
        assert all(w.product.metrics.get(k) for k in ("closed", "valid", "step_valid", "stl_valid", "probes_valid"))
        assert not w.notice.isVisible(), w.notice_body.text()
        builds.append(dict(kind=kind, **w.product.timings))

    def export_file(kind, filename, **options):
        label = {
            "full": w.t("Full history  ·  ZIP", "完整历史  ·  ZIP"),
            "selected": w.t("Selected revision only  ·  ZIP", "仅分享当前修订  ·  ZIP"),
            "step": w.t("STEP  ·  solid", "STEP  ·  实体"),
            "stl": w.t("STL  ·  binary mesh", "STL  ·  二进制网格"),
            "receipt": w.t("Receipt  ·  JSON", "检查回执  ·  JSON"),
        }[kind]
        click(w.export_button)
        wait_for(lambda: isinstance(app.activePopupWidget(), QMenu))
        menu = app.activePopupWidget()
        matches = [a for a in menu.actions() if a.text() == label]
        assert len(matches) == 1 and matches[0].isEnabled() and matches[0].isVisible(), label
        respond_file(filename, **options)
        click(menu, menu.actionGeometry(matches[0]).center())
        wait_for(lambda: not app.activeModalWidget())
        if errors:
            raise AssertionError(errors[-1])
        if not options.get("cancel"):
            assert (out / filename).is_file(), filename

    try:
        w.resize(1360, 850)
        done("bracket")
        cold = round(1000 * (time.monotonic() - started))
        w.view.setFocus()
        capture(w, "bracket")
        passed("entry_and_default")
        export_file("full", "bracket.zip")
        export_file("step", "baseline.step")
        export_file("stl", "baseline.stl")
        export_file("receipt", "baseline.json")
        assert (out / "baseline.step").read_bytes() == w.product.step
        assert (out / "baseline.stl").read_bytes() == w.product.stl
        assert json.loads((out / "baseline.json").read_bytes())["metrics"] == w.product.metrics
        before = sha((out / "baseline.step").read_bytes())
        baseline = w.timeline
        passed("real_export_menu_four_formats")

        wait_for(lambda: "length" in w.view.dimension_regions)
        click(w.view, w.view.dimension_regions["length"].center().toPoint())
        edit = w.inspector.fields["length"]
        assert edit.selectedText() == "96"
        type_into(edit, "100 kg")
        click(w.inspector.action)
        assert w.inspector.failure.isVisible() and w.timeline == baseline
        type_into(edit, "60")
        click(w.inspector.action)
        assert w.inspector.failure.isVisible() and w.timeline == baseline
        type_into(edit, "11 cm")
        click(w.inspector.action)
        done("bracket")
        assert w.timeline.current["params"]["length"] == 110 and w.product.metrics["bounds"][3] == 110
        export_file("step", "baseline.step", decline_replace=True)
        export_file("step", "never.step", cancel=True)
        assert not (out / "never.step").exists()
        assert sha((out / "baseline.step").read_bytes()) == before and sha(w.product.step) != before
        passed("dimension_pick_units_constraints_no_clobber")

        click(w.undo)
        done("bracket")
        assert w.timeline.cursor == 0 and w.timeline.fingerprint == baseline.fingerprint
        # The undone length must remain in the full ZIP only.
        history = w.timeline.pack()
        assert len(w.timeline.revisions) == 2 and w.timeline.at(1)["params"]["length"] == 110
        export_file("full", "history.zip")
        export_file("selected", "selected.zip")
        full_path = out / "history.zip"
        full_bytes = full_path.read_bytes()
        full, full_info = check_bundle(full_bytes)
        single, info = check_bundle((out / "selected.zip").read_bytes())
        assert full.pack() == history and single.cursor == 0
        assert single.revisions == (baseline.revisions[0],)
        assert info["design_sha256"] == full_info["design_sha256"] == baseline.fingerprint
        assert full_info["sha256"]["design.forge"] == sha(history)
        assert info["sha256"]["design.forge"] == sha(single.pack()) != sha(history)
        for name, data in (("model.step", w.product.step), ("model.stl", w.product.stl)):
            assert info["sha256"][name] == full_info["sha256"][name] == sha(data)
        export_file("selected", "cancelled.zip", cancel=True)
        assert not (out / "cancelled.zip").exists()
        export_file("selected", "history.zip")
        assert w.notice.isVisible() and w.notice_title.text() == w.t("File exists", "文件已存在")
        assert full_path.read_bytes() == full_bytes and w.timeline.pack() == history
        click(w.dismiss)
        passed("selected_zip_undo_scope_cancel_no_clobber")
        click(w.redo)
        done("bracket")
        assert w.timeline.cursor == 1 and w.timeline.current["params"]["length"] == 110
        click(w.inspector.tabs[1])
        capture(w, "checks")
        click(w.inspector.tabs[0])
        click(w.view, w.view.rect().center())
        assert w.inspector._face >= 0
        click(w.features.viewport(), w.features.visualItemRect(w.features.item(2)).center())
        assert w.inspector._face >= 0
        selected = w.product.mesh["faces"][w.inspector._face]
        assert selected["type"] == "cylinder" and selected["through"]
        capture(w, "bore")
        click(w.mode_buttons["wire"])
        assert w.mode == "wire"
        click(w.mode_buttons["edges"])
        click(w.camera)
        choose_menu(3)
        assert w.view.camera_state()[0] == "top"
        QTest.keyClick(w.view, Qt.Key_Right)
        assert w.view.camera_state()[0] == "custom"
        QTest.keyClick(w.view, Qt.Key_I)
        passed("undo_redo_face_feature_wire_and_camera")

        previous = w.timeline
        type_into(w.prompt, "width 20 kg")
        click(w.send)
        assert w.notice.isVisible() and previous == w.timeline
        click(w.dismiss)
        click(w.examples)
        choose_menu(0)
        click(w.send)
        wait_for(lambda: app.activeModalWidget() is not None)
        review = app.activeModalWidget()
        assert review.objectName() == "proposal" and previous == w.timeline
        capture(review, "proposal")
        click(review.findChild(QPushButton, "reject"))
        assert previous == w.timeline
        click(w.send)
        wait_for(lambda: app.activeModalWidget() is not None)
        click(app.activeModalWidget().findChild(QPushButton, "approve"))
        done("bracket")
        assert w.timeline.current["params"]["width"] == 61
        passed("rule_rejection_preview_back_approval")

        previous = w.timeline
        click(w.part_buttons["enclosure"])
        assert w.runner.busy
        click(w.cancel)
        assert previous == w.timeline and not w.runner.busy and w.retry.isVisible()
        click(w.retry)
        done("enclosure")
        export_file("full", "enclosure.zip")
        click(w.findChild(QPushButton, "theme"))
        assert w.dark and w.view.camera_state()[0] == "interior"
        w.view.setFocus()
        capture(w, "enclosure")
        w.resize(1000, 660)
        capture(w, "compact")
        assert w.inspector.action.isVisible() and w.send.isVisible()
        w.resize(1360, 850)
        click(w.language)
        assert w.lang != args.lang
        wait_for(lambda: w.part_buttons["fixture"].isVisible() and w.part_buttons["fixture"].isEnabled())
        passed("cancel_retry_theme_compact_language")

        if args.faults:
            previous = w.timeline
            click(w.part_buttons["fixture"])
            w.runner._child.kill()  # This test owns the just-created CAD process.
            wait_for(lambda: not w.runner.busy)
            assert w.runner.ledger.events[-1]["state"] == "crashed"
            assert previous == w.timeline and w.retry.isVisible()
            click(w.retry)
            passed("cad_process_loss_last_good_retry")
        else:
            click(w.part_buttons["fixture"])
        done("fixture")
        export_file("full", "fixture.zip")
        assert w.product.metrics["bore_count"] == 6
        w.view.setFocus()
        capture(w, "fixture")
        respond_file("saved.forge")
        click(w.save_button)
        if errors:
            raise AssertionError(errors[-1])
        saved = Timeline.open(out / "saved.forge")
        assert w.timeline == saved
        (out / "corrupt.forge").write_bytes(b'{"schema":1,"schema":2}')
        respond_file("corrupt.forge")
        click(w.open_button)
        assert w.notice.isVisible() and w.timeline == saved
        click(w.dismiss)
        click(w.part_buttons["bracket"])
        done("bracket")
        respond_file("saved.forge", discard=True)
        click(w.open_button)
        done("fixture")
        assert w.timeline == saved, "wrong restored history"
        for kind in ("bracket", "fixture", "enclosure"):
            loaded, receipt = check_bundle((out / (kind + ".zip")).read_bytes())
            assert loaded.current["kind"] == kind and receipt["metrics"]["valid"]
        passed("project_save_corrupt_rejection_reopen_and_bundles")
        click(w.task_log)
        wait_for(lambda: app.activeModalWidget() is not None)
        capture(app.activeModalWidget(), "tasks")
        click(app.activeModalWidget().findChild(QPushButton, "tasksClose"))
        click(w.findChild(QPushButton, "help"))
        wait_for(lambda: app.activeModalWidget() is not None)
        capture(app.activeModalWidget(), "about")
        click(app.activeModalWidget().findChild(QPushButton, "helpClose"))
        assert not errors, errors
        passed("task_history_about")
        report = {"version": forge.__version__, "python": sys.version.split()[0],
                  "os": sys.platform, "platform": app.platformName(), "language": args.lang,
                  "startup_to_first_build_ms": cold, "steps": records, "builds": builds}
        (out / "acceptance.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        failed = False
        w.close()
    except BaseException:
        traceback.print_exc()
        for error in errors:
            print(error, file=sys.stderr)
        capture(w, "failure")
    finally:
        w.runner.close()
        app.exit(int(failed))


def fatal(kind, error, tb):
    traceback.print_exception(kind, error, tb)
    app.exit(1)


sys.excepthook = fatal
QTimer.singleShot(0, run)
QTimer.singleShot(480000, lambda: app.exit(2))
code = main(["gui", "--private", "--language", args.lang])
faulthandler.cancel_dump_traceback_later()
raise SystemExit(code or int(failed))
