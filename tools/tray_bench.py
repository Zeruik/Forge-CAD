"""Experimental top view. Does not open or write Forge documents."""
from dataclasses import asdict, replace
import json
from pathlib import Path
import sys

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QCheckBox, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QVBoxLayout, QWidget)

from forge.theme import prepare_fonts
from tools.tray_pair import Mirror, Recess, Tray, build, ends

FORMAT = "experiment.stationery/1"


def encode(items, cursor):
    return json.dumps(dict(format=FORMAT, cursor=cursor, revisions=[asdict(t) for t in items]),
                      allow_nan=False, sort_keys=True).encode()


def decode(data):
    raw = json.loads(data)
    if raw.get("format") != FORMAT or not 1 <= len(raw["revisions"]) <= 64:
        raise ValueError("Only tray experiment files are accepted")
    items = []
    for row in raw["revisions"]:
        b = row["pencil"]
        item = Tray(row["width"], Recess(**row["pen"]), Mirror(**b) if "source" in b else Recess(**b))
        item.solve()
        if item.pen.side != "right" or item.detach().pencil.side != "left":
            raise ValueError("This bench requires right and left inset references")
        items.append(item)
    index = raw["cursor"]
    if type(index) is not int or not 0 <= index < len(items) or encode(items, index) != data:
        raise ValueError("Incomplete or modified experiment file")
    return items, index


class Plan(QWidget):
    def paintEvent(self, event):
        preview = self.parent().preview
        item = preview or self.parent().current
        slots, _ = item.solve()
        scale = min((self.width()-24)/item.width, (self.height()-24)/120)
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.translate((self.width()-item.width*scale)/2, self.height()/2+60*scale)
            painter.scale(scale, -scale)
            painter.fillRect(QRectF(0, 0, item.width, 120), QColor("#dae6ed"))
            if isinstance(item.pencil, Mirror):
                painter.setPen(QPen(QColor("#668699"), .5, Qt.DashLine))
                painter.drawLine(QPointF(item.width/2, 0), QPointF(item.width/2, 120))
            for key, (cut, spine) in slots.items():
                color = "#006e72" if key == "pen" else "#b14c16"
                pen = QPen(QColor(color))
                pen.setWidthF(2*cut.radius)
                pen.setCapStyle(Qt.RoundCap)
                painter.setPen(pen)
                painter.drawLine(*(QPointF(*p) for p in ends(spine)))


