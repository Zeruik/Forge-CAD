"""Use temporary portable data to exercise a v1 import and clean process restart."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def child(phase):
    sys.path.insert(0, str(ROOT))
    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QPushButton
    from forge.__main__ import main
    from forge.app import Workbench
    from forge.projects import Timeline
    from forge.switching import Profiles

    if (Path(sys.executable).resolve().parents[1] / "Forge.portable").exists():
        raise RuntimeError("Run the test with a source environment, not an installed portable interpreter")
    app = QApplication(["Forge"])
    app.setQuitOnLastWindowClosed(False)
    timer = QTimer()
    stage = 0
    legacy = Path("user-data/session.forge")
    current = Profiles(Path("user-data")).current / "session.forge"

    def inspect():
        nonlocal stage
        w = next(i for i in app.topLevelWidgets() if isinstance(i, Workbench))
        if w.runner.busy:
            return
        timer.stop()
        assert w.product and w.recovery and w.recovery.latest.resolve() == current.resolve()
        if phase == "import" and stage == 0:
            assert w.timeline == Timeline.open(legacy)
            edit = w.inspector.fields["spacing"]
            edit.selectAll()
            QTest.keyClicks(edit, "=length-4*hole")
            QTest.mouseClick(w.inspector.action, Qt.LeftButton)
            stage = 1
            timer.start()
            return
        if phase == "import":
            preview = app.activeModalWidget()
            assert preview and preview.objectName() == "graphPreview"
            QTest.mouseClick(preview.findChild(QPushButton, "commitGraph"), Qt.LeftButton)
        assert w.timeline.document["relations"]["spacing"] and w.timeline == Timeline.open(current)
        assert w.product.metrics["step_valid"] and w.product.metrics["stl_valid"]
        w.close()
        app.exit(0)

    def fail(kind, error, trace):
        sys.__excepthook__(kind, error, trace)
        app.exit(2)

    sys.excepthook = fail
    timer.timeout.connect(inspect)
    timer.start(100)
    QTimer.singleShot(330000, lambda: app.exit(3))
    return main(["gui", "--portable", "--language", "en"] + ([str(legacy)] if phase == "import" else []))


def run(folder, old):
    folder.mkdir(parents=True)
    session = folder / "user-data/session.forge"
    session.parent.mkdir()
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
    for key in ("HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "XDG_DATA_HOME",
                "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "TMPDIR", "TMP", "TEMP"):
        env[key] = str(folder)
    # Optional Python belongs to an explicitly selected, trusted Forge 0.1.0 installation.
    setup = "import forge; assert forge.__version__ == '0.1.0'; " if old else (
        "import sys; sys.path.insert(0," + repr(str(ROOT)) + "); ")
    setup += "from pathlib import Path; from forge import catalog; from forge.projects import Timeline; "
    setup += "p=Path('user-data/session.forge'); d=Timeline.first(catalog.design('bracket')); "

    def invoke(*args):
        subprocess.run(args, cwd=folder, env=env, timeout=360, check=True)

    invoke(old or sys.executable, "-I", "-B", "-c", setup + "p.write_bytes(d.pack())")
    digest = hashlib.sha256(session.read_bytes()).hexdigest()
    for phase in ("import", "restart"):
        invoke(sys.executable, "-I", "-B", Path(__file__).resolve(), "--child", phase)
        assert hashlib.sha256(session.read_bytes()).hexdigest() == digest
        print("PASS", phase, digest, flush=True)
    invoke(old or sys.executable, "-I", "-B", "-c", setup + "assert Timeline.open(p)==d")
    print("PASS original reader", "installed" if old else "source")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path)
    parser.add_argument("--old-python", type=Path)
    parser.add_argument("--child", choices=["import", "restart"])
    args = parser.parse_args()
    if args.child:
        raise SystemExit(child(args.child))
    if not args.out:
        parser.error("Use --out with a fresh directory")
    run(args.out.resolve(), args.old_python.resolve() if args.old_python else None)
