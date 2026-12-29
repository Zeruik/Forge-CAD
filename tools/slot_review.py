"""Read-only inspection of the pinned synthetic tray. No Forge session, lock or recovery."""
from dataclasses import dataclass
from pathlib import Path

from forge.projects import atomic_write, decode, encode, read_limited, sha
from tools.slot_bridge import A, B, Bridge, history

COPY = "lab.slot-copy/1"
LIMIT = 3 * (history.LIMIT + 16384)


@dataclass(frozen=True)
class Review:
    source: bytes
    edits: bytes | None
    graph: Bridge

    @classmethod
    def load(cls, path, changes=None):
        data = read_limited(path, LIMIT)
        raw = decode(data, LIMIT)
        if raw.get("format") == COPY:
            if changes is not None or not isinstance(raw.get("source"), str):
                raise ValueError("A copy already contains its overlay")
            if raw.get("edits") is not None and not isinstance(raw["edits"], str):
                raise ValueError("Invalid embedded edits")
            source = raw["source"].encode("utf8")
            edits = None if raw.get("edits") is None else raw["edits"].encode("utf8")
            result = cls(source, edits, Bridge.open(source, edits))
            if result.copy_bytes() != data:
                raise ValueError("Invalid copy or checksum")
            return result
        edits = None if changes is None else read_limited(changes, 16384)
        return cls(data, edits, Bridge.open(data, edits))

    def copy_bytes(self):
        body = dict(format=COPY, source=self.source.decode("utf8"),
                    edits=self.edits.decode("utf8") if self.edits is not None else None)
        return encode(dict(body, sha256=sha(encode(body))))

    def save_new(self, destination):
        data = self.copy_bytes()
        if len(data) > LIMIT:
            raise ValueError("Copy too large")
        atomic_write(destination, data)

    def view(self, index):
        if type(index) is not int or not 0 <= index < len(self.graph.rows):
            raise ValueError("Unknown overlay revision")
        row = self.graph.rows[index]
        plan, axes = self.graph.plan(row)
        drivers = {A: "right-inset", B: "mirror-A" if row.companion == "mirror" else "left-inset"}
        slots = {}
        for key, line in axes.items():
            op, = [item for item in plan["ops"] if item["id"] == key]
            length, width, height = op["size"]
            slots[key] = dict(driver=drivers[key], follows=A if drivers[key] == "mirror-A" else None,
                              geometry=dict(x=line.x, y=line.y, angle=line.slope, length=length,
                                            radius=width/2, depth=height-1))
        return plan, slots

    def compare(self, before, after):
        _, left = self.view(before)
        _, right = self.view(after)
        return dict(format="lab.slot-impact/1", source=sha(self.source),
                    edits=sha(self.edits) if self.edits is not None else None,
                    cursor=self.graph.cursor, before=before, after=after, rows=delta(left, right))


def delta(left, right):
    rows = []
    for key in (A, B):
        if key not in left and key not in right:
            continue
        a, b = left.get(key), right.get(key)
        if not a or not b:
            flags = ["added" if b else "removed"]
        else:
            flags = [label for field, label in (("driver", "reference"), ("geometry", "geometry"))
                     if a[field] != b[field]]
        rows.append(dict(id=key, changes=flags, before=a, after=b))
    return rows


