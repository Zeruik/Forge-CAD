"""Dimension table for the current orthogonal profile."""
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QPushButton, QTableWidget, QVBoxLayout)

from . import catalog, features, ports, sketch_linear
from .outline_editor import Plan


class DimensionDialog(QDialog):
    def __init__(self, parent, doc, *, pair=False):
        super().__init__(parent)
        self.doc, self.t, self.pair = doc, parent.t, pair
        self.revision = features.compile_design(doc)["fingerprint"]
        t = self.t
        self.setWindowTitle(t("Sketch dimensions", "草图尺寸约束"))
        self.resize(940, 615)
        row = QHBoxLayout(self)
        left, right = QVBoxLayout(), QVBoxLayout()
        row.addLayout(left, 3)
        row.addLayout(right, 2)
        self.points = doc["features"][0]["points"][:-1]
        self.errors, self.candidate = (), None
        self.canvas = Plan(self)
        left.addWidget(self.canvas, 3)
        self.edges = QListWidget()
        self.edges.currentRowChanged.connect(lambda _: self.canvas.update())
        left.addWidget(self.edges, 1)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setMinimumHeight(64)
        left.addWidget(self.notice)
        hint = QLabel(t("Parallel edges only · lengths in mm unless specified",
                        "每行仅用平行边，长度默认 mm") + "\n" +
                      t("Position", "位置") + "   E2 = 20 cm      " + t("Align", "对齐") + "   E3 = E7\n" +
                      t("Gap", "间距") + "   E4 - E6 = 32 mm\n" +
                      t("Symmetry", "对称") + "   E4 + E10 = E2 + E12")
        if pair:
            self.setWindowTitle(t("Twin circular ports", "双圆开口"))
            hint.setText(t("L, R · center X    Y · shared height    DL, DR · diameters",
                           "L、R 为圆心 X，Y 为共用高度，DL、DR 为直径") +
                         "\nL + R = E4 + E6      R - L = 48\nY - E5 = -38      DL = 24      DR = 16")
        hint.setWordWrap(True)
        right.addWidget(hint)
        self.table = QTableWidget(0, 1)
        self.table.setHorizontalHeaderLabels([t("One equation per row", "每行一个约束")])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setDefaultSectionSize(32)
        right.addWidget(self.table, 1)
        actions = QHBoxLayout()
        right.addLayout(actions)

        def control(title, fn, layout=actions):
            button = QPushButton(title)
            button.setAutoDefault(False)
            button.clicked.connect(fn)
            layout.addWidget(button)
            return button

        self.add = control(t("+ Row", "+ 新增"), self.append)
        self.remove = control(t("Delete row", "删除选中行"), self.erase)
        control(t("Reset", "还原"), self.reset)
        note = QLabel(t("Fixed topology · save v9 separately. RC9 cannot open it.",
                        "拓扑固定 · 请另存 v9 历史，RC9 无法打开。"))
        if pair or "ports" in doc:
            note.setText(t("Save v10 separately. RC10 cannot open it.", "请另存 v10，RC10 无法打开。"))
        if pair and "ports" in doc:
            self.drop = control(t("Preview removing both", "预览移除双圆"), self.drop_ports, right)
        if "routing" in doc:
            if pair:
                self.drop.setEnabled(False)
            note.setText(t("Remove routing before deleting ports. Save full JSON separately.",
                           "删除双圆前先移除理线开口。请另存完整 JSON。"))
        note.setWordWrap(True)
        right.addWidget(note)
        self.apply = control(t("Preview solid", "预览实体"), self.accept, right)
        self.cancel = control(t("Cancel", "取消"), self.reject, right)
        self.reset()

    def drop_ports(self):
        result = ports.apply(self.doc, dict(revision=self.revision, remove=True))
        self.candidate = features.compile_design(result)
        self.accept()

    def insert(self, text):
        i = self.table.rowCount()
        self.table.insertRow(i)
        field = QLineEdit(text)
        field.setMaxLength(96)
        field.setAccessibleName(self.t("Equation ", "约束 ")+str(i+1))
        field.textChanged.connect(self.review)
        self.table.setCellWidget(i, 0, field)

    def append(self):
        self.insert("")
        i = self.table.rowCount()-1
        self.table.setCurrentCell(i, 0)
        self.table.cellWidget(i, 0).setFocus()
        self.review()

    def erase(self):
        i = self.table.currentRow()
        if i >= 0:
            self.table.removeRow(i)
            self.review()

    def reset(self):
        self.table.setRowCount(0)
        rules = self.doc.get("sketch", {}).get("rules")
        if self.pair:
            rules = self.doc.get("ports", {}).get("rules", ports.DEFAULT)
        for text in rules or sketch_linear.fixed(self.doc["features"][0]["points"]):
            self.insert(text)
        self.review()

    def review(self):
        fields = [self.table.cellWidget(i, 0) for i in range(self.table.rowCount())]
        self.add.setEnabled(len(fields) < (12 if self.pair else 40))
        self.candidate, self.errors, rows = None, (), ()
        try:
            rules = [field.text().strip() for field in fields]
            doc = (ports.apply(self.doc, dict(revision=self.revision, rules=rules)) if self.pair
                   else sketch_linear.apply(self.doc, rules))
            self.candidate = features.compile_design(doc)
            self.points = doc["features"][0]["points"][:-1]
            msg = self.t("Fully constrained · 0 linear DOF", "尺寸已确定 · 0 个线性自由度")
            if "ports" in self.candidate:
                for name, (x, y, d) in self.candidate["ports"]["x_y_d_mm"].items():
                    msg += f"\n{name}   ({x:g}, {y:g})   Ø{d:g} mm"
        except catalog.DesignError as error:
            self.errors, rows = getattr(error, "edges", ()), getattr(error, "rows", ())
            self.points = self.doc["features"][0]["points"][:-1]
            msg = self.t(error.en, error.zh) + self.t(" · Original outline shown", " · 显示原始轮廓")
        for i, field in enumerate(fields):
            field.setStyleSheet("border: 1px solid #bd4023" if i in rows else "")
        self.apply.setEnabled(bool(self.candidate))
        self.notice.setStyleSheet("color: #00766e" if self.candidate else "color: #a53220")
        self.notice.setText(msg)
        selected = self.edges.currentRow()
        self.edges.clear()
        for i, a in enumerate(self.points):
            b = self.points[(i+1) % len(self.points)]
            axis = int(a[1] == b[1])
            self.edges.addItem(f"E{i+1}    {'XY'[axis]} = {a[axis]:.10g} mm")
        self.edges.setCurrentRow(selected)
        self.canvas.update()
