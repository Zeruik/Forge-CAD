"""Native controls, synthetic files and a single serial CAD worker."""
import argparse
from copy import deepcopy
import os
from pathlib import Path
import sys
import subprocess
import time

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
parser = argparse.ArgumentParser()
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--lang", choices=["zh", "en"], default="en")
parser.add_argument("--interrupt", action="store_true", help=argparse.SUPPRESS)
parser.add_argument("--installed", type=Path)
sessions = parser.add_mutually_exclusive_group()
parser.add_argument("--pair-examples", type=Path)
parser.add_argument("--prior-vertical", type=Path)
sessions.add_argument("--paired", action="store_true")
sessions.add_argument("--resume-paired", action="store_true")
sessions.add_argument("--inclined", action="store_true")
sessions.add_argument("--resume-inclined", action="store_true")
sessions.add_argument("--vertical", action="store_true")
sessions.add_argument("--resume-vertical", action="store_true")
sessions.add_argument("--round", action="store_true", help="Round channel")
sessions.add_argument("--resume-round", action="store_true", help="Resume round channel in a fresh process")
sessions.add_argument("--cable", action="store_true", help="Cable box")
sessions.add_argument("--routing", action="store_true", help="Cable plate")
sessions.add_argument("--ports", action="store_true", help="Twin circular openings")
sessions.add_argument("--dimensions", action="store_true", help="Paired openings with linear constraints")
sessions.add_argument("--transfer", action="store_true", help="Joint sketch and array edit")
sessions.add_argument("--jaws", action="store_true", help="Two-edge locating slot")
sessions.add_argument("--bench", action="store_true", help="Bench stop identity")
sessions.add_argument("--outline", action="store_true", help="Two-access fixture")
sessions.add_argument("--taper", action="store_true", help="Six-sided locating cradle")
sessions.add_argument("--link-test", action="store_true", help="Run the five-hole alignment plate")
sessions.add_argument("--diameters", action="store_true", help="Run the two-compartment organizer")
sessions.add_argument("--walls", action="store_true", help="Run the persistent wall workflow")
sessions.add_argument("--edges", action="store_true", help="Run only the opposing edge fixture")
sessions.add_argument("--compare", action="store_true", help="Run only the asymmetric locator workflow")
sessions.add_argument("--tray", type=Path, help="Run just the seven-hole fixture workflow")
parser.add_argument("--tray-action", choices=["save", "edit", "redo"], default="edit")
parser.add_argument("--copy-set", type=Path, nargs=4, help="Four synthetic v8 through v11 full histories")
args = parser.parse_args()
paired_test = args.paired or args.resume_paired
if paired_test:
    if not args.pair_examples:
        parser.error("Use --pair-examples with the synthetic sample directory")
    args.pair_examples = args.pair_examples.resolve(strict=True)
    if args.prior_vertical:
        args.prior_vertical = args.prior_vertical.resolve(strict=True)
if args.copy_set:
    args.copy_set = [p.resolve(strict=True) for p in args.copy_set]
base = args.installed.resolve() if args.installed else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(base))
if args.installed:
    import forge
    assert Path(forge.__file__).resolve() == base / "forge/__init__.py"
    print("Installed Forge", forge.__version__, flush=True)
out = args.out.resolve()
if paired_test or args.compare or args.edges or args.walls or args.diameters or args.link_test or args.taper or args.outline or args.bench or args.jaws or args.transfer or args.dimensions or args.ports or args.routing or args.cable or args.round or args.resume_round or args.vertical or args.resume_vertical or args.inclined or args.resume_inclined:
    out.mkdir(parents=True, exist_ok=args.resume_paired or args.resume_round or args.resume_vertical or args.resume_inclined)
elif args.tray:
    out.mkdir(parents=True)
    (out / "tray.json").write_bytes(args.tray.read_bytes())
elif not args.interrupt:
    out.mkdir(parents=True)
    child = subprocess.run([sys.executable, "-I", "-B", Path(__file__).resolve(), "--out", out,
                            "--lang", args.lang, "--interrupt",
                            *(["--installed", base] if args.installed else [])], timeout=400)
    assert child.returncode == 73, child.returncode
elif not out.is_dir():
    raise ValueError("Use a fresh test folder")
os.chdir(out)
for key in ("HOME", "APPDATA", "LOCALAPPDATA", "USERPROFILE", "TMPDIR", "TMP", "TEMP",
            "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
    os.environ[key] = str(out)
native_pair = (paired_test and sys.platform == "win32" and os.getenv("GITHUB_ACTIONS") == "true"
               and os.getenv("GITHUB_REPOSITORY") == "Zeruik/Forge-CAD" and os.getenv("RUNNER_OS") == "Windows")
os.environ["QT_QPA_PLATFORM"] = "windows" if native_pair else "offscreen"

from PySide6.QtCore import QPoint, Qt, QTimer, QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QLineEdit, QDialogButtonBox
from forge.app import Workbench
from forge.feature_editor import Editor
from forge.feature_history import History
from forge.delivery import archive_data, check_bundle
from forge.theme import prepare_fonts
from forge.features import dumps, receipt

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


def checkpoint_bytes():
    return tuple(p.read_bytes() if p.exists() else None
                 for p in (editor.recovery.latest, editor.recovery.previous))


def file_action(key, name, *, existing=False):
    if key == "load":
        source = (out / name).read_bytes()
        stored = checkpoint_bytes()
    if not existing and key not in ("load", "compare"):
        assert not (out / name).exists(), ("duplicate test output", key, name)

    # Older installed readers have no review step. Never accept a generic dialog.
    review_timer = QTimer()
    reviewed = False
    expected = False
    if key == "load":
        from forge import feature_editor
        review_type = getattr(feature_editor, "HistoryReview", None)
        if review_type is not None:
            from forge.native_review import inspect
            from PySide6.QtWidgets import QListWidget, QPushButton
            target, report = inspect(source)
            expected = report["standalone"] or any(r["migration"] for r in report["revisions"])

            def review_open():
                nonlocal reviewed
                box = app.activeModalWidget()
                if not isinstance(box, review_type):
                    return
                review_timer.stop()
                try:
                    assert expected and box.parent() == editor and box.objectName() == "nativeHistoryReview"
                    assert box.findChild(QListWidget, "reviewRows").count() == len(report["revisions"])
                    assert box.findChild(QPushButton, "reviewClose").isDefault()
                    assert checkpoint_bytes() == stored and (out / name).read_bytes() == source
                    click(box.findChild(QPushButton, "reviewOpen"))
                    assert not box.isVisible()
                    reviewed = True
                finally:
                    if box.isVisible():
                        box.reject()

            review_timer.timeout.connect(review_open)

    def respond():
        modal = app.activeModalWidget()
        assert isinstance(modal, QFileDialog)
        if Path(modal.directory().absolutePath()).resolve() != out:
            modal.setDirectory(str(out))
        wait(lambda: Path(modal.directory().absolutePath()).resolve() == out)
        if key in ("load", "compare"):
            from PySide6.QtWidgets import QFileSystemModel
            model = modal.findChild(QFileSystemModel)
            if model:
                wait(lambda: model.index(str(out / name)).isValid())
        field = modal.findChild(QLineEdit, "fileNameEdit")
        type_into(field, name)
        box = modal.findChild(QDialogButtonBox)
        action = box.button(QDialogButtonBox.Open if key in ("load", "compare") else QDialogButtonBox.Save)
        deadline = time.monotonic() + 7
        while not action.isEnabled() and time.monotonic() < deadline:
            QTest.qWait(80)
            if field.text() != name:
                type_into(field, name)
        assert action.isEnabled() and field.text() == name, (key, name, field.text())
        if key == "load" and review_type is not None:
            review_timer.start(80)
        click(action)

    def abort():
        modal = app.activeModalWidget()
        if isinstance(modal, QFileDialog) and modal.property("probe") == name:
            modal.reject()

    def drive():
        modal = app.activeModalWidget()
        if modal:
            modal.setProperty("probe", name)
        QTimer.singleShot(30000, abort)
        respond()

    if key == "rc2":
        def confirm():
            from PySide6.QtWidgets import QMessageBox
            warning = app.activeModalWidget()
            assert isinstance(warning, QMessageBox)
            assert warning.defaultButton() == warning.button(QMessageBox.No)
            warning.button(QMessageBox.Yes).click()
            QTimer.singleShot(220, drive)
        QTimer.singleShot(120, confirm)
    else:
        QTimer.singleShot(220, drive)
    try:
        command(editor.tools[key])
    finally:
        review_timer.stop()
    assert reviewed == expected, (key, name, "history review")
    if reviewed:
        assert editor.timeline == target
    assert (out / name).is_file(), editor.notice.text()
    if key == "load":
        assert (out / name).read_bytes() == source and checkpoint_bytes() == stored


def backup_session(paths):
    import json
    for version, path in enumerate(paths, 8):
        original = path.read_bytes()
        assert json.loads(original)["format"] == f"forge.feature-history/{version}"
        name = f"v{version}-original.json"
        target = f"v{version}-separate.json"
        (out / name).write_bytes(original)
        file_action("load", name)
        assert "JSON" in editor.notice.text() and not (out / target).exists()
        assert editor.timeline == History.unpack(original)
        file_action("save", target)
        assert (out / target).read_bytes() == (out / name).read_bytes() == original
        print("Full history preserved", version, len(editor.timeline.revisions), flush=True)


def inspect_impact(name):
    import json
    failed = []
    before = editor.timeline.pack(), state_file.read_bytes()

    def drive():
        box = app.activeModalWidget()
        try:
            rows = {row["id"]: row for row in box.report["rows"]}
            assert len(rows) == box.table.rowCount() == 5
            assert rows["pocket.cut1"]["state"] == "same"
            slot = rows["tie_channel"]
            if name == "grow":
                assert slot["after"]["mm"]["cx"] == 196 and slot["before"]["mm"]["cx"] == 180
                assert rows["cable_window"]["after"]["mm"]["cx"] == 108
                assert rows["port_left"]["after"]["mm"]["cx"] == 78
            if name == "notch":
                assert slot["state"] == "reference" and slot["after"]["drivers"]["cx"] == "E6 - offset"
                assert all(row["state"] != "geometry" for row in rows.values())
            if name == "swap":
                assert slot["after"]["drivers"]["cx"] == "E8 + offset"
                assert [key for key, row in rows.items() if row["state"] != "same"] == ["tie_channel"]
            if name == "fall":
                assert slot["state"] == "geometry"
                assert slot["before"]["mm"]["dy"] == 40 and slot["after"]["mm"]["dy"] == -40
            if name == "round":
                assert slot["after"]["shape"] == "round_channel"
            if name in ("grow", "notch", "swap"):
                assert box.grab().save(str(out / (name+"-impact.png")))
            (out / (name+"-impact.json")).write_text(json.dumps(box.report), encoding="utf8")
            click(box.close_button)
        except BaseException as exc:
            failed.append(exc)
            if box:
                box.reject()

    assert editor.impact_button.isVisible() and editor.impact_button.isEnabled()
    QTimer.singleShot(160, drive)
    click(editor.impact_button)
    if failed:
        raise failed[0]
    assert before == (editor.timeline.pack(), state_file.read_bytes())


def paired_session():
    """Exercise the shipped feature editor, including the file dialog and a fresh process."""
    from forge import impact
    assert state_file.name.startswith("features.v16.")
    if native_pair:
        assert app.platformName() == "windows" and QTest.qWaitForWindowExposed(editor, 5000)
    print("Pair platform", app.platformName(), "exposed", editor.windowHandle().isExposed(), flush=True)
    src = args.pair_examples
    original = (src/"tray-start.json").read_bytes()
    prior = state_file.with_name("features.v15.0.2.0rc12.current.json")
    legacy = state_file.with_name("features.v13.0.2.0rc12.current.json")
    if args.prior_vertical:
        import json
        vertical = args.prior_vertical.read_bytes()
        assert History.unpack(vertical).pack() == vertical
        assert json.loads(vertical)["format"] == "forge.feature-history/13"
    old = out/"original.json"

    def page(box, index):
        bar = box.tabs.tabBar()
        QTest.mouseClick(bar, Qt.LeftButton, Qt.NoModifier, bar.tabRect(index).center())
        QTest.qWait(60)
        assert box.tabs.currentIndex() == index

    def modal(control, fn):
        failures = []
        def drive():
            box = app.activeModalWidget()
            try:
                assert box and box is not editor
                fn(box)
            except BaseException as exc:
                failures.append(exc)
                if box and box is not editor:
                    box.reject()
        QTimer.singleShot(150, drive)
        if control is not editor.impact_button:
            editor.scroll.ensureWidgetVisible(control)
        click(control)
        if failures:
            raise failures[0]
        wait(lambda: not editor.pending)

    def edit(action, keep=True):
        select(0)
        if action == "detach":
            click(editor.views["top"])
            view = editor.viewer
            faces = editor.product.mesh["faces"]
            for x, role in ((190, "tie_channel"), (36, "companion")):
                pos = view._camera().project((x, 117, 15)).toPoint()
                assert view.rect().contains(pos)
                QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, pos)
                assert editor.focus_slot == role, (role, editor.focus_slot)
                assert {faces[i]["op"] for i in view._selection} == {role}
        snapshot = checkpoint_bytes()
        timeline = editor.timeline
        control = editor.route_button

        def drive(box):
            if action == "grow":
                type_into(box.table.cellWidget(1, 0), "E2 = 232")
            elif action == "split":
                for _ in range(2):
                    QTest.keyClick(box.edge, Qt.Key_Down)
                for name, value in (("offset", "24"), ("width", "10"), ("depth", "4")):
                    type_into(box.fields[name], value)
                QTest.keyClick(box.keep, Qt.Key_Down)
                assert not box.apply.isEnabled() and "E2" in box.notice.text()
                QTest.keyClick(box.keep, Qt.Key_Down)
                assert all("E6" in box.rows.item(i).text() for i in range(2))
            elif action == "bins":
                type_into(box.fields["channel.offset"], "32")
                page(box, 1)
                assert not box.fields["companion.offset"].isEnabled()
                assert box.fields["companion.offset"].text() == "32"
            else:
                if action == "detach":
                    assert box.tabs.currentIndex() == 1
                else:
                    page(box, 1)
                b = lambda name: box.fields["companion."+name]
                if action == "pair":
                    QTest.keyClick(box.mode, Qt.Key_Down)
                    assert not box.apply.isEnabled()
                    QTest.keyClick(box.second, Qt.Key_Down)
                    assert not box.apply.isEnabled()
                    a, z = box.canvas.lines[3]
                    QTest.mouseClick(box.canvas, Qt.LeftButton, Qt.NoModifier, ((a+z)/2).toPoint())
                    assert box.second.currentText().startswith("E4 ")
                elif action == "detach":
                    QTest.keyClick(box.mode, Qt.Key_Down)
                    assert b("offset").text() == "36"
                    QTest.keyClick(box.second, Qt.Key_Up)
                    assert b("offset").text() == "190" and "source only" in box.notice.text()
                    assert box.grab().save(str(out/"rebind.png"))
                elif action == "deepen":
                    type_into(b("offset"), "148")
                    assert "port_left" in box.notice.text() and not box.apply.isEnabled()
                    assert box.conflict.obstacle == "port_left" and box.candidate is None
                    assert box.grab().save(str(out/"conflict.png"))
                    type_into(b("offset"), "190")
                    type_into(b("depth"), "22")
                    assert "companion.depth" in box.notice.text() and not box.apply.isEnabled()
                    for name, value in (("depth", "9"), ("length", "56"), ("width", "8"),
                                        ("slope", "47"), ("center_y", "114")):
                        type_into(b(name), value)
                    page(box, 0)
                    type_into(box.fields["channel.offset"], "34")
                elif action == "mount":
                    type_into(b("center_y"), "70")
                    type_into(b("depth"), "7")
                    pending = box.candidate["fingerprint"]
                    QTest.keyClick(box.mode, Qt.Key_Up)
                    QTest.keyClick(box.mode, Qt.Key_Up)
                    assert "removed" in box.notice.text()
                    QTest.keyClick(box.mode, Qt.Key_Down)
                    QTest.keyClick(box.mode, Qt.Key_Down)
                    assert b("center_y").text() == "70" and b("depth").text() == "7"
                    assert box.candidate["fingerprint"] == pending
            assert box.apply.isEnabled(), box.notice.text()
            click(box.apply)

        if action == "grow":
            control = editor.dimension_button
        elif action == "split":
            control = editor.splice_button
        modal(control, drive)
        assert editor.preview and not editor.tools["zip"].isEnabled(), editor.notice.text()
        assert editor.timeline == timeline and checkpoint_bytes() == snapshot
        if action == "detach":
            def inspect(box):
                row, = [r for r in box.report["rows"] if r["id"] == "companion"]
                assert row["state"] == "reference" and row["drivers_changed"]
                assert row["after"]["drivers"]["cx"] == "E2 - offset"
                click(box.close_button)
            modal(editor.impact_button, inspect)
        click(editor.commit if keep else editor.cancel)
        if keep:
            assert editor.timeline != timeline and state_file.read_bytes() == editor.timeline.pack()
        else:
            assert editor.timeline == timeline and checkpoint_bytes() == snapshot

    if args.paired:
        assert not prior.exists() and not state_file.exists()
        prior.write_bytes(original)
        if args.prior_vertical:
            with legacy.open("xb") as dst:
                dst.write(vertical)
        old.write_bytes(original)
        file_action("load", old.name)
        assert not state_file.exists()
        edit("pair", False)
        edit("pair")
        assert editor.timeline.pack() == (src/"tray-pair.features.json").read_bytes()
        file_action("save", old.name, existing=True)
        assert old.read_bytes() == original and "new file" in editor.notice.text()
        file_action("save", "linked.json")
        file_action("zip", "linked.zip")
        command(editor.tools["undo"])
        assert editor.timeline.current == History.unpack(original).current and "v16" in editor.history_hint.text()
        file_action("save", "pending.json")
        assert state_file.read_bytes() == (out/"pending.json").read_bytes()
        assert prior.read_bytes() == original and not window.runner.busy
        assert not args.prior_vertical or legacy.read_bytes() == vertical
        print("PASS pair checkpoint before exit", flush=True)
        os._exit(73)

    assert editor.timeline.pack() == (out/"pending.json").read_bytes()
    command(editor.tools["redo"])
    assert editor.timeline.pack() == (out/"linked.json").read_bytes()
    file_action("save", "restored.json")
    edit("detach")
    file_action("save", "detached.json")
    file_action("zip", "detached.zip")
    file_action("compare", "linked.zip")
    assert "different design" in editor.notice.text()
    edit("deepen")
    edit("grow")
    assert impact.snapshot(editor.timeline.current)["companion"]["mm"]["cx"] == 42
    file_action("save", "wide.json")
    file_action("zip", "wide.zip")
    edit("split")
    file_action("zip", "split.zip")
    command(editor.tools["undo"])
    assert editor.timeline.current == History.unpack((out/"wide.json").read_bytes()).current
    command(editor.tools["redo"])
    file_action("save", "split.json")
    file_action("load", "split.json")
    file_action("zip", "reopened.zip")
    assert (out/"split.zip").read_bytes() == (out/"reopened.zip").read_bytes()
    for action, name in (("mount", "mount-pair"), ("bins", "bin-pair")):
        sample = (src/(name+".features.json")).read_bytes()
        (out/(name+".json")).write_bytes(sample)
        file_action("load", name+".json")
        file_action("zip", name+".zip")
        edit(action)
        file_action("save", action+"-edited.json")
        file_action("zip", action+"-edited.zip")
        assert (out/(name+".json")).read_bytes() == sample
    assert old.read_bytes() == prior.read_bytes() == original
    if args.prior_vertical:
        assert legacy.read_bytes() == vertical
        print("PASS pair v13 and v15 recovery preserved", flush=True)
    print("PASS pair tray, mounting plate and bins", flush=True)


