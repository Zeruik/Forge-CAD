"""Compare the installed dev16 workbench with a five-module source overlay using private synthetic data."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
from time import monotonic
from unittest.mock import patch

packages, samples, folder = (Path(x).resolve(strict=True) for x in sys.argv[1:4])
variant = sys.argv[4]
assert variant in ("installed", "overlay") and sys.flags.isolated and __debug__
assert not any(folder.iterdir())
if sys.argv[5:] == ["--restart"]:
    # Each stage is a separate workbench process. The interrupted owner cannot
    # release its Qt lock or hand over an in-memory previous history.
    assert variant == "overlay"
    for phase, code in (("writer", 72), ("reader", 0), ("reopen", 0)):
        child = folder / phase
        child.mkdir(mode=0o700)
        command = [sys.executable, "-IBS", str(Path(__file__).resolve()),
                   str(packages), str(samples), str(child), variant, "--" + phase]
        result = subprocess.run(command, cwd=child, timeout=180)
        assert result.returncode == code, (phase, result.returncode)
    raise SystemExit
os.chdir(folder)
for key in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR",
            "XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME", "XDG_RUNTIME_DIR"):
    os.environ[key] = str(folder)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(packages))

import forge

assert forge.__version__ == "0.2.0.dev16"
assert Path(forge.__file__).resolve() == packages / "forge/__init__.py"
source = packages / "forge"
if variant == "overlay":
    source = folder / "overlay"
    source.mkdir()
    for name in ("projects.py", "app.py", "dialogs.py", "shell.py", "switching.py"):
        shutil.copyfile(Path(__file__).resolve().parents[1] / "forge" / name, source / name)
    forge.__path__.insert(0, str(source))

from forge import app, catalog, dialogs, jobs, projects, shell
from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QFileDialog, QLineEdit, QMessageBox, QPushButton

assert Path(app.__file__).resolve() == source / "app.py"
assert Path(projects.__file__).resolve() == source / "projects.py"
assert Path(shell.__file__).resolve() == source / "shell.py"
assert Path(dialogs.__file__).resolve() == source / "dialogs.py"
assert Path(jobs.__file__).resolve() == packages / "forge/jobs.py"
QApplication.setAttribute(Qt.AA_DontUseNativeDialogs)
QSettings.setDefaultFormat(QSettings.IniFormat)
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(folder))
gui = QApplication(["Forge"])
gui.setStyle("Fusion")
gui.setQuitOnLastWindowClosed(False)
good = (samples / "old-full.forge").read_bytes()
other = (samples / "new.forge").read_bytes()
unknown = json.loads(other)
unknown.pop("sha256")
unknown["format"] = "forge.project/99"
unknown = projects.encode({**unknown, "sha256": projects.sha(projects.encode(unknown))})


def click(control):
    assert control.isVisible() and control.isEnabled()
    QTest.mouseClick(control, Qt.LeftButton)
    gui.processEvents()


def ready():
    limit = monotonic()+120
    while window.runner.busy:
        assert monotonic() < limit
        QTest.qWait(40)
    gui.processEvents()
    assert window.product and window.product.fingerprint == window.timeline.fingerprint
    assert window.lock.isLocked()


def modal(action, operation):
    handled, faults = [], []
    def respond():
        dialog = gui.activeModalWidget()
        try:
            operation(dialog)
            handled.append(True)
        except Exception as exc:
            faults.append(exc)
            if dialog:
                dialog.reject()
    QTimer.singleShot(180, respond)
    action()
    if faults:
        raise faults[0]
    assert handled == [True]


def refuse_close(box):
    assert isinstance(box, QMessageBox) and box.defaultButton() == box.button(QMessageBox.No)
    click(box.button(QMessageBox.No))


def save_as(box):
    assert isinstance(box, QFileDialog)
    box.setDirectory(str(target.parent))
    QTest.qWait(150)
    edit = box.findChild(QLineEdit, "fileNameEdit")
    click(edit)
    QTest.keyClick(edit, Qt.Key_A, Qt.ControlModifier)
    QTest.keyClicks(edit, target.name)
    click(box.findChild(QDialogButtonBox).button(QDialogButtonBox.Save))


def cancel_copy(box):
    assert isinstance(box, QFileDialog)
    click(box.findChild(QDialogButtonBox).button(QDialogButtonBox.Cancel))


def only_previous(box):
    assert "previous snapshot" in box.text() and "current history" not in box.text()
    refuse_close(box)


def save_stranded():
    global target
    assert window.save_previous.isVisible() and window.recovery.has_previous_copy
    modal(window.close, only_previous)
    assert window.isVisible() and not window.has_unsaved()
    click(window.task_log)
    log = gui.activeModalWidget()
    assert log and not log.findChild(QPushButton, "clearRecovery")
    click(log.findChild(QPushButton, "tasksClose"))
    click(window.theme_button)
    assert window.save_previous.isVisible()
    modal(lambda: click(window.save_previous), cancel_copy)
    assert window.recovery.has_previous_copy and window.save_previous.isVisible()
    # Deliberately choose the current project's name. No replacement is allowed.
    modal(lambda: click(window.save_previous), save_as)
    assert window.recovery.has_previous_copy and target.read_bytes() == result
    assert window.notice.isVisible() and "not confirmed" in window.notice_title.text()
    assert window.recovery.pending.read_bytes() == before[1]
    click(window.dismiss)
    target = folder / "previous-safe.forge"
    modal(lambda: click(window.save_previous), save_as)
    assert target.read_bytes() == before[1]
    assert not window.recovery.has_previous_copy and not window.save_previous.isVisible()
    assert not window.recovery.pending.exists()
    assert window.recovery_failed and not window.has_unsaved()
    assert window.timeline.pack() == result


def reopen_previous(recovered=None, state=None):
    global window, target
    recovered = recovered or folder / "previous-safe.forge"
    window = app.Workbench("en", file=recovered, state=state or folder / "fresh-profile")
    window.show()
    ready()
    assert window.timeline.pack() == recovered.read_bytes() == before[1]
    assert window.timeline.current["params"]["gap"] == 56 and window.redo.isEnabled()
    assert not window.save_previous.isVisible()
    click(window.redo)
    ready()
    assert window.timeline.current["params"]["gap"] == 64
    target = folder / "previous-redone.forge"
    modal(lambda: click(window.save_button), save_as)
    assert target.read_bytes() == window.timeline.pack()
    click(window.undo)
    ready()
    assert window.timeline.pack() == recovered.read_bytes() == before[1]
    assert window.close() and not window.lock.isLocked()


if sys.argv[5:] in (["--writer"], ["--reader"], ["--reopen"]):
    phase = sys.argv[5][2:]
    assert variant == "overlay" and folder.name == phase
    root = folder.parent / "writer" / "profile"
    assert root.resolve() == root
    current, previous = root / "session.forge", root / "previous.forge"
    pending = root / "previous-pending-v1.forge"
    fixture = projects.Timeline.first(catalog.design("fixture", {"gap": 56}))
    before = (good, fixture.change(catalog.design("fixture", {"gap": 64})).move(0).pack())
    reader = folder.parent / "reader"
    event = dict(phase=phase, backend=gui.platformName(), variant=variant,
                 previous_sha256=projects.sha(before[1]))
    if phase == "writer":
        root.mkdir(mode=0o700)
        current.write_bytes(good)
        previous.write_bytes(before[1])
        window = app.Workbench("en", state=root)
        window.show()
        ready()
        assert window.timeline.pack() == good and not pending.exists()
        real = os.replace

        def stop_after_backup(src, dest):
            real(src, dest)
            if dest == previous:
                assert current.read_bytes() == previous.read_bytes() == good
                assert pending.read_bytes() == before[1] and window.lock.isLocked()
                print(json.dumps(dict(event, interrupted_after_backup=True, lock_held=True)), flush=True)
                os._exit(72)

        with patch("os.replace", stop_after_backup):
            click(window.undo)
            ready()
        raise AssertionError("Missed rotation boundary")
    assert current.read_bytes() == previous.read_bytes() == good
    if phase == "reader":
        assert pending.read_bytes() == before[1] and (root / "session.lock").is_file()
        window = app.Workbench("en", state=root)
        window.show()
        ready()
        assert window.recovery_failed and window.save_previous.isVisible()
        assert window.notice.isVisible() and "on disk" in window.notice_body.text()
        click(window.dismiss)
        target = pending
        modal(lambda: click(window.save_button), save_as)
        assert window.notice_title.text() == "Recovery folder"
        assert pending.read_bytes() == before[1]
        click(window.dismiss)
        result = window.timeline.pack()
        assert result == good
        target = folder / "current-safe.forge"
        modal(lambda: click(window.save_button), save_as)
        assert target.read_bytes() == result
        save_stranded()
        assert window.close() and not window.lock.isLocked()
        assert current.read_bytes() == previous.read_bytes() == good
        event.update(lock_reacquired=True, protected_manual_target=True, cancel=True,
                     existing_destination_refused=True, copied=True, current_sha256=projects.sha(result))
    else:
        assert not pending.exists() and (reader / "current-safe.forge").read_bytes() == good
        reopen_previous(reader / "previous-safe.forge", root)
        assert not pending.exists() and current.read_bytes() == before[1]
        assert previous.read_bytes() == (folder / "previous-redone.forge").read_bytes()
        assert (reader / "current-safe.forge").read_bytes() == good
        event.update(gap_mm=[56, 64, 56], undo_redo=True, resumed=True,
                     redone_sha256=projects.sha(previous.read_bytes()))
    print(json.dumps(event), flush=True)
    raise SystemExit


cases = ("future-current", "future-previous", "write-error")
if variant == "overlay":
    cases += ("future-pending",)
if sys.argv[5:] == ["--rotation"]:
    cases = ("final-rejected", "rollback-blocked") if variant == "overlay" else ("final-rejected",)
else:
    assert not sys.argv[5:]


for case in cases:
    root = folder / case
    root.mkdir()
    current, previous = root / "session.forge", root / "previous.forge"
    current.write_bytes(unknown if case == "future-current" else good)
    previous_bytes = other if case in {"final-rejected", "rollback-blocked"} else good
    if case == "rollback-blocked":
        fixture = projects.Timeline.first(catalog.design("fixture", {"gap": 56}))
        previous_bytes = fixture.change(catalog.design("fixture", {"gap": 64})).move(0).pack()
    previous.write_bytes(unknown if case == "future-previous" else previous_bytes)
    before = (current.read_bytes(), previous.read_bytes())
    if case == "future-pending":
        (root / "previous-pending-v1.forge").write_bytes(unknown)
    window = app.Workbench("en", state=root)
    window.show()
    ready()
    assert window.timeline.pack() == good
    if window.notice.isVisible():
        click(window.dismiss)
    if case == "future-pending":
        assert window.recovery_failed and not window.save_previous.isVisible()
        click(window.task_log)
        log = gui.activeModalWidget()
        assert log and not log.findChild(QPushButton, "clearRecovery")
        click(log.findChild(QPushButton, "tasksClose"))
    attempts = []
    if case in {"final-rejected", "rollback-blocked"}:
        real = os.replace

        def fault(src, dest):
            if dest in (current, previous):
                attempts.append(dest.name)
                if dest == current or (case == "rollback-blocked" and len(attempts) > 2):
                    raise PermissionError("injected file replacement refusal")
            return real(src, dest)

        with patch("os.replace", fault):
            click(window.undo)
            ready()
        assert attempts == ["previous.forge", "session.forge"] + (
            ["previous.forge"] if variant == "overlay" else [])
    elif case == "write-error":
        with patch.object(window.recovery, "update", side_effect=OSError("injected write failure")):
            click(window.undo)
            ready()
    else:
        click(window.undo)
        ready()
    assert window.timeline.cursor == 1 and window.has_unsaved()
    result = window.timeline.pack()
    preserved = (current.read_bytes(), previous.read_bytes()) == before
    if variant == "installed":
        assert preserved == (case == "write-error")
        assert window.close()
    else:
        assert preserved == (case != "rollback-blocked") and window.recovery_failed
        if case == "rollback-blocked":
            assert "previous snapshot is on disk" in window.notice_body.text()
            assert window.recovery.pending.read_bytes() == before[1]
            assert current.read_bytes() == previous.read_bytes() == good
            click(window.dismiss)
            click(window.redo)
            ready()
            assert window.recovery_failed and "previous snapshot" in window.notice_body.text()
            click(window.dismiss)
            click(window.undo)
            ready()
            assert window.recovery_failed and window.timeline.pack() == result
        after = (current.read_bytes(), previous.read_bytes())
        assert window.notice.isVisible() and "paused" in window.notice_title.text()
        assert "Save" in window.notice_body.text()
        click(window.dismiss)
        modal(window.close, refuse_close)
        assert window.isVisible() and window.timeline.pack() == result
        target = folder / (case + ".forge")
        modal(lambda: click(window.save_button), save_as)
        assert not window.has_unsaved() and target.read_bytes() == result
        assert projects.Timeline.open(target) == window.timeline
        if case == "rollback-blocked":
            save_stranded()
        else:
            assert not window.save_previous.isVisible()
        assert window.close() and not window.lock.isLocked()
        if case == "rollback-blocked":
            reopen_previous()
        assert (current.read_bytes(), previous.read_bytes()) == after
        if case == "future-pending":
            assert (root / "previous-pending-v1.forge").read_bytes() == unknown
    assert not window.lock.isLocked()
    print(json.dumps(dict(case=case, variant=variant, both_slots_preserved=preserved,
          backend=gui.platformName(), close_blocked_and_saved=variant == "overlay",
          replacement_order=attempts, second_failure_warning=case == "rollback-blocked",
          copied_and_reopened=case == "rollback-blocked")), flush=True)
