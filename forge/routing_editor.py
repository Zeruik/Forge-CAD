"""Live orthographic review of the linked cable cuts."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QPushButton, QScrollArea, QTabWidget, QVBoxLayout, QWidget)

from . import catalog, features, inclined, outline, routing
from .outline_editor import Plan
from .theme import colors


class RoutingDialog(QDialog):
    def __init__(self, parent, doc):
        super().__init__(parent)
        self.doc, self.t = doc, parent.t
        self.palette_colors = colors(getattr(parent, "dark", False))
        self.setObjectName("cableRoutes")
        self.original = features.compile_design(doc)
        self.revision = self.original["fingerprint"]
        self.sides = outline.edge_table(self.original)
        t = self.t
        self.setWindowTitle(t("Cable routing", "理线开口"))
        self.resize(964, 644)
        row = QHBoxLayout(self)
        left, right = QVBoxLayout(), QVBoxLayout()
        row.addLayout(left, 3)
        row.addLayout(right, 2)
        self.points = doc["features"][0]["points"][:-1]
        self.errors, self.candidate = (), None
        self.edges = QListWidget(self)
        self.edges.hide()
        self.edges.addItems([f"E{i+1}" for i in range(len(self.sides))])
        self.edges.setCurrentRow(-1)
        self.canvas = Plan(self)
        left.addWidget(self.canvas, 1)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setTextFormat(Qt.PlainText)
        self.notice.setMinimumHeight(7*self.notice.fontMetrics().lineSpacing())
        left.addWidget(self.notice)
        hint = QLabel(t("Horizontal follows L/R. Other axes follow a side edge and absolute Y (mm). Save full JSON separately.",
                        "横向跟随双圆，竖向及斜向由侧边和绝对 Y 定位，默认 mm。请另存完整 JSON 历史。"))
        hint.setWordWrap(True)
        right.addWidget(hint)
        if any(it["type"] == "pocket" for it in doc["features"]):
            hint.setText(hint.text() + "\n" + t("Blue · pocket floor     White · through", "蓝色 · 仓底    白色 · 贯穿"))
        self.tabs = QTabWidget()
        right.addWidget(self.tabs, 1)
        first = self.page(t("A · Channel / window", "A · 盲槽与矩形窗"))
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
                for i, edge in enumerate(self.sides):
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
            first.addWidget(group)
        first.addStretch()
        self.setup_second(active)
        self.tabs.currentChanged.connect(self.review)
        self.apply = QPushButton(t("Preview solid", "预览实体"))
        self.apply.setProperty("role", "action")
        self.apply.clicked.connect(self.accept)
        right.addWidget(self.apply)
        self.cancel = QPushButton(t("Cancel", "取消"))
        self.cancel.setProperty("role", "line")
        self.cancel.clicked.connect(self.reject)
        right.addWidget(self.cancel)
        self.review()

    def page(self, title):
        pane = QScrollArea()
        pane.setWidgetResizable(True)
        pane.setMinimumWidth(340)
        page = QWidget()
        pane.setWidget(page)
        self.tabs.addTab(pane, title)
        return QVBoxLayout(page)

    def setup_second(self, active):
        t = self.t
        page = self.page(t("B · Companion", "B · 副槽"))
        rule = QLabel(t("Use Angle from +X on A. Pick a vertical edge here or on the plan. "
                        "Mirror uses the midline of two facing sides and reflects all A dimensions.",
                        "先将 A 设为从 +X 量角。下拉或在图中点选竖边。镜像继承 A 的全部尺寸，"
                        "沿两条相向竖边的中线翻转。紫色为 B。"))
        rule.setWordWrap(True)
        page.addWidget(rule)
        form = QFormLayout()
        page.addLayout(form)
        values = active.get("companion", {})
        self.mode = QComboBox()
        self.mode.addItems([t("Remove B", "移除 B") if values else t("Off", "关闭"),
                            t("Mirror A", "镜像 A"), t("Independent", "独立尺寸")])
        self.mode.setCurrentIndex(0 if not values else 1 if "mirror" in values else 2)
        form.addRow(t("B · Source", "B · 驱动"), self.mode)
        self.second = QComboBox()
        for i in range(self.datum.count()):
            self.second.addItem(self.datum.itemText(i), self.datum.itemData(i))
        link = values.get("datum")
        if link:
            i = outline.stop_index(self.points+[self.points[0]], link, link["profile"])
            self.second.setCurrentIndex(self.second.findData(self.sides[i]["ref"]))
        self.last_edge = self.second.currentData()
        form.addRow(t("Reference", "基准边"), self.second)
        self.retain = QCheckBox(t("Keep X when switching sides", "换边时保持 X 坐标"))
        self.retain.setChecked(True)
        page.addWidget(self.retain)
        self.details = QGroupBox(t("B · Dimensions", "B · 槽尺寸"))
        dimensions = QFormLayout(self.details)
        for key, label in (("offset", t("Inward to axis", "内偏至轴线")),
                           ("center_y", t("Centre Y", "中心 Y")), ("length", t("Tip to tip", "总长")),
                           ("width", t("Width", "宽度")), ("depth", t("Depth", "深度")),
                           ("slope", t("Degrees ±", "角度 ±"))):
            field = QLineEdit(values.get(key, "").removesuffix("deg") if key == "slope" else values.get(key, ""))
            field.setMaxLength(32)
            self.fields["companion."+key] = field
            dimensions.addRow(label, field)
            field.textChanged.connect(self.review)
        self.copy_reflection = QPushButton(t("Replace B dimensions with A’s reflection", "按 A 的镜像重填 B 尺寸"))
        self.copy_reflection.setProperty("role", "line")
        self.copy_reflection.setAutoDefault(False)
        self.copy_reflection.clicked.connect(self.reflect_dimensions)
        dimensions.addRow(self.copy_reflection)
        page.addWidget(self.details)
        page.addStretch()
        self.last_mode, self.draft_b = self.mode.currentIndex(), None
        self.mode.currentIndexChanged.connect(self.change_source)
        self.second.currentIndexChanged.connect(self.reselect)

    def change_source(self, mode):
        # Moving through Mirror with the keyboard must not erase independent edits.
        if self.last_mode == 2:
            self.draft_b = (self.second.currentIndex(), self.last_edge,
                            {k: v.text() for k, v in self.fields.items() if k.startswith("companion.")})
        if mode == 2 and self.draft_b:
            row, self.last_edge, fields = self.draft_b
            self.second.blockSignals(True)
            self.second.setCurrentIndex(row)
            self.second.blockSignals(False)
            for key, value in fields.items():
                self.fields[key].blockSignals(True)
                self.fields[key].setText(value)
                self.fields[key].blockSignals(False)
        self.last_mode = mode
        self.review()

    def reflect_dimensions(self):
        self.fill_reflection()
        self.review()

    def fill_reflection(self):
        for key in (*routing.SIDE, "slope"):
            value = self.fields["channel."+key].text().strip()
            if key == "slope" and value:
                value = value[1:] if value.startswith("-") else "-"+value
            field = self.fields["companion."+key]
            field.blockSignals(True)
            field.setText(value)
            field.blockSignals(False)

    def reselect(self):
        if not self.second.currentData():
            self.review()
            return
        old, self.last_edge = self.last_edge, self.second.currentData()
        if old and self.last_edge and self.retain.isChecked() and self.mode.currentIndex() == 2:
            field = self.fields["companion.offset"]
            def side(ref):
                edge = next(e for e in self.sides if e["ref"] == ref)
                return edge["mm"], -1 if edge["end"][1] > edge["start"][1] else 1
            x, sign = side(old)
            u, direction = side(self.last_edge)
            try:
                cx = x+sign*catalog.length_mm(field.text())
                offset = direction*(cx-u)
                value = format(offset, ".12f").rstrip("0").rstrip(".")
                field.setText(value if 1 <= offset <= 600 and abs(catalog.length_mm(value)-offset) < 1e-10 else "")
            except catalog.DesignError:
                field.clear()
        self.review()

    def pick_side(self, index):
        chooser = self.second if self.tabs.currentIndex() else self.datum
        if not chooser.isEnabled() or (chooser is self.datum and not self.axis.currentIndex()):
            return
        ref = self.sides[index]["ref"] if index >= 0 and self.sides[index]["axis"] == "X" else None
        chooser.setCurrentIndex(chooser.findData(ref) if ref else 0)
        if not ref:
            self.notice.setText(self.t("Select one vertical edge away from corners.",
                                       "请避开端点，点选一条竖边。"))

    @staticmethod
    def degrees(field):
        entry = field.text().strip()
        return entry + ("" if "." in entry else ".0") + "deg"

    def companion(self, request):
        t = self.t
        mode = self.mode.currentIndex()
        self.tabs.setTabText(1, (t("B · Off", "B · 已关"), t("B · Mirror", "B · 镜像"),
                                 t("B · Independent", "B · 独立"))[mode])
        self.second.setEnabled(bool(mode))
        self.retain.setEnabled(mode == 2)
        self.details.setEnabled(mode == 2)
        if mode != 2:
            self.fill_reflection()
        if mode == 1:
            request["companion"] = dict(mirror="tie_channel", edge=self.second.currentData())
        elif mode == 2:
            terms = {k: self.fields["companion."+k].text().strip() for k in routing.SIDE}
            request["companion"] = dict(terms, axis="inclined", ends="round", edge=self.second.currentData(),
                                        slope=self.degrees(self.fields["companion.slope"]))
        elif "companion" in self.doc.get("routing", {}):
            request["companion"] = None
            if "remove" not in request:
                request.setdefault("channel", None)
        if "companion" in request and "remove" not in request and "window" not in request:
            request["window"] = None
        chooser = self.second if self.tabs.currentIndex() else self.datum
        chosen = chooser.currentData() if chooser.isEnabled() and (self.tabs.currentIndex()
                                                                 or self.axis.currentIndex()) else None
        self.edges.setCurrentRow(next((i for i, e in enumerate(self.sides) if e["ref"] == chosen), -1))

    def review(self):
        self.candidate, self.errors, self.conflict = None, (), None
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
                        slope = self.degrees(self.angle)
                    request["channel"].update(axis="inclined", slope=slope)
            else:
                request["channel"]["ends"] = self.ends.currentData()
        if not request:
            request["remove"] = True
        self.companion(request)
        bad = None
        try:
            self.candidate = routing.preview(self.original, dict(revision=self.revision, **request))
            doc = self.candidate["design"]
            lines = []
            for key, (x, y, z, a, b, d) in self.candidate.get("routing", {}).get("xyz_lwd_mm", {}).items():
                if key in routing.SLOTS.values() and doc["format"] in (features.V14, features.V15, features.V16):
                    op, = [op for op in self.candidate["plan"]["ops"] if op["id"] == key]
                    length, width = op["size"][:2]
                    if doc["format"] == features.V16:
                        tag = "A" if key == "tie_channel" else "B"
                        lines.append(f'{tag}   {op["slope"]}   X={x+a/2:g}   Y={y+b/2:g}   L{length:g}   R{width/2:g}   D{d:g}')
                        continue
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
            if doc["format"] == features.V16:
                old = self.doc.get("routing", {}).get("companion")
                new = doc["routing"]["companion"]
                if old and old != new and self.original["plan"]["ops"] == self.candidate["plan"]["ops"]:
                    lines.append(self.t("B · source only. A new receipt is required.", "B · 仅来源变化，需要新收据。"))
                gap = self.candidate["routing"]["web_mm"]
                lines.append(self.t("A ↔ B web", "A ↔ B 净距")+f" {gap:.6g} mm   ·   "+
                             self.t("v16 · keep original JSON", "v16 · 请保留原版 JSON"))
            elif "companion" in self.doc.get("routing", {}):
                lines.append(self.t("B will be removed.", "将移除副槽 B。"))
            msg = "\n".join(lines) or self.t("Remove all routing cuts", "移除全部理线开口")
        except catalog.DesignError as exc:
            bad, self.errors = exc.field, getattr(exc, "edges", ())
            if isinstance(exc, routing.ChannelConflict):
                self.conflict = exc.with_traceback(None)
                msg = self.t(exc.en, exc.zh) + self.t(
                    "\nDashed red · rejected cut. Only checked features are shown.",
                    "\n红色虚线为被拒绝的开口，背景仅显示已检查的特征。")
            else:
                msg = self.t(exc.en, exc.zh) + self.t(" · Outline only", " · 仅显示轮廓")
        for key, field in self.fields.items():
            field.setStyleSheet("border: 1px solid #bd4023" if key == bad else "")
        self.apply.setEnabled(bool(self.candidate))
        tone = "good" if self.candidate else "bad"
        self.notice.setStyleSheet(f"color: {self.palette_colors[tone]}; background: {self.palette_colors[tone+'bg']}; "
                                  "padding: 5px 8px; border-radius: 6px")
        self.notice.setText(msg)
        self.canvas.update()
