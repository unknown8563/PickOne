"""Regenerate every PickOne icon file from icon.svg (option B: one card picked from several, chosen 2026-12-13).

Same pattern as RawBaker assets/convert_icon.py: one vector source, per-size renders.
Sizes 24 px and below use icon_small.svg (back cards removed so the check stays readable).
Run from the project root: venv/Scripts/python.exe assets/convert_icon.py
Writes pickone_icon.png (1024 px), pickone.ico (16-256 px) and pickone.icns.
"""
import io
import struct
import sys
from pathlib import Path

import PyQt5
from PIL import Image
from PyQt5.QtCore import QBuffer, QCoreApplication, Qt
from PyQt5.QtGui import QGuiApplication, QImage, QPainter
from PyQt5.QtSvg import QSvgRenderer

HERE = Path(__file__).resolve().parent
QCoreApplication.addLibraryPath(str(Path(PyQt5.__file__).parent / "Qt5/plugins"))


def render(size):
    source = HERE / ("icon_small.svg" if size <= 24 else "icon.svg")
    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(str(source)).render(painter)
    painter.end()
    buffer = QBuffer()
    buffer.open(QBuffer.ReadWrite)
    image.save(buffer, "PNG")
    return Image.open(io.BytesIO(bytes(buffer.data()))).convert("RGBA")


if __name__ == "__main__":
    app = QGuiApplication(sys.argv[:1] + ["-platform", "offscreen"])
    big = render(1024)
    big.save(HERE / "pickone_icon.png")
    # Pillow's ICO writer downsamples one image; build the file from per-size vector renders instead.
    frames = []
    for s in [16, 20, 24, 32, 40, 48, 64, 128, 256]:
        buf = io.BytesIO()
        render(s).save(buf, format="PNG")
        frames.append((s, buf.getvalue()))
    offset = 6 + 16 * len(frames)
    header, entries, data = struct.pack("<HHH", 0, 1, len(frames)), b"", b""
    for s, png in frames:
        entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(png), offset)
        data += png
        offset += len(png)
    (HERE / "pickone.ico").write_bytes(header + entries + data)
    big.save(HERE / "pickone.icns", format="ICNS")
    for name in ("pickone_icon.png", "pickone.ico", "pickone.icns"):
        print(name, (HERE / name).stat().st_size, "bytes")
