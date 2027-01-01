"""Human approval, local audit history, help and delivery choices."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem, QMessageBox, QVBoxLayout,
)

from . import graph, AUTHOR, CONTACT, __version__, catalog, intent
from .delivery import export
from .plugins import compile_design
from .projects import CopyRetained, Timeline, UnsupportedRevision
from .switching import CopyUnconfirmed, OlderSessionBusy, Record, SelectionChanged, Unavailable
from .widgets import button, dialog, glyph, label, line, pair, panel, popup, pretty, scroll


class Dialogs:
    def examples_menu(self):
        suggestions = [
            self.t("Increase width by 5 mm", "宽度增加 5 毫米"),
            self.t("Set hole diameter to 6 mm", "把孔径改为 6 毫米"),
            self.t("Make a 110 x 60 x 70 mm bracket with 8 mm holes", "做一个 L 形支架，长 110 mm，孔距 72 mm，孔径 8 mm"),
            self.t("Open enclosure 120 x 80 x 40 mm, wall thickness 3 mm", "开口外壳 120×80×40 mm，壁厚 3 mm，孔径 4 mm"),
            self.t("Locating fixture, jaw opening 60 mm", "定位夹具，开口 60 mm，钳口厚度 16 mm"),
        ]
        popup(self.examples, [(s, lambda text=s: self.fill_prompt(text)) for s in suggestions])

    def fill_prompt(self, text):
        self.prompt.setText(text)
        self.prompt.setFocus()
        self.prompt.selectAll()

    def review(self):
        if self.runner.busy or not self.ensure_clean():
            return
        if not self.prompt.text().strip():
            self.examples_menu()
            return
        self.notice.hide()
        current = self.timeline.current if self.product else None
        try:
            doc = self.timeline.document
            candidate = intent.parse(self.prompt.text(), current,
                                     linked=doc if current and doc["schema"] == 2 else None)
            proposal = graph.flatten(candidate) if candidate["schema"] == 2 else candidate
            spec = compile_design(proposal)
        except catalog.DesignError as exc:
            self.message(self.t("Check the request", "请核对指令"), getattr(exc, self.lang))
            return
        if current == proposal and doc == candidate:
            self.message(self.t("No change", "尺寸没有变化"), self.t(
                "This request matches the current design.", "指令与当前设计一致，可直接查看或导出。"))
            return
        title = self.t("Review the design", "确认建模意图")
        view, stack = dialog(self, "proposal", title, 445)
        part = catalog.PARTS[proposal["kind"]]
        row = QHBoxLayout()
        row.addWidget(glyph(proposal["kind"], self.c["hot"], 24))
        row.addWidget(label(part["name"][self.lang], "section"))
        row.addStretch()
        row.addWidget(label(self.t("Millimeters", "毫米") + "  ·  mm", "badge"))
        stack.addLayout(row)
        details, fields = panel("surface", margin=(15, 13, 15, 13), gap=9)
        before = current["params"] if current and current["kind"] == proposal["kind"] else {}
        for key, field in part["fields"].items():
            value = proposal["params"][key]
            changed = key in before and value != before[key]
            text = f"{pretty(before[key])}   →   {pretty(value)}" if changed else pretty(value)
            pair(fields, field["name"][self.lang], text, role="hint" if changed else "section")
        stack.addWidget(details)
        ops = spec["plan"]["ops"]
        stack.addWidget(label(f"{spec['recipe']}   →   {spec['kernel']}", "mono"))
        stack.addWidget(label(self.t(
            f"{len(ops)} features. Build a local solid and verify STEP and STL in temporary storage. "
            "The project changes only on success.",
            f"共 {len(ops)} 个特征。将在本机创建实体并临时写出、回读 STEP 与 STL。通过后才更新工程。"),
            "label", wrap=True))
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button("reject", self.t("Back", "返回修改"), callback=view.reject, role="line"))
        approve = button("approve", self.t("Approve & build", "确认并建模"), callback=view.accept, role="action")
        approve.setDefault(True)
        row.addWidget(approve)
        stack.addLayout(row)
        view.accepted.connect(lambda: self.apply_design(candidate, "prompt"))
        view.open()

    def preview_graph(self, timeline, action, product):
        from .viewport import Viewport

        base = self.timeline
        view, stack = dialog(self, "graphPreview", self.t("Review rebuilt solid", "核对重建结果"), 650)
        views = QHBoxLayout()
        for title, item in ((self.t("Current", "当前"), self.product),
                            (self.t("Proposed", "候选"), product)):
            column = QVBoxLayout()
            column.addWidget(label(f"{title}    {item.metrics['volume']:,.3f} mm³", "section"))
            viewport = Viewport()
            viewport.setMinimumSize(260, 222)
            viewport.set_language(self.lang)
            viewport.set_dark(self.dark)
            viewport.set_mesh(item.mesh)
            pose = viewport.camera_state()
            viewport.restore_camera((*pose[:3], 1.45, pose[-1]))
            column.addWidget(viewport)
            views.addLayout(column)
        stack.addLayout(views)
        stack.addWidget(label(self.t("STEP and STL read back · independent fit per view",
                                     "STEP 与 STL 已回读 · 两侧视图分别适配比例"), "ok"))
        details, rows = panel(gap=7)
        for change in graph.diff(base.document, timeline.document):
            key = change["field"]
            name = catalog.PARTS[timeline.current["kind"]]["fields"][key]["name"][self.lang]
            pair(rows, f"{name}  ·  {key}",
                 f"{pretty(change['before'])}  →  {pretty(change['after'])} mm")
            formula = change["relation"]
            previous = change["before_relation"]
            if previous or formula:
                text = formula if previous == formula else f"{previous or '—'}  →  {formula or '—'}"
                rows.addWidget(label(text, "hint", wrap=True))
        area = scroll(details)
        area.setMinimumHeight(130)
        stack.addWidget(area)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(button("discardGraph", self.t("Back to draft", "返回草稿"),
                                 callback=view.reject, role="line"))
        buttons.addWidget(button("commitGraph", self.t("Keep revision", "保留此版本"),
                                 callback=view.accept, role="action"))
        stack.addLayout(buttons)

        def finish(result):
            if self.closing or self.timeline != base or self.runner.busy:
                return
            if result:
                self.commit_product(timeline, action, product)
            else:
                self.sync_controls()
                self.feedback(self.t("Draft retained. Model unchanged.", "已保留草稿，模型未更改。"), "hint")

        view.finished.connect(finish)
        view.open()

    def export_menu(self):
        if not self.product or self.runner.busy or not self.ensure_clean():
            return
        popup(self.export_button, [
            (self.t("Verified bundle  ·  ZIP", "核验交付包  ·  ZIP"), lambda: self.save_as("zip")),
            ("", None),
            (self.t("STEP  ·  solid", "STEP  ·  实体"), lambda: self.save_as("step")),
            (self.t("STL  ·  binary mesh", "STL  ·  二进制网格"), lambda: self.save_as("stl")),
            (self.t("Receipt  ·  JSON", "检查回执  ·  JSON"), lambda: self.save_as("json")),
        ])

    def open_file(self):
        if self.runner.busy or not self.ensure_clean():
            return
        if self.product and self.has_unsaved() and len(self.timeline.revisions) > 1:
            answer = QMessageBox.question(
                self, self.t("Open another design", "打开其他工程"),
                self.t("The current history has unsaved changes. Save before opening?",
                       "当前历史有未保存的更改。打开前是否先保存？"),
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save,
            )
            if answer == QMessageBox.Cancel or (answer == QMessageBox.Save and not self.save_file()):
                return
        name, _ = QFileDialog.getOpenFileName(
            self, self.t("Open design", "打开工程"), "", "Forge (*.forge *.json)")
        if name:
            self.open_path(Path(name))

    def open_path(self, path):
        if self.profiles and self.profiles.reserved(Path(path)):
            self.message(self.t("Recovery folder", "恢复目录"), self.t(
                "Open a separate .forge file. Use Version copies in a normal session for older recovery.",
                "请打开独立的 .forge 文件。可在普通会话中用「换版另存」导出旧恢复记录。"))
            return False
        try:
            timeline = Timeline.open(path)
        except UnsupportedRevision as exc:
            self.message(self.t("Could not open", "无法打开工程"), getattr(exc, self.lang))
            return False
        except (OSError, ValueError):
            self.message(self.t("Could not open", "无法打开工程"), self.t(
                "Choose an intact .forge project or a validated design JSON. Files with unknown fields, "
                "invalid dimensions or mismatched checksums are rejected.",
                "请选择有效的 .forge 工程或设计 JSON。未知字段、尺寸错误或校验值不符的文件会被拒绝。"))
            return False
        self.begin(timeline, "open")
        return True

    def _reserved(self, path):
        if self.profiles and self.profiles.reserved(path):
            return True
        try:
            return bool(self.recovery and path.resolve().is_relative_to(self.recovery.root.resolve()))
        except (OSError, RuntimeError):
            return True

    def version_copies(self):
        if not self.recovery or not self.profiles or self.runner.busy or not self.ensure_clean():
            return
        view, stack = dialog(self, "switchVersions", self.t("Version copies", "换版另存"), 610)
        stack.addWidget(label(self.t(
            "RC12 and dev16 share older recovery. Close both first. Save each history you need "
            "as a new .forge file. The current design stays open. Save feature JSON separately.",
            "RC12 与 dev16 共用旧恢复目录，请先关闭两版。将需要的每份历史另存为新的 .forge 文件，"
            "当前画面不会切换。组合特征请另存完整 JSON。"), "label", name="versionGuide", wrap=True))
        status = label("", "hint", name="copyStatus", wrap=True)

        def save(record):
            name, _ = QFileDialog.getSaveFileName(
                view, self.t("Save a new history", "另存完整历史"), f"forge-{record.slot}.forge",
                "Forge (*.forge)", options=QFileDialog.DontConfirmOverwrite)
            if not name:
                status.setText(self.t("Cancelled. No copy saved.", "已取消，未保存副本。"))
                return
            path = Path(name if name.lower().endswith(".forge") else name + ".forge")
            try:
                digest = self.profiles.save_copy(record, path)
            except OlderSessionBusy:
                status.setText(busy)
            except SelectionChanged:
                status.setText(self.t("The source changed. Close and reopen Version copies to review it.",
                                      "源记录已变更。请关闭并重新打开「换版另存」核对。"))
            except FileExistsError:
                status.setText(self.t("Name already in use. Choose a new file. Nothing was replaced.",
                                      "该名称已占用，请另选新文件。原文件未被替换。"))
            except CopyUnconfirmed:
                status.setText(self.t("Copy unconfirmed. Keep the source and check the destination. "
                                      "Review the records again before trying another name.",
                                      "副本未确认。请保留原件，核查目标文件，重新核对记录后再另取新名。"))
            except (OSError, ValueError, RuntimeError):
                status.setText(self.t("Cannot save. Choose a new .forge name outside recovery storage.",
                                      "无法另存。请在恢复目录之外选择未用过的 .forge 文件名。"))
            else:
                if record.slot == "active" and record.timeline == self.timeline:
                    self.saved = self.timeline
                    self.update_title()
                status.setText(self.t("Copy verified. Use Open to load it.", "副本已核验。可用「打开」载入。")
                               + "   ·   SHA-256  " + digest[:12])

        busy = self.t("Older recovery is locked. Close the older editor and reopen this dialog. "
                      "Leave any remaining lock in place.",
                      "旧恢复目录已锁定。请关闭旧版后重开此窗口。若仍有锁，请保留锁文件。")
        warning = ""
        try:
            rows = self.profiles.review()
        except OlderSessionBusy:
            rows, warning = [], busy
        except OSError:
            rows, warning = [], self.t("Older recovery is unavailable. Leave the original folder intact.",
                                       "旧恢复目录无法核验，请原样保留。")
        if not rows and not warning:
            warning = self.t("No older ordinary project snapshots found here.", "此处没有旧版普通工程快照。")
        if self.product:
            rows.insert(0, ("active", Record.active(self.timeline)))
        names = {
            "active": self.t("Open design", "当前画面"),
            "current": self.t("Older current", "旧版当前档"),
            "previous": self.t("Older previous", "旧版上一代"),
            "pending": self.t("Older pending", "旧版待处理档"),
        }
        for slot, record in rows:
            row = QHBoxLayout()
            row.addWidget(label(names[slot], "section"))
            row.addStretch()
            if isinstance(record, Unavailable):
                detail = self.t(record.en, record.zh)
                record = None
            else:
                history = record.timeline
                index, total = history.cursor + 1, len(history.revisions)
                part = catalog.PARTS[history.current["kind"]]["name"][self.lang]
                detail = self.t(f"{part}  {index}/{total}  ·  {total - index} redo",
                                f"{part}  {index}/{total}  ·  可重做 {total - index} 步")
                detail += "  ·  " + record.digest[:12]
            details = QVBoxLayout()
            details.setSpacing(3)
            details.addWidget(label(detail, "small", name="summary-" + slot))
            if record and index < total:
                following = history.at(index)
                target = catalog.PARTS[following["kind"]]
                next_step = target["name"][self.lang]
                if history.current["kind"] == following["kind"]:
                    before = history.current["params"]
                    changed = [target["fields"][key]["name"][self.lang] + " " + pretty(value) + " mm"
                               for key, value in following["params"].items() if value != before[key]]
                    next_step = " · ".join(changed[:2]) + (" …" if len(changed) > 2 else "")
                    if not changed:
                        next_step = self.t("same dimensions, check relations", "尺寸相同，请核对关系")
                details.addWidget(label(self.t("Next redo · ", "下一步重做 · ") + next_step,
                                        "small", name="next-" + slot))
            row.addLayout(details)
            action = button("copy-" + slot, self.t("Save copy…", "另存副本…"),
                            callback=lambda source=record: save(source), role="line")
            action.setEnabled(record is not None)
            action.setAccessibleName(names[slot] + " " + action.text())
            row.addWidget(action)
            stack.addLayout(row)
        if warning:
            stack.addWidget(label(warning, "hint", name="legacyWarning", wrap=True))
        stack.addWidget(line())
        stack.addWidget(label(self.t(
            "Before downgrading, verify the separate copy. Close this editor. In the older version use "
            "gui --private to open the copy and check undo and redo. Older pending records stay in place.",
            "回退前请先核对独立副本，关闭此窗口，再用旧版 gui --private 打开副本，检查撤销和重做。"
            "旧版待处理档仍保留在原处。"), "label", name="rollbackGuide", wrap=True))
        stack.addWidget(status)
        from .feature_copies import FeatureCopies
        actions = QHBoxLayout()
        actions.addWidget(button("featureCopiesButton", self.t("Feature histories…", "组合特征恢复档…"),
                                 callback=lambda: FeatureCopies(view, self.profiles, self.lang).exec(), role="line"))
        actions.addStretch()
        actions.addWidget(button("finishCopies", self.t("Close", "关闭"), callback=view.accept, role="line"))
        stack.addLayout(actions)
        view.open()

    def save_file(self):
        return self.save_as("forge")

    def save_previous_file(self):
        if self.runner.busy or not self.recovery or not self.recovery.has_previous_copy:
            return False
        dest, _ = QFileDialog.getSaveFileName(
            self, self.t("Save previous snapshot", "另存上一代快照"),
            "previous-copy.forge", "Forge (*.forge)", options=QFileDialog.DontConfirmOverwrite,
        )
        if not dest:
            return False
        path = Path(dest if dest.lower().endswith(".forge") else dest + ".forge")
        try:
            if self._reserved(path):
                raise ValueError()
            self.recovery.save_previous_copy(path)
        except CopyRetained:
            self.message(self.t("Copy saved and verified", "副本已保存并核验"), self.t(
                "Could not clear the pending record. Check the new file and recovery folder before restarting.",
                "未能清理待处理记录。请检查新文件和恢复目录后再重启。"))
            return False
        except (OSError, ValueError, RuntimeError):
            self.message(self.t("Previous copy not confirmed", "未能确认上一代副本"), self.t(
                "Check recovery storage and choose a new name outside it. Existing files will not be replaced.",
                "请检查恢复目录，并在其外选择一个新文件名。不会覆盖已有文件。"))
            return False
        self.sync_previous()
        self.notice.hide()
        self.feedback(self.t("Previous copy verified. Check both files and restart to resume recovery.",
                             "上一代副本已核验。请核对两份文件后重启，恢复自动写入。"), "hint")
        return True

    def save_as(self, ext):
        if not self.product or self.runner.busy or not self.ensure_clean():
            return False
        name = f"{self.timeline.current['kind']}-r{self.timeline.cursor + 1:02d}.{ext}"
        title = self.t("Save project", "保存工程") if ext == "forge" else self.t("Export", "导出")
        dest, _ = QFileDialog.getSaveFileName(
            self, title, name, f"{ext.upper()} (*.{ext})",
            options=QFileDialog.DontConfirmOverwrite,
        )
        if not dest:
            return False
        path = Path(dest)
        if path.suffix.lower() != "." + ext:
            path = Path(str(path) + "." + ext)
        if self._reserved(path):
            self.message(self.t("Recovery folder", "恢复目录"), self.t(
                "Choose a file outside recovery storage.", "请将文件保存在恢复目录之外。"))
            return False
        overwrite = path.exists()
        if overwrite:
            choice = QMessageBox.question(
                self, self.t("Replace an existing file?", "是否覆盖已有文件？"),
                self.t("This exact file already exists. Replace it with this revision?",
                       "目标文件已存在，是否用当前版本替换？") + "\n" + path.name,
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if choice != QMessageBox.Yes:
                return False
        try:
            digest = export(path, self.timeline, self.product, replace=overwrite)
        except (OSError, ValueError):
            self.message(self.t("Write failed", "写入失败"), self.t(
                "Choose another name or a writable directory. The in-memory model is still available.",
                "请改用其他名称或可写目录。内存中的模型仍可继续编辑。"))
            return False
        if ext == "forge":
            self.saved = self.timeline
            self.update_title()
            self.runner.ledger.record("saved")
        else:
            self.runner.ledger.record("exported")
        self.notice.hide()
        self.feedback(self.t("Saved", "已保存") + "   ·   " + ext.upper() + "   ·   SHA-256  " + digest[:12], "ok")
        return True

    def help_dialog(self):
        view, outer = dialog(self, "helpDialog", self.t("Using Forge", "使用 Forge"), 550)
        content, stack = panel("paper", margin=(0, 0, 8, 0), gap=10)
        body = scroll(content)
        body.setMinimumHeight(300)
        outer.addWidget(body, 1)
        view.resize(550, min(675, max(465, self.screen().availableGeometry().height() - 80)))
        stack.addWidget(label(f"Forge   {__version__}     ·     {AUTHOR}     ·     {CONTACT}", "label"))
        stack.addWidget(line())
        for title, body in [
            (self.t("Build a part", "创建零件"), self.t(
                "Choose a part or use Examples. Describe dimensions, review the proposal and approve it. "
                "Local rules accept mm, cm, m, µm and inches. A named part starts from its defaults.",
                "选择零件或插入示例。输入尺寸，审阅后确认建模。离线规则支持毫米、厘米、米、微米和英寸。明确新建零件时从默认尺寸开始。")),
            (self.t("Inspect and edit", "查看和修改"), self.t(
                "Drag to orbit, Shift-drag to pan and scroll to zoom. Double-click to fit. Select a face "
                "or feature for inspection. Change dimensions and choose Rebuild model.",
                "拖动旋转，按住 Shift 拖动平移，滚轮缩放，双击适应窗口。点选表面或特征可检查几何。修改尺寸后点击「应用并重建」。")),
            (self.t("Save and recover", "保存和恢复"), self.t(
                "Ctrl+S saves editable history. The ZIP includes the project, STEP, STL and a receipt. "
                "Recovery keeps two snapshots and 80 task events without prompts. After an interruption, "
                "Save previous can copy a pending snapshot to a new file. Use gui --private to disable recovery.",
                "Ctrl+S 保存可编辑的历史。交付包含工程、STEP、STL 和回执。默认保留两份快照与 80 条任务事件，不记录指令。"
                "轮换中断时，可用「另存上一代」另存待处理快照。gui --private 可关闭恢复。")),
            (self.t("Switch versions", "切换版本"), self.t(
                "Use Version copies to save each ordinary history separately. Close this editor, then "
                "open a verified copy with gui --private in the older version. Save feature JSON separately.",
                "请用「换版另存」单独保存每份普通工程历史。关窗后用旧版 gui --private 打开已核验的副本。"
                "组合特征需另存完整 JSON。")),
            (self.t("Scope", "核验范围"), self.t(
                "Geometry only. No structural simulation, machine qualification or physical testing. "
                "Independent application by TechABJ with AI-assisted development.",
                "只校核几何，未执行结构仿真、设备认证或实机试验。TechABJ 个人项目，使用 AI 辅助开发。")),
        ]:
            stack.addWidget(label(title, "section"))
            stack.addWidget(label(body, "label", wrap=True))
        stack.addWidget(line())
        stack.addWidget(label(
            "Qt for Python 6.12.1 · LGPL-3.0   /   OCP · Apache-2.0\n"
            "Open CASCADE Technology © OPEN CASCADE SAS\nLGPL-2.1 with OCCT Exception 1.0   ·   See NOTICE",
            "small", wrap=True))
        for i in range(stack.count()):
            widget = stack.itemAt(i).widget()
            if hasattr(widget, "wordWrap") and widget.wordWrap():
                widget.ensurePolished()
                widget.setMinimumHeight(max(widget.heightForWidth(459), 20) + 5)
        stack.addStretch()
        from . import RELEASES
        outer.addWidget(label(self.t("Check releases manually", "手动查看更新") + "   " + RELEASES, "small", wrap=True))
        outer.addWidget(button("helpClose", self.t("Close", "关闭"), callback=view.accept, role="action"))
        view.open()

    def tasks_dialog(self):
        view, stack = dialog(self, "tasksDialog", self.t("Local task history", "本机任务记录"), 420)
        stack.addWidget(label(self.t("Newest first. Requests and file paths are omitted.",
                                     "最新记录在前，记录中不包含指令或文件路径。"), "small", wrap=True))
        events = QListWidget()
        events.setMinimumHeight(220)
        view_names = {
            "running": "开始建模", "interrupted": "意外中断", "complete": "建模与回读完成",
            "cancelled": "已取消", "timeout": "建模超时", "crashed": "进程中断", "integrity": "校验错误",
            "storage": "临时目录不可写", "rejected": "几何校验未通过", "missing-kernel": "内核不可用",
            "saved": "已保存", "exported": "已导出",
        }
        from datetime import datetime
        for event in reversed(self.runner.ledger.events):
            try:
                stamp = datetime.fromtimestamp(event["time"]).strftime("%m-%d  %H:%M:%S")
            except (ValueError, OSError, OverflowError):
                continue
            state = self.t(event["state"].replace("-", " ").capitalize(), view_names[event["state"]])
            elapsed = f"    {event['ms']:,} ms" if event["ms"] else ""
            events.addItem(f"{stamp}      {state}{elapsed}")
        stack.addWidget(events)
        if self.product:
            stack.addWidget(label("SHA-256  " + self.product.fingerprint[:24] + "…", "mono"))
        row = QHBoxLayout()
        if self.recovery and self.recovery.has_previous_copy:
            stack.addWidget(label(self.t("Save the previous copy before clearing local history.",
                                         "清除本机记录前，请先另存上一代副本。"), "small", wrap=True))
        elif self.recovery and self.recovery.pending_protected:
            stack.addWidget(label(self.t("An unverified recovery record prevents clearing local history.",
                                         "有一份恢复记录无法核验，已暂停清除本机记录。"), "small", wrap=True))
        elif self.recovery and not self.runner.busy:
            row.addWidget(button("clearRecovery", self.t("Clear local history", "清除本机恢复记录"),
                                 callback=lambda: self.forget(view), role="line"))
        row.addStretch()
        row.addWidget(button("tasksClose", self.t("Close", "关闭"), callback=view.accept, role="action"))
        stack.addLayout(row)
        view.open()

    def forget(self, view):
        confirm = QMessageBox.question(
            view, self.t("Clear local records?", "清除本机记录？"),
            self.t("Remove project and feature recovery snapshots and the task log? Saved projects stay intact. "
                   "New builds will start a fresh history.",
                   "删除工程与组合特征的恢复快照和任务记录？已另存的工程会保留。下次建模会开始新的记录。"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if confirm == QMessageBox.Yes:
            try:
                from .feature_history import Checkpoints
                self.recovery.check_clearable()
                Checkpoints(self.recovery.root).clear()
                self.recovery.clear()
                self.runner.ledger.path.unlink(missing_ok=True)
                self.runner.ledger.events.clear()
            except OSError:
                QMessageBox.warning(view, "Forge", self.t("Could not clear all records.", "部分记录无法清除。"))
            view.accept()
