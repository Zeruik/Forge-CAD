"""Desktop controller. A submitted edit is a candidate until the whole worker receipt passes."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QLocale, QLockFile, QStandardPaths, Qt, QTimer
from PySide6.QtGui import QFontDatabase, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox

from . import APP_ID, AUTHOR, __version__, catalog
from .art import icon
from .dialogs import Dialogs
from .jobs import JobError, Runner
from .projects import ProtectedSnapshot, Recovery, RotationUncertain, Timeline
from .shell import Shell
from .switching import Profiles
from .theme import prepare_fonts
from .widgets import refresh


class Workbench(QMainWindow, Shell, Dialogs):
    def __init__(self, language=None, file=None, state: Path | None = None, *, profiles: Profiles | None = None):
        super().__init__()
        self.has_chinese = bool(QFontDatabase.families(QFontDatabase.SimplifiedChinese))
        self.lang = language or ("zh" if self.has_chinese and QLocale.system().language() == QLocale.Chinese else "en")
        self.dark, self.mode = False, "edges"
        self.dimensions = True
        self.setWindowIcon(icon("mark"))
        self.profiles = profiles
        self.lock = None
        self.recovery = None
        self.recovery_failed = False
        self.warn_private = False
        if state is not None:
            try:
                if self.profiles:
                    self.profiles.check_current()
                state.mkdir(mode=0o700, parents=True, exist_ok=True)
                self.lock = QLockFile(str(state / "session.lock"))
                if self.lock.tryLock(0):
                    self.recovery = Recovery(state)
                else:
                    self.warn_private = True
            except (OSError, RuntimeError):
                self.warn_private = True
        self.runner = Runner(state if self.recovery else None)
        self.timer = QTimer(self)
        self.timer.setInterval(35)
        self.timer.timeout.connect(self.tick)
        self.product = self.pending = self.attempt = self.saved = None
        self.timeline = Timeline.first(catalog.design("bracket"))
        self.closing = False
        self.damaged = False
        action = "initial"
        if self.recovery and not file:
            last, self.damaged = self.recovery.read()
            if last:
                self.timeline, action = last, "recover"
        self.assemble()
        self.setMinimumSize(990, 645)
        self.resize(1360, 850)
        self.show_design()
        self._shortcuts()
        self.sync_controls()
        if file:
            self.open_path(file)
        else:
            self.begin(self.timeline, action)

    def _shortcuts(self):
        for key, action in (
            ("Ctrl+S", self.save_file), ("Ctrl+O", self.open_file),
            ("Ctrl+Z", lambda: self.move_by(-1)), ("Ctrl+Y", lambda: self.move_by(1)),
            ("Ctrl+Shift+Z", lambda: self.move_by(1)),
            ("Ctrl+K", self.prompt_focus), ("Ctrl+E", self.export_menu),
            ("Escape", self.escape), ("F1", self.help_dialog),
        ):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(action)

    def prompt_focus(self):
        self.prompt.setFocus()
        self.prompt.selectAll()

    def t(self, en, zh):
        return zh if self.lang == "zh" else en

    def has_unsaved(self):
        return self.timeline != self.saved

    def update_title(self):
        part = catalog.PARTS[self.timeline.current["kind"]]["name"][self.lang]
        modified = self.has_unsaved() and len(self.timeline.revisions) > 1
        suffix = "  •" if modified or self.inspector.dirty else ""
        self.filename.setText(part + suffix)
        self.setWindowTitle(f"{part}{suffix}   —   Forge {__version__}")

    def edit_state(self, dirty):
        self.update_title()
        if self.product and not self.runner.busy:
            if dirty:
                self.feedback(self.t("Draft dimensions   ·   Rebuild to update the model",
                                     "尺寸尚未应用   ·   重建后模型才会更新"), "hint")
            else:
                self.ready_status()

    def ensure_clean(self):
        if self.inspector.dirty:
            self.inspector.show_tab(0)
            self.message(self.t("Unapplied dimensions", "尚有未应用的尺寸"), self.t(
                "Rebuild the model or reset the edited fields first. Your changes are still in the editor.",
                "请先重建模型或还原已编辑的字段。当前输入仍保留在参数栏中。"))
            self.history.setCurrentRow(self.timeline.cursor)
            self.set_active_part(self.timeline.current["kind"])
            return False
        return True

    def sync_previous(self):
        self.save_previous.setVisible(bool(self.recovery and self.recovery.has_previous_copy))
        self.save_previous.setEnabled(not self.runner.busy)

    def sync_controls(self):
        self.sync_previous()
        busy, valid = self.runner.busy, self.product is not None
        self.version_button.setVisible(bool(self.profiles and self.recovery))
        self.version_button.setEnabled(not busy)
        self.open_button.setEnabled(not busy)
        self.save_button.setEnabled(not busy and valid)
        self.export_button.setEnabled(not busy and valid)
        self.undo.setEnabled(not busy and valid and self.timeline.cursor > 0)
        self.redo.setEnabled(not busy and valid and self.timeline.cursor + 1 < len(self.timeline.revisions))
        self.inspector.set_busy(busy or not valid)
        for widget in [*self.part_buttons.values(), self.history, self.send, self.examples, self.prompt]:
            widget.setEnabled(not busy)
        self.feature_button.setEnabled(not busy and valid)
        self.language.setEnabled(not busy)
        self.theme_button.setEnabled(not busy)
        self.history.setCurrentRow(self.timeline.cursor)
        self.set_active_part(self.timeline.current["kind"])

    def feedback(self, text, role="small"):
        self.status.setText(text)
        self.status.setToolTip(text)
        self.status.setProperty("role", role)
        refresh(self.status)
        name = {"ok": "pass", "hint": "edit", "error": "error"}.get(role, "clock")
        shade = {"ok": "good", "hint": "hot", "error": "bad"}.get(role, "mid")
        self.indicator.setPixmap(icon(name, self.c[shade]).pixmap(30, 30))

    def ready_status(self):
        if self.product:
            seconds = self.product.timings["total_ms"] / 1000
            self.feedback(self.t(
                f"Solid verified   ·   STEP + STL checked   ·   {seconds:.2f} s",
                f"实体有效   ·   STEP 与 STL 回读通过   ·   {seconds:.2f} 秒"), "ok")

    def message(self, title, body, *, busy=False, retry=False):
        self.notice_title.setText(title)
        self.notice_body.setText(body)
        self.cancel.setVisible(busy)
        self.dismiss.setVisible(not busy)
        self.retry.setVisible(retry)
        self.notice.show()
        self.notice.raise_()

    def escape(self):
        if self.runner.busy:
            self.cancel_job()
        elif self.notice.isVisible():
            self.notice.hide()
        else:
            self.view.select_face(-1)
            self.pick_face(-1)

    def edit_features(self):
        if not self.runner.busy and self.product and self.ensure_clean():
            from .feature_editor import Editor
            editor = Editor(self)
            editor.open()

    def template(self, kind):
        if self.runner.busy or not self.ensure_clean():
            return
        self.apply_design(catalog.design(kind), "template")

    def apply_design(self, design, action="edit"):
        if self.runner.busy:
            return
        candidate = self.timeline.change(design) if self.product else Timeline.first(design)
        if self.product and candidate == self.timeline:
            self.sync_controls()
            self.notice.hide()
            return
        self.begin(candidate, action)

    def move_by(self, offset):
        self.move_to(self.timeline.cursor + offset)

    def pick_revision(self, item):
        self.move_to(self.history.row(item))

    def move_to(self, index):
        if self.runner.busy or not self.ensure_clean() or not self.product:
            return
        if 0 <= index < len(self.timeline.revisions) and index != self.timeline.cursor:
            self.begin(self.timeline.move(index), "move")

    def begin(self, timeline, action):
        if self.runner.busy or self.closing:
            return
        self.pending = self.attempt = (timeline, action)
        try:
            self.runner.start(timeline.current)
        except JobError as exc:
            self.failed(exc)
            return
        self.sync_controls()
        self.feedback(self.t("Building and checking the model…", "正在建模并回读核验…"))
        self.message(self.t("Building the solid", "正在构建实体"),
                     self.t("Starting the local CAD worker…", "正在启动本机建模进程…"), busy=True)
        self.timer.start()

    def tick(self):
        try:
            product = self.runner.poll()
        except JobError as exc:
            self.failed(exc)
            return
        if product is None:
            seconds = self.runner.elapsed_ms // 1000
            if seconds:
                self.notice_body.setText(self.t(
                    f"Local modeling and file checks   ·   {seconds} s\nThe first build loads the CAD kernel.",
                    f"本机造型与文件核验   ·   {seconds} 秒\n首次建模需要加载几何内核。"))
            return
        self.timer.stop()
        timeline, action = self.pending
        self.pending = self.attempt = None
        self.notice.hide()
        if action in ("edit", "prompt") and timeline.document["schema"] == 2 and self.product:
            self.preview_graph(timeline, action, product)
            return
        self.commit_product(timeline, action, product)

    def commit_product(self, timeline, action, product):
        prior = self.timeline.current
        reset = (not self.product or prior["kind"] != timeline.current["kind"]
                 or action in ("open", "template", "recover"))
        self.timeline, self.product = timeline, product
        if action == "open":
            self.saved = timeline
        if action == "prompt":
            self.prompt.clear()
        self.show_design(reset)
        self.sync_controls()
        self.ready_status()
        problem = None
        if self.recovery:
            try:
                self.recovery.update(timeline)
            except RotationUncertain:
                problem = self.t(
                    "Recovery stopped. The previous snapshot may have changed. "
                    "Save a new .forge file now and check both snapshots before reopening.",
                    "自动恢复已停止，上一代快照可能已变更。请立即另存新的 .forge 文件，重开前核对两代快照。")
            except ProtectedSnapshot:
                problem = self.t(
                    "A snapshot could not be verified. Existing files were kept. "
                    "Save this history as a separate .forge file before closing or changing versions.",
                    "有一份快照无法核验，已保留原文件。关闭或切换版本前，请将当前历史另存为独立的 .forge 文件。")
            except OSError:
                problem = self.t("Recovery write failed. Save this project as a separate .forge file.",
                                 "自动恢复写入失败。请将工程另存为独立的 .forge 文件。")
            self.recovery_failed = problem is not None
        self.sync_previous()
        if problem:
            if self.recovery.has_previous_copy:
                problem = self.t(
                    "A previous snapshot is on disk. Choose Save previous to keep it in a new file. "
                    "Save the current project separately before closing. Restart after checking both files.",
                    "磁盘上有待处理的上一代快照。请用「另存上一代」保存到新文件，关闭前单独保存当前工程。核对两份文件后重启。")
            self.message(self.t("Automatic recovery paused", "自动恢复已暂停"), problem)
            self.feedback(self.t("Save manually before closing", "关闭前请手动保存"), "hint")
        elif self.warn_private:
            self.feedback(self.t("Recovery location busy or unavailable. Running privately.",
                                 "恢复目录被占用或不可用，已使用隐私会话。"), "hint")
        elif self.damaged or self.runner.ledger.interrupted:
            self.message(self.t("Recovery check", "恢复检查"), self.t(
                "An interrupted build or an invalid snapshot was detected. "
                "Only a validated model is shown. Check the history before continuing.",
                "检测到中断的建模任务或损坏的快照。只展示已通过验证的模型，请核对历史版本。"))
            self.damaged = self.runner.ledger.interrupted = False
        elif action == "initial" and self.recovery and self.profiles and self.profiles.has_legacy_location():
            self.feedback(self.t("Switching versions? Choose Version copies to save older histories.",
                                 "换版时，请用「换版另存」保留旧版历史。"), "hint")
        elif action == "recover":
            self.feedback(self.t("Local session restored and verified", "已恢复并核验上次本机会话"), "ok")
        if not problem and not self.runner.ledger.writable:
            self.feedback(self.t("Task log is unavailable.", "无法写入任务记录。"), "hint")

    def cancel_job(self):
        if not self.runner.busy:
            return
        self.timer.stop()
        self.runner.cancel()
        self.pending = None
        self.sync_controls()
        self.message(self.t("Build cancelled", "已取消建模"), self.t(
            "No changes were committed. Retry this request or return to the editor.",
            "没有应用这次变更。可以重试，也可以返回继续编辑。"), retry=True)
        self.feedback(self.t("Cancelled", "已取消"), "hint")

    def retry_job(self):
        if self.attempt and not self.runner.busy:
            self.begin(*self.attempt)

    def failed(self, error):
        self.timer.stop()
        self.pending = None
        self.sync_controls()
        why = {
            "timeout": self.t("The CAD worker exceeded its time budget.", "建模任务超时。"),
            "crashed": self.t("The CAD worker stopped unexpectedly.", "建模进程意外中断。"),
            "integrity": self.t("Build integrity checks failed.", "模型或交付文件的校验未通过。"),
            "missing-kernel": self.t("CAD libraries are unavailable. Check the installation.",
                                     "几何库无法加载，请检查安装。"),
            "storage": self.t("A temporary file is unavailable.", "临时文件读写失败。"),
        }.get(error.code, self.t("Geometric checks failed.", "几何检查未通过。"))
        suffix = self.t("The last valid model is unchanged.", "保留上次有效模型。") if self.product else ""
        self.message(self.t("Could not build", "未能完成建模"), "\n".join(
            part for part in (why, error.detail, suffix) if part), retry=True)
        self.feedback(why, "error")

    def toggle_language(self):
        if not self.runner.busy:
            self.lang = "en" if self.lang == "zh" else "zh"
            self._rebuild_shell()

    def toggle_theme(self):
        if not self.runner.busy:
            self.dark = not self.dark
            self._rebuild_shell()

    def _rebuild_shell(self):
        draft = {k: e.text() for k, e in self.inspector.fields.items()}
        camera = self.view.camera_state()
        prompt, idx = self.prompt.text(), self.inspector.pages.currentIndex()
        self.assemble()
        self.show_design()
        self.view.restore_camera(camera)
        self.inspector.show_tab(idx)
        for key, value in draft.items():
            self.inspector.fields[key].setText(value)
        self.prompt.setText(prompt)
        self.sync_controls()
        self.view.setFocus()

    def closeEvent(self, event):
        if self.inspector.dirty and not self.runner.busy:
            answer = QMessageBox.question(
                self, self.t("Discard pending dimensions?", "放弃未应用的尺寸？"),
                self.t("This closes the editor without rebuilding those dimensions.", "关闭后不会保留未应用的尺寸。"),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                event.ignore()
                return
        unprotected = ((not self.recovery or self.recovery_failed) and self.product
                       and self.has_unsaved() and len(self.timeline.revisions) > 1)
        previous_pending = self.recovery and self.recovery.has_previous_copy
        if unprotected or previous_pending:
            warnings = []
            if unprotected:
                warnings.append(self.t("The current history may not be recoverable.", "当前历史可能无法恢复。"))
            if previous_pending:
                warnings.append(self.t("The previous snapshot still needs a separate copy. "
                                       "Recovery stays paused until you use Save previous and restart.",
                                       "仍需单独保存上一代快照。使用「另存上一代」并重启后才能恢复自动写入。"))
            warnings.append(self.t("Close without saving?", "确认不保存直接关闭？"))
            answer = QMessageBox.question(
                self, self.t("Unsaved history", "历史尚未保存"), "\n".join(warnings),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                event.ignore()
                return
        self.closing = True
        self.timer.stop()
        self.runner.close()
        if self.lock and self.lock.isLocked():
            self.lock.unlock()
        super().closeEvent(event)


def launch(language=None, file=None, private=False, portable=False, *, self_test=False, feature_copies=False):
    app = QApplication.instance() or QApplication([sys.argv[0]])
    app.setOrganizationName(AUTHOR)
    app.setApplicationName("ForgeCAD")
    app.setApplicationDisplayName("Forge")
    app.setDesktopFileName(APP_ID)
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    prepare_fonts(app)
    state = Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    if portable:
        root = Path(sys.executable).resolve().parents[1]
        state = (root if (root / "Forge.portable").is_file() else Path.cwd()) / "user-data"
    # Older ordinary snapshots are read only on an explicit handoff request.
    profiles = Profiles(state)
    if feature_copies:
        # Do not start a Workbench here. Its normal startup can acquire a lock
        # and rotate a same-version profile before the user has made a backup.
        from .feature_copies import FeatureCopies
        from .theme import style
        lang = language or ("zh" if QLocale.system().language() == QLocale.Chinese else "en")
        view = FeatureCopies(None, profiles, lang)
        style(view, False)
        view.exec()
        return 0
    state = None if private or self_test else profiles.current
    window = Workbench(language, file, state, profiles=profiles)
    if self_test:
        window.setAttribute(Qt.WA_DontShowOnScreen, True)
        # Use the normal workbench, execution pipeline and native paint path.
        probe = QTimer(window)
        def finish_probe():
            if window.runner.busy:
                return
            probe.stop()
            good = (window.product is not None and not window.view.grab().isNull()
                    and window.product.fingerprint == window.timeline.fingerprint
                    and window.product.metrics.get("probes_valid") is True)
            window.close()
            app.exit(0 if good else 1)
        probe.timeout.connect(finish_probe)
        probe.start(100)
    window.show()
    return app.exec()
