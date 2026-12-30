"""Experimental slot editor. Explicit fork or resume only, no desktop app profile."""
from pathlib import Path
import sys

from PySide6.QtCore import Qt, QProcess
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QPushButton, QVBoxLayout, QWidget)
from forge.catalog import length_mm
from forge.outline_editor import Plan
from forge.projects import atomic_write, read_limited, sha
from forge.theme import prepare_fonts
from tools.slot_receipt import MAX
from tools.slot_workspace import A, B, Draft, Journal, Work, LEFT, RIGHT, MODES, MIRROR, changes


class Studio(QWidget):
    def __init__(self, journal):
        super().__init__()
        self.journal = journal
        self.verified = {}
        self.worker = self.pending = None
        self.setWindowTitle("Forge   /   双槽实验室   ·   Tray workspace")
        self.resize(900, 520)
        self.edges = QListWidget(self)
        self.edges.hide()
        self.errors = ()
        self.points = journal.state.solved()[0]["ops"][0]["points"][:-1]
        self.setStyleSheet("""
            QWidget { background:#f6f8f8; color:#193540 }
            QPushButton, QLineEdit, QComboBox { background:white; padding:7px; border:1px solid #b7c9cd; border-radius:4px }
            QPushButton:disabled,QLineEdit:disabled { background:#ecf0f0; color:#6c8388 }
            QPushButton:enabled:hover { border-color:#167872 }
            QPushButton#keep:enabled { color:white; background:#006d68 }
        """)
        root = QVBoxLayout(self)
        root.addWidget(QLabel("FORGE    /    TRAY LAB      ·      原档只读   /   Source locked"))
        columns = QHBoxLayout()
        root.addLayout(columns, 1)
        self.canvas = Plan(self)
        self.canvas.setAttribute(Qt.WA_TransparentForMouseEvents)
        columns.addWidget(self.canvas, 3)
        controls = QVBoxLayout()
        columns.addLayout(controls, 2)
        self.revision = QLabel()
        controls.addWidget(self.revision)
        form = QFormLayout()
        controls.addLayout(form)
        self.mode = QComboBox()
        self.mode.addItems(["无副槽 / A only", "跟随 A / Mirror", "左边 / Left E4", "右边 / Right E2"])
        self.right, self.offset, self.depth = QLineEdit(), QLineEdit(), QLineEdit()
        for field in (self.right, self.offset, self.depth):
            field.setMaxLength(32)
            field.textChanged.connect(self.invalidate)
        for label, field in (("A · 右内偏", self.right), ("B · 基准", self.mode),
                             ("B · 内偏", self.offset), ("B · 深度", self.depth)):
            form.addRow(label, field)
        controls.addWidget(QLabel("mm     ·     Y 108    R5    L60    ±35.5°"))
        self.impact = QLabel()
        self.impact.setTextFormat(Qt.PlainText)
        self.impact.setWordWrap(True)
        self.impact.setMinimumHeight(85)
        controls.addWidget(self.impact)
        controls.addStretch()
        for group in ((("preview", "预览", self.review), ("keep", "保留", self.commit),
                       ("cancel", "取消", self.reset)),
                      (("undo", "撤销", lambda: self.move(-1)), ("redo", "重做", lambda: self.move(1)),
                       ("save", "独立另存", self.save_copy)),
                      (("export", "重建并导出 ZIP", self.generate), ("check", "核验已有 ZIP", self.verify))):
            row = QHBoxLayout()
            controls.addLayout(row)
            for key, text, action in group:
                button = QPushButton(text)
                button.setObjectName(key)
                button.clicked.connect(action)
                setattr(self, key, button)
                row.addWidget(button)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setMinimumHeight(42)
        self.notice.setTextFormat(Qt.PlainText)
        root.addWidget(self.notice)
        self.mode.currentIndexChanged.connect(self.rebind)
        self.reset()

    def display(self, solved):
        plan, slots = solved
        ports = {op["id"]: [*op["origin"][:2], 2*op["radius"]]
                 for op in plan["ops"] if op["shape"] == "cylinder"}
        self.candidate = dict(plan=plan, ports={"x_y_d_mm": ports},
                              routing={"xyz_lwd_mm": {*slots, "cable_window"}})
        self.canvas.update()

    def status(self):
        state = self.journal.state
        key = state.fingerprint()
        badge = "待核验 / Unverified"
        if key in self.verified:
            path, digest = self.verified[key]
            try:
                if sha(read_limited(path, MAX)) == digest:
                    badge = "本次已核验 / Verified"
            except (OSError, ValueError):
                pass
        self.revision.setText(f"{state.cursor+1} / {len(state.rows)}    {key[:9]}    {badge}")

    def reset(self):
        self.pending = None
        state = self.journal.state
        self.active = state.solved()
        row = state.current
        self.loading = True
        self.binding = row.binding
        self.mode.setCurrentIndex(MODES.index(row.binding))
        self.right.setText(row.right)
        self.offset.setText(row.inset or (row.right if row.binding == MIRROR else ""))
        self.depth.setText(row.depth or ("6" if row.binding == MIRROR else ""))
        self.loading = False
        self.invalidate()
        self.cancel.setEnabled(False)
        self.preview.setEnabled(not self.journal.warning)
        self.undo.setEnabled(state.cursor > 0 and not self.journal.warning)
        self.redo.setEnabled(state.cursor+1 < len(state.rows) and not self.journal.warning)
        self.save.setEnabled(True)
        self.check.setEnabled(not self.journal.warning)
        self.export.setEnabled(not self.journal.warning)
        self.mode.setEnabled(not self.journal.warning)
        self.right.setEnabled(not self.journal.warning)
        self.impact.setText(self.describe(self.active[1]))
        self.status()
        self.notice.setText("恢复到上一份有效记录，请独立另存后在新目录继续。 / Recovered previous. Save a copy."
                            if self.journal.warning else "已保留状态 · 预览不会写入恢复目录 / Preview stays in memory.")

    def invalidate(self):
        if getattr(self, "loading", True):
            return
        self.pending = None
        if self.binding == MIRROR:
            self.offset.blockSignals(True)
            self.offset.setText(self.right.text())
            self.offset.blockSignals(False)
        for field in self.offset, self.depth:
            field.setEnabled(self.binding in (LEFT, RIGHT) and not self.journal.warning)
        for button in self.keep, self.undo, self.redo, self.save, self.export, self.check:
            button.setEnabled(False)
        self.cancel.setEnabled(True)
        self.display(self.active)
        self.impact.setText("当前图为已保留版本 / Confirmed view")
        self.notice.setText("请选择预览或取消 / Preview or cancel")

    def rebind(self):
        if self.loading:
            return
        old, self.binding = self.binding, MODES[self.mode.currentIndex()]
        self.loading = True
        if self.binding == "off":
            self.offset.clear()
            self.depth.clear()
        elif self.binding == MIRROR or old == "off":
            self.offset.setText(self.right.text())
            self.depth.setText("6")
        if self.binding in (LEFT, RIGHT) and (old == RIGHT) != (self.binding == RIGHT):
            try:
                self.offset.setText(format(200-length_mm(self.offset.text()), ".15g"))
            except ValueError:
                self.offset.clear()
        self.loading = False
        self.invalidate()

    def describe(self, slots):
        flags = changes(self.active[1], slots)
        names = dict(added="新增", removed="移除", driver="引用", geometry="几何", expression="输入")
        lines = []
        for key in flags:
            title = "A" if key == A else "B"
            if key in slots:
                d, g = slots[key]["driver"], slots[key]["geometry"]
                edge = "镜像 A" if d["source"] else ("E2" if d["side"] == RIGHT else "E4")
                title += f"  {edge}   X {g['x']:g}   深 {g['depth']:g}"
            if flags[key]:
                title += "   · "+" + ".join(names[v] for v in flags[key])
                if flags[key] == ["driver"]:
                    title += " / Link only"
            lines.append(title)
        return "\n".join(lines)

    def review(self):
        self.invalidate()
        independent = self.binding in (LEFT, RIGHT)
        row = Draft(self.right.text().strip(), self.binding,
                    self.offset.text().strip() if independent else None,
                    self.depth.text().strip() if independent else None)
        try:
            proposal = self.journal.state.preview(row)
            solved = proposal.solved()
        except ValueError as exc:
            self.notice.setText("拒绝 / Rejected · "+str(exc))
            return
        self.pending = proposal
        self.display(solved)
        self.impact.setText(self.describe(solved[1]))
        self.keep.setEnabled(proposal != self.journal.state)
        self.notice.setText("顶视预览 · 改引用也需要新收据 / Plan preview. A new link requires a new receipt.")

    def accept_state(self, state):
        try:
            self.journal.advance(state)
        except (OSError, ValueError):
            self.notice.setText("未提交，原状态保留。请取消并另存。 / Checkpoint conflict or write failure.")
            return
        self.reset()

    def commit(self):
        self.accept_state(self.pending)

    def move(self, delta):
        self.accept_state(self.journal.state.move(delta))

    def choose(self, name, opening=False):
        pick = QFileDialog.getOpenFileName if opening else QFileDialog.getSaveFileName
        filename, _ = pick(self, "Choose file" if opening else "仅新文件 / New file only", name)
        return Path(filename) if filename else None

    def save_copy(self):
        path = self.choose("tray.lab.json")
        if path:
            try:
                atomic_write(path, self.journal.state.pack())
                self.notice.setText("已独立另存完整历史 / Full history saved")
            except (OSError, ValueError):
                self.notice.setText("未保存，请使用新文件名 / Save failed. Choose a new name.")

    def generate(self):
        self.run(False)

    def verify(self):
        self.run(True)

    def run(self, check):
        path = self.choose("" if check else "tray.zip", check)
        if not path:
            return
        journal = self.journal
        key = journal.state.fingerprint()
        snapshot = journal.folder/f"{journal.sequence:06}.work"
        worker = self.worker = QProcess(self)
        worker.setProcessChannelMode(QProcess.MergedChannels)
        self.setEnabled(False)
        self.notice.setText("正在核验 · STEP / STL / 引用关系…")
        def finish(code):
            if self.worker is not worker:
                return
            self.worker = None
            self.setEnabled(True)
            self.notice.setText("未通过 · 请核对修订、文件名或构建环境 / Verification failed")
            try:
                marker = f"SLOT_OK {key} {sha(read_limited(path, MAX))}".encode() if code == 0 else None
                if marker and marker in bytes(worker.readAllStandardOutput()).splitlines():
                    self.verified[key] = (path, marker.split()[-1].decode())
                    self.notice.setText("本修订已核验 / Verified for this revision")
            except (ValueError, OSError):
                pass
            self.status()
            worker.deleteLater()
        worker.finished.connect(finish)
        worker.errorOccurred.connect(lambda error: finish(1) if error == QProcess.FailedToStart else None)
        worker.start(sys.executable, ["-I", "-B", str(Path(__file__).with_name("slot_receipt.py").resolve()),
                                     str(snapshot.resolve()), str(path.absolute()), "--expect", key]
                     + (["--check"] if check else []))

    def closeEvent(self, event):
        if self.worker:
            event.ignore()
        else:
            event.accept()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--from-file", type=Path, help="Fork this synthetic source into a fresh folder")
    parser.add_argument("--edits", type=Path)
    args = parser.parse_args()
    if args.edits and not args.from_file:
        parser.error("Provide --from-file with --edits")
    try:
        session = (Journal.start(args.folder, Work.load(args.from_file, args.edits))
                   if args.from_file else Journal.resume(args.folder))
    except (OSError, ValueError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "Use a fresh folder or valid input")
    app = QApplication([])
    prepare_fonts(app)
    editor = Studio(session)
    editor.show()
    sys.exit(app.exec())
