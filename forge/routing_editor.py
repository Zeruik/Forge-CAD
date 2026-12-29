"""Live orthographic review of the linked cable cuts."""
from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QPushButton, QVBoxLayout)

from . import catalog, features, routing
from .outline_editor import Plan


class RoutingDialog(QDialog):
    def __init__(self, parent, doc):
        super().__init__(parent)
        self.doc, self.t = doc, parent.t
        self.revision = features.compile_design(doc)["fingerprint"]
        t = self.t
        self.setWindowTitle(t("Cable routing", "理线开口"))
        self.resize(900, 560)
        row = QHBoxLayout(self)
        left, right = QVBoxLayout(), QVBoxLayout()
        row.addLayout(left, 3)
        row.addLayout(right, 2)
        self.points = doc["features"][0]["points"][:-1]
        self.errors, self.candidate = (), None
        self.edges = QListWidget(self)
        self.edges.hide()
        self.canvas = Plan(self)
        left.addWidget(self.canvas, 1)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setMinimumHeight(75)
        left.addWidget(self.notice)
        hint = QLabel(t("Both cuts follow the midpoint of L and R. Lengths default to mm. Save full JSON separately.",
                        "两处开口跟随 L、R 中点，长度默认 mm。请另存完整 JSON 历史。"))
        hint.setWordWrap(True)
        right.addWidget(hint)
        if any(it["type"] == "pocket" for it in doc["features"]):
            hint.setText(hint.text() + "\n" + t("Blue · pocket floor     White · through", "蓝色 · 仓底    白色 · 贯穿"))
        self.groups, self.fields = {}, {}
        previous = routing.previous_sizes(parent.timeline)
        active = doc.get("routing", {} if previous else routing.DEFAULT)
        restored = [self.t("window", "矩形窗") if k == "window" else self.t("channel", "盲槽")
                    for k in routing.DEFAULT if k in previous and k not in active]
        if restored:
            hint.setText(hint.text() + "\n" + self.t("From previous edits · ", "从历史载入尺寸 · ")
                         + " / ".join(restored))
        names = {"length": t("Length", "长度"), "width": t("Width", "宽度"),
                 "drop": t("Center below Y", "中心低于圆心"),
                 "extension": t("Past L and R per end", "两端各超出圆心"),
                 "rise": t("Center above Y", "中心高于圆心"), "depth": t("Depth", "深度")}
        for role, defaults in routing.DEFAULT.items():
            group = QGroupBox(t("Through window", "贯穿矩形窗") if role == "window" else
                              t("Blind channel · amber", "平底盲槽 · 橙色"))
            self.groups[role] = group
            group.setCheckable(True)
            form = QFormLayout(group)
            for name in defaults:
                value = active.get(role, previous.get(role, defaults))[name]
                field = QLineEdit(value)
                field.setMaxLength(32)
                self.fields[role+"."+name] = field
                form.addRow(names[name], field)
                field.textChanged.connect(self.review)
            if role == "channel":
                self.ends = QComboBox()
                self.ends.addItem(t("Square", "方端"), "square")
                self.ends.addItem(t("Round", "圆端"), "round")
                values = active.get(role, previous.get(role, defaults))
                self.ends.setCurrentIndex(int(values.get("ends") == "round"))
                form.addRow(t("Ends", "端部"), self.ends)
                self.ends.currentIndexChanged.connect(self.review)
            group.setChecked(role in active)
            group.toggled.connect(self.review)
            right.addWidget(group)
        self.apply = QPushButton(t("Preview solid", "预览实体"))
        self.apply.clicked.connect(self.accept)
        right.addWidget(self.apply)
        self.cancel = QPushButton(t("Cancel", "取消"))
        self.cancel.clicked.connect(self.reject)
        right.addWidget(self.cancel)
        self.review()

    def review(self):
        self.candidate, self.errors = None, ()
        request = {k: {n: self.fields[k+"."+n].text().strip() for n in routing.DEFAULT[k]}
                   for k, group in self.groups.items() if group.isChecked()}
        if "channel" in request:
            request["channel"]["ends"] = self.ends.currentData()
        if not request:
            request["remove"] = True
        bad = None
        try:
            doc = routing.apply(self.doc, dict(revision=self.revision, **request))
            self.candidate = features.compile_design(doc)
            lines = []
            for key, (x, y, z, a, b, d) in self.candidate.get("routing", {}).get("xyz_lwd_mm", {}).items():
                lines.append(f"{key}   ({x:g}, {y:g})   {a:g} × {b:g} × {d:g} mm   Z={z:g}")
            if doc["format"] == features.V12:
                x, y, _, a, b, _ = self.candidate["routing"]["xyz_lwd_mm"]["tie_channel"]
                lines.append(self.t("Round ends", "圆端") +
                             f"  R{b/2:g}   X={x+b/2:g}, {x+a-b/2:g}   Y={y+b/2:g}   · v12")
            msg = "\n".join(lines) or self.t("Remove all routing cuts", "移除全部理线开口")
        except catalog.DesignError as exc:
            bad, self.errors = exc.field, getattr(exc, "edges", ())
            msg = self.t(exc.en, exc.zh) + self.t(" · Outline only", " · 仅显示轮廓")
        for key, field in self.fields.items():
            field.setStyleSheet("border: 1px solid #bd4023" if key == bad else "")
        self.apply.setEnabled(bool(self.candidate))
        self.notice.setStyleSheet("color: #00766e" if self.candidate else "color: #a53220")
        self.notice.setText(msg)
        self.canvas.update()
