"""Projected extent dimensions for the axis-aligned, millimetre-based catalogue."""

from __future__ import annotations

from math import hypot

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPolygonF


def paint_dimensions(painter, frame, area: QRectF, dark=False, hovered="") -> dict[str, QRectF]:
    """Pick support edges of the projected bounding box. Return clickable label rectangles."""
    if not frame.mesh:
        return {}
    low, high = frame.mesh.low, frame.mesh.high
    origin = frame.project(low)
    axes = []
    for k in range(3):
        end = list(low)
        end[k] = high[k]
        axes.append(frame.project(end) - origin)
    line_color = QColor("#B8C7CC" if dark else "#687B82")
    text_color = QColor("#F4F7F7" if dark else "#384A51")
    bg = QColor("#292F33" if dark else "#FCFCF8")
    accent = QColor("#F79F69" if dark else "#B44B18")
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing)
    font = painter.font()
    font.setPixelSize(12)
    font.setWeight(QFont.DemiBold)
    painter.setFont(font)
    hit = {}
    for k, key in enumerate(("length", "width", "height")):
        v = axes[k]
        length = hypot(v.x(), v.y())
        if length < 57:
            continue
        direction = v / length
        normal = QPointF(-direction.y(), direction.x())
        # Length and width below the object, height to its right.
        if (normal.x() if k == 2 or abs(normal.y()) < 0.12 else normal.y()) < 0:
            normal *= -1
        start = QPointF(origin)
        for other, vec in enumerate(axes):
            if other != k and QPointF.dotProduct(vec, normal) > 1e-7:
                start += vec
        offset = 26
        a, b = start + normal * offset, start + v + normal * offset
        center = (a + b) / 2
        value = f"{high[k]-low[k]:.7g}"
        width = max(36, painter.fontMetrics().horizontalAdvance(value) + 15)
        rect = QRectF(center.x() - width/2, center.y() - 10.5, width, 21)
        if not area.adjusted(5, 54, -5, -36).contains(rect):
            continue
        if any(rect.intersects(r.adjusted(-5, -4, 5, 4)) for r in hit.values()):
            continue
        if rect.left() < 102 and rect.bottom() > area.bottom() - 120:
            continue
        hit[key] = rect
        stroke = accent if key == hovered else line_color
        painter.setPen(QPen(stroke, 0.9))
        painter.setBrush(Qt.NoBrush)
        for point in (start, start + v):
            painter.drawLine(point + normal*4, point + normal*(offset+5))
        painter.drawLine(a, b)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(stroke))
        for point, unit in ((a, direction), (b, direction * -1)):
            painter.drawPolygon(QPolygonF([point, point + unit*7 + normal*2, point + unit*7 - normal*2]))
        painter.setBrush(bg)
        painter.setPen(QPen(stroke, 1.1 if key == hovered else 0.55))
        painter.drawRoundedRect(rect, 4, 4)
        painter.setPen(accent if key == hovered else text_color)
        painter.drawText(rect, Qt.AlignCenter, value)
    painter.restore()
    return hit
