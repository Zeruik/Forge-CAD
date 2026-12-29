"""Live orthographic review of the linked cable cuts."""
from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QPushButton, QVBoxLayout)

from . import catalog, features, inclined, outline, routing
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
        hint = QLabel(t("Horizontal follows L/R. Other axes follow a side edge and absolute Y (mm). Save full JSON separately.",
                        "横向跟随双圆，竖向及斜向由侧边和绝对 Y 定位，默认 mm。请另存完整 JSON 历史。"))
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
                value = active.get(role, previous.get(role, defaults)).get(name, defaults[name])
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
                self.form = form
                self.axis = QComboBox()
                self.axis.addItems([t("Horizontal", "水平"), t("Vertical · round", "竖直 · 圆端")])
                for slope, angle in zip(inclined.SLOPES, ("+53.13°", "−53.13°")):
                    self.axis.addItem(t("Inclined", "斜向")+f"  {slope}  ({angle})", slope)
                self.axis.addItem(t("Angle from +X · round", "从 +X 量角 · 圆端"), "degrees")
                slope = values.get("slope")
                custom = inclined.is_angle(slope)
                self.axis.setCurrentIndex(self.axis.findData("degrees" if custom else slope) if slope
                                          else int(values.get("axis") == "vertical"))
                form.addRow(t("Direction", "方向"), self.axis)
                self.angle = QLineEdit(slope[:-3] if custom else "")
                self.angle.setPlaceholderText(t("10–80° · negative falls", "10–80° · 负值向下"))
                self.fields["channel.slope"] = self.angle
                form.addRow(t("Degrees ±", "角度 ±"), self.angle)
                self.angle.textChanged.connect(self.review)
                self.datum = QComboBox()
                self.datum.addItem(t("Select side…", "请选侧边…"))
                link = active.get(role, {}).get("datum")
                for i, edge in enumerate(outline.edge_table(features.compile_design(doc))):
                    if edge["axis"] != "X":
                        continue
                    self.datum.addItem(f'E{i+1}   X {edge["mm"]:g}   Y {edge["start"][1]:g} → {edge["end"][1]:g}',
                                       edge["ref"])
                    if link and all(link[k] == edge[k] for k in ("start", "end")):
                        self.datum.setCurrentIndex(self.datum.count()-1)
                form.addRow(t("Reference", "基准边"), self.datum)
                for name, label in (("offset", t("Inward to axis", "内偏至轴线")),
                                    ("center_y", t("Centre Y", "中心 Y")), ("length", t("Tip to tip", "总长"))):
                    field = QLineEdit(values.get(name, routing.SIDE[name]))
                    field.setMaxLength(32)
                    self.fields["channel."+name] = field
                    form.addRow(label, field)
                    field.textChanged.connect(self.review)
                self.axis.currentIndexChanged.connect(self.review)
                self.datum.currentIndexChanged.connect(self.review)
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
        side_bound = self.axis.currentIndex() >= 1
        for key in ("extension", "rise"):
            self.form.setRowVisible(self.fields["channel."+key], not side_bound)
        self.form.setRowVisible(self.ends, not side_bound)
        self.form.setRowVisible(self.datum, side_bound)
        self.form.setRowVisible(self.angle, self.axis.currentData() == "degrees")
        for key in ("offset", "center_y", "length"):
            self.form.setRowVisible(self.fields["channel."+key], side_bound)
        if "channel" in request:
            if side_bound:
                values = {k: self.fields["channel."+k].text().strip() for k in routing.SIDE}
                request["channel"] = dict(values, axis="vertical", ends="round", edge=self.datum.currentData())
                if self.axis.currentData():
                    slope = self.axis.currentData()
                    if slope == "degrees":
                        entry = self.angle.text().strip()
                        slope = entry + ("" if "." in entry else ".0") + "deg"
                    request["channel"].update(axis="inclined", slope=slope)
            else:
                request["channel"]["ends"] = self.ends.currentData()
        if not request:
            request["remove"] = True
        bad = None
        try:
            doc = routing.apply(self.doc, dict(revision=self.revision, **request))
            self.candidate = features.compile_design(doc)
            lines = []
            for key, (x, y, z, a, b, d) in self.candidate.get("routing", {}).get("xyz_lwd_mm", {}).items():
                if key == "tie_channel" and doc["format"] in (features.V14, features.V15):
                    op = self.candidate["plan"]["ops"][-1]
                    length, width = op["size"][:2]
                    lines.append(self.t("Envelope", "外接范围")+f" {a:g} × {b:g}   Z={z:g}")
                    version = doc["format"].split("/")[-1]
                    lines.append(f'{op["slope"]}   X={x+a/2:g}   Y={y+b/2:g}   L{length:g}   R{width/2:g}   · v{version}')
                    continue
                lines.append(f"{key}   ({x:g}, {y:g})   {a:g} × {b:g} × {d:g} mm   Z={z:g}")
            if doc["format"] == features.V13:
                x, y, _, a, b, _ = self.candidate["routing"]["xyz_lwd_mm"]["tie_channel"]
                lines.append(self.t("Vertical", "竖直") +
                             f"  R{a/2:g}   X={x+a/2:g}   Y={y+b/2:g}    · v13")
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