def round_session(resume):
    assert state_file.name.startswith("features.v16.")

    def edit(action, keep=True):
        select(0)
        failed = []

        def drive():
            box = app.activeModalWidget()
            try:
                if action == "rise":
                    for _ in range(2):
                        QTest.keyClick(box.axis, Qt.Key_Down)
                    assert not box.apply.isEnabled()
                    QTest.keyClick(box.datum, Qt.Key_Down)
                    for key, bad, good in (("offset", "70", "30"), ("center_y", "80", "108"),
                                           ("width", "60", "10"), ("depth", "24", "6")):
                        field = box.fields["channel."+key]
                        type_into(field, bad)
                        assert not box.apply.isEnabled(), box.notice.text()
                        type_into(field, good)
                    assert "3:4" in box.notice.text(), box.notice.text()
                    if keep:
                        assert box.grab().save(str(out / "inclined.png"))
                elif action in ("35.5", "-35.5", "80"):
                    assert box.datum.currentText().startswith("E2 ")
                    if box.axis.currentData() != "degrees":
                        QTest.keyClick(box.axis, Qt.Key_End)
                        for bad in ("-80.1", "190", "0", "35.55", "10"):
                            type_into(box.angle, bad)
                            assert not box.apply.isEnabled(), box.notice.text()
                    else:
                        assert box.angle.text() == "35.5"
                    type_into(box.angle, action)
                    assert "v15" in box.notice.text(), box.notice.text()
                    if keep and action == "35.5":
                        assert box.grab().save(str(out / "degrees.png"))
                elif action in ("fall", "shift-axis"):
                    assert box.axis.currentData() == "3:4" and box.datum.currentText().startswith("E2 ")
                    if action == "fall":
                        QTest.keyClick(box.axis, Qt.Key_Down)
                        assert "3:-4" in box.notice.text()
                    else:
                        type_into(box.fields["channel.offset"], "33")
                elif action == "notch":
                    QTest.keyClick(box.edge, Qt.Key_Home)
                    for _ in range(2):
                        QTest.keyClick(box.edge, Qt.Key_Down)
                    for key, value in (("offset", "24"), ("width", "10"), ("depth", "5")):
                        type_into(box.fields[key], value)
                    QTest.keyClick(box.keep, Qt.Key_Down)
                    assert not box.apply.isEnabled() and "E2" in box.notice.text(), box.notice.text()
                    QTest.keyClick(box.keep, Qt.Key_Down)
                    assert "E6" in box.rows.item(0).text()
                elif action == "swap":
                    assert box.datum.currentText().startswith("E6 ")
                    QTest.keyClick(box.datum, Qt.Key_End)
                    assert box.datum.currentText().startswith("E8 ")
                elif action == "side":
                    QTest.keyClick(box.axis, Qt.Key_Down)
                    assert not box.apply.isEnabled()
                    QTest.keyClick(box.datum, Qt.Key_Down)
                    type_into(box.fields["channel.width"], "8")
                    type_into(box.fields["channel.depth"], "5")
                elif action == "grow":
                    type_into(box.table.cellWidget(1, 0), "E2 = 216")
                elif action in ("slide", "misplace"):
                    assert box.datum.currentText().startswith("E2 ")
                    if action == "slide":
                        for key, bad, good in (("offset", "78", "22"), ("center_y", "90", "108"),
                                               ("length", "8", "64"), ("width", "64", "10"),
                                               ("depth", "24", "6")):
                            field = box.fields["channel."+key]
                            type_into(field, bad)
                            assert not box.apply.isEnabled(), box.notice.text()
                            type_into(field, good)
                        assert "X=194" in box.notice.text(), box.notice.text()
                        if keep:
                            assert box.grab().save(str(out / "vertical.png"))
                    else:
                        type_into(box.fields["channel.offset"], "19")
                elif action == "pitch":
                    type_into(box.table.cellWidget(1, 0), "R - L = 76")
                elif action == "round":
                    assert box.ends.currentData() == "square"
                    box.ends.setFocus()
                    QTest.keyClick(box.ends, Qt.Key_End)
                    assert box.ends.currentData() == "round"
                else:
                    assert box.ends.currentData() == "round"
                    if action == "tune":
                        for key, value in (("depth", "24"), ("width", "95.5"), ("rise", "44")):
                            field = box.fields["channel."+key]
                            original = field.text()
                            type_into(field, value)
                            assert not box.apply.isEnabled(), box.notice.text()
                            print("Blocked channel", box.notice.text(), flush=True)
                            type_into(field, original)
                        for key, value in (("extension", "14"), ("width", "10"), ("rise", "24"), ("depth", "6")):
                            type_into(box.fields["channel."+key], value)
                        assert "R5" in box.notice.text()
                        if keep:
                            assert box.grab().save(str(out / "round.png"))
                    elif action == "shift":
                        type_into(box.fields["channel.rise"], "27")
                    else:
                        box.ends.setFocus()
                        QTest.keyClick(box.ends, Qt.Key_Home)
                assert box.apply.isEnabled(), box.notice.text()
                click(box.apply)
            except BaseException as exc:
                failed.append(exc)
                box.reject()

        QTimer.singleShot(140, drive)
        click(editor.splice_button if action == "notch" else
              editor.dimension_button if action == "grow" else
              editor.ports_button if action == "pitch" else editor.route_button)
        if failed:
            raise failed[0]
        wait(lambda: not editor.pending)
        assert editor.preview and not editor.tools["zip"].isEnabled(), editor.notice.text()
        if action in ("grow", "notch", "swap", "round", "fall") and keep:
            inspect_impact(action)
        click(editor.commit if keep else editor.cancel)

    if args.inclined:
        command(editor.tools["cable"])
        file_action("save", "base.json")
        original = (out / "base.json").read_bytes()
        before = editor.timeline.pack(), state_file.read_bytes()
        edit("rise", False)
        assert before == (editor.timeline.pack(), state_file.read_bytes())
        edit("rise")
        file_action("save", "rise.json")
        file_action("zip", "rise.zip")
        command(editor.tools["undo"])
        assert editor.timeline.current == History.unpack(original).current
        assert "RC12" in editor.history_hint.text()
        file_action("save", "redo.json")
        command(editor.tools["redo"])
        edit("shift-axis")
        file_action("zip", "translate.zip")
        command(editor.tools["undo"])
        edit("fall")
        file_action("save", "fall.json")
        file_action("zip", "fall.zip")
        command(editor.tools["undo"])
        file_action("save", "pending.json")
        assert (out / "base.json").read_bytes() == original
        command(editor.tools["redo"])
        before = editor.timeline.pack(), state_file.read_bytes()
        edit("35.5", False)
        assert before == (editor.timeline.pack(), state_file.read_bytes())
        edit("35.5")
        file_action("save", "degrees.json")
        file_action("zip", "degrees.zip")
        edit("80")
        file_action("zip", "steep.zip")
        command(editor.tools["undo"])
        edit("-35.5")
        file_action("save", "mirror.json")
        file_action("zip", "mirror.zip")
        command(editor.tools["undo"])
        command(editor.tools["undo"])
        assert "v15" in editor.history_hint.text()
        file_action("save", "angle-pending.json")
        assert (out / "base.json").read_bytes() == original
        print("PASS inclined edit", flush=True)
        return
    if args.resume_inclined:
        assert editor.timeline.pack() == state_file.read_bytes() == (out / "angle-pending.json").read_bytes()
        assert editor.timeline.current == History.unpack((out / "fall.json").read_bytes()).current
        command(editor.tools["redo"])
        command(editor.tools["redo"])
        assert editor.timeline.pack() == (out / "mirror.json").read_bytes()
        file_action("save", "angle-recovered.json")
        assert (out / "angle-recovered.json").read_bytes() == (out / "mirror.json").read_bytes()
        file_action("load", "mirror.json")
        file_action("zip", "angle-replay.zip")
        assert (out / "angle-replay.zip").read_bytes() == (out / "mirror.zip").read_bytes()
        file_action("load", "pending.json")
        command(editor.tools["redo"])
        assert editor.timeline.pack() == (out / "fall.json").read_bytes()
        file_action("save", "recovered.json")
        file_action("load", "fall.json")
        file_action("zip", "replay.zip")
        assert (out / "replay.zip").read_bytes() == (out / "fall.zip").read_bytes()
        print("PASS inclined replay", flush=True)
        return
    if args.vertical:
        command(editor.tools["cable"])
        file_action("save", "base.json")
        original = (out / "base.json").read_bytes()
        edit("side")
        file_action("zip", "side.zip")
        command(editor.tools["undo"])
        assert editor.history_hint.text().startswith("v13")
        assert editor.timeline.current == History.unpack(original).current
        command(editor.tools["redo"])
        file_action("save", "narrow-side.json")
        edit("grow")
        file_action("save", "grown-side.json")
        before, recovery = editor.timeline.pack(), state_file.read_bytes()
        edit("slide", False)
        assert editor.timeline.pack() == before and state_file.read_bytes() == recovery
        edit("slide")
        file_action("save", "vertical.json")
        file_action("zip", "vertical.zip")
        edit("misplace")
        file_action("zip", "displaced.zip")
        command(editor.tools["undo"])
        command(editor.tools["undo"])
        file_action("save", "pending.json")
        assert (out / "base.json").read_bytes() == original
        print("PASS vertical edit", flush=True)
        return
    if args.resume_vertical:
        assert editor.timeline.pack() == state_file.read_bytes() == (out / "pending.json").read_bytes()
        command(editor.tools["redo"])
        assert editor.timeline.current == History.unpack((out / "vertical.json").read_bytes()).current
        file_action("save", "recovered.json")
        file_action("load", "vertical.json")
        file_action("zip", "replay.zip")
        assert (out / "replay.zip").read_bytes() == (out / "vertical.zip").read_bytes()
        before = editor.timeline.pack(), state_file.read_bytes()
        edit("notch", False)
        assert before == (editor.timeline.pack(), state_file.read_bytes())
        edit("notch")
        file_action("save", "notched.json")
        file_action("zip", "notched.zip")
        edit("swap")
        file_action("save", "left.json")
        file_action("zip", "left.zip")
        command(editor.tools["undo"])
        assert editor.timeline.current == History.unpack((out / "notched.json").read_bytes()).current
        command(editor.tools["redo"])
        assert editor.timeline.current == History.unpack((out / "left.json").read_bytes()).current
        print("PASS vertical replay", flush=True)
        return
    if resume:
        assert editor.timeline.pack() == state_file.read_bytes() == (out / "round-pending.json").read_bytes()
        command(editor.tools["redo"])
        final = History.unpack((out / "round-final.json").read_bytes())
        assert editor.timeline.current == final.current
        file_action("zip", "round-replay.zip")
        assert (out / "round-replay.zip").read_bytes() == (out / "round-final.zip").read_bytes()
        file_action("save", "round-recovered.json")
        file_action("load", "round-final.json")
        edit("square")
        assert editor.timeline.current["format"] == "forge.features/11"
        assert editor.history_hint.text().startswith("v12")
        command(editor.tools["undo"])
        assert editor.timeline.current == final.current
        print("PASS round restart", flush=True)
        return

    command(editor.tools["cable"])
    file_action("save", "round-base.json")
    original = (out / "round-base.json").read_bytes()
    edit("round")
    file_action("zip", "round-first.zip")
    command(editor.tools["undo"])
    assert editor.timeline.current == History.unpack(original).current
    assert "RC11" in editor.history_hint.text()
    file_action("save", "round-redo.json")
    command(editor.tools["redo"])
    edit("pitch")
    before = editor.timeline
    data = state_file.read_bytes()
    edit("tune", False)
    assert editor.timeline == before and state_file.read_bytes() == data
    edit("tune")
    file_action("save", "round-final.json")
    file_action("zip", "round-final.zip")
    edit("shift")
    file_action("zip", "round-shift.zip")
    command(editor.tools["undo"])
    command(editor.tools["undo"])
    assert editor.timeline.current == before.current
    file_action("save", "round-pending.json")
    assert (out / "round-base.json").read_bytes() == original
    print("PASS round channel", flush=True)


