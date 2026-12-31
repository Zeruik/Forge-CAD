"""Review one local topology change before the normal native preview."""
from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QPushButton, QVBoxLayout)

from . import catalog, features, outline, routing
from .outline_editor import Plan
from .splice import splice, TOKEN


class SpliceDialog(QDialog):
    def __init__(self, parent, doc):
        super().__init__(parent)
        self.t = t = parent.t
        self.doc = doc
        self.source = outline.edge_table(features.compile_design(doc))
        self.setWindowTitle(t("Split / merge a notch", "拆边开口 / 合边"))
        self.resize(930, 610)
        row = QHBoxLayout(self)
        left, right = QVBoxLayout(), QVBoxLayout()
        row.addLayout(left, 3)
        row.addLayout(right, 2)
        self.canvas = Plan(self)
        left.addWidget(self.canvas, 3)
        self.edges = QListWidget()
        self.edges.currentRowChanged.connect(lambda _: self.canvas.update())
        left.addWidget(self.edges, 1)
        form = QFormLayout()
        right.addLayout(form)
        self.mode, self.edge, self.keep = QComboBox(), QComboBox(), QComboBox()
        self.mode.addItems([t("Split inward", "向内开口"), t("Merge five segments", "合并五段")])
        self.edge.addItem(t("Select original edge", "选择原始边"))
        for j, entry in enumerate(self.source):
            a, b = entry["start"], entry["end"]
            flags = (" A" if "stop_ref" in entry else "") + (" B" if "guide_ref" in entry else "")
            for role, datum in routing.datums(doc):
                if all(datum[k] == entry[k] for k in ("start", "end")):
                    flags += t(" · slot ", " · 槽 ") + ("A" if role == "channel" else "B")
            self.edge.addItem(f"E{j+1}{flags}   {a[0]:g},{a[1]:g} → {b[0]:g},{b[1]:g}")
        self.keep.addItems([t("Choose explicitly", "请明确重选"), t("First segment", "前段"),
                            t("Last segment", "后段")])
        form.addRow(t("Action", "操作"), self.mode)
        form.addRow(t("Start", "起始边"), self.edge)
        form.addRow(t("Inherit", "继承段"), self.keep)
        self.fields = {}
        for key, label in (("offset", t("From start", "距起点")), ("width", t("Width", "宽度")),
                           ("depth", t("Depth", "深度"))):
            field = QLineEdit()
            field.setPlaceholderText("mm")
            field.setMaxLength(64)
            self.fields[key] = field
            form.addRow(label, field)
            field.textChanged.connect(self.review)
        hint = QLabel(t("Merge starts on the first shoulder. Reassigned locators receive a new ID.",
                        "合并从第一段开始。重新指定的定位边会获得新标识。"))
        hint.setWordWrap(True)
        right.addWidget(hint)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setMinimumHeight(72)
        right.addWidget(self.notice)
        self.rows = QListWidget()
        right.addWidget(self.rows, 1)
        self.apply = QPushButton(t("Preview solid", "预览实体"))
        self.apply.clicked.connect(self.accept)
        right.addWidget(self.apply)
        cancel = QPushButton(t("Cancel", "取消"))
        cancel.clicked.connect(self.reject)
        right.addWidget(cancel)
        for box in (self.mode, self.edge):
            box.currentIndexChanged.connect(self.reset_choice)
        self.keep.currentIndexChanged.connect(self.review)
        self.review()

    def reset_choice(self):
        self.keep.setCurrentIndex(0)
        self.review()

    def review(self):
        t = self.t
        self.candidate, self.errors = None, ()
        i = self.edge.currentIndex()-1
        split = self.mode.currentIndex() == 0
        for field in self.fields.values():
            field.setEnabled(split)
        doc = self.doc
        msg = t("Choose a source and the surviving side.", "请选择原始边和继承段。")
        selected = i
        if i >= 0 and self.keep.currentIndex():
            last = self.keep.currentIndex() == 2
            request = dict(ref=self.source[i]["ref"], mode="split" if split else "merge",
                           keep="last" if last else "first")
            if split:
                request.update({k: v.text().strip() for k, v in self.fields.items()})
            try:
                self.candidate = features.compile_design(splice(self.doc, request))
                doc = self.candidate["design"]
                selected = i+4 if split and last else i
                origin = i+4 if not split and last else i
                msg = f"E{origin+1} → E{selected+1}   " + t("New equations below", "变更后的约束如下")
            except catalog.DesignError as exc:
                msg = t(exc.en, exc.zh)
        if not self.candidate:
            msg += t(" · Original shown", " · 显示原图")
        self.notice.setText(msg)
        self.notice.setStyleSheet("color: #00766e" if self.candidate else "color: #a53220")
        self.apply.setEnabled(bool(self.candidate))
        self.points = doc["features"][0]["points"][:-1]
        self.edges.clear()
        for j, a in enumerate(self.points):
            b = self.points[(j+1) % len(self.points)]
            self.edges.addItem(f"E{j+1}   {a[0]:g},{a[1]:g} → {b[0]:g},{b[1]:g}")
        self.edges.setCurrentRow(selected)
        self.rows.clear()
        for j, text in enumerate(doc["sketch"]["rules"]):
            linked = any(int(m[1]) == selected+1 for m in TOKEN.finditer(text))
            self.rows.addItem(f"{'●' if linked else ' '} #{j+1}   {text}")
        for role, link in routing.datums(doc):
            index = outline.stop_index(doc["features"][0]["points"], link, doc["features"][0]["id"])
            self.rows.insertItem(0, t("Channel datum", "槽基准")+(" A" if role == "channel" else " B")+f"   E{index+1}")
        self.canvas.update()
