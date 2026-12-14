"""Generate official multi-resolution Windows .ico from the vector MailScope brand logo."""

from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath, QPen  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

SIZES = (16, 24, 32, 48, 64, 128, 256)


def render_logo_png(size: int) -> bytes:
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)

    u = size / 24.0
    # Rounded Fluent Outlook-blue tile
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(QColor("#0F6CBD")))
    p.drawRoundedRect(QRectF(1.0 * u, 2.5 * u, 22.0 * u, 19.0 * u), 4.0 * u, 4.0 * u)

    # Crisp inner envelope body + flap
    stroke = max(1.4, 1.8 * u)
    p.setPen(QPen(QColor("#FFFFFF"), stroke, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(QRectF(4.2 * u, 6.2 * u, 15.6 * u, 11.6 * u), 1.6 * u, 1.6 * u)
    flap = QPainterPath()
    flap.moveTo(QPointF(5.0 * u, 7.2 * u))
    flap.lineTo(QPointF(12.0 * u, 12.8 * u))
    flap.lineTo(QPointF(19.0 * u, 7.2 * u))
    p.drawPath(flap)
    p.end()

    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def encode_ico(frames: list[tuple[int, bytes]]) -> bytes:
    """Encode PNG frames into a standard Windows ICO container."""
    count = len(frames)
    header = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    entries = []
    blobs = []
    for size, png in frames:
        dim = 0 if size >= 256 else size
        entries.append(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset))
        blobs.append(png)
        offset += len(png)
    return header + b"".join(entries) + b"".join(blobs)


def main() -> None:
    _app = QApplication([])
    out = ROOT / "src" / "mailscope" / "resources" / "icons" / "mailscope.ico"
    out.parent.mkdir(parents=True, exist_ok=True)
    frames = [(s, render_logo_png(s)) for s in SIZES]
    ico = encode_ico(frames)
    out.write_bytes(ico)
    print(f"Generated {out} ({len(ico):,} bytes, sizes={SIZES})")


if __name__ == "__main__":
    main()