def cable_session():
    import json
    from forge import features
    sample = Path(__file__).resolve().parents[1] / "examples/cable-box.features.json"
    command(editor.tools["cable"])
    assert editor.timeline.current == json.loads(sample.read_bytes())
    file_action("save", "box-original.json")
    original = (out / "box-original.json").read_bytes()

    def edit(action, keep=True):
        select(0)
        failed = []

        def drive():
            box = app.activeModalWidget()
            try:
                if action == "ports":
                    type_into(box.table.cellWidget(1, 0), "R - L = 76")
                    assert box.candidate["routing"]["xyz_lwd_mm"]["tie_channel"][3] == 96
                elif action == "tune":
                    type_into(box.fields["window.drop"], "34")
                    assert not box.apply.isEnabled() and "cut1" in box.notice.text(), box.notice.text()
                    type_into(box.fields["window.drop"], "25")
                    type_into(box.fields["window.length"], "46")
                    type_into(box.fields["channel.extension"], "14")
                    type_into(box.fields["channel.depth"], "6")
                else:
                    key = "window" if action == "hide" else "channel"
                    if action == "restore":
                        assert not any(g.isChecked() for g in box.groups.values())
                        assert box.fields["window.length"].text() == "46"
                        assert box.fields["channel.depth"].text() == "6"
                        key = "window"
                    for name in ([key, "channel"] if action == "restore" else [key]):
                        box.groups[name].setFocus()
                        QTest.keyClick(box.groups[name], Qt.Key_Space)
                    if action == "restore":
                        assert box.grab().save(str(out / "box-restored.png"))
                assert box.apply.isEnabled(), box.notice.text()
                click(box.apply)
            except BaseException as exc:
                failed.append(exc)
                box.reject()

        QTimer.singleShot(150, drive)
        click(editor.ports_button if action == "ports" else editor.route_button)
        if failed:
            raise failed[0]
        wait(lambda: not editor.pending)
        assert editor.preview and not editor.tools["zip"].isEnabled(), editor.notice.text()
        click(editor.commit if keep else editor.cancel)

    edit("ports")
    before = editor.timeline
    saved = state_file.read_bytes()
    edit("tune", False)
    assert editor.timeline == before and saved == state_file.read_bytes()
    edit("tune")
    tuned = editor.timeline.current
    assert features.compile_design(tuned)["routing"]["xyz_lwd_mm"] == {
        "cable_window": [77, 73, 0, 46, 12, 24], "tie_channel": [48, 124, 18, 104, 6, 6]}
    file_action("zip", "box-tuned.zip")
    assert "JSON" in editor.notice.text()
    edit("hide")
    assert "window" not in editor.timeline.current["routing"]
    file_action("zip", "box-channel.zip")
    edit("clear")
    assert "routing" not in editor.timeline.current and "v11" in editor.history_hint.text()
    file_action("zip", "box-off.zip")
    command(editor.tools["undo"])
    assert "channel" in editor.timeline.current["routing"]
    command(editor.tools["redo"])
    file_action("save", "box-off.json")
    file_action("load", "box-off.json")
    assert "JSON" in editor.notice.text()
    edit("restore")
    assert editor.timeline.current == tuned
    file_action("save", "box-restored.json")
    file_action("zip", "box-restored.zip")
    assert (out / "box-restored.zip").read_bytes() == (out / "box-tuned.zip").read_bytes()
    assert (out / "box-original.json").read_bytes() == original
    print("PASS cable box", flush=True)


def routing_session():
    global editor
    import json
    src = Path(__file__).resolve().parents[1] / "examples"
    from forge import features, ports
    desk = json.loads((src / "desk.features.json").read_bytes())
    pair = ports.apply(desk, json.loads((src / "desk.ports.json").read_bytes()))
    original = json.dumps(pair).encode()
    (out / "cable.json").write_bytes(original)
    file_action("load", "cable.json")
    base = editor.timeline
    assert state_file.name.startswith("features.v16.")

    def edit(action, keep=True):
        select(0)
        errors_seen = []

        def drive():
            box = app.activeModalWidget()
            try:
                def write(i, value):
                    box.table.setCurrentCell(i, 0)
                    field = box.table.cellWidget(i, 0)
                    field.setFocus()
                    QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
                    QTest.keyClicks(field, value)
                    assert field.text() == value

                if action in ("create", "tune", "shift"):
                    def set_value(name, value):
                        field = box.fields[name]
                        field.setFocus()
                        QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
                        QTest.keyClicks(field, value)
                        assert field.text() == value
                    if action == "create":
                        set_value("channel.depth", "8")
                        assert not box.apply.isEnabled() and "channel.depth" in box.notice.text()
                        set_value("channel.depth", "3")
                        set_value("window.drop", "8")
                        assert not box.apply.isEnabled() and "port_left" in box.notice.text()
                        print("Blocked", box.notice.text(), flush=True)
                        set_value("window.drop", "27")
                    elif action == "tune":
                        for name, value in zip(("window.length", "window.width", "window.drop",
                                                "channel.extension", "channel.width", "channel.rise",
                                                "channel.depth"), ("40", "14", "26", "12", "8", "24", "4")):
                            set_value(name, value)
                        assert box.grab().save(str(out / "routing.png"))
                    else:
                        set_value("window.drop", "23")
                elif action == "resize":
                    write(1, "E2 = 21 cm")
                    write(4, "E3 - E5 = 20")
                    assert box.candidate["ports"]["x_y_d_mm"]["port_left"] == [81, 42, 24]
                elif action == "adjust":
                    for i, value in enumerate(("R - L = 62", "Y - E5 = -34", "DL = 26", "DR = 18"), 1):
                        write(i, value)
                    assert box.candidate["ports"]["x_y_d_mm"]["port_right"] == [136, 46, 18]
                    assert not box.drop.isEnabled()
                assert box.apply.isEnabled(), box.notice.text()
                click(box.apply)
            except BaseException as exc:
                errors_seen.append(exc)
                box.reject()

        QTimer.singleShot(130, drive)
        click(editor.dimension_button if action == "resize" else
              editor.ports_button if action == "adjust" else editor.route_button)
        if errors_seen:
            raise errors_seen[0]
        wait(lambda: not editor.pending)
        assert editor.preview and not editor.tools["zip"].isEnabled(), editor.notice.text()
        click(editor.commit if keep else editor.cancel)

    edit("create", False)
    assert editor.timeline == base
    edit("create")
    first = editor.timeline
    file_action("save", "route.json")
    file_action("zip", "route.zip")
    command(editor.tools["undo"])
    assert editor.timeline.current == base.current and "v11" in editor.history_hint.text()
    file_action("save", "route-redo.json")
    command(editor.tools["redo"])
    assert editor.timeline == first
    edit("resize")
    edit("adjust")
    before = editor.timeline
    data = state_file.read_bytes()
    edit("tune", False)
    assert editor.timeline == before and state_file.read_bytes() == data
    edit("tune")
    final = editor.timeline
    assert features.compile_design(final.current)["routing"]["xyz_lwd_mm"] == {
        "cable_window": [85, 13, 0, 40, 14, 8], "tie_channel": [62, 66, 4, 86, 8, 4]}
    file_action("save", "route-final.json")
    file_action("zip", "route-final.zip")
    edit("shift")
    file_action("zip", "route-shift.zip")
    command(editor.tools["undo"])
    command(editor.tools["undo"])
    assert editor.timeline.current == before.current
    editor.reject()
    click(window.feature_button)
    editor = app.activeModalWidget()
    wait(lambda: not editor.pending)
    assert editor.timeline == History.unpack(state_file.read_bytes())
    command(editor.tools["redo"])
    assert editor.timeline.current == final.current
    file_action("save", "route-recovered.json")
    file_action("load", "route-final.json")
    assert editor.timeline == final
    file_action("zip", "route-reopen.zip")
    assert (out / "route-reopen.zip").read_bytes() == (out / "route-final.zip").read_bytes()
    assert (out / "cable.json").read_bytes() == original
    print("PASS routing", flush=True)


