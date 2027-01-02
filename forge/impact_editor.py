"""Inspect solved geometry and its sources without starting another CAD job."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QLabel, QPlainTextEdit, QPushButton, QTabWidget,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QAbstractItemView, QHeaderView)

from .impact import compare


class ImpactDialog(QDialog):
    def __init__(self, parent, before, after):
        super().__init__(parent)
        t = parent.t
        self.report = compare(before, after)
        self.setWindowTitle(t("Cable layout · Impact", "理线盒 · 变更影响"))
        self.resize(924, 565)
        layout = QVBoxLayout(self)
        title = t("Confirmed → Preview", "已确认 → 预览") if parent.preview else t("Current layout", "当前布局")
        layout.addWidget(QLabel(title + t("   /   Ports, window, channel and pockets · mm",
                                         "   /   双圆、矩形窗、盲槽与收纳仓 · mm")))
        names = dict(circle=t("Port", "圆孔"), window=t("Window", "矩形窗"), pocket=t("Pocket", "收纳仓"),
                     vertical_channel=t("Vertical round", "竖向圆端"), round_channel=t("Horizontal round", "横向圆端"),
                     inclined_channel=t("Inclined round", "斜向圆端"), box=t("Horizontal square", "横向方端"))
        states = dict(geometry=t("Geometry", "几何变化"), reference=t("Source only", "仅来源变化"),
                      same=t("Same", "无变化"), added=t("Added", "新增"), removed=t("Removed", "移除"))
        labels = dict(dx="ΔX", dy="ΔY", cx="X", cy="Y", diameter="Ø", radius="R", length=t("L", "长"), width=t("W", "宽"),
                      depth=t("D", "深"), floor="Z", x="X₀", y="Y₀")

        def describe(row):
            if not row:
                return "—"
            text = [" ".join(labels[k]+f" {v:.9g}" for k, v in row["mm"].items())]
            if "segment" in row:
                a, b = row["segment"]
                text.append(f'X {a[0]:g} · Y {a[1]:g} → {b[1]:g}')
            return "\n".join(text)

        def drivers(row):
            if not row:
                return "—"
            lines = []
            for k, value in row["drivers"].items():
                if row["shape"] == "pocket" and "." in k:
                    lines.append(f"{k} {value}" if value.startswith("=") else f"{k} ← {value}")
                    continue
                terms = row.get("edges", {}).get(k, {})
                links = " + ".join(edge if w == "1" else w+"×"+edge for edge, w in terms.items())
                lines.append(f"{labels.get(k, k)} ← {value}" + ("   ["+links+"]" if links else ""))
            return "\n".join(lines)

        tabs = QTabWidget()
        layout.addWidget(tabs)
        rows = sorted(self.report["rows"], key=lambda row: (row["state"] == "same", row["id"] != "tie_channel"))
        self.table = table = QTableWidget(len(rows), 4)
        table.setHorizontalHeaderLabels([t("Feature", "特征"), t("Impact", "影响"),
                                         t("Values · before / after", "数值 · 修改前 / 后"),
                                         t("Drivers · resolved edges", "驱动 · 已求解基准边")])
        table.verticalHeader().hide()
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectRows)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        table.horizontalHeader().setStretchLastSection(True)
        tabs.addTab(table, t("Overview", "概览"))
        for i, entry in enumerate(rows):
            a, b = entry["before"], entry["after"]

            def pair(fn):
                old, new = fn(a), fn(b)
                return old if old == new else old+"\n→ "+new

            feature = pair(lambda row: names[row["shape"]] if row else "—")
            state = states[entry["state"]]
            if entry["state"] == "geometry" and entry["drivers_changed"]:
                state += t(" + source", " + 来源")
            values = (feature+"\n"+entry["id"], state if parent.preview else "·",
                      pair(describe), pair(drivers))
            for j, text in enumerate(values):
                cell = QTableWidgetItem(text)
                cell.setToolTip(text)
                table.setItem(i, j, cell)
        table.resizeRowsToContents()
        for key, index, label in (("before", 0, t("Current sources", "当前来源")),
                                  ("after", 1, t("Preview sources", "预览来源"))):
            if index and not parent.preview:
                continue
            lines = [t("Sketch", "草图"), *self.report["sketch"][index]]
            for entry in rows:
                row = entry[key]
                if not row:
                    continue
                lines.extend(["", entry["id"]+" · "+names[row["shape"]], drivers(row)])
                lines.extend(row.get("rules", []))
                lines.extend(f"{k} = {v}" for k, v in row.get("inputs", {}).items())
            detail = QPlainTextEdit("\n".join(lines))
            detail.setReadOnly(True)
            tabs.addTab(detail, label)
        help_text = QLabel(t("Brackets show edge contributions with other coordinates held fixed. "
                             "See Sources for equations. E numbers belong to one revision. "
                             "If a segment disappears, cancel and reselect before merging.",
                             "方括号表示其余坐标固定时各边的贡献。方程见来源页。边号仅限当前修订。"
                             "若基准段将消失，请取消并先重新选边，再合并。"))
        help_text.setWordWrap(True)
        layout.addWidget(help_text)
        self.close_button = QPushButton(t("Back to editor", "返回编辑器"))
        self.close_button.clicked.connect(self.reject)
        layout.addWidget(self.close_button, 0, Qt.AlignRight)
