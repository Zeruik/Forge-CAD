"""Reusable native controls used by the desktop shell."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QMenu, QPushButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

from .art import icon


def panel(name="paper", *, row=False, margin=(0, 0, 0, 0), gap=0):
    surface = QFrame()
    surface.setObjectName(name)
    layout = (QHBoxLayout if row else QVBoxLayout)(surface)
    layout.setContentsMargins(*margin)
    layout.setSpacing(gap)
    return surface, layout


def line(vertical=False, *, header=False):
    rule = QFrame()
    rule.setObjectName("barRule" if header else "rule")
    if vertical:
        rule.setFixedWidth(1)
        if header:
            rule.setFixedHeight(24)
    else:
        rule.setFixedHeight(1)
    return rule


def label(text="", role="default", *, name="", wrap=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setProperty("role", role)
    widget.setObjectName(name)
    widget.setWordWrap(wrap)
    return widget


def glyph(name, color, size=16):
    image = label()
    image.setFixedSize(size, size)
    image.setPixmap(icon(name, color).pixmap(size * 2, size * 2))
    image.setScaledContents(True)
    return image


def button(name, text="", tip="", callback=None, *, image=None, color="#566268", role="",
           height=34, width=None, size=17, check=False):
    control = QPushButton(text)
    control.setObjectName(name)
    control.setProperty("role", role)
    control.setToolTip(tip)
    control.setAccessibleName((tip or text or name).strip())
    control.setCursor(Qt.PointingHandCursor)
    control.setCheckable(check)
    control.setAutoDefault(False)
    control.setFixedHeight(height)
    if width:
        control.setFixedWidth(width)
    if image:
        control.setIcon(icon(image, color))
        control.setIconSize(QSize(size, size))
    if callback:
        control.clicked.connect(lambda checked=False: callback())
    return control


def refresh(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


def flex(widget):
    widget.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    return widget


def scroll(widget):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setWidget(widget)
    return area


def popup(control, choices):
    menu = QMenu(control)
    menu.setObjectName(control.objectName() + "Menu")
    for text, callback in choices:
        if not text:
            menu.addSeparator()
        else:
            act = menu.addAction(text)
            act.triggered.connect(lambda checked=False, call=callback: call())
    menu.setAttribute(Qt.WA_DeleteOnClose)
    origin = control.mapToGlobal(control.rect().bottomLeft())
    if origin.y() + menu.sizeHint().height() > control.screen().availableGeometry().bottom():
        origin.setY(origin.y() - menu.sizeHint().height() - control.height())
    menu.popup(origin)


def pair(layout, key, value, *, role="section", monospace=False):
    row = QHBoxLayout()
    row.setSpacing(5)
    row.addWidget(label(key, "label"))
    row.addStretch()
    row.addWidget(label(value, "mono" if monospace else role))
    layout.addLayout(row)


def dialog(parent, name, title, width=440):
    view = QDialog(parent)
    view.setObjectName(name)
    view.setWindowTitle(title)
    view.setWindowIcon(icon("mark"))
    view.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
    view.setMinimumWidth(width)
    view.setModal(True)
    view.setAttribute(Qt.WA_DeleteOnClose)
    stack = QVBoxLayout(view)
    stack.setContentsMargins(24, 22, 24, 22)
    stack.setSpacing(13)
    stack.addWidget(label(title, "title"))
    return view, stack


def pretty(value: float, significant=8):
    return f"{value:.{significant}g}"


def editable(value: float):
    """Changing one field must not round a different, untouched field."""
    return str(int(value)) if value.is_integer() else repr(value)


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())