def ports_session():
    global editor
    import json
    src = Path(__file__).resolve().parents[1] / "examples"
    original = (src / "desk.features.json").read_bytes()
    (out / "desk.json").write_bytes(original)
    file_action("load", "desk.json")
    base = editor.timeline
    assert state_file.name.startswith("features.v16.")
    rules = json.loads((src / "desk.ports.json").read_bytes())["rules"]

    def edit(action, keep=True):
        select(0)
        errors_seen = []

        def drive():
            box = app.activeModalWidget()
            try:
                def write(i, value):
                    box.table.setCurrentCell(i, 0)
                    field = box.table.cellWidget(i, 0)
                    field.setFocus()
                    QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
                    QTest.keyClicks(field, value)
                    assert field.text() == value

                if action == "create":
                    for i, value in enumerate(rules):
                        write(i, value)
                    assert box.candidate, box.notice.text()
                    click(box.remove)
                    assert not box.apply.isEnabled() and "DR" in box.notice.text()
                    click(box.add)
                    write(4, rules[4])
                    click(box.add)
                    for invalid in ("L = 66", "L = 69"):
                        write(5, invalid)
                        assert not box.apply.isEnabled() and "#6" in box.notice.text()
                        print("Blocked", box.notice.text(), flush=True)
                    click(box.remove)
                    write(1, "R - L = 12")
                    assert not box.apply.isEnabled() and "port_" in box.notice.text()
                    write(1, rules[1])
                elif action == "resize":
                    write(1, "E2 = 21 cm")
                    write(4, "E3 - E5 = 20")
                    assert box.candidate["ports"]["x_y_d_mm"]["port_left"] == [81, 42, 24]
                elif action == "adjust":
                    for i, value in enumerate(("R - L = 62", "Y - E5 = -34", "DL = 26", "DR = 18"), 1):
                        write(i, value)
                    assert box.candidate["ports"]["x_y_d_mm"]["port_right"] == [136, 46, 18]
                    if keep:
                        assert box.grab().save(str(out / "ports.png"))
                elif action == "drop":
                    click(box.drop)
                    return
                assert box.apply.isEnabled(), box.notice.text()
                click(box.apply)
            except BaseException as exc:
                errors_seen.append(exc)
                box.reject()

        QTimer.singleShot(130, drive)
        click(editor.dimension_button if action == "resize" else editor.ports_button)
        if errors_seen:
            raise errors_seen[0]
        wait(lambda: not editor.pending)
        assert editor.preview and not editor.tools["zip"].isEnabled(), editor.notice.text()
        click(editor.commit if keep else editor.cancel)

    edit("create")
    first = editor.timeline
    assert first.cursor == base.cursor+1
    file_action("save", "pair.json")
    file_action("zip", "pair.zip")
    command(editor.tools["undo"])
    assert editor.timeline.current == base.current and "RC10" in editor.history_hint.text()
    file_action("save", "pair-redo.json")
    command(editor.tools["redo"])
    edit("resize")
    wide = editor.timeline
    file_action("save", "desk-wide.json")
    file_action("zip", "desk-wide.zip")
    before_data = state_file.read_bytes()
    edit("adjust", False)
    assert editor.timeline == wide and state_file.read_bytes() == before_data
    edit("adjust")
    final = editor.timeline
    file_action("save", "desk-final.json")
    file_action("zip", "desk-final.zip")
    edit("drop")
    assert "ports" not in editor.timeline.current and "RC10" in editor.history_hint.text()
    command(editor.tools["undo"])
    assert editor.timeline.current == final.current
    command(editor.tools["undo"])
    assert editor.timeline.current == wide.current
    editor.reject()
    click(window.feature_button)
    editor = app.activeModalWidget()
    wait(lambda: not editor.pending)
    assert editor.timeline == History.unpack(state_file.read_bytes())
    command(editor.tools["redo"])
    assert editor.timeline.current == final.current
    file_action("save", "desk-resumed.json")
    file_action("load", "desk-final.json")
    assert editor.timeline == final
    file_action("zip", "desk-reopen.zip")
    assert (out / "desk-reopen.zip").read_bytes() == (out / "desk-final.zip").read_bytes()
    assert (out / "desk.json").read_bytes() == original
    print("PASS twin ports", flush=True)


def dimensions_session():
    global editor
    src = Path(__file__).resolve().parents[1] / "examples"
    example = (src / "symmetric-seat.features.json").read_bytes()
    (out / "profile.json").write_bytes(example)
    import json
    rules = json.loads((src / "symmetric-seat.rules.json").read_bytes())["rules"]
    file_action("load", "profile.json")
    original = editor.timeline
    assert state_file.name.startswith("features.v16.")

    def edit(action):
        select(0)
        failures = []

        def drive():
            box = app.activeModalWidget()
            try:
                def write(i, text):
                    box.table.setCurrentCell(i, 0)
                    field = box.table.cellWidget(i, 0)
                    field.setFocus()
                    QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
                    QTest.keyClicks(field, text)
                    assert field.text() == text

                if action == "bind":
                    for i, value in enumerate(rules):
                        write(i, value)
                    assert box.candidate, box.notice.text()
                    click(box.add)
                    write(12, "E10 = 32")
                    assert not box.apply.isEnabled() and "#13" in box.notice.text()
                    print("REDUNDANT", box.notice.text(), flush=True)
                    write(12, "E10 = 35")
                    assert not box.apply.isEnabled() and "#13" in box.notice.text()
                    print("CONFLICT", box.notice.text(), flush=True)
                    assert box.grab().save(str(out / "conflict.png"))
                    click(box.remove)
                    box.table.setCurrentCell(11, 0)
                    click(box.remove)
                    assert not box.apply.isEnabled() and "E10" in box.notice.text()
                    print("FREE", box.notice.text(), flush=True)
                    click(box.add)
                    write(11, rules[11])
                elif action == "expand":
                    write(1, "E2 = 24 cm")
                    click(box.add)
                    write(16, "E7 = E11")
                    assert not box.apply.isEnabled() and "#17" in box.notice.text()
                    write(16, "E7 - E11 = 2")
                    assert not box.apply.isEnabled() and "#17" in box.notice.text()
                    click(box.remove)
                    box.table.setCurrentCell(15, 0)
                    click(box.remove)
                    assert not box.apply.isEnabled()
                    click(box.add)
                    write(15, "E11 - E9 = 16")
                else:
                    write(1, "E2 = 22 cm")
                    write(6, "E3 - E5 = 26")
                    write(10, "E6 - E8 = 80")
                    write(11, "E4 - E6 = 36")
                    assert box.grab().save(str(out / "dimensions.png"))
                assert box.apply.isEnabled(), box.notice.text()
                click(box.apply)
            except BaseException as exc:
                failures.append(exc)
                box.reject()

        QTimer.singleShot(100, drive)
        click(editor.dimension_button)
        if failures:
            raise failures[0]
        wait(lambda: not editor.pending)
        assert editor.preview and not editor.tools["zip"].isEnabled(), editor.notice.text()
        click(editor.cancel if action == "cancel" else editor.commit)

    edit("bind")
    bound = editor.timeline
    assert bound.cursor == original.cursor+1
    assert bound.current["sketch"]["rules"] == rules
    assert editor.outline_button is None
    file_action("save", "bound.json")
    file_action("zip", "bound.zip")
    data = state_file.read_bytes()
    edit("cancel")
    assert editor.timeline == bound and state_file.read_bytes() == data
    edit("resize")
    final = editor.timeline
    assert final.cursor == bound.cursor+1
    command(editor.tools["undo"])
    command(editor.tools["undo"])
    assert editor.timeline.current == original.current and "RC9" in editor.history_hint.text()
    file_action("save", "legacy-cursor.json")
    editor.reject()
    click(window.feature_button)
    editor = app.activeModalWidget()
    wait(lambda: not editor.pending)
    assert editor.timeline == final.move(-2) == History.unpack(state_file.read_bytes())
    command(editor.tools["redo"])
    command(editor.tools["redo"])
    assert editor.timeline == final
    file_action("save", "solved.json")
    file_action("load", "solved.json")
    assert editor.timeline == final
    file_action("zip", "solved.zip")
    assert (out / "profile.json").read_bytes() == example
    print("PASS dimensions", flush=True)

    def change_loop(merge=False, cancel=False):
        select(0)
        failures = []

        def drive():
            box = app.activeModalWidget()
            try:
                if merge:
                    QTest.keyClick(box.mode, Qt.Key_Down)
                QTest.keyClick(box.edge, Qt.Key_Home)
                for _ in range(7):
                    QTest.keyClick(box.edge, Qt.Key_Down)
                assert box.edge.currentIndex() == 7
                if not merge:
                    for field, value in zip(box.fields.values(), ("24", "24", "16")):
                        type_into(field, value)
                assert not box.apply.isEnabled()
                QTest.keyClick(box.keep, Qt.Key_Down)
                if merge:
                    assert not box.apply.isEnabled() and "#" in box.notice.text()
                QTest.keyClick(box.keep, Qt.Key_Down)
                assert box.apply.isEnabled(), box.notice.text()
                if not cancel:
                    assert box.grab().save(str(out / ("merge.png" if merge else "split.png")))
                click(box.apply)
            except BaseException as exc:
                failures.append(exc)
                box.reject()

        QTimer.singleShot(100, drive)
        click(editor.splice_button)
        if failures:
            raise failures[0]
        wait(lambda: not editor.pending)
        assert editor.preview and not editor.tools["zip"].isEnabled(), editor.notice.text()
        click(editor.cancel if cancel else editor.commit)

    data = state_file.read_bytes()
    change_loop(cancel=True)
    assert editor.timeline == final and state_file.read_bytes() == data
    change_loop()
    assert editor.timeline.cursor == final.cursor+1
    file_action("save", "notched.json")
    file_action("zip", "notched.zip")
    edit("expand")
    expanded = editor.timeline
    file_action("save", "wider.json")
    file_action("zip", "wider.zip")
    change_loop(merge=True)
    merged = editor.timeline
    assert merged.cursor == expanded.cursor+1
    expected = final.current
    expected["sketch"]["rules"][1] = "E2 = 24 cm"
    assert merged.current["sketch"] == expected["sketch"]
    file_action("save", "flush.json")
    file_action("zip", "flush.zip")
    command(editor.tools["undo"])
    assert editor.timeline.current == expanded.current
    editor.reject()
    click(window.feature_button)
    editor = app.activeModalWidget()
    wait(lambda: not editor.pending)
    assert editor.timeline == merged.move(-1)
    command(editor.tools["redo"])
    assert editor.timeline == merged
    file_action("save", "recovered-notch.json")
    assert (out / "recovered-notch.json").read_bytes() == (out / "flush.json").read_bytes()
    file_action("load", "flush.json")
    assert editor.timeline == merged
    assert History.unpack((out / "solved.json").read_bytes()) == final
    print("PASS splice", flush=True)


def transfer_session():
    global editor
    # This session also runs after the pocket transfer in the same output directory.
    for name in ("row-transfer.png", "reassign.png", "transfer.json"):
        assert not (out / name).exists(), "duplicate transfer output"
    original = (Path(__file__).resolve().parents[1] / "examples/transfer.features.json").read_bytes()
    (out / "transfer.json").write_bytes(original)
    file_action("load", "transfer.json")

    def edit(action):
        select(0)
        failures = []

        def drive():
            box = app.activeModalWidget()
            try:
                def choose(row):
                    item = box.edges.item(row)
                    box.edges.scrollToItem(item)
                    QTest.mouseClick(box.edges.viewport(), Qt.LeftButton, Qt.NoModifier,
                                     box.edges.visualItemRect(item).center())
                    assert box.edges.currentRow() == row

                if action == "assign":
                    choose(3)
                    click(box.pin)
                    choose(5)
                    click(box.pin_b)
                elif action == "lost":
                    choose(4)
                    click(box.remove)
                    assert box.lost == {"A", "B"} and not box.apply.isEnabled()
                    assert box.notice.isVisible() and "A + B" in box.notice.text()
                    assert box.pin.isEnabled() and not box.pin_b.isEnabled()
                    assert box.grab().save(str(out / "reassign.png"))
                    click(box.pin)
                    assert box.lost == {"B"} and not box.apply.isEnabled()
                    choose(1)
                    click(box.pin_b)
                    assert not box.lost
                else:
                    click(box.jumps[0])
                    type_into(box.offset, "144")
                    click(box.jumps[1])
                    type_into(box.offset, "96")
                    assert not box.apply.isEnabled() and "cut1" in box.notice.text(), box.notice.text()
                    print("ROW conflict", box.notice.text(), flush=True)
                    QTest.keyClick(box.row_choice, Qt.Key_Down)
                    assert box.row_choice.currentIndex() == 1
                    for field, value in zip(box.row_inputs, ("14", "84", "22", "7")):
                        type_into(field, value)
                    assert not box.apply.isEnabled()
                    type_into(box.row_inputs[-1], "4")
                    assert box.grab().save(str(out / "row-transfer.png"))
                assert box.apply.isEnabled(), box.notice.text()
                click(box.apply)
            except BaseException as exc:
                failures.append(exc)
                box.reject()

        QTimer.singleShot(120, drive)
        click(editor.outline_button)
        if failures:
            raise failures[0]
        wait(lambda: not editor.pending)
        assert editor.preview and not editor.tools["zip"].isEnabled(), editor.notice.text()
        if action in ("keep", "cancel"):
            assert "cut1" in editor.notice.text() and "×4" in editor.notice.text(), editor.notice.text()
        click(editor.commit if action in ("assign", "keep") else editor.cancel)

    edit("assign")
    prior = editor.timeline
    file_action("save", "transfer-start.json")
    file_action("zip", "transfer-start.zip")
    data = state_file.read_bytes()
    for action in ("lost", "cancel"):
        edit(action)
        assert editor.timeline == prior and state_file.read_bytes() == data
    edit("keep")
    done = editor.timeline
    assert done.cursor == prior.cursor+1
    for role in ("stop", "guide"):
        assert done.current[role]["id"] == prior.current[role]["id"]
    command(editor.tools["undo"])
    assert editor.timeline.current == prior.current
    file_action("save", "row-transfer-redo.json")
    editor.reject()
    click(window.feature_button)
    editor = app.activeModalWidget()
    wait(lambda: not editor.pending)
    assert editor.timeline == done.move(-1) == History.unpack(state_file.read_bytes())
    file_action("save", "transfer-recovered.json")
    assert (out / "transfer-recovered.json").read_bytes() == (out / "row-transfer-redo.json").read_bytes()
    command(editor.tools["redo"])
    assert done == editor.timeline
    # An old active revision can still have a v8 redo branch.
    for _ in range(2):
        command(editor.tools["undo"])
    assert editor.timeline.current["format"] == "forge.features/6"
    assert editor.history_hint.isVisible() and "v8" in editor.history_hint.text()
    assert "RC7/8" in editor.history_hint.text()
    file_action("save", "row-legacy-cursor.json")
    file_action("load", "row-legacy-cursor.json")
    assert editor.history_hint.text().startswith("v8")
    for _ in range(2):
        command(editor.tools["redo"])
    assert done == editor.timeline
    file_action("save", "row-transfer-final.json")
    file_action("load", "row-transfer-final.json")
    file_action("zip", "transfer-final.zip")
    assert (out / "transfer.json").read_bytes() == original
    print("PASS transfer", flush=True)


