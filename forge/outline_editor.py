"""Edit absolute edge coordinates on a single orthogonal sketch."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QPushButton, QVBoxLayout, QWidget)

from . import catalog, features, feature_history as history
from .widgets import editable


class Plan(QWidget):
    def __init__(self, dialog):
        super().__init__(dialog)
        self.dialog = dialog
        self.setMinimumSize(340, 290)

    def paintEvent(self, event):
        box = self.dialog
        pts = box.points
        xs, ys = zip(*pts)
        scale = min((self.width()-80)/max(1, max(xs)-min(xs)),
                    (self.height()-80)/max(1, max(ys)-min(ys)))

        def project(x, y):
            return QPointF(self.width()/2+(x-(max(xs)+min(xs))/2)*scale,
                           self.height()/2-(y-(max(ys)+min(ys))/2)*scale)

        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            p.fillRect(self.rect(), QColor("#edf3f6"))
            poly = [project(*pt) for pt in pts]
            p.setBrush(QColor("#d2e6ea"))
            p.setPen(Qt.NoPen)
            p.drawPolygon(QPolygonF(poly))
            p.setPen(QPen(QColor("#71949c"), 1.5))
            p.setBrush(QColor("#ffffff"))
            conflict = getattr(box, "conflict", None)
            if box.candidate or conflict:
                if conflict:
                    operations, cuts, ports = conflict.diagram
                else:
                    operations = box.candidate["plan"]["ops"][1:]
                    cuts = box.candidate.get("routing", {}).get("xyz_lwd_mm", {})
                    ports = box.candidate.get("ports", {}).get("x_y_d_mm", {})
                for op in operations:
                    hit = conflict and op["id"] == conflict.obstacle
                    x, y = op["origin"][:2]
                    if op["shape"] in ("box", "round_channel", "vertical_channel", "inclined_channel"):
                        a, b = op["size"][:2]
                        p.save()
                        if op["id"] in cuts:
                            fill, line = {"tie_channel": ("#ffd58c", "#985200"),
                                          "companion": ("#decdfa", "#5b3691")}.get(op["id"], ("#ffffff", "#006c66"))
                            p.setBrush(QColor(fill))
                            p.setPen(QPen(QColor(line), 2))
                        elif ports:
                            p.setBrush(QColor("#a3cde6"))
                        if hit:
                            p.setBrush(QColor("#ffb7ac"))
                            p.setPen(QPen(QColor("#9e261c"), 2))
                        rect = QRectF(project(x, y+b), project(x+a, y))
                        if op["shape"] in ("round_channel", "vertical_channel", "inclined_channel"):
                            if op["shape"] == "inclined_channel":
                                import math
                                from .inclined import direction
                                u, v = direction(op["slope"])
                                pivot = rect.center()
                                p.translate(pivot)
                                p.rotate(-math.degrees(math.atan2(v, u)))
                                p.translate(-pivot)
                            radius = min(rect.height(), rect.width())/2
                            p.drawRoundedRect(rect, radius, radius)
                        else:
                            p.drawRect(rect)
                        p.restore()
                        if ("companion" in cuts
                                and op["id"] in ("tie_channel", "companion") and min(a, b)*scale > 16):
                            p.save()
                            p.setPen(QColor(line))
                            p.drawText(rect, Qt.AlignCenter, "A" if op["id"] == "tie_channel" else "B")
                            p.restore()
                    else:
                        radius = op["radius"]*scale
                        center = project(x, y)
                        port = op["id"] in ports
                        if port or hit:
                            p.save()
                            p.setBrush(QColor("#ffb7ac" if hit else "#ffffff"))
                            p.setPen(QPen(QColor("#9e261c" if hit else "#006c66"), 2))
                        p.drawEllipse(center, radius, radius)
                        if port or hit:
                            if port and radius >= 10:
                                p.drawText(QRectF(center.x()-10, center.y()-10, 20, 20),
                                           Qt.AlignCenter, "L" if op["id"] == "port_left" else "R")
                            p.restore()
            if conflict:
                import math
                start, end, r = conflict.attempt
                a, b = project(*start), project(*end)
                radius = r*scale
                p.save()
                p.translate(a)
                p.rotate(math.degrees(math.atan2(b.y()-a.y(), b.x()-a.x())))
                p.setPen(QPen(QColor("#b02c1a"), 2.5, Qt.DashLine))
                p.setBrush(QColor(210, 61, 36, 42))
                p.drawRoundedRect(QRectF(-radius, -radius, math.dist(start, end)*scale+2*radius,
                                         2*radius), radius, radius)
                p.restore()
            self.lines = list(zip(poly, poly[1:]+poly[:1]))
            labels = []
            for i, (u, v) in enumerate(self.lines):
                active = i == box.edges.currentRow()
                color = "#bb3028" if i in box.errors else "#00766e" if active else "#243e54"
                p.setPen(QPen(QColor(color), 4 if active or i in box.errors else 2))
                p.drawLine(u, v)
                d = v-u
                normal = QPointF(-d.y(), d.x()) / max(1, d.manhattanLength())
                priority = 0 if active else 1 if i in box.errors else 2
                labels.append((priority, i, (u+v)/2, normal, color))
            # Reserve active and conflict labels first. Crowded edges remain
            # selectable in the list even when neither side has room for text.
            occupied = []
            for _, i, mid, normal, color in sorted(labels):
                tag = f"E{i+1}"
                metrics = p.fontMetrics()
                w, h = metrics.horizontalAdvance(tag)+6, metrics.height()+2
                for sign in (1, -1):
                    center = mid + normal * (sign * (w/2+5 if normal.x() else h/2+5))
                    rect = QRectF(center.x()-w/2, center.y()-h/2, w, h)
                    if not QRectF(self.rect()).contains(rect) or any(rect.intersects(r) for r in occupied):
                        continue
                    if any(rect.intersects(QRectF(a, b).normalized().adjusted(-2, -2, 2, 2))
                           for a, b in self.lines):
                        continue
                    occupied.append(rect)
                    p.setPen(QColor(color))
                    p.drawText(rect, Qt.AlignCenter, tag)
                    break

    def mousePressEvent(self, event):
        x, y = event.position().x(), event.position().y()

        def distance(pair):
            a, b = pair
            return (max(0, min(a.x(), b.x())-x, x-max(a.x(), b.x())) +
                    max(0, min(a.y(), b.y())-y, y-max(a.y(), b.y())))

        (gap, i), (second, _) = sorted((distance(pair), i) for i, pair in enumerate(self.lines))[:2]
        if gap <= 12:
            if hasattr(self.dialog, "pick_side"):
                self.dialog.pick_side(-1 if second-gap < 2 else i)
                return
            if second-gap < 2:
                self.dialog.edges.setCurrentRow(-1)
                if isinstance(self.dialog, OutlineDialog):
                    for control in (self.dialog.apply, self.dialog.add, self.dialog.remove,
                                    self.dialog.pin, self.dialog.pin_b, self.dialog.offset):
                        control.setEnabled(False)
                else:
                    return
                self.dialog.notice.setText(self.dialog.t("Ambiguous pick. Select from the list.",
                                                        "点击位置接近多条边，请在列表中选择。"))
                return
            self.dialog.edges.setCurrentRow(i)


class OutlineDialog(QDialog):
    def __init__(self, parent, doc):
        super().__init__(parent)
        t = parent.t
        self.t, self.doc = t, doc
        self.setWindowTitle(t("Orthogonal sketch", "正交草图"))
        self.resize(860, 520)
        row = QHBoxLayout(self)
        left, right = QVBoxLayout(), QVBoxLayout()
        row.addLayout(left, 3)
        row.addLayout(right, 2)
        self.canvas = Plan(self)
        left.addWidget(self.canvas, 1)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setMinimumHeight(62)
        left.addWidget(self.notice)
        hint = QLabel(t("Set absolute X or Y. Edge numbers change after insert/delete. Hole offsets use the bounding box.",
                        "点选边，输入绝对 X 或 Y。增删后边号会变化，请重新选边。孔位边距以外接矩形为准。"))
        hint.setWordWrap(True)
        right.addWidget(hint)
        self.edges = QListWidget()
        self.edges.currentRowChanged.connect(self.select)
        right.addWidget(self.edges)
        self.offset = QLineEdit()
        self.offset.setMaxLength(64)
        self.offset.textChanged.connect(self.move_side)
        right.addWidget(self.offset)

        def action(en, zh, callback):
            b = QPushButton(t(en, zh))
            b.setAutoDefault(False)
            b.clicked.connect(callback)
            right.addWidget(b)
            return b

        self.pin = action("Assign selected edge to A", "选中边设为定位边 A", lambda: self.pin_edge(False))
        self.pin_b = action("Assign selected edge to B", "选中边设为定位边 B", lambda: self.pin_edge(True))
        jumps = QHBoxLayout()
        left.insertLayout(1, jumps)
        self.jumps = []
        for slot in ("binding", "guide"):
            jump = QPushButton()
            jump.setAutoDefault(False)
            jump.clicked.connect(lambda checked=False, key=slot: self.edges.setCurrentRow(getattr(self, key)[0]))
            self.jumps.append(jump)
            jumps.addWidget(jump)
        self.rows = history.independent_rows(doc)
        self.row_inputs = []
        if self.rows:
            self.row_choice = QComboBox()
            self.row_choice.addItem(t("Outline only", "仅编辑轮廓"))
            for item in self.rows:
                self.row_choice.addItem(t("Include row · ", "同步修改单排孔 · ")+item["id"])
            left.insertWidget(2, self.row_choice)
            fields = QHBoxLayout()
            left.insertLayout(3, fields)
            for title in ("X", "Y", t("Pitch", "孔距"), t("Count", "列数")):
                column = QVBoxLayout()
                column.addWidget(QLabel(title))
                field = QLineEdit()
                field.setMaxLength(64)
                field.textChanged.connect(self.row_changed)
                self.row_inputs.append(field)
                column.addWidget(field)
                fields.addLayout(column)
            self.row_choice.currentIndexChanged.connect(self.load_row)
        self.add = action("Insert notch", "插入凹口", self.insert)
        self.remove = action("Remove at notch floor", "按底边移除凹口", self.erase)
        action("Reset sketch and row", "还原草图和孔阵列", self.reset)
        self.apply = action("Preview solid", "预览实体", self.accept)
        self.cancel = action("Cancel", "取消", self.reject)
        self.reset()

    def load_row(self, index):
        values = [""]*4
        if index:
            item = self.rows[index-1]
            values = [editable(self.doc["fields"][item[k]]["mm"]) for k in ("x", "y", "pitch_x")]
            values.append(str(item["columns"]))
        for field, value in zip(self.row_inputs, values):
            field.blockSignals(True)
            field.setText(value)
            field.setEnabled(bool(index))
            field.blockSignals(False)
        self.row_defaults = values
        self.row_changed()

    def row_changed(self):
        dirty = self.row_defaults != [field.text() for field in self.row_inputs]
        self.row_choice.setEnabled(not dirty)
        self.review()

    def row_request(self):
        if self.rows and self.row_choice.currentIndex():
            item = self.rows[self.row_choice.currentIndex()-1]
            x, y, pitch, n = (field.text().strip() for field in self.row_inputs)
            if n not in ("2", "3", "4", "5", "6"):
                raise catalog.DesignError("Use 2–6 columns.", "请输入 2 至 6 列。")
            return item["id"], x, y, pitch, int(n)

    def reset(self):
        op = features.compile_design(self.doc)["plan"]["ops"][0]
        x, y = op["size"][:2]
        self.points = op["points"][:-1] if "points" in op else [[0, 0], [x, 0], [x, y], [0, y]]
        self.binding = history.current_stop(self.doc)
        self.guide = history.current_stop(self.doc, "guide")
        self.lost = set()
        if self.rows:
            self.row_choice.blockSignals(True)
            self.row_choice.setCurrentIndex(0)
            self.row_choice.blockSignals(False)
        self.refresh(self.binding[0] if self.binding else 0)
        if self.rows:
            self.load_row(0)

    def pin_edge(self, secondary):
        i = self.edges.currentRow()
        setattr(self, "guide" if secondary else "binding", history.fresh_stop(self.points, i))
        self.lost.discard("B" if secondary else "A")
        for j in range(len(self.points)):
            self.edges.item(j).setText(self.caption(j))
        self.review()

    def splice(self, first, consumed, created):
        for attr, label in (("binding", "A"), ("guide", "B")):
            link = getattr(self, attr)
            if link:
                i, key, direction = link
                if first <= i < first+consumed:
                    setattr(self, attr, None)
                    self.lost.add(label)
                elif i >= first+consumed:
                    setattr(self, attr, (i+created-consumed, key, direction))

    def caption(self, i):
        axis = self.axes[i]
        mark = " · A" if self.binding and self.binding[0] == i else ""
        if self.guide and self.guide[0] == i:
            mark = " · B"
        return f"E{i+1}    {'XY'[axis]} = {editable(self.points[i][axis])} mm{mark}"

    def refresh(self, index):
        self.invalid = {}
        self.axes = [int(a[1] == b[1]) for a, b in zip(self.points, self.points[1:]+self.points[:1])]
        self.edges.clear()
        self.edges.addItems([self.caption(i) for i in range(len(self.points))])
        self.edges.setCurrentRow(index)

    def select(self, index):
        if index < 0:
            return
        self.offset.setEnabled(True)
        self.offset.blockSignals(True)
        self.offset.setText(self.invalid[index][0] if index in self.invalid else editable(self.points[index][self.axes[index]]))
        self.offset.blockSignals(False)
        self.review()

    def move_side(self, text):
        i = self.edges.currentRow()
        try:
            value = catalog.length_mm(text)
            if not 0 <= value <= 600:
                raise catalog.DesignError("Use 0–600 mm.", "范围为 0 至 600 mm。")
        except catalog.DesignError as exc:
            self.invalid[i] = (text, exc)
            self.edges.item(i).setText(f"E{i+1}   ·   ?")
            self.review()
            return
        self.invalid.pop(i, None)
        axis = self.axes[i]
        self.points[i][axis] = self.points[(i+1) % len(self.points)][axis] = value
        self.edges.item(i).setText(self.caption(i))
        self.review()

    def insert(self):
        i = self.edges.currentRow()
        a, b = self.points[i], self.points[(i+1) % len(self.points)]
        dx, dy = b[0]-a[0], b[1]-a[1]
        span = abs(dx)+abs(dy)
        u, v = [[x if x == y else round(x+(y-x)*k/3, 6) for x, y in zip(a, b)] for k in (1, 2)]

        def inward(pt):
            return [pt[0]-12*(dy/span), pt[1]+12*(dx/span)]

        self.splice(i, 1, 5)
        self.points[i+1:i+1] = [u, inward(u), inward(v), v]
        self.refresh(i+2)

    def erase(self):
        i = self.edges.currentRow()
        self.splice(i-2, 5, 1)
        del self.points[i-1:i+3]
        self.refresh(i-2)

    def review(self):
        self.candidate, self.errors = None, ()
        i = self.edges.currentRow()
        pts = self.points
        if i < 0:
            return
        for jump, name, link in zip(self.jumps, "AB", (self.binding, self.guide)):
            jump.setEnabled(link is not None)
            if link:
                k = link[0]
                jump.setText(f"{name}   {self.caption(k).rsplit(' · ', 1)[0]}")
            else:
                jump.setText(name + (self.t(" · reselect", " · 请重选") if name in self.lost else "  —"))
        try:
            if self.invalid:
                from .outline import OutlineError
                error = next(iter(self.invalid.values()))[1]
                raise OutlineError(error.en, error.zh, *self.invalid)
            if self.lost:
                lost = " + ".join(sorted(self.lost))
                target = "A" if "A" in self.lost else "B"
                raise catalog.DesignError(
                    f"{lost} lost. Select an edge, then assign {target}. Cancel to keep the original.",
                    f"{lost} 已失效。请点选替代边，再设为定位边 {target}。取消可保留原件。")
            row = self.row_request()
            doc = history.sketch_revision(self.doc, pts+pts[:1], self.binding, self.guide, row)
            self.candidate = features.compile_design(doc)
            x, y, _ = self.candidate["plan"]["ops"][0]["size"]
            note = self.t("Closed · 1 mm clearance checked", "轮廓闭合 · 已检查 1 mm 余量")
            if self.guide:
                note = self.t("A and B · save v8 separately", "A 与 B · 请另存 v8 历史")
            elif self.binding:
                note = self.t("Stop", "定位边") + f" E{self.binding[0]+1} · v7"
            if row:
                note = self.t("One revision", "一次提交") + f" · {row[0]} × {row[-1]}"
            self.notice.setText(f"{note}   ·   {len(pts)} E   ·   {x:g} × {y:g} mm")
        except catalog.DesignError as exc:
            self.errors = getattr(exc, "edges", ())
            self.notice.setText(self.t(exc.en, exc.zh))
        self.notice.setStyleSheet("color: #a53220; font-weight: 600" if self.lost else "")
        for button, role in ((self.pin, "A"), (self.pin_b, "B")):
            button.setStyleSheet("border: 2px solid #bc5126" if role in self.lost else "")
        valid = not self.invalid and pts[i] != pts[(i+1) % len(pts)]
        for button, link, other, role in ((self.pin, self.binding, self.guide, "A"),
                                          (self.pin_b, self.guide, self.binding, "B")):
            allowed = (role == "A" or self.binding is not None) and (not self.lost or role in self.lost)
            button.setEnabled(bool(valid and allowed and (not other or other[0] != i)
                                   and (not link or link[0] != i or self.candidate is None)))
        self.apply.setEnabled(bool(self.candidate and self.candidate["design"] != self.doc))
        self.add.setEnabled(bool(self.candidate and len(pts) <= 16 and
                                 abs(pts[i][1-self.axes[i]]-pts[(i+1)%len(pts)][1-self.axes[i]]) >= 3))
        axis = self.axes[i]
        self.remove.setEnabled(not self.invalid and 2 <= i < len(pts)-2 and pts[i-2][axis] == pts[i+2][axis])
        self.canvas.update()
