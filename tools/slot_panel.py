"""Top-view editor for the slot bridge experiment, no production session or recovery writes."""
from pathlib import Path
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QComboBox, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QPushButton, QVBoxLayout, QWidget)
from forge.outline_editor import Plan
from forge.theme import prepare_fonts
from tools.slot_bridge import A, B, Bridge, Edit, atomic_write, history, read_limited


class Panel(QWidget):
    def __init__(self, state, target):
        super().__init__()
        self.setWindowTitle("Slot bridge · 实验副本")
        self.target = target
        self.state = state
        self.edges = QListWidget(self)
        self.edges.hide()
        self.errors = ()
        self.points = state.plan()[0]["ops"][0]["points"][:-1]
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("v15 只读 · Source locked     |     E2 → A     E4 → B"))
        self.canvas = Plan(self)
        self.canvas.setAttribute(Qt.WA_TransparentForMouseEvents)
        layout.addWidget(self.canvas)
        self.mode = QComboBox()
        self.mode.addItems(["单槽 / A only", "镜像 / B ← A", "解除联动 / independent B"])
        self.right, self.left = QLineEdit(), QLineEdit()
        form = QFormLayout()
        layout.addLayout(form)
        for label, control in (("B", self.mode), ("A · 右内偏 mm", self.right), ("B · 左内偏 mm", self.left)):
            form.addRow(label, control)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setMinimumHeight(44)
        self.notice.setTextFormat(Qt.PlainText)
        layout.addWidget(self.notice)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        for key, label, action in (("review", "预览", self.check), ("keep", "保留", self.commit),
                                   ("cancel", "取消", self.reset), ("undo", "撤销", lambda: self.move(-1)),
                                   ("redo", "重做", lambda: self.move(1)), ("save", "另存变更", self.write)):
            button = QPushButton(label)
            button.clicked.connect(action)
            setattr(self, key, button)
            bar.addWidget(button)
        self.right.textChanged.connect(self.invalidate)
        self.left.textChanged.connect(self.invalidate)
        self.mode.currentIndexChanged.connect(self.invalidate)
        self.reset()

    def display(self, state):
        plan, axes = state.plan()
        ports = {op["id"]: [*op["origin"][:2], 2*op["radius"]] for op in plan["ops"] if op["shape"] == "cylinder"}
        self.candidate = dict(plan=plan, ports={"x_y_d_mm": ports},
                              routing={"xyz_lwd_mm": {*axes, "cable_window"}})
        self.canvas.update()
        return "    ".join(f"{key} X={line.x:g}" for key, line in axes.items())

    def invalidate(self):
        self.pending = None
        for button in self.save, self.keep, self.undo, self.redo:
            button.setEnabled(False)
        self.left.setEnabled(self.mode.currentIndex() == 2)
        if not self.left.isEnabled():
            self.left.blockSignals(True)
            self.left.setText(self.right.text() if self.mode.currentIndex() else "")
            self.left.blockSignals(False)
        if hasattr(self, 'saved_view'):
            self.candidate = self.saved_view
            self.canvas.update()
        self.notice.setText("图为当前版本 · Preview or cancel")

    def reset(self):
        row = self.state.rows[self.state.cursor]
        self.mode.setCurrentIndex(0 if row.companion is None else 1 if row.companion == "mirror" else 2)
        self.right.setText(row.tie_channel)
        if self.mode.currentIndex() == 2:
            self.left.setText(row.companion)
        self.invalidate()
        self.undo.setEnabled(self.state.cursor > 0)
        self.redo.setEnabled(self.state.cursor+1 < len(self.state.rows))
        self.save.setEnabled(True)
        self.notice.setText("当前 · "+self.display(self.state))
        self.saved_view = self.candidate

    def check(self):
        self.invalidate()
        try:
            companion = (None, "mirror", self.left.text().strip())[self.mode.currentIndex()]
            if self.mode.currentIndex() == 2 and companion == "mirror":
                raise ValueError("Independent B requires an offset")
            self.pending = self.state.preview(Edit(self.right.text().strip(), companion))
            self.notice.setText("预览 · "+self.display(self.pending))
            self.keep.setEnabled(self.pending != self.state)
        except ValueError as exc:
            self.notice.setText("拒绝 · "+str(exc))

    def commit(self):
        self.state = self.pending
        self.reset()

    def move(self, delta):
        self.state = self.state.move(delta)
        self.reset()

    def write(self):
        try:
            atomic_write(self.target, self.state.pack())
        except OSError:
            self.notice.setText("未写入 · Choose a new destination")
            return
        self.notice.setText("仅保存变更 · Keep the original JSON too")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("new_file", type=Path)
    parser.add_argument("--edits", type=Path)
    args = parser.parse_args()
    session = Bridge.open(read_limited(args.source, history.LIMIT),
                          read_limited(args.edits, 16384) if args.edits else None)
    app = QApplication([])
    prepare_fonts(app)
    panel = Panel(session, args.new_file)
    panel.show()
    sys.exit(app.exec())