def jaws_session():
    original = (Path(__file__).resolve().parents[1] / "examples/jaws.features.json").read_bytes()
    (out / "jaws.json").write_bytes(original)
    file_action("load", "jaws.json")

    def edit(action):
        select(0)
        failures = []

        def drive():
            box = app.activeModalWidget()
            try:
                def choose(row):
                    item = box.edges.item(row)
                    box.edges.scrollToItem(item)
                    QTest.mouseClick(box.edges.viewport(), Qt.LeftButton, Qt.NoModifier,
                                     box.edges.visualItemRect(item).center())
                    assert box.edges.currentRow() == row

                if action == "assign":
                    choose(3)
                    click(box.pin)
                    assert not box.pin_b.isEnabled()
                    choose(5)
                    click(box.pin_b)
                elif action in ("BA", "AB"):
                    for role in action:
                        click(box.jumps["AB".index(role)])
                        assert box.edges.currentRow() == (3 if role == "A" else 5)
                        type_into(box.offset, "14.4 cm" if role == "A" else "96")
                        if role == "B" and action == "BA":
                            assert not box.apply.isEnabled()
                            print("PAIR conflict", box.notice.text(), flush=True)
                else:
                    click(box.jumps[0])
                    click(box.remove if action == "merge" else box.add)
                    assert box.lost == {"A"} and not box.apply.isEnabled() and not box.pin_b.isEnabled()
                    assert box.guide[0] == (5 if action == "merge" else 9)
                    print("PAIR lost A", box.notice.text(), flush=True)
                    if action != "split":
                        click(box.cancel)
                        return
                    click(box.pin)
                    click(box.jumps[1])
                    assert box.edges.currentRow() == 9
                    assert box.grab().save(str(out / "jaws.png"))
                assert box.apply.isEnabled(), box.notice.text()
                click(box.apply)
            except BaseException as exc:
                failures.append(exc)
                box.reject()

        QTimer.singleShot(120, drive)
        click(editor.outline_button)
        if failures:
            raise failures[0]
        wait(lambda: not editor.pending)
        if action not in ("cancel", "merge"):
            assert editor.preview, editor.notice.text()
            click(editor.commit)

    edit("assign")
    first = editor.timeline.current
    file_action("save", "jaw-assigned.json")
    select(1)
    type_into(editor.inputs["height"][0], "10")
    preview(True)
    select(2)
    for key, value in (("cut1_pitch_x", "36"), ("cut1_diameter", "8")):
        field = editor.inputs[key][0]
        editor.scroll.ensureWidgetVisible(field)
        type_into(field, value)
    click(editor.counts[0])
    QTest.keyClick(editor.counts[0], Qt.Key_Up)
    preview(True)
    base = editor.timeline
    assert base.current["stop"] == first["stop"] and base.current["guide"] == first["guide"]
    file_action("save", "jaw-base.json")
    file_action("zip", "jaw-base.zip")
    edit("BA")
    moved = editor.timeline
    assert moved.cursor == base.cursor+1
    assert moved.current["stop"]["start"] == [144, 108] and moved.current["guide"]["start"] == [96, 72]
    file_action("save", "jaw-ba.json")
    command(editor.tools["undo"])
    assert editor.timeline.current == base.current
    edit("AB")
    assert moved == editor.timeline
    file_action("save", "jaw-ab.json")
    file_action("zip", "jaw-moved.zip")
    file_action("load", "jaw-ba.json")
    edit("cancel")
    assert moved == editor.timeline == History.unpack(state_file.read_bytes())
    edit("split")
    split = editor.timeline
    assert split.current["stop"]["id"] != first["stop"]["id"]
    assert split.current["guide"] == moved.current["guide"]
    edit("merge")
    assert split == editor.timeline == History.unpack(state_file.read_bytes())
    command(editor.tools["undo"])
    assert editor.timeline.current == moved.current
    file_action("save", "jaw-redo.json")
    file_action("load", "jaw-redo.json")
    command(editor.tools["redo"])
    assert split == editor.timeline == History.unpack(state_file.read_bytes())
    file_action("save", "jaw-split.json")
    file_action("load", "jaw-split.json")
    file_action("zip", "jaw-split.zip")
    assert (out / "jaws.json").read_bytes() == original
    print("PASS jaws A+B", flush=True)


def bench_session():
    from forge.outline_editor import OutlineDialog

    original = (Path(__file__).resolve().parents[1] / "examples/bench.features.json").read_bytes()
    (out / "bench.json").write_bytes(original)
    file_action("load", "bench.json")
    assert state_file.name.startswith("features.v16.")

    def sketch(action):
        select(0)
        failures = []

        def drive():
            box = app.activeModalWidget()
            try:
                assert isinstance(box, OutlineDialog)

                def choose(row):
                    item = box.edges.item(row)
                    box.edges.scrollToItem(item)
                    QTest.mouseClick(box.edges.viewport(), Qt.LeftButton, Qt.NoModifier,
                                     box.edges.visualItemRect(item).center())
                    assert box.edges.currentRow() == row

                if action == "mark":
                    corner = box.canvas.lines[2][0].toPoint()
                    QTest.mouseClick(box.canvas, Qt.LeftButton, Qt.NoModifier, corner)
                    assert box.edges.currentRow() == -1 and not box.offset.isEnabled()
                    assert not box.apply.isEnabled() and not box.pin.isEnabled()
                    a, b = box.canvas.lines[4]
                    QTest.mouseClick(box.canvas, Qt.LeftButton, Qt.NoModifier, ((a+b)/2).toPoint())
                    assert box.edges.currentRow() == 4
                    click(box.pin)
                elif action == "right":
                    assert box.edges.currentRow() == 4
                    choose(1)
                    click(box.add)
                    assert box.binding[0] == 8
                elif action == "move":
                    assert box.edges.currentRow() == 8
                    type_into(box.offset, "7.4 cm")
                else:
                    assert box.edges.currentRow() == (10 if action == "merge" else 8)
                    click(box.remove if action == "merge" else box.add)
                    assert box.lost and not box.apply.isEnabled()
                    print("INVALIDATED", box.notice.text(), flush=True)
                    if action != "rebind":
                        click(box.cancel)
                        return
                    assert box.edges.currentRow() == 10
                    click(box.pin)
                    assert box.grab().save(str(out / "bench-stop.png"))
                assert box.apply.isEnabled(), box.notice.text()
                click(box.apply)
            except BaseException as exc:
                failures.append(exc)
                box.reject()

        QTimer.singleShot(120, drive)
        click(editor.outline_button)
        if failures:
            raise failures[0]
        wait(lambda: not editor.pending)
        if action not in ("cancel", "merge"):
            assert editor.preview, editor.notice.text()
            click(editor.commit)

    sketch("mark")
    token = editor.timeline.current["stop"]["id"]
    file_action("save", "marked.json")
    select(2)
    click(editor.counts[0])
    QTest.keyClick(editor.counts[0], Qt.Key_Up)
    preview(True)
    assert editor.timeline.current["features"][2]["columns"] == 4
    sketch("right")
    file_action("save", "renumbered.json")
    file_action("zip", "renumbered.zip")
    file_action("load", "renumbered.json")
    assert editor.timeline.current["stop"]["id"] == token
    sketch("move")
    file_action("save", "located.json")
    file_action("zip", "located.zip")
    old = editor.timeline
    assert old.current["stop"]["start"] == [120, 74] and old.current["stop"]["id"] == token
    sketch("cancel")
    assert old == editor.timeline == History.unpack(state_file.read_bytes())
    sketch("rebind")
    new = editor.timeline
    assert new.current["stop"]["id"] != token and new.current["stop"]["start"] == [100, 62]
    sketch("merge")
    assert new == editor.timeline == History.unpack(state_file.read_bytes())
    command(editor.tools["undo"])
    assert editor.timeline.current == old.current
    file_action("save", "stop-redo.json")
    file_action("load", "stop-redo.json")
    command(editor.tools["redo"])
    assert new == editor.timeline == History.unpack(state_file.read_bytes())
    file_action("save", "reselected.json")
    file_action("load", "reselected.json")
    file_action("zip", "reselected.zip")
    assert (out / "bench.json").read_bytes() == original
    print("PASS bench stop", flush=True)


def outline_session():
    from forge.outline_editor import OutlineDialog

    original = (Path(__file__).resolve().parents[1] / "examples/clearance.features.json").read_bytes()
    (out / "clearance.json").write_bytes(original)
    file_action("load", "clearance.json")
    start = editor.timeline
    before = checkpoint_bytes()

    def sketch(row, add, invalid, valid, action):
        select(0)
        failures = []

        def drive():
            box = app.activeModalWidget()
            try:
                assert isinstance(box, OutlineDialog)
                item = box.edges.item(row)
                box.edges.scrollToItem(item)
                QTest.mouseClick(box.edges.viewport(), Qt.LeftButton, Qt.NoModifier,
                                 box.edges.visualItemRect(item).center())
                if add:
                    click(box.add)
                type_into(box.offset, invalid)
                print("OUTLINE", box.notice.text(), flush=True)
                assert not box.apply.isEnabled() and box.errors
                if row == 2:
                    assert "cut3" in box.notice.text() and box.errors == (4,)
                elif add:
                    assert len(box.errors) == 2
                else:
                    box.edges.setCurrentRow(0)
                    assert not box.apply.isEnabled()
                    box.edges.setCurrentRow(row)
                    assert box.offset.text() == invalid
                type_into(box.offset, valid)
                assert box.apply.isEnabled(), box.notice.text()
                if action == "cancel":
                    click(box.remove)
                    assert len(box.points) == 4
                    click(box.cancel)
                else:
                    if row == 1:
                        assert box.grab().save(str(out / "outline.png"))
                    click(box.apply)
            except BaseException as exc:
                failures.append(exc)
                box.reject()

        QTimer.singleShot(120, drive)
        click(editor.outline_button)
        if failures:
            raise failures[0]
        wait(lambda: not editor.pending)
        if action != "cancel":
            assert editor.preview, editor.notice.text()
            click(editor.commit if action == "keep" else editor.cancel)

    for action in ("cancel", "discard", "keep"):
        sketch(2, True, "52", "5.4 cm", action)
        if action != "keep":
            assert editor.timeline == start and checkpoint_bytes() == before
    file_action("save", "top.json")
    file_action("zip", "top.zip")
    first = editor.timeline
    sketch(1, True, "95", "110", "keep")
    second = editor.timeline
    file_action("save", "side.json")
    file_action("zip", "side.zip")
    command(editor.tools["undo"])
    assert editor.timeline.current == first.current
    file_action("save", "redo-outline.json")
    file_action("load", "redo-outline.json")
    command(editor.tools["redo"])
    assert second == editor.timeline == History.unpack(state_file.read_bytes())
    file_action("save", "again.json")
    file_action("load", "side.json")
    sketch(3, False, "bad", "118", "keep")
    file_action("save", "access.json")
    file_action("load", "access.json")
    file_action("zip", "access.zip")
    assert (out / "clearance.json").read_bytes() == original
    assert editor.timeline == History.unpack(state_file.read_bytes())
    print("PASS outline", flush=True)


def taper_session():
    global editor
    from forge import features as f

    source = Path(__file__).resolve().parents[1] / "examples/saddle.features.json"
    original = source.read_bytes()
    (out / "saddle.json").write_bytes(original)
    file_action("load", "saddle.json")
    start = editor.timeline
    before = checkpoint_bytes()
    click(editor.views["top"])

    def enter(names, values):
        for name, text in zip(names, values, strict=True):
            field = editor.inputs[name][0]
            editor.scroll.ensureWidgetVisible(field)
            type_into(field, str(text))

    select(0)
    click(editor.taper_button)
    enter(f.TRIMS, [42, 30, 26, 26])
    command(editor.build)
    print("SETBACK", editor.notice.text(), flush=True)
    assert "cut3" in editor.notice.text() and "lower_y" in editor.notice.text()
    assert len(editor.viewer._rim_marks) == 1 and not editor.preview
    assert editor.timeline == start and checkpoint_bytes() == before
    enter(f.TRIMS, [32, 24, 20, 30])
    preview(False)
    assert editor.timeline == start and checkpoint_bytes() == before
    select(0)
    click(editor.taper_button)
    enter(f.TRIMS, ["3.2 cm", 24, 20, 30])
    preview(True)
    first = editor.timeline
    assert first.current["format"] == f.V5 and not editor.tools["rc2"].isVisible()
    file_action("save", "first.json")
    file_action("zip", "first.zip")
    command(editor.tools["undo"])
    assert editor.timeline.current == start.current
    file_action("save", "redo-taper.json")
    undone = editor.timeline
    editor.reject()
    click(window.feature_button)
    editor = app.activeModalWidget()
    wait(lambda: not editor.pending)
    assert editor.timeline == undone == History.unpack(state_file.read_bytes())
    assert editor.tools["redo"].isEnabled()
    # A restored checkpoint has no associated save path. Back it up before opening a file.
    file_action("save", "recovered-taper.json")
    assert (out / "recovered-taper.json").read_bytes() == (out / "redo-taper.json").read_bytes()
    file_action("load", "redo-taper.json")
    command(editor.tools["redo"])
    assert editor.timeline == first == History.unpack(state_file.read_bytes())
    select(0)
    enter(f.TRIMS, [38, 26, 26, 26])
    preview(True)
    file_action("save", "trimmed.json")
    file_action("zip", "trimmed.zip")
    select(0)
    enter(["length", "width"], [156, 92])
    preview(True)
    file_action("save", "grown.json")
    file_action("load", "grown.json")
    select(0)
    click(editor.views["iso"])
    assert editor.grab().save(str(out / "taper.png"))
    file_action("zip", "grown.zip")
    assert (out / "saddle.json").read_bytes() == original
    assert editor.timeline == History.unpack(state_file.read_bytes())
    print("PASS taper", flush=True)


