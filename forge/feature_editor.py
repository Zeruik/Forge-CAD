"""Interactive, verified feature revisions. Shares the workbench's serial worker."""
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLineEdit, QListWidget,
    QMessageBox, QSpinBox, QVBoxLayout,
)

from . import catalog, diameters, features, feature_history as history
from .delivery import archive_data, check_bundle
from .jobs import JobError
from .projects import atomic_write, read_limited
from .viewport import Viewport
from .widgets import button, clear, editable, label, panel, scroll

NAMES = {"outline": ("Orthogonal sketch", "正交草图"),
         "taper": ("Tapered sketch", "双斜边草图"), "rectangle": ("Sketch", "草图"), "extrude": ("Extrude", "拉伸"),
         "pocket": ("Pocket", "凹腔"), "hole": ("Hole", "孔"), "array": ("Array", "孔阵列")}
FIELDS = {"linked": "关联输入",
          "lower_x": "右下水平退距", "lower_y": "右下垂直退距", "upper_x": "右上水平退距",
          "upper_y": "右上垂直退距", "driver": "间接驱动", "length": "长度", "width": "宽度", "height": "高度", "inset": "内缩", "floor": "底厚",
          "depth": "深度", "x": "X", "y": "Y", "diameter": "直径", "pitch_x": "X 孔距", "pitch_y": "Y 孔距"}


