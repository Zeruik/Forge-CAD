"""Original vector artwork and controls. All icons render locally at device scale."""

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

ASSETS = Path(__file__).with_name("assets")

_PATHS = {
    "bracket": "M3 4 8 6.5V14L21 8V13L8 20 3 17.5Z M3 4 16 1.5 21 4 8 9 M21 4V8 M8 14 3 11.5 M8 14V20",
    "enclosure": "M2 7 12 2 22 7 12 12Z M2 7V16L12 21 22 16V7 M12 12V21 M6 7 12 4 18 7 12 10Z",
    "fixture": "M2 12 12 7 22 12V16L12 21 2 16Z M2 12 12 17 22 12 M12 21V17 M5 13V7L8 5V11 M13 14V8L17 6V12",
    "box": "M3 6.5 12 2 21 6.5V17L12 22 3 17Z M3 6.5 12 11 21 6.5 M12 11V22",
    "cut": "M5 6C5 1 19 1 19 6S5 11 5 6 M5 6V18C5 23 19 23 19 18V6 M9 15H15",
    "boss": "M5 6C5 1 19 1 19 6S5 11 5 6 M5 6V18C5 23 19 23 19 18V6 M9 15H15 M12 12V18",
    "pocket": "M3 7 12 2 21 7V17L12 22 3 17Z M3 7 12 12 21 7 M12 12V22 M7 7 12 4.5 17 7 12 9.5Z",
    "open": "M2 18V5Q2 4 4 4H9L11 7H19Q20 7 20 9V10 M2 19 5 10H22L19 19Z",
    "save": "M4 3H16L21 8V20H4Z M8 3V9H16V3 M8 20V14H17V20",
    "undo": "M8 5 3 10 8 15 M3 10H14C22 10 22 19 16 20",
    "redo": "M16 5 21 10 16 15 M21 10H10C2 10 2 19 8 20",
    "export": "M12 3V15 M7 10 12 15 17 10 M3 15V20H21V15",
    "up": "M12 20V4 M5 11 12 4 19 11",
    "arrow": "M4 12H20 M14 6 20 12 14 18",
    "down": "M6 9 12 15 18 9",
    "check": "M4 12 9 17 20 6",
    "pass": "M12 2A10 10 0 1 0 12 22A10 10 0 1 0 12 2 M7 12 10.5 15.5 17 9",
    "history": "M3 5V10H8 M3 10A9 9 0 1 1 5 18 M12 7V12L16 14",
    "fit": "M3 9V3H9 M15 3H21V9 M21 15V21H15 M9 21H3V15 M8 8H16V16H8Z",
    "wire": "M3 6.5 12 2 21 6.5V17L12 22 3 17Z M3 6.5 12 11 21 6.5 M12 11V22 M3 17 12 12 21 17 M12 2V12",
    "solid": "M3 6.5 12 2 21 6.5V17L12 22 3 17Z M3 6.5 12 11 21 6.5 M12 11V22 M15 10V19 M18 8V18",
    "moon": "M20 15A9 9 0 0 1 9 3 9 9 0 1 0 20 15Z",
    "sun": "M12 7A5 5 0 1 0 12 17A5 5 0 1 0 12 7 M12 1V4 M12 20V23 M1 12H4 M20 12H23 M4 4 6 6 M18 18 20 20 M4 20 6 18 M18 6 20 4",
    "help": "M12 2A10 10 0 1 0 12 22A10 10 0 1 0 12 2 M8.5 9A3.5 3.5 0 1 1 14 11.5Q12 12.5 12 14 M12 17V17.3",
    "sliders": "M3 6H10 M15 6H21 M3 18H6 M11 18H21 M10 4H15V8H10Z M6 16H11V20H6Z",
    "lock": "M5 10H19V21H5Z M8 10V7A4 4 0 1 1 16 7V10 M12 14V17",
    "close": "M5 5 19 19 M5 19 19 5",
    "plus": "M12 4V20 M4 12H20",
    "minus": "M4 12H20",
    "layers": "M2 7 12 2 22 7 12 12Z M2 12 12 17 22 12 M2 17 12 22 22 17",
    "ruler": "M2 16 16 2 22 8 8 22Z M6 12 9 15 M10 8 12 10 M14 4 17 7",
    "plane": "M2 15 9 6H22L15 15Z M2 18H15L22 9",
    "prompt": "M4 5 11 12 4 19 M12 18H21",
    "mouse": "M5 9A7 7 0 0 1 19 9V15A7 7 0 0 1 5 15Z M12 6V10",
    "list": "M3 5H5 M9 5H21 M3 12H5 M9 12H21 M3 19H5 M9 19H21",
    "more": "M5 11V13 M12 11V13 M19 11V13",
    "bars": "M3 19V13H7V19Z M10 19V5H14V19Z M17 19V9H21V19Z",
    "edit": "M4 16 16 4 20 8 8 20 3 21Z M13 7 17 11",
    "clock": "M12 2A10 10 0 1 0 12 22A10 10 0 1 0 12 2 M12 6V12L16 14",
    "error": "M12 2 23 21H1Z M12 9V14 M12 17V17.5",
    "doc": "M5 2H14L20 8V22H5Z M14 2V8H20 M9 13H16 M9 17H14",
}


@lru_cache(maxsize=256)
def icon(name: str, color: str = "#525D60") -> QIcon:
    if name in ("mark", "mark-dark"):
        return QIcon(str(ASSETS / (name + ".svg")))
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        f'<path fill="none" stroke="{color}" stroke-width="1.75" '
        f'stroke-linejoin="round" stroke-linecap="round" d="{_PATHS[name]}"/></svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode()))
    result = QIcon()
    for size in (16, 20, 24, 32, 40, 48):
        image = QPixmap(size, size)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        renderer.render(painter)
        painter.end()
        result.addPixmap(image)
    return result