def link_session():
    from forge import diameters

    source = Path(__file__).resolve().parents[1] / "examples/alignment.features.json"
    original = source.read_bytes()
    (out / "alignment.json").write_bytes(original)
    file_action("load", "alignment.json")
    click(editor.views["top"])
    start = editor.timeline
    checkpoint = checkpoint_bytes()

    def link():
        select(3)
        box = editor.diameter_choice
        editor.scroll.ensureWidgetVisible(box)
        box.setFocus()
        for _ in range(box.findData("cut1")):
            QTest.keyClick(box, Qt.Key_Down)
        assert box.currentData() == "cut1"
        editor.scroll.ensureWidgetVisible(editor.join_size)
        assert not editor.build.isEnabled() and not window.runner.busy
        assert not editor.pending and editor.timeline == start and checkpoint_bytes() == checkpoint
        assert "9 mm" in editor.group_hint.text() and "cut3" not in editor.group_hint.text()
        assert len(editor.viewer._rim_marks) == 4
        assert "9 mm" in editor.notice.text() and "cut3" in editor.notice.text(), editor.notice.text()

    link()
    print("LIMIT", editor.notice.text(), flush=True)
    assert editor.grab().save(str(out / "link-limit.png"))
    type_into(editor.join_size, "9.001")
    assert not editor.build.isEnabled()
    type_into(editor.join_size, "9")
    preview(False)
    assert editor.timeline == start and checkpoint_bytes() == checkpoint
    link()
    type_into(editor.join_size, "0.8 cm")
    preview(True)
    joined = editor.timeline
    assert joined.cursor == start.cursor + 1
    assert diameters.members(joined.current, "cut2") == ["cut1", "cut2"]
    assert diameters.members(joined.current, "cut3") == ["cut3"]
    file_action("save", "joined.json")
    file_action("zip", "joined.zip")
    command(editor.tools["undo"])
    assert editor.timeline.current == start.current
    file_action("save", "redo-link.json")
    file_action("load", "redo-link.json")
    command(editor.tools["redo"])
    assert editor.timeline == joined == History.unpack(state_file.read_bytes())
    select(0)
    type_into(editor.inputs["length"][0], "144")
    preview(True)
    file_action("save", "longer.json")
    file_action("load", "longer.json")
    file_action("zip", "longer.zip")
    assert (out / "alignment.json").read_bytes() == original
    print("PASS link preflight", flush=True)


def diameter_session():
    """Two compartments, dissimilar floor thicknesses, three separate hole features."""
    from forge import features, feature_history as h

    doc, left = h.append(features.plate(150, 90, 20), "pocket", None,
                         dict(x=10, y=10, length=62, width=70, depth=14))
    doc, right = h.append(doc, "pocket", None, dict(x=80, y=10, length=60, width=70, depth=12))
    doc, _ = h.append(doc, "array", left, dict(x=22, y=26, pitch_x=38, pitch_y=38, diameter=4))
    doc, _ = h.append(doc, "array", right, dict(x=90, y=30, pitch_x=10, diameter=5), 3, 1)
    doc, _ = h.append(doc, "hole", right, dict(x=130, y=55, diameter=6))
    original = dumps(doc)
    (out / "organizer.json").write_bytes(original)
    file_action("load", "organizer.json")
    initial = editor.timeline

    def choose(row, data):
        select(row)
        box = editor.diameter_choice
        editor.scroll.ensureWidgetVisible(box)
        assert box.isVisible() and box.isEnabled() and box.findData(data) > 0
        box.setFocus()
        for _ in range(box.findData(data)):
            QTest.keyClick(box, Qt.Key_Down)
        assert box.currentData() == data

    def size(row, text):
        select(row)
        field = editor.inputs[editor.selected()["diameter"]][0]
        editor.scroll.ensureWidgetVisible(field)
        type_into(field, text)

    choose(7, "cut3")
    preview(False)
    assert editor.timeline == initial
    choose(7, "cut3")
    preview(True)
    file_action("save", "equal.json")
    file_action("load", "equal.json")
    linked = editor.timeline
    click(editor.views["top"])
    size(6, "9.001")
    command(editor.build)
    message = editor.notice.text()
    print("DIAMETER", message, flush=True)
    assert not editor.preview and "cut4__" in message and "9 mm" in message
    assert editor.timeline == linked == History.unpack(state_file.read_bytes())
    assert set(editor.viewer._rim_marks) == {((x, 30, 8), 2) for x in (90, 100)}
    assert editor.grab().save(str(out / "diameter-limit.png"))
    type_into(editor.inputs["cut3_diameter"][0], "0.8 cm")
    assert not editor.viewer._rim_marks
    command(editor.build)
    assert editor.preview and "7" in editor.notice.text(), editor.notice.text()
    assert len(editor.viewer._selection) == 7
    click(editor.commit)
    file_action("zip", "matched.zip")
    file_action("save", "matched.json")
    shared = editor.timeline
    choose(7, "")
    preview(True)
    size(7, "5")
    preview(True)
    file_action("zip", "split.zip")
    command(editor.tools["undo"])
    command(editor.tools["undo"])
    assert editor.timeline.current == shared.current
    file_action("save", "organizer-redo.json")
    file_action("load", "organizer-redo.json")
    command(editor.tools["redo"])
    command(editor.tools["redo"])
    file_action("save", "split.json")
    assert History.unpack(state_file.read_bytes()) == editor.timeline
    assert (out / "organizer.json").read_bytes() == original
    print("PASS shared diameters", flush=True)


def wall_session():
    """Resize a six-position cradle after a saved edit and a checkpoint restore."""
    global editor
    from forge import features, feature_history as h

    doc, host = h.append(features.plate(160, 98, 16), "pocket", None,
                         dict(x=10, y=12, length=120, width=70, depth=6))
    doc, _ = h.append(doc, "array", host, dict(x=94, y=53, diameter=4, pitch_x=24, pitch_y=20))
    doc, _ = h.append(doc, "hole", host, dict(x=20, y=24, diameter=6))
    original = dumps(doc)
    (out / "holder.json").write_bytes(original)
    file_action("load", "holder.json")

    def enter(row, **values):
        select(row)
        for name, value in values.items():
            field = editor.inputs[name][0]
            editor.scroll.ensureWidgetVisible(field)
            type_into(field, value)

    def verify(name, xs, ys, datum):
        file_action("zip", name + ".zip")
        design, info = check_bundle((out / (name + ".zip")).read_bytes(), features_only=True)
        assert design == editor.timeline.current and len(info["wall_offsets"]) == 4
        bores = features.compile_design(design)["reference"]["bores"]
        expected = [(x, y) for y in ys for x in xs] + [datum]
        assert [tuple(v["center"][:2]) for v in bores.values()] == expected
        print("WALL", name, expected, flush=True)

    enter(4, cut2_x="=right 1.2 cm", cut2_y="=top 9")
    preview(True)
    enter(5, cut3_x="=left 10", cut3_y="=bottom 12")
    preview(True)
    enter(2, cut1_x="16", cut1_y="10", cut1_length="96", cut1_width="64")
    preview(True)
    verify("wall-linked", (76, 100), (45, 65), (26, 22))
    file_action("save", "holder-linked.json")
    command(editor.tools["plate"])
    file_action("load", "holder-linked.json")
    saved = editor.timeline
    enter(4, cut2_pitch_x="=symmetric")
    command(editor.build)
    assert not editor.preview and "right" in editor.notice.text(), editor.notice.text()
    print("REJECT", editor.notice.text(), flush=True)
    click(editor.cancel)
    enter(4, cut2_pitch_x="2 cm")
    click(editor.counts[0])
    QTest.keyClick(editor.counts[0], Qt.Key_Up)
    preview(True)
    expanded = editor.timeline
    command(editor.tools["undo"])
    assert editor.timeline.current == saved.current
    command(editor.tools["redo"])
    assert expanded == editor.timeline == History.unpack(state_file.read_bytes())
    enter(2, cut1_length="40")
    command(editor.build)
    assert not editor.preview and "cut2" in editor.notice.text(), editor.notice.text()
    assert editor.timeline == expanded == History.unpack(state_file.read_bytes())
    click(editor.cancel)
    enter(2, cut1_x="20", cut1_y="14", cut1_length="108", cut1_width="66")
    preview(True)
    verify("expanded", (76, 96, 116), (51, 71), (30, 26))
    previous = editor.timeline
    editor.reject()
    click(window.feature_button)
    editor = app.activeModalWidget()
    wait(lambda: not editor.pending)
    assert editor.timeline == previous and editor.persisted == previous
    enter(2, cut1_length="104")
    preview(False)
    assert editor.timeline == previous
    enter(2, cut1_length="104")
    preview(True)
    verify("resumed", (72, 92, 112), (51, 71), (30, 26))
    file_action("save", "holder-final.json")
    file_action("rc2", "holder-frozen.json")
    frozen = features.loads((out / "holder-frozen.json").read_bytes())
    assert features.compile_design(frozen)["plan"] == features.compile_design(editor.timeline.current)["plan"]
    assert frozen["format"] != features.V4 and (out / "holder.json").read_bytes() == original
    print("PASS wall bindings", flush=True)


