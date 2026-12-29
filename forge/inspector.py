"""Bound parameter editor and evidence pane. Displayed measurements belong to the live solid."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLineEdit, QSizePolicy, QStackedWidget, QVBoxLayout,
)

from . import catalog, graph
from .widgets import button, clear, editable, glyph, label, line, pair, panel, pretty, refresh, scroll


class Inspector(QFrame):
    apply = Signal(dict)
    edited = Signal(bool)

    def __init__(self, lang, colors):
        super().__init__()
        self.lang, self.colors = lang, colors
        self.design = self.product = None
        self.fields = {}
        self.busy = False
        self.setObjectName("panel")
        self.setFixedWidth(284)
        self.stack = QVBoxLayout(self)
        self.stack.setContentsMargins(0, 0, 0, 0)
        self.stack.setSpacing(0)
        self.pages = QStackedWidget()
        tabs, row = panel(row=True)
        self.tabs = []
        for i, (title, image) in enumerate(((self.t("Parameters", "参数"), "sliders"),
                                            (self.t("Checks", "检查"), "pass"))):
            tab = button("tab" + str(i), " " + title, callback=lambda k=i: self.show_tab(k),
                         image=image, color=colors["mid"], role="tab", height=47, check=True)
            row.addWidget(tab, 1)
            self.tabs.append(tab)
        self.stack.addWidget(tabs)
        self.stack.addWidget(self.pages, 1)
        surface, self.controls = panel("fields", margin=(17, 17, 17, 17), gap=12)
        self.pages.addWidget(scroll(surface))
        proof, self.evidence = panel("fields", margin=(17, 17, 17, 17), gap=12)
        self.pages.addWidget(scroll(proof))
        self.show_tab(0)

    def t(self, en, zh):
        return zh if self.lang == "zh" else en

    def show_tab(self, index):
        for i, tab in enumerate(self.tabs):
            tab.setChecked(i == index)
        self.pages.setCurrentIndex(index)

    def bind(self, design, product, document=None):
        self.document = document or design
        links = self.document.get("relations", {})
        self.original = {k: "=" + links[k] if k in links else editable(v)
                         for k, v in design["params"].items()}
        self.design, self.product = design, product
        self.fields.clear()
        clear(self.controls)
        clear(self.evidence)
        part = catalog.PARTS[design["kind"]]
        header = QHBoxLayout()
        header.addWidget(label(self.t("Dimensions", "尺寸约束"), "section"))
        header.addStretch()
        self.reset = button("reset", self.t("Reset", "还原"), callback=self.reset_fields,
                            height=24, role="quiet")
        header.addWidget(self.reset)
        self.controls.addLayout(header)
        for key, info in part["fields"].items():
            field = QHBoxLayout()
            field.setSpacing(8)
            name = info["name"][self.lang]
            title = label(name, "label")
            title.setMinimumWidth(75)
            field.addWidget(title, 1)
            edit = QLineEdit(self.original[key])
            edit.setObjectName("field_" + key)
            edit.setAccessibleName(name + " (mm)")
            edit.setAlignment(Qt.AlignRight)
            edit.setFixedSize(94, 32)
            edit.setMaxLength(512)
            origin = self.document.get("sources", {}).get(key, "import")
            edit.setToolTip(f"{name} · {key} · {origin} · {info['min']} – {info['max']} mm")
            if key in links:
                title.setText(f"{name}  ƒ")
                title.setToolTip(self.original[key])
            edit.textChanged.connect(self._changed)
            edit.returnPressed.connect(self.submit)
            title.setBuddy(edit)
            field.addWidget(edit)
            field.addWidget(label("mm", "small"))
            self.controls.addLayout(field)
            self.fields[key] = edit
            if key in links:
                self.controls.addWidget(label(f"{key} = {editable(design['params'][key])} mm", "hint"))
        self.controls.addWidget(label(self.t(
            "Use =length/2 for a formula. Clear a formula to freeze its value. Hover for field names.",
            "输入 =length/2 建立关系。清空公式可冻结当前值。悬停查看变量名。"), "small", wrap=True))
        self.failure = label("", "error", name="fieldError", wrap=True)
        self.failure.hide()
        self.controls.addWidget(self.failure)
        self.action = button("apply", self.t("Rebuild model", "应用并重建"),
                             callback=self.submit, role="action", height=37)
        self.controls.addWidget(self.action)
        self.controls.addSpacing(4)
        self.controls.addWidget(line())
        self.properties, self.details = panel(gap=10)
        self.controls.addWidget(self.properties)
        self.controls.addStretch()
        self._face = -1
        self.inspect_face(-1)
        self._render_checks()
        self._changed()

    def _render_checks(self):
        stack = self.evidence
        if not self.product:
            stack.addWidget(label(self.t("Awaiting a valid solid.", "等待有效实体。"), "small"))
            stack.addStretch()
            return
        m = self.product.metrics
        spec = catalog.plan(self.design)
        stack.addWidget(label(self.t("Solid geometry", "实体几何"), "section"))
        for title in [self.t("One closed, valid solid", "单个闭合有效实体"),
                      self.t("STEP readback verified", "STEP 实体回读通过"),
                      self.t("STL closed and oriented", "STL 网格闭合且法向一致")]:
            row = QHBoxLayout()
            row.addWidget(glyph("pass", self.colors["good"]))
            row.addWidget(label(title, "label"), 1)
            stack.addLayout(row)
        if m.get("probes_valid"):
            pair(stack, self.t("Bores / STEP", "孔段数 / STEP"),
                 f"{m['bore_count']} / {m['step_bore_count']}")
            pair(stack, self.t("Probe points / STEP", "采样点 / STEP"),
                 f"{m['probe_count']} / {m['step_probe_count']}")
        stack.addWidget(line())
        stack.addWidget(label(self.t("Volume comparison", "体积核对") + "   ·   mm³", "section"))
        for key, value in [(self.t("Analytic", "解析值"), spec["volume"]),
                           ("B-rep", m["volume"]), ("STEP", m["step_volume"]), ("STL", m["stl_volume"])]:
            pair(stack, key, f"{value:,.4f}", monospace=True)
        pair(stack, self.t("STL deviation", "STL 相对误差"), f"{m['stl_relative_error']:.5%}")
        pair(stack, self.t("Triangle count", "三角面片"), f"{m['stl_facets']:,}")
        stack.addWidget(line())
        stack.addWidget(label(self.t("Clearances", "几何余量"), "section"))
        for check in spec["checks"]:
            stack.addWidget(label(check[self.lang], "label", wrap=True))
        stack.addWidget(line())
        pair(stack, self.t("Kernel + readback", "造型及回读"), f"{self.product.timings['kernel_ms']:.0f} ms")
        stack.addWidget(label(self.t(
            "Geometric verification only. Loads, fits and manufacturing limits require separate checks.",
            "仅核验几何与输出文件。承载、装配公差和加工能力需要另行验证。"), "small", wrap=True))
        stack.addStretch()

    def inspect_face(self, index):
        self._face = index
        clear(self.details)
        if not self.product:
            return
        stack = self.details
        if index < 0:
            m = self.product.metrics
            heading = QHBoxLayout()
            heading.addWidget(label(self.t("Body properties", "实体属性"), "section"))
            heading.addStretch()
            heading.addWidget(label(self.t("1 solid", "1 个实体"), "badge"))
            stack.addLayout(heading)
            pair(stack, self.t("Volume", "体积"), f"{m['volume'] / 1000:,.3f} cm³")
            pair(stack, self.t("Surface area", "表面积"), f"{m['area'] / 100:,.2f} cm²")
            pair(stack, self.t("Faces", "面数"), str(len(self.product.mesh["faces"])))
            stack.addWidget(label(self.t("Click a face to inspect its geometry.", "点选模型表面可查看几何信息。"),
                                  "small", wrap=True))
            return
        face = self.product.mesh["faces"][index]
        heading = QHBoxLayout()
        heading.addWidget(label(self.t("Selected face", "选中面") + f"  {index+1:02d}", "hint"))
        heading.addStretch()
        heading.addWidget(label({"plane": self.t("Plane", "平面"), "cylinder": self.t("Cylinder", "圆柱面"),
                                 "slot_end": self.t("Channel end", "槽端半圆柱面")}
                                .get(face["type"], self.t("Surface", "曲面")), "badge"))
        stack.addLayout(heading)
        pair(stack, self.t("Area", "面积"), f"{face['area']:,.3f} mm²")
        if "radius" in face:
            pair(stack, self.t("Diameter", "直径"), f"{pretty(2 * face['radius'])} mm")
        if "depth" in face:
            pair(stack, self.t("Axial length", "轴向长度"), f"{pretty(face['depth'])} mm")
        if face.get("center"):
            pair(stack, self.t("Center", "中心"), ", ".join(pretty(x, 5) for x in face["center"]))
        if face.get("normal"):
            pair(stack, self.t("Normal", "法向"), ", ".join(pretty(x or 0) for x in face["normal"]))
        if face.get("through"):
            stack.addWidget(label(self.t("Through bore verified", "通孔已核验"), "ok"))
        stack.addWidget(label(self.t("Click empty space to clear.", "点击空白处取消选择。"), "small"))

    @property
    def dirty(self):
        return bool(self.design) and any(
            e.text().strip() != self.original[key] for key, e in self.fields.items()
        )

    def _changed(self, *_):
        dirty = self.dirty
        for key, edit in self.fields.items():
            edit.setProperty("changed", edit.text().strip() != self.original[key])
            edit.setProperty("invalid", False)
            refresh(edit)
        self.failure.hide()
        self.reset.setEnabled(dirty and not self.busy)
        self.action.setEnabled(dirty and not self.busy)
        self.edited.emit(dirty)

    def set_busy(self, busy):
        self.busy = busy
        if not self.fields:
            return
        for edit in self.fields.values():
            edit.setEnabled(not busy)
        self.reset.setEnabled(self.dirty and not busy)
        self.action.setEnabled(self.dirty and not busy)

    def reset_fields(self):
        for key, edit in self.fields.items():
            edit.setText(self.original[key])
        self._changed()

    def submit(self):
        if self.busy or not self.dirty:
            return
        values = {}
        for key, edit in self.fields.items():
            text = edit.text().strip()
            if text != self.original[key]:
                values[key] = None if not text and self.original[key].startswith("=") else text
        try:
            if self.document["schema"] == 2 or any(str(v).startswith("=") for v in values.values()):
                proposal = graph.edit(self.document, values)
            else:
                proposal = catalog.design(self.design["kind"], {**self.design["params"], **values})
        except catalog.DesignError as exc:
            self.failure.setText(getattr(exc, self.lang))
            self.failure.show()
            if exc.field in self.fields:
                edit = self.fields[exc.field]
                edit.setProperty("invalid", True)
                refresh(edit)
                edit.setFocus()
                edit.selectAll()
            self.pages.widget(0).ensureWidgetVisible(self.failure)
            return
        if proposal == self.document:
            self.reset_fields()
        else:
            self.apply.emit(proposal)