class Editor(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.t, self.runner, self.dark = parent.t, parent.runner, parent.dark
        self.setWindowTitle(self.t("Feature editor · Forge", "组合特征 · Forge"))
        self.setObjectName("featureEditor")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(1080, 680)
        self.setMinimumSize(930, 560)
        self.focus_slot = None
        self.timeline = self.saved = self.product = self.pending = self.preview = None
        self.inputs = {}
        self.route_button = self.ports_button = self.splice_button = self.dimension_button = self.outline_button = self.taper_button = None
        self.diameter_choice = None
        self.release = self.adopt = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)
        top = QHBoxLayout()
        layout.addLayout(top)
        top.addWidget(label(self.t("Feature editor", "组合特征"), "title"))
        top.addStretch()
        self.tools = {}
        for key, en, zh, fn in (
            ("plate", "Plate", "平板", lambda: self.new(features.plate())),
            ("case", "Case", "壳体", lambda: self.new(history.derived_case())),
            ("load", "Open copy", "打开副本", self.load),
            ("save", "Save as", "另存为", self.save),
            ("rc2", "RC2 copy", "RC2 副本", self.export_copy),
            ("undo", "Undo", "撤销", lambda: self.start(self.timeline.move(-1), "move")),
            ("redo", "Redo", "重做", lambda: self.start(self.timeline.move(1), "move")),
            ("zip", "Export ZIP", "导出 ZIP", lambda: self.save(True)),
        ):
            self.tools[key] = button("feature_" + key, self.t(en, zh), callback=fn, role="line")
            top.addWidget(self.tools[key])
        body = QHBoxLayout()
        layout.addLayout(body, 1)
        left, column = panel("surface", margin=(10, 12, 10, 12), gap=8)
        left.setFixedWidth(205)
        body.addWidget(left)
        self.revision = label("", "section")
        column.addWidget(self.revision)
        self.history_hint = label("", "hint", wrap=True)
        column.addWidget(self.history_hint)
        self.tools["rc12"] = button("feature_rc12", self.t("RC12 history…", "RC12 完整历史…"),
                                    self.t("Save all revisions for RC12, including undo and redo",
                                           "为 RC12 另存所有修订，保留撤销和重做"),
                                    callback=lambda: self.save(compat="RC12"), role="line", height=29)
        self.tools["review"] = button("feature_review", self.t("Review history…", "核对历史…"),
                                     self.t("Inspect formulas and references across all revisions",
                                            "核对全部修订的公式和引用"), callback=self.review, role="line", height=29)
        column.addWidget(self.tools["review"])
        column.addWidget(self.tools["rc12"])
        self.resume_button = button("resumeFeatureRecovery", self.t("Resume autosave…", "恢复自动保存…"),
                                    callback=self.resume_autosave, role="line", height=29)
        self.resume_button.hide()
        column.addWidget(self.resume_button)
        self.tree = QListWidget()
        self.tree.setObjectName("featureTree")
        self.tree.currentRowChanged.connect(self.select)
        column.addWidget(self.tree, 1)
        self.tools["cable"] = button("feature_cable", self.t("New cable box", "新建理线盒"),
                                     callback=self.new_cable, role="line")
        column.addWidget(self.tools["cable"])
        self.adds = []
        for kind in ("pocket", "hole", "array"):
            b = button("add_" + kind, "+  " + self.t(*NAMES[kind]), role="line",
                       callback=lambda key=kind: self.add(key))
            column.addWidget(b)
            self.adds.append(b)
        self.remove = button("removeCut", self.t("Remove cut", "移除切除特征"), role="quiet",
                             callback=self.delete)
        column.addWidget(self.remove)
        self.viewer = Viewport()
        self.viewer.set_dark(parent.dark)
        self.viewer.set_language(parent.lang)
        self.viewer.faceSelected.connect(self.pick)
        center = QVBoxLayout()
        angles = QHBoxLayout()
        self.views = {}
        for key, en, zh in (("iso", "Isometric", "等轴测"), ("interior", "Interior", "内视图"),
                            ("top", "Top", "俯视图")):
            self.views[key] = button("view_" + key, self.t(en, zh), role="line", height=29,
                                     callback=lambda k=key: self.viewer.set_view(k))
            angles.addWidget(self.views[key])
        angles.addStretch()
        self.impact_button = button("layoutImpact", self.t("Impact", "变更影响"), role="line", height=29,
                                    callback=self.show_impact)
        angles.addWidget(self.impact_button)
        self.tools["compare"] = button("feature_compare", self.t("Compare ZIP", "对照 ZIP"),
                                       role="line", height=29, callback=self.compare_export)
        angles.addWidget(self.tools["compare"])
        center.addLayout(angles)
        center.addWidget(self.viewer, 1)
        body.addLayout(center, 1)
        right, side = panel("surface", margin=(12, 12, 12, 12), gap=10)
        right.setFixedWidth(268)
        body.addWidget(right)
        self.title = label("", "section", wrap=True)
        side.addWidget(self.title)
        form, self.form = panel("fields", gap=7)
        self.scroll = scroll(form)
        side.addWidget(self.scroll, 1)
        self.build = button("featurePreview", self.t("Rebuild preview", "重建预览"),
                            callback=self.submit, role="action")
        side.addWidget(self.build)
        self.commit = button("keepFeature", self.t("Keep revision", "保留此版本"),
                             callback=self.accept_preview, role="action")
        side.addWidget(self.commit)
        self.cancel = button("cancelFeature", self.t("Cancel", "取消"), callback=self.reset, role="line")
        side.addWidget(self.cancel)
        self.metrics = label("", "mono", wrap=True)
        self.notice = label("", "hint", wrap=True)
        layout.addWidget(self.metrics)
        layout.addWidget(self.notice)
        self.mode = ""
        self.array_counts = None
        self.new_pitches = {}
        self.margin_buttons = {}
        self.profiles = getattr(parent, "profiles", None)
        self.recovery = history.Checkpoints(parent.recovery.root) if parent.recovery else None
        latest, self.damaged = self.recovery.read() if self.recovery else (None, False)
        self.reviewed_slots = None
        if self.recovery and self.profiles:
            try:
                if self.recovery._blocked():
                    self.reviewed_slots = self.recovery.review_interruption()
                    self.resume_button.show()
            except (ValueError, OSError):
                pass  # Keep the guard. The recovery notice explains the failure.
        self.persisted = None
        if latest is not None:
            self.start(latest, "recover")
        else:
            self.start(history.History.first(history.derived_case()), "initial")

    def dirty(self):
        resized = self.array_counts and self.array_counts != tuple(spin.value() for spin in self.counts)
        relation = self.diameter_choice is not None and self.diameter_choice.currentIndex() > 0
        return bool(self.mode or resized or relation or any(
            e.text().strip() != initial for e, initial in self.inputs.values()))

    def sync(self, *_):
        busy = self.pending is not None
        clean = not busy and not self.preview and not self.dirty()
        valid = self.timeline is not None
        self.resume_button.setEnabled(clean and valid and self.reviewed_slots is not None)
        self.impact_button.setVisible(bool(valid and ("ports" in self.timeline.current or
                                                     (self.preview and "ports" in self.preview[0].current))))
        self.impact_button.setEnabled(not busy and (clean or bool(self.preview)))
        for key, tool in self.tools.items():
            enabled = clean and (valid or key in ("load", "plate", "case", "cable"))
            if enabled and key == "undo":
                enabled = self.timeline.cursor > 0
            if enabled and key == "redo":
                enabled = self.timeline.cursor + 1 < len(self.timeline.revisions)
            tool.setEnabled(enabled)
        for control in [self.tree, *self.adds]:
            control.setEnabled(bool(valid and clean))
        self.remove.setEnabled(bool(clean and valid and self.tree.currentRow() >= 0
                                    and self.selected()["type"] in ("pocket", "hole", "array")))
        if self.route_button is not None:
            self.route_button.setEnabled(clean)
        if self.ports_button is not None:
            self.ports_button.setEnabled(clean)
        if self.splice_button is not None:
            self.splice_button.setEnabled(clean)
        if self.dimension_button is not None:
            self.dimension_button.setEnabled(clean)
        if self.outline_button is not None:
            self.outline_button.setEnabled(clean)
        if self.taper_button is not None:
            self.taper_button.setEnabled(clean)
        if self.release is not None:
            self.release.setEnabled(clean)
        self.scroll.setEnabled(not busy and not self.preview)
        self.build.setVisible(not self.preview)
        self.build.setEnabled(bool(valid and self.dirty() and not busy))
        self.cancel.setEnabled(not clean)
        self.commit.setVisible(bool(self.preview))
        if not busy and not self.preview and self.dirty():
            self.viewer.mark_rims({})
            self.notice.setText(self.t("Draft · rebuild or cancel before changing selection.",
                                       "草稿 · 请重建或取消，再切换特征。"))

        if not busy and not self.preview and self.diameter_choice is not None:
            peer = self.diameter_choice.currentData()
            self.group_hint.setText(self.group_summary)
            self.join_size.setVisible(bool(peer))
            if peer:
                self.check_join(peer)

    def check_join(self, peer):
        if ((self.array_counts and self.array_counts != tuple(s.value() for s in self.counts))
                or any(e.text().strip() != old for e, old in self.inputs.values())):
            self.build.setEnabled(False)
            self.notice.setText(self.t("Reset other edits and enter the shared size below the group.",
                                       "请先还原其他编辑，在孔径组下方填写联动直径。"))
            return
        spec = self.join_spec
        self.group_hint.setText(self.t("Proposed group", "拟联动组"))
        try:
            report = diameters.inspect_link(spec, self.selected()["id"], peer, self.join_size.text().strip() or None)
        except catalog.DesignError as exc:
            self.build.setEnabled(False)
            self.error(exc)
            return
        conflicts = report["conflicts"]
        tags = {t for pair in conflicts for t in pair} if conflicts else report["holes"]
        self.mark_holes(spec, tags)
        self.build.setEnabled(not conflicts)
        size, cap = report["diameter_mm"], report["maximum_mm"]
        group = ", ".join(report["members"])
        self.group_hint.setText(self.t("After link", "联动后") + f" · {group} · 1 ≤ Ø ≤ {cap:.9g} mm")
        text = group + f" · Ø{size:g} mm"
        if conflicts:
            text += self.t(f" · {len(conflicts)} conflicts · enter ≤ {cap:.9g} mm",
                           f" · {len(conflicts)} 处冲突 · 请改为 ≤ {cap:.9g} mm")
            text += " · " + report["limiting"]
        else:
            text += self.t(f" · {len(tags)} holes · limit {cap:.9g} mm",
                           f" · {len(tags)} 孔 · 上限 {cap:.9g} mm")
        if report["stays"]:
            text += self.t(" · Unchanged ", " · 保持原径 ") + ", ".join(report["stays"])
        self.notice.setText(text)

    def mark_holes(self, spec, tags):
        self.viewer.mark_rims({
            tag: dict(xy_mm=b["center"][:2], depth_mm=b["depth"], diameter_mm=2*b["radius"])
            for tag, b in spec["reference"]["bores"].items() if tag in tags})

    def group_changed(self):
        self.join_size.clear()
        if not self.diameter_choice.currentIndex():
            self.highlight(self.timeline.current, self.selected()["id"])
            self.notice.setText("")
        self.sync()
        if self.diameter_choice.currentData():
            self.scroll.ensureWidgetVisible(self.join_size)

    def discard_ok(self):
        if not self.timeline or (self.saved == self.timeline and not self.dirty() and not self.preview):
            return True
        return QMessageBox.question(self, self.windowTitle(),
                                    self.t("Discard unsaved feature work?", "放弃尚未保存的特征修改？"),
                                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes

    def reject(self):
        if self.pending or self.preview or self.dirty():
            self.reset()
        elif self.persisted == self.timeline or self.discard_ok():
            super().reject()

    def new_cable(self):
        from .routing import cable_box
        self.new(cable_box())

    def new(self, doc):
        if self.discard_ok():
            self.start(history.History.first(doc), "new")

    def start(self, timeline, action, focus=None):
        if self.pending or self.runner.busy:
            return
        if action == "preview" and timeline == self.timeline:
            self.reset()
            return
        try:
            self.runner.start(timeline.current)
        except (catalog.DesignError, JobError) as exc:
            self.error(exc)
            return
        self.pending = (timeline, action, focus)
        self.notice.setText(self.t("Building and reading STEP and STL…", "正在建模并回读 STEP 和 STL…"))
        self.sync()
        self.timer.start(45)

    def poll(self):
        try:
            product = self.runner.poll()
            if product is None:
                return
            timeline, action, focus = self.pending
            features.receipt(timeline.current, product)
        except (catalog.DesignError, JobError) as exc:
            self.timer.stop()
            self.pending = None
            self.sync()
            self.error(exc)
            return
        self.timer.stop()
        self.pending = None
        if action == "preview":
            self.preview = (timeline, product, focus)
            self.viewer.set_mesh(product.mesh, reset=False)
            self.highlight(timeline.current, focus)
            self.measure(product)
            note = self.preview_note(timeline.current)
            redo = len(self.timeline.revisions)-1-self.timeline.cursor
            if redo:
                note = self.t(f"Keeping replaces {redo} redo revision(s). Cancel to retain them. ",
                              f"保留预览会替换 {redo} 条重做记录，取消可保留。") + note
            elif len(self.timeline.revisions) == history.COUNT:
                note = self.t("Keeping removes the oldest revision. ", "保留预览会移除最早一条修订。") + note
            self.notice.setText(note)
            self.sync()
        else:
            if action in ("initial", "new", "open"):
                self.saved = timeline
            self.show_revision(timeline, product, focus)
            if action == "recover":
                self.persisted = timeline
                self.notice.setText(self.t("Feature session restored and checked.", "已恢复并核验组合特征。"))
            elif action != "initial":
                if action == "open":
                    self.notice.setText(self.t("Working in memory. Save as a new JSON for a separate copy.",
                                               "仅在内存中打开，另存新 JSON 才有独立副本。"))
                elif action == "new" and "routing" in timeline.current:
                    self.notice.setText(self.t("Edit ports and cuts on the outline. Save full history as JSON.",
                                               "选择轮廓修改双圆和开口。请另存 JSON 完整历史。"))
                if action != "open":
                    self.checkpoint()
            if self.recovery and action in ("initial", "recover"):
                self.recovery_notice(action == "recover")

    def resume_autosave(self):
        if not self.reviewed_slots or self.pending or self.preview or self.dirty():
            return
        name, _ = QFileDialog.getOpenFileName(
            self, self.t("Select the separate pending backup", "选择已另存的待处理档副本"), "", "JSON (*.json)")
        cancelled = self.t("Cancelled. Autosave stays paused.", "已取消，自动保存仍暂停。")
        if not name:
            self.notice.setText(cancelled)
            return

        def confirm(digest):
            prompt = self.t(
                "Verified the separate backup. Remove the pending record and resume on the next edit? "
                "This does not save the current screen or change the backup.",
                "独立副本核验一致。移除待处理档并从下一次修改开始自动保存？"
                "本次不会保存当前画面，已另存的副本也不会改变。")
            box = QMessageBox(QMessageBox.Question, self.t("Resume autosave", "恢复自动保存"),
                              prompt + "\nSHA-256 " + digest, QMessageBox.Yes | QMessageBox.Cancel, self)
            box.button(QMessageBox.Yes).setText(self.t("Resume on next edit", "下次修改时恢复"))
            box.button(QMessageBox.Cancel).setText(self.t("Cancel", "取消"))
            box.setDefaultButton(QMessageBox.Cancel)
            return box.exec() == QMessageBox.Yes

        try:
            ok = self.recovery.resume(self.profiles, Path(name), self.reviewed_slots,
                                      lambda: self.parent().lock.isLocked(), confirm)
        except (OSError, ValueError, RuntimeError):
            self.notice.setText(self.t(
                "Still paused. Check the exact pending backup, session and storage. Reopen after a source change.",
                "自动保存仍暂停。请检查待处理档的完整副本、会话锁和存储。来源改变后请重新打开。"))
            return
        if not ok:
            self.notice.setText(cancelled)
            return
        self.reviewed_slots = None
        self.resume_button.hide()
        self.notice.setText(self.t(
            "Autosave resumes on the next edit or undo/redo. Save current work separately.",
            "下次修改、撤销或重做时自动保存。请单独另存当前工作。"))

    def recovery_notice(self, restored):
        if self.damaged:
            state = (self.t("Using the previous snapshot. ", "已从前一份快照恢复。") if restored else
                     self.t("No readable snapshot. Showing a new example. ", "没有可读的快照。当前显示新示例。"))
            reason = self.recovery.read_reason or ("Cannot read the recovery file.", "无法读取恢复文件。")
            self.notice.setText(state + self.t(*reason) + self.t(
                " Recovery writes blocked. Save new JSON.", "恢复写入已阻止。请另存新 JSON。"))
        elif restored:
            # The current slot can be valid even when the other slot blocks rotation.
            try:
                self.recovery.check_formats()
            except catalog.DesignError as exc:
                self.notice.setText(self.t("Restored. Recovery writes blocked. Save new JSON. ",
                                           "已恢复。恢复写入已阻止，请另存新 JSON。") + self.t(exc.en, exc.zh))
            except (OSError, ValueError):
                self.notice.setText(self.t("Restored. Check recovery storage and save separately.",
                                           "已恢复。请检查恢复目录并单独另存。"))

    def preview_note(self, candidate):
        previous = self.timeline.current
        if features.V16 in (candidate["format"], previous["format"]):
            return self.t("Paired slots · check Impact. Save full v16 JSON separately.",
                          "双槽 · 请检查变更影响，单独保存完整 v16 历史。")
        if features.V15 in (candidate["format"], previous["format"]):
            return self.t("Angle · save v15 separately. Older editors cannot open it.",
                          "角度 · 请另存 v15 完整历史，旧版不能读取。")
        if features.V14 in (candidate["format"], previous["format"]):
            return self.t("Sloping channel · save v14 separately. RC12 cannot open it.",
                          "斜槽 · 请另存 v14 完整历史。RC12 不支持。")
        if features.V13 in (candidate["format"], previous["format"]):
            return self.t("Vertical channel · save full v13 separately. Undo retains redo.",
                          "竖槽 · 请另存 v13 完整历史。撤销仍保留重做记录。")
        if features.V12 in (candidate["format"], previous["format"]):
            return self.t("Round channel · save v12 separately. RC11 cannot read it.",
                          "圆端槽 · 请另存 v12 完整历史，RC11 无法打开。")
        if "routing" in candidate or "routing" in previous:
            return self.t("Routing · save full v11 separately. RC10 cannot read it.",
                          "理线开口 · 请另存 v11 完整历史，RC10 无法打开。")
        if "ports" in candidate or "ports" in previous:
            return self.t("Port edit · save full v10 history separately. RC10 cannot open it.",
                          "双圆编辑 · 请另存 v10 完整历史，RC10 无法打开。")
        if "sketch" in candidate and self.tree.currentRow() == 0:
            return self.t("Solved sketch · save v9 separately. RC9 cannot open it.",
                          "尺寸约束已求解 · 请另存 v9，RC9 无法打开。")
        if candidate["format"] in (features.V6, features.V7, features.V8) and self.tree.currentRow() == 0:
            n = len(candidate["features"][0]["points"])-1
            labels = []
            before_rows = {f["id"]: f for f in history.independent_rows(previous)}
            for item in history.independent_rows(candidate):
                if item["id"] not in before_rows:
                    continue

                def row_pose(doc, entry):
                    return (entry["columns"], *(doc["fields"][entry[k]]["mm"] for k in ("x", "y", "pitch_x")))

                before = row_pose(previous, before_rows[item["id"]])
                after = row_pose(candidate, item)
                if before != after:
                    labels.append(f"{item['id']} ×{before[0]} → ×{after[0]}  "
                                  f"({after[1]:g}, {after[2]:g})  ΔX {after[3]:g} mm")
            row_note = " · ".join(labels + [""])
            if "guide" in candidate:
                for role, letter in (("stop", "A"), ("guide", "B")):
                    i, token, _ = history.current_stop(candidate, role)
                    status = self.t("new", "新") if token != previous.get(role, {}).get("id") else self.t("kept", "保留")
                    labels.append(f"{letter} E{i+1} ({status})")
                return " · ".join(labels) + self.t(" · Save v8 separately (RC7/8 cannot open)", " · 请单独保存 v8 历史，RC7/8 无法打开")
            if "stop" in candidate:
                i, token, _ = history.current_stop(candidate)
                changed = token != previous.get("stop", {}).get("id")
                prefix = self.t("New stop", "新定位边") if changed else self.t("Retained stop", "保留定位边")
                return row_note + prefix + f" E{i+1} · " + self.t("Save v7 separately. RC8 cannot open it.",
                                                        "请另存 v7 历史，RC8 无法读取。")
            return row_note + self.t(f"{n} edges · save full history JSON", f"{n} 条边 · 请另存完整历史 JSON")
        if candidate["format"] == features.V5 and self.tree.currentRow() == 0:
            op = features.compile_design(candidate)["plan"]["ops"][0]
            a, b, c, d = op["setbacks"]
            land = op["size"][1] - b - d
            return self.t(f"Lower {a:g} × {b:g} · upper {c:g} × {d:g} · right edge {land:g} mm",
                          f"右下 {a:g} × {b:g} · 右上 {c:g} × {d:g} · 右侧直边 {land:g} mm")
        if self.follow is not None and self.follow.isChecked():
            profile = self.selected()["id"]
            target = next(f["id"] for f in previous["features"] if f.get("profile") == profile)

            def pose(spec):
                cut = next(op for op in spec["plan"]["ops"] if op["id"] == target)
                x, y, _ = cut["origin"]
                length, width, _ = cut["size"]
                return f"({editable(x)}, {editable(y)})  {editable(length)} × {editable(width)}"

            old, new = features.compile_design(previous), features.compile_design(candidate)
            bores = old["reference"]["bores"]
            shifted = {k for k, b in new["reference"]["bores"].items()
                       if b["center"] != bores[k]["center"]}
            self.viewer.select_ops(shifted | {target})
            summary = f"{target} · {pose(old)} → {pose(new)} mm"
            return summary + self.t(f" · {len(shifted)} holes moved", f" · {len(shifted)} 个孔移位")
        if self.diameter_choice is not None:
            key = self.selected()["id"]
            old, new = diameters.groups(previous), diameters.groups(candidate)
            if key in new and (old[key] != new[key] or
                               previous["fields"][old[key]] != candidate["fields"][new[key]]):
                peers = diameters.members(candidate, key)
                ref = features.compile_design(candidate)["reference"]
                tags = {op for op, owner in ref["owners"].items() if owner in peers}
                self.viewer.select_ops(tags)
                a, b = previous["fields"][old[key]]["mm"], candidate["fields"][new[key]]["mm"]
                action = ""
                if old[key] != new[key]:
                    action = self.t("Link · ", "联动 · ") if len(peers) > 1 else self.t("Separate · ", "解除联动 · ")
                return (action + f"Ø{a:g} → Ø{b:g} mm · " + ", ".join(peers)
                        + self.t(f" · {len(tags)} holes in this size group", f" · 同组共 {len(tags)} 孔"))
        if "driver" in previous and "driver" in candidate and not self.mode:
            item = self.selected()
            linked = history.linked_inputs(previous, item)
            old, new = previous["driver"]["params"], candidate["driver"]["params"]
            if any(old[k] != new[k] for k in linked):
                changes = [f"{k} {editable(old[k])} → {editable(new[k])}"
                           for k in old if old[k] != new[k]]
                return self.t("Driver changes", "驱动变化") + " (mm) · " + " · ".join(changes)
        hosts = {f["id"]: f["target"] for f in previous["features"] if "target" in f}
        moved = [f for f in candidate["features"] if f["id"] in hosts and f.get("target") != hosts[f["id"]]]
        if not moved:
            return self.t("Verified preview · keep or cancel", "已核验预览 · 保留或取消")
        old = features.compile_design(previous)["reference"]
        new = features.compile_design(candidate)["reference"]
        ids = {f["id"] for f in moved}
        tags = [k for k in old["bores"] if old["owners"][k] in ids]
        self.viewer.select_ops(set(tags))
        depth = f'{old["bores"][tags[0]]["depth"]:g} → {new["bores"][tags[0]]["depth"]:g} mm'
        route = f'{hosts[moved[0]["id"]]} → {moved[0]["target"]}'
        names = ", ".join(sorted(ids))
        return self.t(f"{route} · {len(tags)} holes · depth {depth} · XY kept · {names}",
                      f"{route} · {len(tags)} 孔 · 孔深 {depth} · XY 不变 · {names}")

    def error(self, exc):
        if isinstance(exc, catalog.DesignError):
            message = self.t(exc.en, exc.zh)
        elif isinstance(exc, JobError):
            message = self.t("Build failed · ", "重建失败 · ") + exc.code
        elif isinstance(exc, FileExistsError):
            message = self.t("Choose a new file name.", "请选择未使用的文件名。")
        else:
            message = self.t("Check file format, integrity and permissions.", "请检查文件格式、完整性与权限。")
        self.notice.setText(message)

    def measure(self, product):
        m = product.metrics
        prefix = f"{self.product.metrics['volume']:,.3f} → " if self.preview else ""
        self.metrics.setText(f"mm³   ·   B-rep   {prefix}{m['volume']:,.3f}      "
                             f"STEP   {m['step_volume']:,.3f}      STL   {m['stl_volume']:,.3f}")

    def accept_preview(self):
        args = self.preview
        self.preview = None
        self.show_revision(*args)
        self.checkpoint()

    def checkpoint(self):
        if not self.recovery:
            return
        try:
            self.recovery.update(self.timeline, automatic=True)
            self.persisted = self.timeline
        except catalog.DesignError as exc:
            self.persisted = None
            self.notice.setText(self.t("Recovery blocked. Save new JSON. ", "恢复写入已阻止。请另存新 JSON。")
                                + self.t(exc.en, exc.zh))
        except (ValueError, OSError):
            self.persisted = None
            self.notice.setText(self.t("Automatic recovery write failed. Save a new JSON file.",
                                       "自动恢复写入失败，请手动另存 JSON 文件。"))

    def show_revision(self, timeline, product, focus):
        refit = self.timeline is None or timeline == self.saved and len(timeline.revisions) == 1
        self.timeline, self.product = timeline, product
        self.tools["rc2"].setText(self.t("RC3 copy", "RC3 副本") if timeline.current["format"] in (features.V3, features.V4)
                                  else self.t("RC2 copy", "RC2 副本"))
        self.tools["rc2"].setVisible(timeline.current["format"] not in (features.V5, features.V6, features.V7, features.V8, features.V9, features.V10, features.V11, features.V12, features.V13, features.V14, features.V15, features.V16))
        self.viewer.set_mesh(product.mesh, reset=refit)
        if refit and any(f["type"] == "pocket" for f in timeline.current["features"]):
            self.viewer.set_view("interior")
        self.measure(product)
        self.revision.setText(self.t("Features", "特征树") + f"   {timeline.cursor+1} / {len(timeline.revisions)}")
        version = history.decode(timeline.pack(), history.LIMIT)["format"].split("/")[-1]
        hint = self.t("Save full JSON. ZIP omits history.", "另存完整 JSON。ZIP 不含历史。")
        if version == "16":
            hint = self.t("v15 cannot read paired history, even after undo. Keep the original JSON.",
                          "撤销后仍含双槽历史，v15 无法读取。请保留原 JSON。")
        elif version == "15":
            hint = self.t("Undo retains v15. Save separately from v14 and RC12.",
                          "撤销后仍为 v15。请与 v14 和 RC12 分开保存。")
        elif version == "14":
            hint = self.t("RC12 cannot read v14 even after undo. Keep full JSON separately.",
                          "撤销后仍为 v14，RC12 无法读取。请单独保存完整 JSON。")
        elif version == "13":
            hint = self.t("RC11 and v12 cannot read v13 after undo. Save a separate full JSON.",
                          "撤销后仍为 v13，RC11 和 v12 无法读取。请单独保存完整 JSON。")
        elif version == "12":
            hint = self.t("RC11 cannot open this history, even after undo. Keep the original.",
                          "即使已撤销，RC11 也无法读取此历史。请保留原件。")
        elif version in ("10", "11"):
            hint = self.t("RC10 cannot open this history, even after undo. Keep the original.",
                          "即使撤销，RC10 也无法读取这份历史。请保留旧版原件。")
        elif version == "9":
            hint = self.t("RC9 cannot open this history, even after undo. Keep the original.",
                          "RC9 无法读取此历史，即使已撤销。请保留原件。")
        elif version in ("7", "8"):
            hint = self.t("RC7/8 cannot open this history, even after undo. Keep the old JSON.",
                          "撤销后仍含新历史，RC7/8 无法打开。请保留旧 JSON。")
        elif version in ("5", "6"):
            hint = self.t("RC7 cannot open this history. Keep the old JSON.", "RC7 无法打开此历史。请保留旧 JSON。")
        self.history_hint.setText(f"v{version} · {hint}")
        self.tree.blockSignals(True)
        self.tree.clear()
        index = 0
        for i, f in enumerate(timeline.current["features"]):
            label = self.t(*NAMES[f["type"]])
            if i == 0 and "ports" in timeline.current:
                label += self.t(" + twin ports", " + 双圆开口")
                if "routing" in timeline.current:
                    label += self.t(" + routing", " + 理线")
            self.tree.addItem(f"{label}   ·   {f['id']}")
            if f["id"] == focus:
                index = i
        self.tree.setCurrentRow(index)
        self.tree.blockSignals(False)
        self.select(index)

    def reset(self):
        if self.pending:
            self.timer.stop()
            self.runner.cancel()
            self.pending = None
        self.preview = None
        if self.timeline:
            self.show_revision(self.timeline, self.product, self.selected()["id"])
        else:
            self.sync()
            self.notice.setText(self.t("Cancelled. Choose a part or open a file.", "已取消。请选择零件或打开文件。"))

    def selected(self):
        return self.timeline.current["features"][self.tree.currentRow()]

    def highlight(self, doc, key):
        items = doc["features"]
        for i, f in enumerate(items):
            if f["id"] == key and f["type"] in ("rectangle", "taper", "outline"):
                key = items[i+1]["id"]
                break
        owners = features.compile_design(doc)["reference"]["owners"]
        outline_id = items[0]["id"] if key == items[1]["id"] else None
        self.viewer.select_ops({op for op, owner in owners.items() if owner in (key, outline_id)})

    def pick(self, face):
        if face < 0 or not self.tree.isEnabled():
            return
        self.focus_slot = None
        op = self.product.mesh["faces"][face].get("op")
        doc = self.timeline.current
        key = features.compile_design(doc)["reference"]["owners"].get(op)
        for i, item in enumerate(doc["features"]):
            if item["id"] == key:
                self.tree.setCurrentRow(i)
                self.highlight(doc, key)
                if doc["format"] == features.V16 and op in ("tie_channel", "companion"):
                    self.focus_slot = op
                    self.viewer.select_ops({op})
                    tag = "A" if op == "tie_channel" else "B"
                    self.notice.setText(self.t("Channel "+tag+" selected · open routing to edit.",
                                               "已选槽 "+tag+" · 打开理线编辑。"))
                break

    def empty(self):
        self.inputs = {}
        self.mode = ""
        self.array_counts = None
        self.new_pitches = {}
        self.margin_buttons = {}
        self.route_button = self.ports_button = self.splice_button = self.dimension_button = self.outline_button = self.taper_button = None
        self.diameter_choice = None
        self.release = self.adopt = None
        self.follow = None
        self.edge_buttons = {}
        clear(self.form)
        self.scroll.verticalScrollBar().setValue(0)

    def field(self, prop, key, text, shared=()):
        caption = " / ".join(self.t(p.replace("_", " ").title(), FIELDS[p]) for p in shared or (prop,))
        self.form.addWidget(label(f"{caption}  ·  {key}", "small", wrap=True))
        edit = QLineEdit(text)
        edit.setObjectName("dim_" + key)
        edit.setMaxLength(512)
        edit.setMinimumHeight(30)
        self.inputs[key] = (edit, text)
        self.form.addWidget(edit)
        edit.textChanged.connect(self.sync)

    def select(self, index):
        self.focus_slot = None
        if index < 0:
            return
        self.empty()
        doc = self.timeline.current
        item = doc["features"][index]
        key = item["id"]
        self.title.setText(self.t(*NAMES[item["type"]]) + "   ·   " + key)
        self.highlight(doc, key)
        solved = features.compile_design(doc)["solved"]
        for attr in ("profile", "target"):
            if attr in item:
                self.form.addWidget(label(self.t("Reference", "引用") + "   " + item[attr], "hint"))
        if item["type"] == "pocket":
            children = [f["id"] for f in doc["features"] if f.get("target") == key]
            if children:
                self.release = button("release_pocket", self.t("Remove pocket, keep holes", "移除凹腔，保留孔位"),
                                      callback=self.release_pocket, role="line")
                self.form.addWidget(self.release)
                self.form.addWidget(label(", ".join(children) + " · " + self.t(
                    "Preview full-depth holes. Center, wall and pitch links freeze.",
                    "预览贯穿基体的孔。居中、持续边距与等边距将冻结为当前坐标和孔距。"), "hint", wrap=True))
        if item["type"] == "array":
            self.array_counts = (item["columns"], item["rows"])
            self.count_controls(self.array_counts)
        if index == 0 and item["type"] == "outline":
            self.dimension_button = button("dimensions", self.t("Sketch dimensions", "草图尺寸约束"),
                                           callback=self.edit_dimensions, role="line")
            self.form.addWidget(self.dimension_button)
            if "sketch" in doc:
                self.ports_button = button("ports", self.t("Twin circular ports", "双圆开口"),
                                           callback=self.edit_ports, role="line")
                self.form.addWidget(self.ports_button)
                if "ports" in doc:
                    self.route_button = button("routing", self.t("Window / blind channel", "矩形窗 / 平底盲槽"),
                                               callback=self.edit_route, role="line")
                    self.form.addWidget(self.route_button)
                    active = doc.get("routing", {})
                    labels = [self.t("Window", "矩形窗") if "window" in active else self.t("Window off", "矩形窗已关"),
                              self.t("Channel", "盲槽") if "channel" in active else self.t("Channel off", "盲槽已关")]
                    if "companion" in active:
                        labels.append(self.t("B mirrored", "B 镜像") if "mirror" in active["companion"]
                                      else self.t("B independent", "B 独立"))
                    self.form.addWidget(label("  ·  ".join(labels), "hint", wrap=True))
                self.splice_button = button("splice", self.t("Split / merge a notch", "拆边开口 / 合边"),
                                            callback=self.edit_splice, role="line")
                self.form.addWidget(self.splice_button)
        if index == 0 and item["type"] in ("rectangle", "outline") and "sketch" not in doc:
            self.outline_button = button("outline", self.t("Edit orthogonal sketch", "编辑正交草图"),
                                         callback=self.edit_outline, role="line")
            self.form.addWidget(self.outline_button)
        if index == 0 and item["type"] == "rectangle":
            self.taper_button = button("taper", self.t("Trim right corners", "设置右侧双斜边"),
                                       callback=self.begin_taper, role="line")
            self.form.addWidget(self.taper_button)
        if item["type"] == "taper":
            self.form.addWidget(label(self.t("X leftward, Y inward. Keep 1 mm straight.",
                                             "X 向左，Y 从上下边向内。直边 ≥ 1 mm。"),
                                      "hint", wrap=True))
        if item["type"] == "rectangle" and "x" in item:
            pocket = doc["features"][index + 1]["id"]
            ids = [f["id"] for f in doc["features"] if f.get("target") == pocket]
            if ids:
                self.follow = QCheckBox(self.t("Move holes with pocket", "随凹腔移动孔"))
                self.follow.setObjectName("move_pocket")
                self.form.addWidget(self.follow)
                self.form.addWidget(label(self.t(
                    "Edit position and size together. Center and equal margins follow the new pocket.",
                    "可同时调整位置与长宽，居中和等边距按新凹腔重算。") +
                    " · " + ", ".join(ids), "hint", wrap=True))
                choices = list(history.edge_choices(doc["features"], solved, pocket))
                if choices:
                    hint = label(self.t("This edit only · default left / bottom. Override by group.",
                                        "仅本次调整 · 默认随左边和下边，可按孔组选另一侧。"), "hint", wrap=True)
                    self.form.addWidget(hint)
                    hint.hide()
                    self.follow.toggled.connect(hint.setVisible)
                for group, axis in choices:
                    side = self.t("Right", "右边") if axis == "x" else self.t("Top", "上边")
                    box = QCheckBox(f"{group} · {side}")
                    box.setObjectName(f"follow_{group}_{axis}")
                    self.edge_buttons[group, axis] = box
                    self.form.addWidget(box)
                    box.hide()
                    self.follow.toggled.connect(box.setVisible)
        for prop in history.DIMENSIONS:
            if prop not in item or item[prop] in self.inputs:
                continue
            name = item[prop]
            value = solved[name]
            numeric = editable(float(value["mm"]))
            driver = value.get("driver")
            expr = doc.get("driver", {}).get("relations", {}).get(driver)
            shared = [p for p in history.DIMENSIONS if item.get(p) == name]
            linked = value.get("layout")
            initial = "=" + linked if linked else ("=" + expr if expr else numeric)
            if linked in features.SIDES:
                initial += " " + editable(value["offset"]) + " mm"
            self.field(prop, name, initial, shared)
            if linked in features.SIDES:
                self.form.addWidget(label(self.t("Wall link", "持续边距") +
                                          f" · {value['target']} · {prop.upper()} = {numeric} mm",
                                          "hint", wrap=True))
            center = item["type"] == "hole" and prop in ("x", "y")
            if ((center or linked in features.SIDES or prop in ("pitch_x", "pitch_y")) and not driver
                    and sum(f.get(k) == name for f in doc["features"] for k in history.DIMENSIONS) == 1):
                field = self.inputs[name][0]
                if linked:
                    caption = self.t("Freeze", "冻结") + f" · {numeric} mm"
                elif center:
                    caption = self.t("Center in host", "在宿主内居中") + " · " + prop.upper()
                else:
                    caption = self.t("Equal end margins", "两端等边距")
                replacement = numeric if linked else ("=center" if center else "=symmetric")
                control = button("margin_" + prop, caption, role="line", height=30,
                                 callback=lambda _=False, e=field, v=replacement: e.setText(v))
                self.margin_buttons[prop] = control
                self.form.addWidget(control)
            if driver:
                self.form.addWidget(label(self.t(f"ƒ Before · {driver} {numeric} mm",
                                                f"ƒ 修改前 · {driver} {numeric} mm"), "hint", wrap=True))
        eligible = diameters.groups(doc)
        if key in eligible and len(eligible) > 1:
            peers = diameters.members(doc, key)
            self.join_spec = features.compile_design(doc)
            maximum, cause = diameters.limit(self.join_spec, peers)
            self.group_summary = (self.t("Diameter group", "孔径组") + " · " + ", ".join(peers) +
                                  self.t(" · Fixed centers", " · 当前孔位") + f" Ø ≤ {maximum:.9g} mm · {cause}")
            self.group_hint = label(self.group_summary, "hint", wrap=True)
            self.form.addWidget(self.group_hint)
            choice = QComboBox()
            choice.setObjectName("diameter_group")
            choice.addItem(self.t("Keep diameter group", "保持当前孔径组"))
            if len(peers) > 1:
                choice.addItem(self.t("Make independent", "解除孔径联动"), "")
            seen = {eligible[key]}
            for other, dimension in eligible.items():
                if dimension not in seen:
                    seen.add(dimension)
                    choice.addItem(self.t("Share with ", "联动至 ") + f"{other} · Ø{solved[dimension]['mm']:g}", other)
            self.diameter_choice = choice
            self.form.addWidget(choice)
            self.join_size = QLineEdit()
            self.join_size.setMaxLength(64)
            self.join_size.setPlaceholderText(self.t("Shared Ø · blank keeps target", "联动直径 · 留空沿用目标值"))
            self.form.addWidget(self.join_size)
            self.join_size.hide()
            self.join_size.textChanged.connect(self.sync)
            choice.currentIndexChanged.connect(self.group_changed)
        for name, key in history.linked_inputs(doc, item).items():
            owners = [row["id"] for row in doc["features"] if any(
                doc["fields"].get(row.get(prop), {}).get("driver") == name
                for prop in history.DIMENSIONS)]
            names = ", ".join(owners)
            self.form.addWidget(label(self.t(
                f"Shared input {name} · {names}. Rebuild together with other edits.",
                f"共用输入 {name} · {names}。可与其他修改一次重建。"), "hint", wrap=True))
            self.field("linked", key, editable(float(solved[key]["mm"])))
        for name in history.indirect_inputs(doc, item):
            driver = doc["driver"]
            expr = driver["relations"].get(name)
            numeric = editable(float(driver["params"][name]))
            self.field("driver", "driver." + name, "=" + expr if expr else numeric)
            self.form.addWidget(label(self.t(
                f"ƒ Before · {name} {numeric} mm. Changes all dependent features.",
                f"ƒ 修改前 · {name} {numeric} mm。修改会影响所有依赖此参数的特征。"), "hint", wrap=True))
        if item["type"] in ("hole", "array"):
            self.form.addWidget(label(self.t(
                "Live offsets · X =left 10 or =right 10 · Y =bottom 8 or =top 8. Right/top use the last center.",
                "持续边距 · X 输入 =left 10 或 =right 10，Y 输入 =bottom 8 或 =top 8。右、上取末孔中心。"),
                "hint", wrap=True))
        if doc["format"] in (features.V5, features.V6, features.V7, features.V8, features.V9, features.V10, features.V11, features.V12, features.V13, features.V14, features.V15, features.V16) and item["type"] in ("hole", "array"):
            self.form.addWidget(label(self.t("Wall offsets use the bounding rectangle. Edges are checked separately.",
                                             "边距以外接矩形为基准，轮廓余量另行校验。"), "hint", wrap=True))
        elif item["type"] == "hole":
            self.form.addWidget(label(self.t(
                "Center follows the host on that axis. Save history separately. Use an RC3 copy for older builds.",
                "居中后该轴随宿主变化。请另存完整历史，回退 RC3 时导出副本。"), "hint", wrap=True))
        if self.array_counts:
            for prop in ("pitch_x", "pitch_y"):
                if prop not in item:
                    field = QLineEdit()
                    field.setObjectName("new_" + prop)
                    field.setPlaceholderText(self.t("New " + prop + " (mm)", "新" + FIELDS[prop] + " (mm)"))
                    field.setMinimumHeight(30)
                    self.new_pitches[prop] = field
                    self.form.addWidget(field)
            self.axes()
        self.form.addWidget(label(self.t("Lengths in mm · units such as 2 cm accepted. ƒ fields accept formulas. Clear a formula to freeze.",
                                          "默认毫米，可输入 2 cm。ƒ 字段可用公式，清空公式冻结尺寸。"), "small", wrap=True))
        self.form.addStretch()
        self.notice.setText(self.t("Select a feature or click a face.", "选择特征或点选模型表面。"))
        self.sync()

    def count_controls(self, values):
        self.counts = []
        row = QHBoxLayout()
        for axis, value in zip(("X", "Y"), values):
            row.addWidget(label(axis, "small"))
            count = QSpinBox()
            count.setRange(1, 6)
            count.setValue(value)
            count.setObjectName("count" + axis)
            count.setAccessibleName(self.t(axis + " count", axis + " 数量"))
            count.setKeyboardTracking(True)
            count.valueChanged.connect(self.axes)
            self.counts.append(count)
            row.addWidget(count)
        self.form.addLayout(row)

    def axes(self, *_):
        item = self.selected() if self.array_counts else {}
        for spin, prop in zip(self.counts, ("pitch_x", "pitch_y")):
            active = spin.value() > 1
            if prop in self.margin_buttons:
                self.margin_buttons[prop].setEnabled(active)
            if prop in self.new_pitches:
                self.new_pitches[prop].setVisible(active)
            name = item.get(prop, prop)
            if name in self.inputs and (self.mode or list(item.values()).count(name) == 1):
                field, original = self.inputs[name]
                if not active and field.text() != original:
                    field.setText(original)
                field.setEnabled(active)
        self.sync()

    def add(self, kind):
        self.empty()
        self.mode = kind
        self.title.setText("+   " + self.t(*NAMES[kind]))
        if kind == "pocket":
            fields = dict(x=24, y=16, length=72, width=48, depth=5)
            items = self.timeline.current["features"]
            base = next(f["id"] for f in items if f["type"] == "extrude")
            if any(f.get("target") == base for f in items):
                self.adopt = QCheckBox(self.t("Keep enclosed holes", "保留腔内已有孔"))
                self.adopt.setObjectName("adopt_holes")
                self.form.addWidget(self.adopt)
                self.form.addWidget(label(self.t(
                    "Whole groups only. Keep XY through the floor. Center, wall and pitch links freeze.",
                    "仅接收完整孔组。保持 XY 并贯穿腔底，冻结居中、持续边距与等边距。"), "hint", wrap=True))
        else:
            self.target = QComboBox()
            self.target.setObjectName("cutTarget")
            for f in self.timeline.current["features"]:
                if f["type"] in ("extrude", "pocket"):
                    self.target.addItem(f["id"])
            self.form.addWidget(label(self.t("Through target", "贯穿目标"), "small"))
            self.form.addWidget(self.target)
            selected = self.selected()
            self.target.setCurrentText(selected.get("target", selected["id"]))
            fields = history.suggested_cut(self.timeline.current, self.target.currentText(), kind == "array")
            self.target.currentTextChanged.connect(self.retarget)
            if kind == "array":
                self.count_controls((2, 2))
        for key, value in fields.items():
            self.field(key, key, str(value))
        self.form.addStretch()
        self.sync()

    def retarget(self, target):
        defaults = history.suggested_cut(self.timeline.current, target, self.mode == "array")
        for key, value in defaults.items():
            field, original = self.inputs[key]
            if field.text() == original:
                self.inputs[key] = (field, str(value))
                field.setText(str(value))

    def edit_route(self):
        from .routing_editor import RoutingDialog
        box = RoutingDialog(self, self.timeline.current)
        if self.focus_slot == "companion" and self.timeline.current["format"] == features.V16:
            box.tabs.setCurrentIndex(1)
        self.preview_sketch(box)

    def edit_ports(self):
        from .sketch_editor import DimensionDialog
        self.preview_sketch(DimensionDialog(self, self.timeline.current, pair=True))

    def edit_splice(self):
        from .splice_editor import SpliceDialog
        self.preview_sketch(SpliceDialog(self, self.timeline.current))

    def edit_dimensions(self):
        from .sketch_editor import DimensionDialog
        self.preview_sketch(DimensionDialog(self, self.timeline.current))

    def preview_sketch(self, box):
        if box.exec() and box.candidate:
            try:
                self.start(self.timeline.change(box.candidate["design"]), "preview", self.selected()["id"])
            except catalog.DesignError as exc:
                self.error(exc)

    def edit_outline(self):
        from .outline_editor import OutlineDialog
        box = OutlineDialog(self, self.timeline.current)
        if box.exec() and box.candidate:
            try:
                self.start(self.timeline.change(box.candidate["design"]), "preview", self.selected()["id"])
            except catalog.DesignError as exc:
                self.error(exc)

    def begin_taper(self):
        self.empty()
        self.mode = "taper"
        self.title.setText(self.t("Right corner setbacks", "右侧双斜边退距"))
        self.form.addWidget(label(self.t("X from right, Y from bottom or top. Leave at least 1 mm on each edge.",
                                         "X 从右边向左，Y 从下边或上边向内。各直边至少保留 1 mm。"),
                                  "hint", wrap=True))
        size = features.compile_design(self.timeline.current)["plan"]["ops"][0]["size"]
        for prop in features.TRIMS:
            self.field(prop, prop, editable(max(1, min(size[:2])/8)))
        self.form.addStretch()
        self.sync()

    def submit(self):
        doc = self.timeline.current
        try:
            if self.mode == "taper":
                result = history.taper(doc, [self.inputs[k][0].text().strip() for k in features.TRIMS])
                focus = self.selected()["id"]
            elif self.mode:
                params = {k: e.text().strip() for k, (e, _) in self.inputs.items()}
                target = None if self.mode == "pocket" else self.target.currentText()
                counts = [spin.value() for spin in self.counts] if self.mode == "array" else []
                result, focus = history.append(doc, self.mode, target, params, *counts,
                                               adopt=self.adopt is not None and self.adopt.isChecked())
            else:
                changes = {}
                for key, (e, old) in self.inputs.items():
                    text = e.text().strip()
                    if text != old:
                        if not text and "layout" in doc["fields"].get(key, {}):
                            changes[key] = features.compile_design(doc)["solved"][key]["mm"]
                        else:
                            changes[key] = None if not text and old.startswith("=") else text
                resize = None
                if self.array_counts:
                    counts = tuple(spin.value() for spin in self.counts)
                    if counts != self.array_counts:
                        pitches = {prop: field.text().strip() for prop, field in self.new_pitches.items()}
                        resize = (self.tree.currentRow(), *counts, pitches)
                choice = self.diameter_choice
                if choice is not None and choice.currentIndex() > 0:
                    if changes or resize:
                        history.reject("Preview the diameter link separately from size changes.",
                                       "请将孔径联动和尺寸变化分开预览。")
                    peer = choice.currentData()
                    result = diameters.change(doc, self.selected()["id"], "share" if peer else "detach",
                                              peer, self.join_size.text().strip() or None)
                elif choice is not None and not resize and changes.keys() == {self.selected()["diameter"]}:
                    result = diameters.change(doc, self.selected()["id"], "size", next(iter(changes.values())))
                elif self.follow is not None and self.follow.isChecked():
                    sketch = self.selected()
                    props = ("x", "y", "length", "width")
                    if changes.keys() - {sketch[k] for k in props}:
                        history.reject("Edit formula inputs separately.", "请单独修改公式输入。")
                    target = doc["features"][self.tree.currentRow() + 1]["id"]
                    values = {k: changes[sketch[k]] for k in props if sketch[k] in changes}
                    far = {key for key, box in self.edge_buttons.items() if box.isChecked()}
                    result = history.fit_pocket(doc, target, values, far_edges=far)
                else:
                    result = history.edit(doc, changes, resize=resize)
                focus = self.selected()["id"]
            self.start(self.timeline.change(result), "preview", focus)
        except catalog.DesignError as exc:
            self.error(exc)
            if isinstance(exc, features.Conflict) and exc.code == "slope":
                self.mark_holes(features.compile_design(doc), {exc.conflicts[0]})
                prop = exc.conflicts[1]
                name = prop if self.mode else self.selected().get(prop)
                if name in self.inputs:
                    self.scroll.ensureWidgetVisible(self.inputs[name][0])
            if isinstance(exc, diameters.DiameterLimit):
                self.mark_holes(features.compile_design(self.timeline.current), exc.targets)
            if isinstance(exc, features.Conflict) and exc.pitch:
                prop = "pitch_" + exc.pitch[0].lower()
                item = self.selected()
                if self.mode == "array" or (not self.mode and item["id"] == exc.conflicts[0].split("__")[0]):
                    key = prop if self.mode else item.get(prop)
                    field = self.inputs[key][0] if key in self.inputs else self.new_pitches.get(prop)
                    if field is not None and field.isEnabled():
                        field.setFocus()
                        field.selectAll()
                        # A focused cursor can be visible while the row is mostly clipped.
                        point = field.mapTo(self.scroll.widget(), field.rect().center())
                        self.scroll.ensureVisible(point.x(), point.y(), 0, field.height() + 20)

    def release_pocket(self):
        try:
            result = history.release_pocket(self.timeline.current, self.selected()["id"])
            self.start(self.timeline.change(result), "preview", result["features"][1]["id"])
        except catalog.DesignError as exc:
            self.error(exc)

    def delete(self):
        try:
            result = history.remove(self.timeline.current, self.tree.currentRow())
            self.start(self.timeline.change(result), "preview")
        except catalog.DesignError as exc:
            self.error(exc)

    def show_impact(self):
        from .impact_editor import ImpactDialog
        before = self.timeline.current
        after = self.preview[0].current if self.preview else before
        ImpactDialog(self, before, after).exec()

    def compare_export(self):
        from .feature_compare import compare

        name, _ = QFileDialog.getOpenFileName(
            self, self.t("Compare ZIP with current revision", "与当前版本对照"), "", "ZIP (*.zip)")
        if not name:
            return
        self.viewer.select_ops(set())
        try:
            report = compare(Path(name), self.timeline.current, self.product)
        except (OSError, ValueError):
            self.notice.setText(self.t("Cannot compare. Choose a valid Forge feature ZIP.",
                                       "无法对照，请选择有效的 Forge 组合特征 ZIP。"))
            return
        if report["matches"]:
            self.notice.setText(self.t("Match · current design, STEP bytes and STL surface.",
                                       "对照通过 · 当前设计、STEP 字节与 STL 表面一致。"))
            return
        checks, rims = report["checks"], report["changed_stl_rims"]
        if not checks["active_design"] and checks["step_bytes"] and checks["stl_receipt"] and report["same_stl_surface"]:
            self.notice.setText(self.t("Mismatch · same STEP and STL geometry, different design. Check sources in Impact.",
                                       "不一致 · STEP 和 STL 几何相同，设计不同。请在变更影响中核对驱动来源。"))
            return
        issues = []
        if not checks["active_design"]:
            issues.append(self.t("design", "设计"))
        if not checks["step_bytes"]:
            issues.append(self.t("STEP bytes", "STEP 字节"))
        if not checks["stl_receipt"]:
            issues.append(self.t("STL receipt", "STL 收据"))
        if not report["same_stl_surface"]:
            issues.append(self.t("STL surface", "STL 表面"))
        message = self.t("Mismatch · ", "不一致 · ") + " / ".join(issues)
        if rims:
            self.viewer.mark_rims(rims)
            ids = ", ".join(list(rims)[:4]) + ("…" if len(rims) > 4 else "")
            message += self.t(" · Expected bore outlines differ at ",
                              f" · 当前模型有 {len(rims)} 个孔的轮廓不符，见 ") + ids
            if len(rims) == 1:
                bore = next(iter(rims.values()))
                x, y = bore["xy_mm"]
                message += f"  ({x:g}, {y:g})  Ø{bore['diameter_mm']:g} mm"
        self.notice.setText(message)

    def review(self):
        from .native_review import inspect
        try:
            _, report = inspect(self.timeline.pack())
            HistoryReview(self, report).exec()
        except ValueError as exc:
            self.error(exc)

    def load(self):
        from .native_review import inspect
        if not self.discard_ok():
            return
        name, _ = QFileDialog.getOpenFileName(self, self.t("Open a working copy · keep the original JSON", "打开工作副本 · 保留原始 JSON"), "", "JSON (*.json)")
        if name:
            try:
                if self.profiles and self.profiles.reserved(Path(name)):
                    self.notice.setText(self.t(
                        "Close editors and use forge-cad gui --feature-copies first. Open the saved JSON.",
                        "请关闭编辑器，先用 forge-cad gui --feature-copies 另存，再打开独立 JSON。"))
                    return
                timeline, report = inspect(read_limited(Path(name), history.LIMIT))
                confirm = report["standalone"] or any(row["migration"] for row in report["revisions"])
                if confirm and not HistoryReview(self, report, opening=True).exec():
                    return
                self.start(timeline, "open")
            except (ValueError, OSError) as exc:
                self.error(exc)

    def export_copy(self):
        rc3 = self.timeline.current["format"] in (features.V3, features.V4)
        version = "RC3" if rc3 else "RC2"
        loss = (self.t("Hole centers become fixed coordinates. Equal margins remain linked.",
                       "居中孔坐标将被冻结，等边距阵列保留联动。") if rc3 else
                self.t("Equal margins become fixed pitches.", "等边距将变为固定孔距。"))
        if self.timeline.current["format"] == features.V4:
            loss += self.t(" Wall offsets also freeze.", " 持续边距也会冻结。")
        answer = QMessageBox.question(
            self, self.t(f"Export {version} copy", f"导出 {version} 副本"),
            loss + self.t(" Only the current revision is copied. Save the original history separately. Continue?",
                          "仅复制当前修订。请单独保存原工程历史。继续吗？"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer == QMessageBox.Yes:
            self.save(compat=version)

    def save(self, archive=False, *, compat=None):
        if compat == "RC12":
            try:
                checked = self.timeline.rc12_copy()
            except ValueError as exc:
                self.error(exc)
                return
        ext = "zip" if archive else "json"
        name, _ = QFileDialog.getSaveFileName(
            self, self.t("Save a new file", "另存新文件"),
            "features.rc12.json" if compat == "RC12" else "features." + ext, f"Forge (*.{ext})",
            options=QFileDialog.DontConfirmOverwrite)
        if not name:
            return
        path = Path(name)
        try:
            if self.profiles and self.profiles.reserved(path):
                self.notice.setText(self.t("Choose a file outside recovery storage.", "请在恢复目录之外另存文件。"))
                return
            if compat == "RC12":
                history.write_rc12(path, checked)
                count = len(self.timeline.revisions)
                redo = count - self.timeline.cursor - 1
                self.notice.setText(self.t(f"RC12 JSON saved · revisions {count} · redo {redo} · ",
                                           f"RC12 JSON 已另存 · 共 {count} 次修订 · 可重做 {redo} 次 · ") + path.name)
                return
            if path.suffix.lower() != "." + ext:
                raise ValueError()
            doc = self.timeline.current
            if compat:
                data = self.timeline.rc3_copy() if compat == "RC3" else self.timeline.rc2_copy()
            elif archive:
                info = features.receipt(doc, self.product)
                data = archive_data(features.dumps(doc), self.product, info)
                check_bundle(data, features_only=True)
            else:
                data = self.timeline.checked()
            if archive or compat:
                atomic_write(path, data)
            else:
                history.write_checked_copy(path, data)
                self.saved = self.timeline
            title = self.t(f"{compat} copy only · no history", f"仅已导出 {compat} 副本 · 无历史") if compat else self.t("Saved", "已保存")
            if archive:
                title = self.t("Active design only · save history separately as JSON",
                               "仅导出当前设计 · 完整历史请另存 JSON")
            self.notice.setText(title + "   ·   " + path.name)
        except (ValueError, OSError) as exc:
            self.error(exc)


class HistoryReview(QDialog):
    """Inspect any retained row without moving the editor cursor or rebuilding a solid."""

    def __init__(self, parent, report, opening=False):
        super().__init__(parent)
        from PySide6.QtWidgets import QPlainTextEdit

        t = parent.t
        rows = report["revisions"]
        self.setObjectName("nativeHistoryReview")
        self.setWindowTitle(t("Review full history", "核对完整历史"))
        self.resize(800, 494)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(10)
        head = QHBoxLayout()
        layout.addLayout(head)
        head.addWidget(label(t("Review before opening", "打开前核对转换") if opening else
                             t("Editing history", "编辑历史"), "title"))
        head.addStretch()
        undo, redo = report["undo"], report["redo"]
        head.addWidget(label(t(f"Active {undo+1} / {len(rows)}    Undo {undo}    Redo {redo}",
                               f"当前 {undo+1} / {len(rows)}    可撤销 {undo} 次    可重做 {redo} 次"), "badge"))
        if opening and report["standalone"]:
            intro = t("A single design has no undo or redo. Check any marked changes. Save a separate full JSON.",
                      "单份设计没有撤销或重做记录。请核对标记的变化，另存独立的完整 JSON。")
        elif opening:
            intro = t("Review the marked conversions. Opening changes only the in-memory copy. Save a new JSON.",
                      "请核对标记的转换。打开后仅在内存中工作，需另存新 JSON。")
        else:
            intro = t("Select a revision to inspect its inputs. This leaves the active revision unchanged.",
                      "选择任一修订查看驱动来源。查看时不会移动当前修订。")
        layout.addWidget(label(intro, "label", wrap=True))
        body = QHBoxLayout()
        layout.addLayout(body, 1)
        picker = QListWidget()
        picker.setObjectName("reviewRows")
        picker.setAccessibleName(t("Revisions", "修订列表"))
        picker.setMinimumWidth(210)
        body.addWidget(picker, 2)
        side = QVBoxLayout()
        body.addLayout(side, 5)
        title = label("", "hint", name="reviewTitle", wrap=True)
        side.addWidget(title)
        detail = QPlainTextEdit()
        detail.setReadOnly(True)
        detail.setObjectName("reviewDetail")
        detail.setAccessibleName(t("Inputs and changes", "驱动来源与变更"))
        side.addWidget(detail, 1)
        roles = dict(active=t("Active", "当前"), undo=t("Undo", "撤销"), redo=t("Redo", "重做"))
        for row in rows:
            tag = "v"+row["native"].split("/")[-1]
            if row["migration"]:
                tag += t(" · Convert", " · 转换")
            elif row["changes"] and row["same_operations"]:
                tag += t(" · Inputs", " · 来源")
            picker.addItem(f'{row["revision"]:02}   {roles[row["role"]]}   {tag}')

        def select(i):
            if i < 0:
                return
            row = rows[i]
            if row["migration"]:
                msg = t("Stored fields will change on opening", "打开时会转换以下存储字段")
            elif row["changes"] and row["same_operations"]:
                msg = t("Same operations, different inputs. Future edits can diverge.",
                        "建模操作相同，输入不同。后续编辑的结果可能不同。")
            elif i == 0:
                msg = t("First retained revision", "首个保留的修订")
            else:
                msg = t("Changed operations", "建模操作有变化") if row["changes"] else t("Unchanged", "与上次相同")
            title.setText(msg)
            detail.setPlainText(self.describe(row, t))
        picker.currentRowChanged.connect(select)
        picker.setCurrentRow(next((i for i, r in enumerate(rows) if r["migration"]), undo))
        actions = QHBoxLayout()
        layout.addLayout(actions)
        actions.addWidget(label(t("Design data only. Verify exported geometry separately.",
                                  "此处仅核对设计数据。导出几何需另行验证。"), "small", wrap=True), 1)
        close = button("reviewClose", t("Cancel", "取消") if opening else t("Close", "关闭"),
                       callback=self.reject, role="line")
        close.setDefault(True)
        actions.addWidget(close)
        if opening:
            accept = button("reviewOpen", t("Open in memory", "在内存中打开"), callback=self.accept, role="action")
            accept.setAutoDefault(False)
            actions.addWidget(accept)

    @staticmethod
    def describe(row, t):
        import json

        def value(x):
            return json.dumps(x, ensure_ascii=False, sort_keys=True) if x is not None else "—"

        def changes(items, title):
            if items:
                lines.extend(["", title])
                for item in items:
                    lines.append(f'{item["path"]}   {value(item.get("before"))} → {value(item.get("after"))}')

        lines = [row["source"] + (" → " + row["native"] if row["source"] != row["native"] else "")]
        changes(row["migration"], t("On opening", "打开时转换"))
        links = row["bindings"]
        for name, ref in links["datums"].items():
            role = dict(channel="A", companion="B").get(name, name)
            lines.append(f'{role}   {ref["profile"]} / {ref["edge"]}   {ref["start"]} → {ref["end"]}')
            if "mode" in ref:
                mode = t("mirrors A", "镜像 A") if ref["mode"] == "mirror" else t("independent", "独立驱动")
                lines.append(f'    {mode}   ·   {t("offset", "内偏")} {ref["offset"]}')
        for name, expr in links["formulas"].items():
            lines.append(f'{name} = {expr["expression"]}   →   {expr["mm"]:g} mm')
        changes(row["changes"], t("From previous revision", "与上一修订相比"))
        for key, rules in links["rules"].items():
            lines.extend(["", t("Sketch equations", "草图方程") if key == "sketch" else t("Port equations", "双圆方程")])
            lines.extend(rules)
        lines.extend(["", t("Dimensions and sources", "尺寸与来源")])
        for name, field in links["fields"].items():
            if "mm" in field:
                text = f'{field["mm"]} mm · {field["source"]}'
            elif "driver" in field:
                text = "driver." + field["driver"]
            else:
                text = value(field)
            lines.append(f"{name} ← {text}")
        return "\n".join(lines)