def window(review):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel,
                                   QListWidget, QVBoxLayout, QWidget)
    from forge.outline_editor import Plan

    from functools import lru_cache
    # Scope the cache to this immutable dialog, never to another source.
    view = lru_cache(maxsize=32)(review.view)

    class Picture(QWidget):
        def __init__(self):
            super().__init__()
            self.edges = QListWidget(self)
            self.edges.hide()
            self.errors = ()
            layout = QVBoxLayout(self)
            self.title = QLabel()
            layout.addWidget(self.title)
            self.canvas = Plan(self)
            self.canvas.setAttribute(Qt.WA_TransparentForMouseEvents)
            layout.addWidget(self.canvas)

        def show_row(self, index, title):
            plan, slots = view(index)
            self.title.setText(title)
            self.points = plan["ops"][0]["points"][:-1]
            ports = {op["id"]: [*op["origin"][:2], 2*op["radius"]]
                     for op in plan["ops"] if op["shape"] == "cylinder"}
            self.candidate = dict(plan=plan, ports={"x_y_d_mm": ports},
                                  routing={"xyz_lwd_mm": {*slots, "cable_window"}})
            self.canvas.update()

    dialog = QDialog()
    dialog.setWindowTitle("只读 · Slot review")
    dialog.resize(890, 530)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("只读   /   READ ONLY     ·     v15     ·     "+sha(review.source)[:12]))
    dialog.dimensions = QLabel()
    layout.addWidget(dialog.dimensions)
    dialog.selector = QComboBox()
    cursor = review.graph.cursor
    for i in range(len(review.graph.rows)):
        label = "原件 / Source" if not i else f"变更 / Edit {i}"
        if i == cursor:
            label += "   · 当前 / Active"
        elif i > cursor:
            label += "   · 重做记录 / Redo"
        dialog.selector.addItem(label)
    dialog.selector.setCurrentIndex(cursor)
    layout.addWidget(dialog.selector)
    dialog.previous = QCheckBox("与上一修订比较 / Compare with previous")
    layout.addWidget(dialog.previous)
    pair = QHBoxLayout()
    layout.addLayout(pair)
    left, right = Picture(), Picture()
    pair.addWidget(left)
    pair.addWidget(right)
    dialog.detail = QLabel()
    dialog.detail.setTextFormat(Qt.PlainText)
    dialog.detail.setMinimumHeight(62)
    layout.addWidget(dialog.detail)

    def refresh():
        end = dialog.selector.currentIndex()
        dialog.previous.setEnabled(end > 0)
        start = end-1 if end and dialog.previous.isChecked() else 0
        angles = "A  −35.5°" + ("     B  +35.5°" if B in view(start)[1] or B in view(end)[1] else "")
        dialog.dimensions.setText(angles+"      |      Y 108    R 5    L 60    深度 / Depth 6 mm")
        left.show_row(start, "原件 / Source" if not start else f"上一修订 / Edit {start}")
        right.show_row(end, dialog.selector.currentText())
        labels = {"added": "新增 / Added", "removed": "移除 / Removed",
                  "geometry": "位置 / Position", "reference": "引用 / Link"}
        drivers = {"right-inset": "E2 − 内偏", "left-inset": "E4 + 内偏",
                   "mirror-A": "跟随 A / Mirror A"}
        def describe(item):
            return "—" if not item else f'X {item["geometry"]["x"]:g}   {drivers[item["driver"]]}'
        lines = []
        for row in delta(view(start)[1], view(end)[1]):
            state = " + ".join(labels[k] for k in row["changes"]) or "不变 / Same"
            if row["changes"] == ["reference"]:
                state = "仅引用 / Link only"
            key = "A" if row["id"] == A else "B"
            lines.append(f'{key}   {state}      {describe(row["before"])}   →   {describe(row["after"])}')
        dialog.detail.setText("\n".join(lines))

    dialog.selector.currentIndexChanged.connect(refresh)
    dialog.previous.toggled.connect(refresh)
    refresh()
    return dialog


if __name__ == "__main__":
    import argparse
    import sys
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--edits", type=Path)
    opts = parser.add_mutually_exclusive_group()
    opts.add_argument("--save-copy", type=Path, help="New standalone lab copy, never replace")
    opts.add_argument("--report", action="store_true", help="Compare active edit with source on stdout")
    args = parser.parse_args()
    try:
        review = Review.load(args.source, args.edits)
        if args.save_copy:
            review.save_new(args.save_copy)
        elif args.report:
            sys.stdout.buffer.write(encode(review.compare(0, review.graph.cursor), pretty=True))
        else:
            from PySide6.QtWidgets import QApplication
            from forge.theme import prepare_fonts
            app = QApplication([])
            prepare_fonts(app)
            window(review).exec()
    except (ValueError, OSError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "Cannot read input or create new copy")
