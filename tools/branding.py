"""Render the original marks at published sizes. No remote fonts or external artwork."""

import os
from pathlib import Path
import struct
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

root = Path(__file__).resolve().parents[1]
folder = root / "forge/assets"


def png_bytes(mark: Path, size: int):
    renderer = QSvgRenderer(str(mark))
    if not renderer.isValid():
        raise ValueError("Invalid Forge artwork")
    image = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    with QPainter(image) as painter:
        renderer.render(painter)
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    assert image.save(buffer, "PNG")
    return bytes(buffer.data())


def main():
    app = QGuiApplication([])
    sizes = (16, 32, 64, 256)
    for kind in ("mark", "mark-dark"):
        images = [png_bytes(folder / f"{kind}.svg", n) for n in sizes]
        for n, data in zip(sizes, images):
            (folder / f"{kind}-{n}.png").write_bytes(data)
        if kind == "mark":
            head = struct.pack("<HHH", 0, 1, len(images))
            pos = 6 + 16 * len(images)
            for n, data in zip(sizes, images):
                head += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(data), pos)
                pos += len(data)
            (folder / "forge.ico").write_bytes(head + b"".join(images))


if __name__ == "__main__":
    main()