class Bench(QWidget):
    def __init__(self, out, data=None):
        super().__init__()
        prepare_fonts(QApplication.instance())
        self.setStyleSheet("QWidget { background: #fafbfb; color:#173641 } QLineEdit { padding:4px; background:white }"
                           "QPushButton { padding:6px 12px; background:#006e72; color:white; border-radius:4px }"
                           "QPushButton:disabled, QLineEdit:disabled { color:#58676a; background:#e4eaeb }")
        self.items, self.index = decode(data) if data else ([Tray()], 0)
        self.out = out
        self.preview = None
        self.setWindowTitle("Forge lab · 双槽文具托盘 / Tray experiment")
        layout = QVBoxLayout(self)
        self.plan = Plan(self)
        self.plan.setMinimumSize(460, 260)
        layout.addWidget(QLabel("双槽文具托盘   /   TRAY LAB     ·     120 × 24 mm     ·     顶视预览"))
        layout.addWidget(self.plan)
        self.link = QCheckBox("橙槽镜像青槽 · Mirror across X = W/2")
        layout.addWidget(self.link)
        form = QFormLayout()
        layout.addLayout(form)
        self.fields = {}
        for key, label in (("width", "托盘宽 W"), ("pen", "青 · 右侧内偏 / right inset"),
                           ("pencil", "橙 · 左侧内偏 / left inset")):
            field = QLineEdit()
            field.setMaxLength(12)
            self.fields[key] = field
            form.addRow(label+" (mm)", field)
            field.textChanged.connect(self.invalidate)
        self.link.toggled.connect(self.toggle)
        self.notice = QLabel()
        layout.addWidget(self.notice)
        row = QHBoxLayout()
        layout.addLayout(row)
        for key, text in (("review", "预览"), ("keep", "保留"), ("cancel", "取消"),
                          ("undo", "撤销"), ("redo", "重做"), ("save", "另存快照")):
            button = QPushButton(text)
            row.addWidget(button)
            setattr(self, key, button)
        self.review.clicked.connect(self.check)
        self.keep.clicked.connect(self.commit)
        self.undo.clicked.connect(lambda: self.show_item(self.index-1))
        self.redo.clicked.connect(lambda: self.show_item(self.index+1))
        self.cancel.clicked.connect(lambda: self.show_item(self.index))
        self.save.clicked.connect(self.snapshot)
        self.show_item(self.index)

    @property
    def current(self):
        return self.items[self.index]

    def invalidate(self):
        self.preview = None
        if self.link.isChecked():
            self.fields["pencil"].blockSignals(True)
            self.fields["pencil"].setText(self.fields["pen"].text())
            self.fields["pencil"].blockSignals(False)
        self.keep.setEnabled(False)
        self.undo.setEnabled(False)
        self.redo.setEnabled(False)
        self.save.setEnabled(False)
        self.notice.setText("图为已保留版本 · Preview or cancel changes")
        self.plan.update()

    def toggle(self, linked):
        self.fields["pencil"].setEnabled(not linked)
        if not linked and isinstance(self.current.pencil, Mirror):
            self.fields["pencil"].setText(self.fields["pen"].text())
        self.invalidate()

    def show_item(self, index):
        self.index = index
        item = self.current
        self.link.setChecked(isinstance(item.pencil, Mirror))
        for key, value in zip(self.fields, (item.width, item.pen.inset, item.detach().pencil.inset)):
            self.fields[key].setText(str(value))
        self.toggle(self.link.isChecked())
        self.undo.setEnabled(index > 0)
        self.redo.setEnabled(index+1 < len(self.items))
        self.save.setEnabled(True)
        self.notice.setText(f"已保留 · {index+1}/{len(self.items)}")

    def check(self):
        self.invalidate()
        try:
            width = float(self.fields["width"].text())
            pen = replace(self.current.pen, inset=float(self.fields["pen"].text()))
            pencil = Mirror() if self.link.isChecked() else replace(
                self.current.detach().pencil, inset=float(self.fields["pencil"].text()))
            candidate = Tray(width, pen, pencil)
            slots, gap = candidate.solve()
        except ValueError as exc:
            self.notice.setText("拒绝 · "+str(exc))
            return
        self.preview = candidate
        self.notice.setText(f"预览 · X {slots['pen'][1].x:g} / {slots['pencil'][1].x:g} · 净距 {gap:.3f} mm")
        self.keep.setEnabled(candidate != self.current and self.index < 63)
        if self.index == 63:
            self.notice.setText('已达 64 个修订 · Undo or save a snapshot')
        self.plan.update()

    def commit(self):
        self.items[self.index+1:] = [self.preview]
        self.show_item(self.index+1)

    def snapshot(self):
        data = encode(self.items, self.index)
        try:
            with self.out.open("xb") as stream:
                stream.write(data)
        except OSError:
            self.notice.setText("未保存 · Choose a fresh output on launch")
            return
        self.notice.setText("已另存 · Experiment JSON only")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="Fresh snapshot path or export directory")
    parser.add_argument("--open", type=Path)
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    data = None
    if args.open:
        with args.open.open("rb") as stream:
            data = stream.read(131073)
        if not data or len(data) > 131072:
            parser.error("Invalid experiment file size")
    if args.export:
        if not data:
            parser.error("--export needs --open")
        history, cursor = decode(data)
        stl, step, report = build(history[cursor])
        args.out.mkdir(exist_ok=False)
        for name, payload in (("tray.stl", stl), ("tray.step", step)):
            with (args.out / name).open("xb") as stream:
                stream.write(payload)
        print(json.dumps(report))
    else:
        app = QApplication([])
        bench = Bench(args.out, data)
        bench.show()
        sys.exit(app.exec())
