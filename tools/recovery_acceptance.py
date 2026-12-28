"""Cross-process recovery, concurrent windows, interrupted saves and local privacy.

Run from a source checkout or pass --installed. All state is synthetic and isolated.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

SOURCE = Path(__file__).resolve().parents[1]
SCRIPT = Path(__file__).resolve()


def check(test, name):
    if not test:
        raise RuntimeError(name)


def child(folder, phase, installed):
    if not installed:
        sys.path.insert(0, str(SOURCE))
    os.chdir(folder)
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton
    import forge
    from forge.app import Workbench
    from forge.theme import prepare_fonts
    from forge.projects import Timeline

    if installed:
        check(Path(forge.__file__).resolve().parent != SOURCE / "forge", "Source path used")
    app = QApplication(["Forge"])
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    prepare_fonts(app)
    state = folder / "isolated"
    timeout = time.monotonic() + 400

    def wait(test):
        while not test():
            check(time.monotonic() < timeout, "Timed out")
            QTest.qWait(30)
        app.processEvents()

    def clicked(button):
        check(button is not None and button.isEnabled() and button.isVisible(), "Unreachable control")
        QTest.mouseClick(button, Qt.LeftButton)

    def verified(w, expected):
        wait(lambda: not w.runner.busy)
        check(w.product and w.product.metrics["step_valid"] and w.product.metrics["stl_valid"], "Rebuild failed")
        check(w.timeline.current["kind"] == expected, "Unexpected recovered part")
        check(w.product.fingerprint == w.timeline.fingerprint, "Stale result")

    w = Workbench("en", state=state)
    w.show()
    check(w.lock and w.lock.isLocked(), "Primary lock")
    try:
        if phase == "create":
            verified(w, "bracket")
            clicked(w.part_buttons["fixture"])
            verified(w, "fixture")
            (folder / "user.forge").write_bytes(w.timeline.pack())
            check(Timeline.open(state / "previous.forge").current["kind"] == "bracket", "Previous version")
            second = Workbench("en", state=state)
            second.show()
            try:
                check(second.warn_private and second.recovery is None and second.runner.ledger.path is None,
                      "Concurrent instance was not private")
                second.cancel_job()
                check(Timeline.open(state / "session.forge") == w.timeline, "Second window wrote state")
            finally:
                second.close()
        elif phase == "interrupt":
            verified(w, "fixture")
            check(w.timeline == Timeline.open(folder / "user.forge"), "Normal restart lost history")
            clicked(w.part_buttons["enclosure"])
            check(w.runner.busy and w.runner.ledger.events[-1]["state"] == "running", "No pending build")
            # Terminate only this isolated test app while its child has a request.
            # Its pipe closes on exit. No signal is sent to unrelated processes.
            os._exit(29)
        elif phase == "restart":
            verified(w, "fixture")
            check(w.notice.isVisible(), "Missing recovery warning")
            check(any(e["state"] == "interrupted" for e in w.runner.ledger.events), "Missing interrupted record")
            clicked(w.dismiss)
            clicked(w.part_buttons["enclosure"])
            verified(w, "enclosure")
            check(Timeline.open(state / "previous.forge").current["kind"] == "fixture", "Recovered backup")
        elif phase == "fallback":
            verified(w, "fixture")
            check(w.notice.isVisible(), "Missing damaged snapshot warning")
            check(w.timeline == Timeline.open(folder / "user.forge"), "Damaged snapshot fallback")
            clicked(w.dismiss)
            clicked(w.task_log)
            wait(lambda: app.activeModalWidget() is not None)
            dialog = app.activeModalWidget()
            button = dialog.findChild(QPushButton, "clearRecovery")

            def confirm(which):
                box = app.activeModalWidget()
                if not isinstance(box, QMessageBox):
                    app.exit(5)
                    return
                clicked(box.button(which))

            QTimer.singleShot(100, lambda: confirm(QMessageBox.No))
            clicked(button)
            check((state / "session.forge").is_file(), "Cancelled purge still wrote")
            QTimer.singleShot(100, lambda: confirm(QMessageBox.Yes))
            clicked(button)
            check(not any((state / n).exists() for n in ("previous.forge", "session.forge", "tasks.json")),
                  "Purge incomplete")
            check(w.timeline == Timeline.open(folder / "user.forge"), "Saved design damaged by purge")
        elif phase == "after-clear":
            verified(w, "bracket")
            check(len(w.timeline.revisions) == 1, "Unexpected recovery after clear")
            check(Timeline.open(folder / "user.forge").current["kind"] == "fixture", "User file changed")
        else:
            raise RuntimeError("Unknown phase")
    finally:
        w.close()
        app.processEvents()
    check(not (state / "session.lock").exists(), "Lock leaked on normal close")


def exercise(folder, installed):
    folder.mkdir(parents=True, exist_ok=False)
    temp = folder / "scratch"
    temp.mkdir()
    env = os.environ.copy()
    env.update(QT_QPA_PLATFORM="offscreen", PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1", TEMP=str(temp), TMP=str(temp), TMPDIR=str(temp),
               USERPROFILE=str(temp), LOCALAPPDATA=str(temp), HOME=str(temp), XDG_DATA_HOME=str(temp),
               XDG_CONFIG_HOME=str(temp), XDG_CACHE_HOME=str(temp))
    log = []
    for name in ("create", "interrupt", "restart", "fallback", "after-clear"):
        if name == "fallback":
            (folder / "isolated/session.forge").write_bytes(b'{"truncated":')
        cmd = [sys.executable, "-I", "-B", str(SCRIPT), "--out", str(folder), "--phase", name]
        if installed:
            cmd.append("--installed")
        before = time.monotonic()
        attempt = subprocess.run(cmd, env=env, timeout=420)
        check(attempt.returncode == (29 if name == "interrupt" else 0), name)
        if name == "after-clear":
            stale = [item for item in temp.glob("forge-cad-*/**/*") if item.is_file()]
            check(not stale, "Orphaned geometry in scratch files")
        print("PASS", name, flush=True)
        log.append(dict(phase=name, code=attempt.returncode, seconds=round(time.monotonic() - before, 2)))
        (folder / "recovery.json").write_text(json.dumps(log, indent=2), encoding="utf8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, required=True, help="new directory under a test workspace")
    cli.add_argument("--installed", action="store_true")
    cli.add_argument("--phase", help=argparse.SUPPRESS)
    args = cli.parse_args()
    if args.phase:
        child(args.out.resolve(), args.phase, args.installed)
    else:
        exercise(args.out.resolve(), args.installed)
