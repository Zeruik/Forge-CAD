"""Explicitly review two feature checkpoints without taking over the old profile."""
from pathlib import Path

from PySide6.QtWidgets import QComboBox, QDialog, QFileDialog, QHBoxLayout, QVBoxLayout

from . import catalog, feature_handoff as handoff
from .art import icon
from .switching import CopyUnconfirmed, OlderSessionBusy, SelectionChanged, Unavailable
from .widgets import button, label, line, panel, scroll


class FeatureCopies(QDialog):
    def __init__(self, parent, profiles, language):
        super().__init__(parent)
        self.profiles = profiles
        self.lang = language
        t = self.t
        self.setObjectName("featureCopies")
        self.setWindowTitle(t("Forge · Feature recovery", "Forge · 组合特征恢复"))
        self.setWindowIcon(icon("mark"))
        self.resize(742, 512)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        layout.addWidget(label(t("Copy feature histories", "另存组合特征历史"), "title"))
        layout.addWidget(label(t(
            "Close the source editor. Check a storage location, then save each history to a new JSON. "
            "This does not replace a recovery file or open a model.",
            "先关闭来源编辑器。核对后将每份历史另存为新 JSON。不会替换恢复档或载入模型。"),
            "label", wrap=True))
        toolbar = QHBoxLayout()
        layout.addLayout(toolbar)
        self.source = QComboBox()
        self.source.setObjectName("copySource")
        self.source.setAccessibleName(t("Recovery location", "恢复位置"))
        for key, (_, prefix) in handoff.SOURCES.items():
            self.source.addItem(key.upper() + "   ·   " + prefix, key)
        self.source.setMinimumHeight(34)
        toolbar.addWidget(self.source, 1)
        toolbar.addWidget(button("checkSlots", t("Check histories", "核对恢复档"), role="primary",
                                 callback=self.check))
        sheet, body = panel("paper", gap=10)
        layout.addWidget(scroll(sheet), 1)
        self.rows = {}
        titles = (t("Current", "当前档"), t("Previous", "上一代"),
                  t("Pending before interruption", "中断前待处理档"))
        for slot, title in zip(handoff.SLOTS, titles, strict=True):
            card, stack = panel("surface", margin=(12, 10, 12, 10), gap=5)
            if slot == "pending":
                self.pending_card = card
                body.insertWidget(0, card)
            else:
                body.addWidget(card)
            top = QHBoxLayout()
            stack.addLayout(top)
            top.addWidget(label(title, "section"))
            top.addStretch()
            details = button("inspect-" + slot, t("Review…", "查看修订…"),
                             callback=lambda s=slot: self.inspect(s), role="line", height=30)
            save = button("save-" + slot, t("Save JSON…", "另存 JSON…"),
                          callback=lambda s=slot: self.save(s), role="action", height=30)
            for action in (details, save):
                action.setAccessibleName(title + " " + action.text())
                top.addWidget(action)
            summary = label("", "label", name="history-" + slot, wrap=True)
            warning = label("", "hint", name="compat-" + slot, wrap=True)
            stack.addWidget(summary)
            stack.addWidget(warning)
            self.rows[slot] = (summary, warning, details, save)
        body.addStretch()
        layout.addWidget(line())
        self.status = label("", "hint", name="featureCopyStatus", wrap=True)
        layout.addWidget(self.status)
        footer = QHBoxLayout()
        layout.addLayout(footer)
        footer.addWidget(label(t(
            "Verify via gui --private → Feature editor → Open copy. RC12 can write recovery on open in normal mode.",
            "用 gui --private → 组合特征 → 打开副本复核。RC12 普通会话在打开时就可能写入恢复档。"), "small", wrap=True), 1)
        footer.addWidget(button("finishFeatureCopies", t("Close", "关闭"), role="line", callback=self.reject))
        self.source.currentIndexChanged.connect(self.reset)
        self.reset()

    def t(self, en, zh):
        return zh if self.lang == "zh" else en

    def reset(self, *_):
        self.records = {}
        self.pending_card.hide()
        for summary, warning, details, save in self.rows.values():
            summary.setText(self.t("Not checked", "尚未核对"))
            warning.clear()
            details.setEnabled(False)
            save.setEnabled(False)
        if self.source.currentData() == "f1912":
            self.status.setText(self.t(
                "Current recovery family. For earlier builds select DEV17 and save a separate JSON.",
                "当前恢复目录。读取旧版请选 DEV17，另存独立 JSON。"))
            return
        self.status.setText(self.t(
            "Earlier F19.11 and F19.12 builds shared DEV17. The file name cannot identify the writer.",
            "早期 F19.11 和 F19.12 曾共用 DEV17 目录，单凭文件名无法识别写入版本。")
            if self.source.currentData() == "dev17" else self.t(
            "RC12 and dev16 share a lock. Check each location separately.",
            "RC12 与 dev16 共用一把锁。请分别核对两处存档。"))

    def locked(self):
        self.reset()
        self.status.setText(self.t(
            "Locked. Close all editors and use forge-cad gui --feature-copies. Leave the lock intact.",
            "目录已锁定。请关闭所有编辑器后运行 forge-cad gui --feature-copies，保留原锁文件。"))

    def changed(self):
        self.reset()
        self.status.setText(self.t("Source changed. Check histories again.", "来源已变化，请重新核对恢复档。"))

    def check(self):
        self.reset()
        try:
            records = handoff.review(self.profiles, self.source.currentData())
        except OlderSessionBusy:
            return self.locked()
        except SelectionChanged:
            return self.changed()
        if "pending" in records:
            self.pending_card.show()
            self.status.setText(self.t(
                "Interrupted rotation. Back up each valid history. Automatic saves remain paused.",
                "轮换中断。请分别备份所有可读历史。自动保存仍暂停。"))
        for slot, (summary, warning, details, save) in self.rows.items():
            record = records.get(slot)
            if record is None:
                summary.setText(self.t("No snapshot here", "此处没有快照"))
                continue
            if isinstance(record, Unavailable):
                summary.setText(self.t("Cannot copy · original kept", "无法复制 · 原件保留"))
                warning.setText(self.t(record.en, record.zh))
                continue
            report = record.report
            i, n = report["cursor"] + 1, len(report["revisions"])
            now = report["revisions"][i-1]["source"].split("/")[-1]
            version = report["source"].split("/")[-1]
            summary.setText(self.t(
                f"History v{version} · active {i}/{n} (v{now}) · redo {n-i}",
                f"历史 v{version} · 当前 {i}/{n}（v{now}）· 可重做 {n-i} 次") +
                "    ·    SHA-256 " + record.digest[:12])
            if record.rc12_issue:
                warning.setText(self.t(*record.rc12_issue))
            else:
                warning.setText(self.t("RC12 format check passed", "RC12 格式预检通过"))
            details.setEnabled(True)
            save.setEnabled(True)
            self.records[slot] = record

    def inspect(self, slot):
        from .feature_editor import HistoryReview
        HistoryReview(self, self.records[slot].report).exec()

    def save(self, slot):
        record = self.records[slot]
        name, _ = QFileDialog.getSaveFileName(
            self, self.t("Save full history", "另存完整历史"), f"forge-{record.source}-{slot}.json",
            "JSON (*.json)", options=QFileDialog.DontConfirmOverwrite)
        if not name:
            self.status.setText(self.t("Cancelled. No copy saved.", "已取消，未保存副本。"))
            return
        try:
            digest = handoff.save_copy(self.profiles, record, Path(name))
        except OlderSessionBusy:
            return self.locked()
        except SelectionChanged:
            return self.changed()
        except CopyUnconfirmed:
            self.reset()
            message = self.t("Copy unconfirmed. Keep both files and check again.",
                             "副本未确认。请保留两份文件并重新核对。")
        except FileExistsError:
            message = self.t("Name in use. Choose a new file.", "文件名已占用，请另取新名。")
        except catalog.DesignError as exc:
            message = self.t(exc.en, exc.zh)
        except (OSError, ValueError, RuntimeError):
            message = self.t("Check the destination and use a fresh JSON name.",
                             "请核对保存位置并选择新的 JSON 名称。")
        else:
            message = self.t("Exact copy verified", "已逐字节核验副本") + "   ·   SHA-256 " + digest[:12]
        self.status.setText(message)
