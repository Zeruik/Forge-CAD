"""Layout and view bindings for the native workbench."""

from __future__ import annotations

from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import (
    QGridLayout, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QSizePolicy,
)

from . import catalog
from .art import icon
from .inspector import Inspector
from .theme import style
from .viewport import Viewport
from .widgets import button, flex, glyph, label, line, panel, popup, pretty


class Shell:
    def assemble(self):
        self.c = style(self, self.dark)
        self._views = dict(iso=self.t("Axonometric", "轴测"), interior=self.t("High angle", "高角度"),
                           front=self.t("Front", "前视"),
                           top=self.t("Top", "俯视"), right=self.t("Right", "右视"),
                           custom=self.t("Custom", "自由视角"))
        shell, root = panel("shell")
        self.setCentralWidget(shell)
        root.addWidget(self._header())
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._navigator())
        body.addWidget(line(True))
        body.addWidget(self._stage(), 1)
        body.addWidget(line(True))
        self.inspector = Inspector(self.lang, self.c)
        self.inspector.apply.connect(self.apply_design)
        self.inspector.edited.connect(self.edit_state)
        body.addWidget(self.inspector)
        root.addLayout(body, 1)
        root.addWidget(self._footer())
        self._connect_to_view()
        self.view.setFocus()

    def _header(self):
        bar, row = panel("bar", row=True, margin=(18, 0, 16, 0), gap=5)
        bar.setFixedHeight(60)
        row.addWidget(glyph("mark-dark", "#FFFFFF", 32))
        row.addSpacing(2)
        row.addWidget(label("Forge", name="brand"))
        row.addSpacing(22)
        row.addWidget(line(True, header=True))
        row.addSpacing(8)

        def tool(key, title, callback, sym=None):
            b = button(key, tip=title, callback=callback, image=sym or key,
                       color="#D3DADC", role="bar", width=34, height=34, size=18)
            row.addWidget(b)
            return b

        self.open_button = tool("open", self.t("Open project", "打开工程") + "  Ctrl+O", self.open_file)
        self.save_button = tool("save", self.t("Save project", "保存工程") + "  Ctrl+S", self.save_file)
        row.addSpacing(5)
        row.addWidget(line(True, header=True))
        row.addSpacing(5)
        self.undo = tool("undo", self.t("Undo", "撤销") + "  Ctrl+Z", lambda: self.move_by(-1))
        self.redo = tool("redo", self.t("Redo", "重做") + "  Ctrl+Y", lambda: self.move_by(1))
        row.addStretch()
        self.filename = label("Forge", name="filename")
        self.rev = label("R01", name="rev")
        self.rev.setFixedHeight(23)
        row.addWidget(self.filename)
        row.addSpacing(4)
        row.addWidget(self.rev)
        row.addStretch()
        self.language = button("language", ("中文" if self.has_chinese else "ZH") if self.lang == "en" else "EN",
                               self.t("Switch to Chinese", "Switch to English"),
                               self.toggle_language, role="bar", width=45)
        row.addWidget(self.language)
        self.theme_button = tool("theme", self.t("Toggle theme", "切换明暗"), self.toggle_theme, "sun" if self.dark else "moon")
        tool("help", self.t("Help and about Forge", "使用帮助与关于 Forge") + "  F1", self.help_dialog)
        row.addSpacing(9)
        self.export_button = button("export", self.t(" Export", " 导出"), self.t("Choose a format", "选择导出格式"),
                                    self.export_menu, image="export", color="#211C17",
                                    role="primary", height=36, size=18)
        row.addWidget(self.export_button)
        return bar

    def _navigator(self):
        left, stack = panel("panel", margin=(12, 17, 12, 12), gap=4)
        left.setFixedWidth(211)

        def group(sym, text, badge=None):
            heading = QHBoxLayout()
            heading.setContentsMargins(6, 2, 5, 4)
            heading.setSpacing(8)
            heading.addWidget(glyph(sym, self.c["mid"]))
            heading.addWidget(label(text, "section"), 1)
            if badge:
                heading.addWidget(badge)
            stack.addLayout(heading)

        group("layers", self.t("Part library", "零件库"))
        stack.addSpacing(2)
        self.part_buttons = {}
        for kind, part in catalog.PARTS.items():
            name = part["name"][self.lang]
            b = button("part_" + kind, "  " + name, self.t("Load defaults", "载入默认尺寸") + " · " + name,
                       lambda k=kind: self.template(k), image=kind, role="part", height=38, size=21,
                       color=self.c["mid"], check=True)
            self.part_buttons[kind] = b
            stack.addWidget(b)
        self.feature_button = button("editFeatures", self.t("Feature editor", "组合特征"),
                                     callback=self.edit_features, role="line", height=32)
        stack.addWidget(self.feature_button)
        stack.addSpacing(9)
        stack.addWidget(line())
        stack.addSpacing(10)
        self.feature_count = label("0", "badge")
        group("box", self.t("Features", "特征树"), self.feature_count)
        self.features = QListWidget()
        self.features.setObjectName("features")
        self.features.setAccessibleName(self.t("Construction features", "建模特征"))
        self.features.setIconSize(QSize(16, 16))
        self.features.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.features.setMinimumHeight(92)
        self.features.setSpacing(0)
        self.features.itemClicked.connect(self.pick_operation)
        self.features.itemActivated.connect(self.pick_operation)
        stack.addWidget(self.features, 3)
        stack.addWidget(line())
        stack.addSpacing(10)
        self.revision_count = label("0", "badge")
        group("history", self.t("Edit history", "版本历史"), self.revision_count)
        self.history = QListWidget()
        self.history.setObjectName("history")
        self.history.setAccessibleName(self.t("Rebuild a revision", "回到指定版本"))
        self.history.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.history.setMinimumHeight(60)
        self.history.setMaximumHeight(178)
        self.history.itemClicked.connect(self.pick_revision)
        self.history.itemActivated.connect(self.pick_revision)
        stack.addWidget(self.history, 1)
        return left

    def _stage(self):
        stage, vertical = panel("stage")
        layers = QGridLayout()
        layers.setContentsMargins(0, 0, 0, 0)
        layers.setSpacing(0)
        self.view = Viewport()
        self.view.setObjectName("viewport")
        self.view.setAccessibleName(self.t("3D model", "三维模型"))
        self.view.setMinimumSize(320, 210)
        self.view.set_dark(self.dark)
        self.view.set_language(self.lang)
        self.view.set_mode(self.mode)
        self.view.set_dimensions(self.dimensions)
        layers.addWidget(self.view, 0, 0, 3, 3)
        layers.setRowStretch(1, 1)
        layers.setColumnStretch(1, 1)
        top, row = panel("overlay", row=True, margin=(16, 16, 16, 0), gap=7)
        self.camera = button("camera", " " + self._views["iso"], self.t("Choose view", "切换视角"),
                             self.view_menu, image="box", color=self.c["mid"], role="line", height=34)
        row.addWidget(self.camera)
        row.addWidget(button("fit", tip=self.t("Fit to view", "适合窗口") + "  F",
                             callback=lambda: self.view.set_view("fit"), image="fit",
                             color=self.c["mid"], role="line", width=35))
        row.addStretch()
        self.dimension_button = button("dimensions", tip=self.t(
            "Extent dimensions   ·   Click a value to edit", "外形尺寸   ·   点击数字编辑"),
            callback=self.toggle_dimensions, image="ruler", color=self.c["mid"],
            role="mode", width=31, height=26, check=True)
        self.dimension_button.setChecked(self.dimensions)
        toggle, items = panel("float", row=True, margin=(3, 3, 3, 3))
        items.addWidget(self.dimension_button)
        row.addWidget(toggle)
        group, modes = panel("float", row=True, margin=(3, 3, 3, 3), gap=2)
        self.mode_buttons = {}
        for key, img, title in (
            ("solid", "solid", self.t("Shaded", "着色")),
            ("edges", "box", self.t("Shaded with edges", "着色与轮廓")),
            ("wire", "wire", self.t("Wireframe", "线框")),
        ):
            b = button("mode_" + key, tip=title, callback=lambda k=key: self.set_mode(k),
                       image=img, color=self.c["mid"], role="mode", check=True, height=26, width=31)
            b.setChecked(self.mode == key)
            self.mode_buttons[key] = b
            modes.addWidget(b)
        row.addWidget(group)
        layers.addWidget(top, 0, 0, 1, 3, Qt.AlignTop)
        dims, row = panel("overlay", row=True, margin=(0, 0, 17, 15), gap=12)
        self.extent = label("", "mono", name="extent")
        self.zoom = label("100%", "mono", name="zoom")
        row.addWidget(self.extent)
        row.addWidget(self.zoom)
        dims.setAttribute(Qt.WA_TransparentForMouseEvents)
        layers.addWidget(dims, 2, 2, Qt.AlignRight | Qt.AlignBottom)
        self.notice, col = panel("notice", margin=(18, 14, 18, 14), gap=9)
        self.notice.setMaximumWidth(360)
        self.notice.setMinimumWidth(270)
        self.notice_title = label("", "section", name="noticeTitle")
        self.notice_body = label("", "label", wrap=True, name="noticeMessage")
        col.addWidget(self.notice_title)
        col.addWidget(self.notice_body)
        actions = QHBoxLayout()
        actions.addStretch()
        self.dismiss = button("dismiss", self.t("Dismiss", "关闭"), callback=self.notice.hide, role="line")
        self.cancel = button("cancel", self.t("Cancel", "取消"), callback=self.cancel_job, role="danger")
        self.retry = button("retry", self.t("Try again", "重试"), callback=self.retry_job, role="action")
        for control in (self.dismiss, self.cancel, self.retry):
            actions.addWidget(control)
        col.addLayout(actions)
        layers.addWidget(self.notice, 1, 0, 1, 3, Qt.AlignCenter)
        self.notice.hide()
        vertical.addLayout(layers, 1)
        prompt_area, base = panel("stage", margin=(16, 0, 16, 15))
        console, stack = panel("console", margin=(15, 10, 11, 10), gap=4)
        title = QHBoxLayout()
        title.setSpacing(7)
        title.addWidget(glyph("prompt", self.c["hot"], 17))
        title.addWidget(label(self.t("Design request", "设计指令"), "section"))
        title.addWidget(label(self.t("Offline rules", "离线规则"), "badge"))
        title.addStretch()
        self.examples = button("examples", self.t("Examples", "示例"), callback=self.examples_menu,
                               image="list", color=self.c["mid"], role="quiet", height=25, size=15)
        title.addWidget(self.examples)
        stack.addLayout(title)
        entry = QHBoxLayout()
        entry.setSpacing(9)
        self.prompt = QLineEdit()
        self.prompt.setObjectName("prompt")
        self.prompt.setAccessibleName(self.t("Describe a design or an edit", "描述设计需求或参数变化"))
        self.prompt.setMaxLength(1024)
        self.prompt.setPlaceholderText(self.t("Try “Increase width by 5 mm”", "试试「把孔径改为 6 毫米」"))
        self.prompt.setFixedHeight(35)
        self.prompt.returnPressed.connect(self.review)
        entry.addWidget(self.prompt, 1)
        self.send = button("review", self.t("Review", "预览指令"), self.t("Review before building", "确认意图后再建模"),
                           self.review, image="arrow", color=self.c["paper"], role="action", height=34, size=16)
        entry.addWidget(self.send)
        stack.addLayout(entry)
        base.addWidget(console)
        vertical.addWidget(prompt_area)
        return stage

    def _footer(self):
        footer, row = panel("footer", row=True, margin=(16, 0, 15, 0), gap=9)
        footer.setFixedHeight(33)
        self.indicator = glyph("clock", self.c["mid"], 15)
        row.addWidget(self.indicator)
        self.status = flex(label("", "small", name="status"))
        row.addWidget(self.status, 1)
        self.save_previous = button(
            "savePrevious", self.t("Save previous…", "另存上一代…"),
            self.t("Save the previous snapshot from disk to a new file", "将磁盘上的上一代快照另存为新文件"),
            callback=self.save_previous_file, role="action", height=26,
        )
        self.save_previous.hide()
        row.addWidget(self.save_previous)
        self.version_button = button(
            "versionCopies", self.t("Version copies…", "换版另存…"),
            self.t("Save ordinary histories before switching versions", "换版前另存普通工程完整历史"),
            callback=self.version_copies, role="quiet", height=26,
        )
        row.addWidget(self.version_button)
        self.task_log = button("tasks", self.t("Tasks", "任务记录"), callback=self.tasks_dialog,
                               image="history", color=self.c["mid"], role="quiet", height=26, size=14)
        row.addWidget(self.task_log)
        row.addSpacing(7)
        row.addWidget(glyph("lock", self.c["mid"], 13))
        self.local = label(self.t("Local only", "仅本机") if self.recovery else self.t("Private session", "隐私会话"),
                           "small", name="privacy")
        row.addWidget(self.local)
        row.addSpacing(8)
        row.addWidget(label("mm", "mono"))
        return footer

    def _connect_to_view(self):
        self.view.viewChanged.connect(lambda k: self.camera.setText(" " + self._views.get(k, self._views["custom"])))
        self.view.zoomChanged.connect(lambda n: self.zoom.setText(f"{n:.0%}"))
        self.view.faceSelected.connect(self.pick_face)
        self.view.dimensionPicked.connect(self.edit_dimension)

    def toggle_dimensions(self):
        self.dimensions = self.dimension_button.isChecked()
        self.view.set_dimensions(self.dimensions)

    def edit_dimension(self, key):
        if key in self.inspector.fields and not self.runner.busy:
            self.inspector.show_tab(0)
            editor = self.inspector.fields[key]
            editor.setFocus()
            editor.selectAll()

    def view_menu(self):
        popup(self.camera, [(title, lambda name=k: self.view.set_view(name))
                            for k, title in self._views.items() if k != "custom"])

    def set_mode(self, mode):
        self.mode = mode
        for k, b in self.mode_buttons.items():
            b.setChecked(k == mode)
        self.view.set_mode(mode)

    def set_active_part(self, kind):
        for key, btn in self.part_buttons.items():
            btn.setChecked(key == kind)
            btn.setIcon(icon(key, self.c["hot" if key == kind else "mid"]))

    def show_design(self, reset=True):
        current = self.timeline.current
        part = catalog.PARTS[current["kind"]]
        self.set_active_part(current["kind"])
        self.rev.setText(f"R{self.timeline.cursor + 1:02d}")
        self.feature_count.setText(str(len(catalog.plan(current)["ops"])))
        self.revision_count.setText(str(len(self.timeline.revisions)))
        self.features.clear()
        for i, op in enumerate(catalog.plan(current)["ops"]):
            if op["shape"] == "box":
                symbol = "box" if op["action"] == "add" else "pocket"
            else:
                symbol = "boss" if op["action"] == "add" else "cut"
            item = QListWidgetItem(icon(symbol, self.c["mid"]), "  " + op["name"][self.lang])
            item.setData(Qt.UserRole, op["id"])
            item.setSizeHint(QSize(150, 30))
            self.features.addItem(item)
        self.history.clear()
        prior = None
        for i in range(len(self.timeline.revisions)):
            d = self.timeline.at(i)
            kind = catalog.PARTS[d["kind"]]
            title = kind["name"][self.lang]
            if prior and prior["kind"] == d["kind"]:
                changed = [key for key, v in d["params"].items() if prior["params"][key] != v]
                if not changed:
                    title = self.t("Parameter bindings", "参数关系与来源")
                elif len(changed) == 1:
                    key = changed[0]
                    title = f"{kind['fields'][key]['name'][self.lang]}  {pretty(d['params'][key])}"
                else:
                    title = self.t(f"{len(changed)} edits", f"修改 {len(changed)} 项")
            item = QListWidgetItem(f"  {i + 1:02d}    {title}")
            item.setToolTip(title)
            item.setSizeHint(QSize(150, 29))
            self.history.addItem(item)
            prior = d
        self.history.setCurrentRow(self.timeline.cursor)
        self.history.scrollToItem(self.history.currentItem())
        self.inspector.bind(current, self.product, self.timeline.document)
        self.view.set_mesh(self.product.mesh if self.product else None, reset=reset)
        if reset and current["kind"] == "enclosure":
            self.view.set_view("interior")
        self.extent.setText(" × ".join(pretty(current["params"][k]) for k in ("length", "width", "height")) + " mm")
        self.update_title()

    def pick_face(self, index):
        self.inspector.inspect_face(index)
        self.features.setCurrentRow(-1)
        if index >= 0 and self.product:
            op = self.product.mesh["faces"][index].get("op")
            for i in range(self.features.count()):
                if self.features.item(i).data(Qt.UserRole) == op:
                    self.features.setCurrentRow(i)
                    break
            self.inspector.show_tab(0)

    def pick_operation(self, item):
        if self.product:
            key = item.data(Qt.UserRole)
            self.view.select_op(key)
            faces = self.product.mesh["faces"]
            ids = [i for i, f in enumerate(faces) if f.get("op") == key]
            if not ids:
                ids = [i for i, f in enumerate(faces) if key in f.get("ops", ())]
            self.inspector.inspect_face(ids[0] if len(ids) == 1 else -1)
            self.inspector.show_tab(0)