def edge_session():
    """Resize a cradle between two sets of locator holes in one revision."""
    from forge import feature_history as h, features

    doc, host = h.append(features.plate(156, 96, 16), "pocket", None,
                         dict(x=12, y=10, length=120, width=70, depth=6))
    for x in (22, 122):
        doc, _ = h.append(doc, "array", host, dict(x=x, y=20, diameter=5, pitch_y=48), 1, 2)
    doc, _ = h.append(doc, "hole", host, dict(x=72, y=45, diameter=8))
    doc = h.edit(doc, {"cut2_pitch_y": "=symmetric", "cut4_x": "=center", "cut4_y": "=center"})
    original = dumps(doc)
    (out / "cradle.json").write_bytes(original)
    file_action("load", "cradle.json")
    stored = checkpoint_bytes()
    before = editor.timeline
    assert before.current == doc
    file_action("zip", "wide.zip")

    def toggle(control):
        editor.scroll.ensureWidgetVisible(control)
        QTest.qWait(50)
        QTest.mouseClick(control, Qt.LeftButton, pos=QPoint(8, control.height() // 2))
        assert control.isChecked()

    def resize(length, far=True):
        select(2)
        assert not editor.follow.isChecked()
        toggle(editor.follow)
        assert set(editor.edge_buttons) == {("cut2", "x"), ("cut3", "x"), ("cut3", "y")}
        if far:
            for axis in "xy":
                toggle(editor.edge_buttons["cut3", axis])
        for prop, value in dict(x="18", y="14", length=length, width="64").items():
            field = editor.inputs["cut1_" + prop][0]
            editor.scroll.ensureWidgetVisible(field)
            type_into(field, value)
        command(editor.build)
        print("EDGE", length, editor.notice.text(), flush=True)
        assert editor.timeline == before and checkpoint_bytes() == stored

    resize("80", False)
    assert not editor.preview and "cut3__r1c1" in editor.notice.text()
    click(editor.cancel)
    resize("24")
    assert not editor.preview and "cut2__" in editor.notice.text() and "cut3__" in editor.notice.text()
    click(editor.cancel)
    for keep in (False, True):
        resize("8 cm")
        assert editor.preview, editor.notice.text()
        click(editor.commit if keep else editor.cancel)
    after = editor.timeline
    assert len(after.revisions) == 2
    spec = features.compile_design(after.current)
    assert [v["center"][:2] for v in spec["reference"]["bores"].values()] == [
        [28, 24], [28, 68], [88, 18], [88, 66], [58, 46]]
    file_action("zip", "narrow.zip")
    command(editor.tools["undo"])
    assert editor.timeline.current == doc
    file_action("save", "cradle-redo.json")
    file_action("load", "cradle-redo.json")
    command(editor.tools["redo"])
    assert editor.timeline == after == History.unpack(state_file.read_bytes())
    file_action("zip", "restored.zip")
    file_action("save", "cradle-final.json")
    assert (out / "cradle.json").read_bytes() == original
    print("PASS edge fit", flush=True)


def compare_session():
    """An asymmetric locator with a floor pattern and a full-height datum."""
    from forge import feature_history as h, features

    doc, pocket = h.append(features.plate(144, 84, 12), "pocket", None,
                           dict(x=10, y=12, length=88, width=56, depth=5))
    doc, _ = h.append(doc, "array", pocket, dict(x=20, y=22, diameter=4, pitch_x=34, pitch_y=36), 3, 2)
    doc = h.edit(doc, {"cut2_pitch_x": "=symmetric", "cut2_pitch_y": "=symmetric"})
    doc, _ = h.append(doc, "hole", pocket, dict(x=67, y=39, diameter=6))
    doc, _ = h.append(doc, "hole", "base", dict(x=120, y=41, diameter=5))
    original = dumps(doc)
    (out / "guide.json").write_bytes(original)
    file_action("load", "guide.json")
    stored = checkpoint_bytes()
    first, product_a = editor.timeline, editor.product
    assert first.current == doc, editor.notice.text()
    file_action("zip", "guide-a.zip")

    def compare_with(name, expected):
        checkpoint = checkpoint_bytes()
        timeline, product = editor.timeline, editor.product
        file_action("compare", name)
        notice = editor.notice.text()
        print("COMPARE", name, notice, flush=True)
        assert (editor.t("Mismatch", "不一致") if expected else editor.t("Match", "对照通过")) in notice
        faces = product.mesh["faces"]
        assert {faces[i]["op"] for i in editor.viewer._selection} == expected
        assert all(tag in notice for tag in expected)
        assert editor.timeline is timeline and editor.product is product
        assert checkpoint_bytes() == checkpoint and not window.runner.busy

    select(5)
    type_into(editor.inputs["cut3_x"][0], "54")
    type_into(editor.inputs["cut3_y"][0], "22")
    assert not editor.tools["compare"].isEnabled()
    command(editor.build)
    assert not editor.preview and "cut2__r1c2" in editor.notice.text(), editor.notice.text()
    click(editor.cancel)
    for keep in (False, True):
        select(5)
        type_into(editor.inputs["cut3_x"][0], "6.8 cm")
        command(editor.build)
        assert editor.preview and not editor.tools["compare"].isEnabled(), editor.notice.text()
        click(editor.commit if keep else editor.cancel)
        if not keep:
            assert editor.timeline == first and checkpoint_bytes() == stored
    file_action("zip", "guide-b.zip")
    compare_with("guide-a.zip", {"cut3"})

    # Equal solid volume, count and bounds. Even matching receipt digests
    # must not make a different bore position pass the design comparison.
    from dataclasses import replace
    from forge.feature_compare import compare
    from forge.projects import sha

    product_b = editor.product
    assert abs(product_a.metrics["step_volume"] - product_b.metrics["step_volume"]) < 1e-6
    binary = product_b.stl
    reversed_records = binary[:84] + b"".join(binary[i:i+50] for i in range(len(binary)-50, 83, -50))
    for key, step, mesh in (("step", product_a.step, binary), ("stl", product_b.step, product_a.stl),
                            ("both", product_a.step, product_a.stl), ("reordered", product_b.step, reversed_records)):
        trusted = editor.timeline.current
        proof = receipt(trusted, product_b)
        proof["sha256"].update({"model.step": sha(step), "model.stl": sha(mesh)})
        mixed = archive_data(dumps(trusted), replace(product_b, step=step, stl=mesh), proof)
        candidate = out / (key + ".zip")
        candidate.write_bytes(mixed)
        assert check_bundle(mixed, features_only=True)[0] == trusted
        report = compare(candidate, trusted, product_b)
        assert report["checks"]["active_design"] and report["checks"]["topology"]
        assert report["matches"] == (key == "reordered")
        assert report["checks"]["step_bytes"] == (key in ("stl", "reordered"))
        assert report["same_stl_surface"] == (key in ("step", "reordered"))
        assert set(report["changed_stl_rims"]) == ({"cut3"} if key in ("stl", "both") else set())
    compare_with("reordered.zip", set())
    compare_with("both.zip", {"cut3"})
    (out / "invalid.zip").write_bytes(b"truncated")
    file_action("compare", "invalid.zip")
    assert editor.t("Cannot compare", "无法对照") in editor.notice.text()
    assert not editor.viewer._rim_marks and editor.product is product_b
    command(editor.tools["undo"])
    compare_with("guide-a.zip", set())
    command(editor.tools["redo"])
    compare_with("guide-b.zip", set())
    select(4)
    type_into(editor.inputs["cut2_x"][0], "22")
    preview(True)
    file_action("zip", "guide-c.zip")
    file_action("save", "guide-history.json")
    current = editor.timeline
    file_action("load", "guide-history.json")
    assert editor.timeline == current == History.unpack(state_file.read_bytes())
    click(editor.views["top"])
    compare_with("guide-b.zip", {f"cut2__r{r}c{c}" for r in (1, 2) for c in (1, 3)})
    assert editor.grab().save(str(out / "compare.png"))
    # A selected cylinder can be entirely invisible from above. Verify the
    # rendered annotations at all six pattern positions, also after rotation.
    view = editor.viewer
    for angle in ("top", "iso"):
        click(editor.views[angle])
        image = view.grab().toImage()
        ratio = image.devicePixelRatio()
        for x in (22, 54, 86):
            for y in (22, 58):
                point = (view._camera().project((x, y, 7)) * ratio).toPoint()
                span = int(19 * ratio)
                marked = any(image.pixelColor(i, j).name() == "#d33812"
                             for i in range(point.x()-span, point.x()+span)
                             for j in range(point.y()-span, point.y()+span))
                assert marked == (x != 54), (angle, x, y)
    file_action("compare", "guide-c.zip")
    assert not view._rim_marks and not view._selection
    assert (out / "guide.json").read_bytes() == original
    print("PASS compare fixture", flush=True)


def tray_session():
    """Use the installed editor in each direction, including RC4 for save and redo."""
    original = (out / "tray.json").read_bytes()
    file_action("load", "tray.json")
    initial = editor.timeline
    assert initial == History.unpack(original)
    assert editor.product.metrics["step_bore_count"] == 7
    if args.tray_action == "save":
        file_action("save", "origin.json")
        file_action("zip", "origin.zip")
    elif args.tray_action == "redo":
        command(editor.tools["redo"])
        assert editor.timeline == initial.move(1)
        file_action("zip", "rollback.zip")
        file_action("save", "rollback.json")
    else:
        def enter(key, value):
            field = editor.inputs[key][0]
            editor.scroll.ensureWidgetVisible(field)
            type_into(field, value)

        def enable(control):
            assert not control.isChecked()
            editor.scroll.ensureWidgetVisible(control)
            QTest.mouseClick(control, Qt.LeftButton, pos=QPoint(8, control.height() // 2))
            assert control.isChecked()

        state_file = editor.recovery.latest
        select(3)
        command(editor.release)
        assert editor.preview and "3 → 16 mm" in editor.notice.text()
        click(editor.commit)
        select(1)
        enter("driver.thickness", "0.4 cm")
        preview(True)
        flat = editor.timeline
        assert flat.current["driver"]["params"]["height"] == 18
        file_action("zip", "flat.zip")
        click(editor.adds[0])
        enable(editor.adopt)
        for field, value in dict(x="10", y="9", length="70", width="62", depth="8").items():
            enter(field, value)
        command(editor.build)
        assert not editor.preview and "4/6" in editor.notice.text(), editor.notice.text()
        assert flat == editor.timeline == History.unpack(state_file.read_bytes())
        print("PARTIAL", editor.notice.text(), flush=True)
        enter("length", "100")
        preview(True)
        file_action("zip", "recut.zip")
        for index, axes in ((4, ("pitch_x", "pitch_y")), (5, ("x", "y"))):
            select(index)
            for axis in axes:
                control = editor.margin_buttons[axis]
                editor.scroll.ensureWidgetVisible(control)
                click(control)
            preview(True)
        linked = editor.timeline
        for keep in (False, True):
            select(2)
            enable(editor.follow)
            for key, value in dict(x="14", y="7", length="102", width="64").items():
                enter("cut1_" + key, value)
            command(editor.build)
            assert editor.preview and "(14, 7)" in editor.notice.text(), editor.notice.text()
            assert linked == editor.timeline == History.unpack(state_file.read_bytes())
            print("TRAY", editor.notice.text(), flush=True)
            click(editor.commit if keep else editor.cancel)
            if not keep:
                assert editor.timeline == linked
        final = editor.timeline
        assert final.cursor == initial.cursor + 6
        assert editor.product.metrics["step_bore_count"] == 7
        select(5)
        assert editor.grab().save(str(out / "tray.png"))
        file_action("zip", "final.zip")
        doc, proof = check_bundle((out / "final.zip").read_bytes(), features_only=True)
        assert doc == final.current and proof == receipt(doc, editor.product)
        assert [proof["centered"]["lift_" + a]["mm"] for a in "xy"] == [65, 39]
        command(editor.tools["undo"])
        assert editor.timeline.current == linked.current
        file_action("save", "redo.json")
        command(editor.tools["plate"])
        file_action("load", "redo.json")
        command(editor.tools["redo"])
        assert final == editor.timeline == History.unpack(state_file.read_bytes())
        file_action("save", "final.json")
    assert (out / "tray.json").read_bytes() == original
    print("PASS tray", args.tray_action, flush=True)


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
    state_file = editor.recovery.latest
    if paired_test or args.tray or args.compare or args.edges or args.walls or args.diameters or args.link_test or args.taper or args.outline or args.bench or args.jaws or args.transfer or args.dimensions or args.ports or args.routing or args.cable or args.round or args.resume_round or args.vertical or args.resume_vertical or args.inclined or args.resume_inclined:
        if paired_test:
            paired_session()
        elif args.round or args.resume_round or args.vertical or args.resume_vertical or args.inclined or args.resume_inclined:
            round_session(args.resume_round or args.resume_vertical)
        elif args.cable:
            if args.copy_set:
                backup_session(args.copy_set)
            cable_session()
        elif args.routing:
            routing_session()
        elif args.ports:
            ports_session()
        elif args.dimensions:
            dimensions_session()
        elif args.transfer:
            transfer_session()
        elif args.jaws:
            jaws_session()
        elif args.bench:
            bench_session()
        elif args.outline:
            outline_session()
        elif args.taper:
            taper_session()
        elif args.link_test:
            link_session()
        elif args.diameters:
            diameter_session()
        elif args.walls:
            wall_session()
        elif args.edges:
            edge_session()
        elif args.compare:
            compare_session()
        else:
            tray_session()
        editor.reject()
        assert window.timeline == before and not window.runner.busy
        sys.exit(0)
    if args.interrupt:
        assert not state_file.exists()
        select(4)
        pitch = editor.inputs["pitch_x"][0]
        click(editor.counts[0])
        QTest.keyClick(editor.counts[0], Qt.Key_Up)
        for value in ("92", "3 mm"):
            type_into(pitch, value)
            command(editor.build)
            assert not editor.preview and not state_file.exists()
            assert "5–50 mm" in editor.notice.text(), editor.notice.text()
            assert pitch.hasFocus() and pitch.selectedText() == value
            print("REJECT", editor.notice.text(), flush=True)
        type_into(pitch, "4 cm")
        preview(True)
        assert editor.product.metrics["bore_count"] == 6
        assert History.unpack(state_file.read_bytes()) == editor.timeline
        select(4)
        QTest.keyClick(editor.counts[0], Qt.Key_Down)
        command(editor.build)
        assert editor.preview and editor.preview[1].metrics["bore_count"] == 4
        assert History.unpack(state_file.read_bytes()) == editor.timeline
        # Abruptly exit only this isolated test process while a preview is uncommitted.
        window.runner.close()
        os._exit(73)
    assert editor.timeline.cursor == 1 and editor.product.metrics["bore_count"] == 6
    assert History.unpack(state_file.read_bytes()) == editor.timeline
    print("PASS process recovery without adopting preview", flush=True)
    command(editor.tools["undo"])
    assert editor.product.metrics["bore_count"] == 4
    command(editor.tools["redo"])
    assert editor.product.metrics["bore_count"] == 6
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
    assert editor.timeline == original == History.unpack(state_file.read_bytes())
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
    assert editor.product.metrics["bore_count"] == 7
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
    command(editor.tools["case"])
    select(4)
    click(editor.margin_buttons["pitch_x"])
    preview(True)
    linked = editor.timeline
    select(0)
    type_into(editor.inputs["length"][0], "10 cm")
    started = time.monotonic()
    preview(True)
    print("Linked resize ms", round((time.monotonic()-started)*1000), flush=True)
    resized = editor.timeline
    assert resized.cursor == linked.cursor + 1
    command(editor.tools["undo"])
    assert editor.timeline.current == linked.current
    command(editor.tools["redo"])
    assert editor.timeline == resized
    select(4)
    assert "72 mm" in editor.margin_buttons["pitch_x"].text()
    click(editor.margin_buttons["pitch_x"])
    preview(False)
    assert editor.timeline == resized
    original = (out / "case.json").read_bytes()
    checkpoint = checkpoint_bytes()
    file_action("rc2", "fixed.json")
    assert editor.timeline == resized and editor.saved != resized
    assert checkpoint_bytes() == checkpoint and (out / "case.json").read_bytes() == original
    assert (out / "fixed.json").read_bytes() == resized.rc2_copy()
    file_action("save", "linked.json")
    command(editor.tools["plate"])
    file_action("load", "linked.json")
    assert editor.timeline == resized
    file_action("zip", "linked.zip")
    doc, data = check_bundle((out / "linked.zip").read_bytes(), features_only=True)
    assert doc == resized.current and data == receipt(doc, editor.product)
    assert doc["fields"]["pitch_x"] == {"layout": "symmetric"}
    print("PASS equal margins, undo, redo, reopen and ZIP", flush=True)
    file_action("load", "fixed.json")
    assert editor.timeline.cursor == 0
    assert editor.timeline.current["fields"]["pitch_x"] == {"mm": 72, "source": "manual"}
    assert History.unpack((out / "linked.json").read_bytes()) == resized
    print("PASS explicit fixed copy and preserved history", flush=True)
    nest = (Path(__file__).resolve().parents[1] / "examples/nest.features.json").read_bytes()
    (out / "nest.json").write_bytes(nest)
    file_action("load", "nest.json")
    initial = editor.timeline
    select(2)
    assert not editor.follow.isChecked()
    type_into(editor.inputs["seat_x"][0], "60")
    command(editor.build)
    assert not editor.preview and "mount" in editor.notice.text()
    # Click near the indicator even if the translated caption is short.
    QTest.mouseClick(editor.follow, Qt.LeftButton, pos=QPoint(8, editor.follow.height() // 2))
    assert editor.follow.isChecked()
    type_into(editor.inputs["seat_x"][0], "77")
    command(editor.build)
    assert not editor.preview and "datum" in editor.notice.text()
    assert editor.timeline == initial
    type_into(editor.inputs["seat_x"][0], "6 cm")
    type_into(editor.inputs["seat_y"][0], "30")
    preview(False)
    assert editor.timeline == initial
    for x, y in [("6 cm", "30"), ("76", "24")]:
        select(2)
        type_into(editor.inputs["seat_x"][0], x)
        type_into(editor.inputs["seat_y"][0], y)
        QTest.mouseClick(editor.follow, Qt.LeftButton, pos=QPoint(8, editor.follow.height() // 2))
        preview(True)
        file_action("zip", "nest-" + x.split()[0] + ".zip")
    moved = editor.timeline
    assert moved.cursor == 2 and moved.current["fields"]["lift_x"]["mm"] == 101
    assert History.unpack(state_file.read_bytes()) == moved
    command(editor.tools["undo"])
    assert editor.timeline.current["fields"]["lift_x"]["mm"] == 85
    command(editor.tools["redo"])
    assert editor.timeline == moved
    file_action("save", "nest-history.json")
    command(editor.tools["plate"])
    file_action("load", "nest-history.json")
    assert editor.timeline == moved and (out / "nest.json").read_bytes() == nest
    print("PASS pocket translation, conflict, cancel, two moves, recovery, undo/redo and reopen", flush=True)
    file_action("load", "nest.json")
    select(5)
    for axis in ("x", "y"):
        click(editor.margin_buttons[axis])
    preview(True)
    anchored = editor.timeline
    assert anchored.current["format"] == "forge.features/3"
    assert "RC3" in editor.tools["rc2"].text()
    select(2)
    type_into(editor.inputs["seat_length"][0], "12 cm")
    command(editor.build)
    assert not editor.preview and "datum" in editor.notice.text() and editor.timeline == anchored
    type_into(editor.inputs["seat_length"][0], "70")
    type_into(editor.inputs["seat_width"][0], "50")
    preview(False)
    assert editor.timeline == anchored and History.unpack(state_file.read_bytes()) == anchored
    for length, width, xy in [(70, 50, (47, 45)), (90, 60, (57, 50))]:
        select(2)
        type_into(editor.inputs["seat_length"][0], str(length))
        type_into(editor.inputs["seat_width"][0], str(width))
        preview(True)
        name = f"center-{length}.zip"
        file_action("zip", name)
        doc, proof = check_bundle((out / name).read_bytes(), features_only=True)
        assert proof == receipt(doc, editor.product)
        assert tuple(proof["centered"]["lift_" + a]["mm"] for a in ("x", "y")) == xy
    # Change a single claim at a time on a real export. Keep all payloads intact.
    for path, value in (("centered.lift_x.mm", 56), ("centered.lift_y.target", "base"),
                        ("unit", "inch"), ("operations", []), ("constraints", []),
                        ("reference_volume", 1), ("kernel", "other"), ("metrics.solids", True),
                        ("metrics.step_bore_count", 9), ("metrics.probe_count", 0),
                        ("metrics.step_volume", 0), ("metrics.step_bounds", None),
                        ("metrics.valid", False), ("metrics.stl_facets", 1),
                        ("metrics.stl_relative_error", 0.5), ("metrics.step_centroid", [0]*3)):
        changed = deepcopy(proof)
        node = changed
        for part in path.split(".")[:-1]:
            node = node[part]
        node[path.split(".")[-1]] = value
        altered = archive_data(dumps(doc), editor.product, changed)
        try:
            check_bundle(altered, features_only=True)
        except ValueError:
            continue
        raise AssertionError("Accepted a changed claim " + path)
    latest = editor.timeline
    command(editor.tools["undo"])
    assert editor.timeline.current["fields"]["seat_length"]["mm"] == 70
    command(editor.tools["redo"])
    assert editor.timeline == latest
    file_action("rc2", "for-rc3.json")
    assert (out / "for-rc3.json").read_bytes() == latest.rc3_copy()
    assert editor.timeline == latest and History.unpack(state_file.read_bytes()) == latest
    file_action("save", "center.json")
    command(editor.tools["plate"])
    file_action("load", "center.json")
    assert editor.timeline == latest and (out / "nest.json").read_bytes() == nest
    select(4)
    QTest.keyClick(editor.counts[0], Qt.Key_Up)
    preview(True)
    expanded = editor.timeline
    assert editor.product.metrics["step_bore_count"] == 8
    file_action("zip", "nest-eight.zip")
    select(4)
    QTest.keyClick(editor.counts[1], Qt.Key_Up)
    command(editor.build)
    assert "mount__r2c2" in editor.notice.text() and "lift" in editor.notice.text()
    assert editor.timeline == expanded and not editor.preview
    assert History.unpack(state_file.read_bytes()) == expanded
    click(editor.cancel)
    command(editor.tools["undo"])
    assert editor.timeline.current == latest.current and editor.product.metrics["bore_count"] == 6
    file_action("save", "nest-redo.json")
    command(editor.tools["plate"])
    file_action("load", "nest-redo.json")
    command(editor.tools["redo"])
    assert editor.timeline == expanded and editor.product.metrics["bore_count"] == 8
    select(5)
    assert editor.grab().save(str(out / "nest-eight.png"))
    command(editor.tools["undo"])
    print("PASS six to eight bores, 3x3 conflict, persisted redo and receipt checks", flush=True)
    select(5)
    click(editor.margin_buttons["x"])
    preview(True)
    assert editor.timeline.current["fields"]["lift_x"]["mm"] == 57
    assert editor.timeline.current["fields"]["lift_y"] == {"layout": "center"}
    command(editor.tools["undo"])
    assert editor.timeline.current == latest.current
    file_action("save", "center-undo.json")
    print("PASS centered axes, resize conflicts, copies, freeze and undo", flush=True)
    # The old move-first pose intersects datum. Resizing first exceeds the plate.
    prior = (out / "nest-redo.json").read_bytes()
    file_action("load", "nest-redo.json")
    command(editor.tools["redo"])
    start_fit = editor.timeline

    def fit_preview(x, y, length, width):
        select(2)
        assert not editor.follow.isChecked()
        for name, value in dict(x=x, y=y, length=length, width=width).items():
            field = editor.inputs["seat_" + name][0]
            editor.scroll.ensureWidgetVisible(field)
            type_into(field, value)
        editor.scroll.ensureWidgetVisible(editor.follow)
        QTest.mouseClick(editor.follow, Qt.LeftButton, pos=QPoint(8, editor.follow.height() // 2))
        assert editor.follow.isChecked()
        started = time.perf_counter()
        command(editor.build)
        print("FIT", round(time.perf_counter() - started, 3), editor.notice.text(), flush=True)
        assert editor.timeline == History.unpack(state_file.read_bytes())

    fit_preview("52.001", "8", "74", "72")
    assert "datum" in editor.notice.text() and not editor.preview
    assert editor.timeline == start_fit
    click(editor.cancel)
    for keep in (False, True):
        fit_preview("4.8 cm", "8", "74", "72")
        assert editor.preview and "(48, 8)" in editor.notice.text(), editor.notice.text()
        assert editor.timeline == start_fit and not editor.tools["zip"].isEnabled()
        if keep:
            assert editor.grab().save(str(out / "fit.png"))
        click(editor.commit if keep else editor.cancel)
        if not keep:
            assert editor.timeline == start_fit
    fitted = editor.timeline
    assert fitted.cursor == start_fit.cursor + 1 and editor.product.metrics["step_bore_count"] == 8
    file_action("zip", "fit.zip")
    fit_preview("42", "12", "80", "60")
    assert editor.preview, editor.notice.text()
    click(editor.commit)
    refit = editor.timeline
    file_action("zip", "refit.zip")
    command(editor.tools["undo"])
    assert editor.timeline.current == fitted.current
    command(editor.tools["undo"])
    assert editor.timeline.current == start_fit.current
    file_action("save", "fit-redo.json")
    command(editor.tools["plate"])
    file_action("load", "fit-redo.json")
    command(editor.tools["redo"])
    assert editor.timeline.current == fitted.current
    command(editor.tools["redo"])
    assert editor.timeline == refit == History.unpack(state_file.read_bytes())
    assert (out / "nest-redo.json").read_bytes() == prior
    file_action("save", "refit.json")
    print("PASS atomic pocket fitting, conflict, cancel and saved two-step redo", flush=True)
    # Replace the seat under the same eight-hole drill pattern.
    prior = (out / "nest-redo.json").read_bytes()
    file_action("load", "nest-redo.json")
    command(editor.tools["redo"])
    original_seat = editor.timeline
    assert editor.product.metrics["step_bore_count"] == 8
    select(3)
    click(editor.remove)
    assert "mount" in editor.notice.text() and "lift" in editor.notice.text()
    assert not editor.preview and editor.timeline == original_seat
    for keep in (False, True):
        select(3)
        command(editor.release)
        assert editor.preview and "4 → 10 mm" in editor.notice.text(), editor.notice.text()
        assert History.unpack(state_file.read_bytes()) == original_seat
        print("TRANSFER", editor.notice.text(), flush=True)
        if keep:
            assert editor.grab().save(str(out / "transfer.png"))
        click(editor.commit if keep else editor.cancel)
        if not keep:
            assert editor.timeline == original_seat
    flat = editor.timeline
    assert flat.cursor == original_seat.cursor + 1
    file_action("zip", "through.zip")
    command(editor.tools["undo"])
    assert editor.timeline.current == original_seat.current
    command(editor.tools["redo"])
    assert editor.timeline == flat
    click(editor.adds[0])
    assert not editor.adopt.isChecked()
    for key, value in dict(x="8", y="16", length="60", width="64", depth="4").items():
        editor.scroll.ensureWidgetVisible(editor.inputs[key][0])
        type_into(editor.inputs[key][0], value)
    command(editor.build)
    assert not editor.preview and editor.timeline == flat
    editor.scroll.ensureWidgetVisible(editor.adopt)
    QTest.mouseClick(editor.adopt, Qt.LeftButton, pos=QPoint(8, editor.adopt.height() // 2))
    assert editor.adopt.isChecked()
    command(editor.build)
    assert not editor.preview and "4/6" in editor.notice.text(), editor.notice.text()
    assert editor.timeline == flat == History.unpack(state_file.read_bytes())
    print("PARTIAL", editor.notice.text(), flush=True)
    type_into(editor.inputs["length"][0], "9.8 cm")
    command(editor.build)
    assert editor.preview and "10 → 6 mm" in editor.notice.text(), editor.notice.text()
    print("TRANSFER", editor.notice.text(), flush=True)
    click(editor.commit)
    replacement = editor.timeline
    assert replacement.cursor == flat.cursor + 1 and editor.product.metrics["bore_count"] == 8
    file_action("zip", "reseated.zip")
    select(3)
    type_into(editor.inputs["cut1_depth"][0], "7")
    preview(True)
    deep = editor.timeline
    file_action("zip", "deep.zip")
    command(editor.tools["undo"])
    assert editor.timeline.current == replacement.current
    file_action("save", "transfer-redo.json")
    command(editor.tools["plate"])
    file_action("load", "transfer-redo.json")
    command(editor.tools["redo"])
    assert editor.timeline == deep == History.unpack(state_file.read_bytes())
    assert (out / "nest-redo.json").read_bytes() == prior
    file_action("save", "transfer-final.json")
    print("PASS pocket release, adopt, depth change and history replay", flush=True)
    # Removing the well removes its wall field, but two formulas still use thickness.
    command(editor.tools["case"])
    select(3)
    command(editor.release)
    assert editor.preview, editor.notice.text()
    click(editor.commit)
    released = editor.timeline
    select(1)
    thickness = editor.inputs["driver.thickness"][0]
    editor.scroll.ensureWidgetVisible(thickness)
    type_into(thickness, "=height")
    command(editor.build)
    assert not editor.preview and "thickness" in editor.notice.text(), editor.notice.text()
    assert editor.timeline == released == History.unpack(state_file.read_bytes())
    print("CYCLE", editor.notice.text(), flush=True)
    type_into(thickness, "0.4 cm")
    preview(True)
    driven = editor.timeline
    params = driven.current["driver"]["params"]
    assert params["height"] == 50 and params["offset"] == 16 and params["thickness"] == 4
    assert editor.product.metrics["step_bore_count"] == 4
    file_action("zip", "driven-flat.zip")
    command(editor.tools["undo"])
    assert editor.timeline.current == released.current
    command(editor.tools["redo"])
    assert editor.timeline == driven == History.unpack(state_file.read_bytes())
    select(2)
    assert float(editor.inputs["driver.thickness"][0].text()) == 4
    file_action("save", "driven-flat.json")
    print("PASS indirect thickness, height, hole offsets, cycle rejection and replay", flush=True)
    compare_session()
    edge_session()
    wall_session()
    diameter_session()
    link_session()
    taper_session()
    outline_session()
    bench_session()
    jaws_session()
    transfer_session()
    dimensions_session()
    ports_session()
    routing_session()
    backup_session([out / name for name in ("row-transfer-final.json", "bound.json",
                                            "desk-final.json", "route-final.json")])
    cable_session()
    editor.reject()
    assert window.timeline == before and not window.runner.busy
finally:
    window.runner.close()
    window.close()
