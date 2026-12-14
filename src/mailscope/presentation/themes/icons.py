"""Crisp, theme-aware vector icons drawn via QPainter (Fluent / Modern Outlook style).

Zero external image dependencies and razor-sharp at every Windows DPI scale.
"""

from __future__ import annotations

import hashlib

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap

AVATAR_PALETTE_LIGHT = [
    ("#0F6CBD", "#FFFFFF"),
    ("#107C41", "#FFFFFF"),
    ("#8764B8", "#FFFFFF"),
    ("#C239B3", "#FFFFFF"),
    ("#CA5010", "#FFFFFF"),
    ("#038387", "#FFFFFF"),
    ("#4F6BED", "#FFFFFF"),
    ("#986F0B", "#FFFFFF"),
]

AVATAR_PALETTE_DARK = [
    ("#479EF5", "#0B1220"),
    ("#54B054", "#0B1220"),
    ("#B490E0", "#0B1220"),
    ("#E372D4", "#0B1220"),
    ("#F08B55", "#0B1220"),
    ("#4CC2C5", "#0B1220"),
    ("#7E95F5", "#0B1220"),
    ("#E6B84C", "#0B1220"),
]


def avatar_colors(seed: str, dark: bool = False) -> tuple[QColor, QColor]:
    pal = AVATAR_PALETTE_DARK if dark else AVATAR_PALETTE_LIGHT
    idx = int(hashlib.md5((seed or "?").lower().encode("utf-8", "replace")).hexdigest()[:8], 16) % len(pal)
    bg, fg = pal[idx]
    return QColor(bg), QColor(fg)


def initials_of(name: str) -> str:
    clean = (name or "").strip().strip('"').strip("'")
    if not clean or clean.startswith("("):
        return "?"
    if "@" in clean and " " not in clean:
        clean = clean.split("@", 1)[0]
    parts = [p for p in clean.replace(".", " ").replace("_", " ").replace("-", " ").split() if p]
    if len(parts) >= 2:
        return (parts[0][0] + parts[-1][0]).upper()
    return (parts[0][:2] if parts else "?").upper()


def avatar_pixmap(name: str, size: int = 36, dark: bool = False) -> QPixmap:
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    bg, fg = avatar_colors(name, dark=dark)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(bg))
    p.drawEllipse(QRectF(0.5, 0.5, size - 1, size - 1))
    p.setPen(fg)
    f = QFont("Segoe UI", max(8, int(size * 0.34)))
    f.setWeight(QFont.DemiBold)
    p.setFont(f)
    p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, initials_of(name))
    p.end()
    return pm


def make_icon(name: str, color: str, size: int = 18) -> QIcon:
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    c = QColor(color)
    pen = QPen(c, 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    s = float(size)
    u = s / 20.0  # normalized 20x20 grid

    def pt(x: float, y: float) -> QPointF:
        return QPointF(x * u, y * u)

    def rect(x: float, y: float, w: float, h: float) -> QRectF:
        return QRectF(x * u, y * u, w * u, h * u)

    if name == "logo":
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(c))
        p.drawRoundedRect(rect(1, 3, 18, 14), 3 * u, 3 * u)
        flap = QColor("#0F6CBD") if c.lightness() > 220 else QColor("#FFFFFF")
        p.setPen(QPen(flap, 1.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        path = QPainterPath()
        path.moveTo(pt(3, 5.5))
        path.lineTo(pt(10, 11))
        path.lineTo(pt(17, 5.5))
        p.drawPath(path)
    elif name == "mail":
        p.drawRoundedRect(rect(2, 4, 16, 12), 2 * u, 2 * u)
        path = QPainterPath()
        path.moveTo(pt(2.8, 5.2))
        path.lineTo(pt(10, 10.8))
        path.lineTo(pt(17.2, 5.2))
        p.drawPath(path)
    elif name == "open_file":
        path = QPainterPath()
        path.moveTo(pt(4, 2.5))
        path.lineTo(pt(12, 2.5))
        path.lineTo(pt(16, 6.5))
        path.lineTo(pt(16, 17.5))
        path.lineTo(pt(4, 17.5))
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(pt(12, 2.5), pt(12, 6.5))
        p.drawLine(pt(12, 6.5), pt(16, 6.5))
        p.drawLine(pt(10, 9.5), pt(10, 14.5))
        p.drawLine(pt(7.5, 12), pt(12.5, 12))
    elif name == "folder":
        path = QPainterPath()
        path.moveTo(pt(2, 5))
        path.lineTo(pt(7.5, 5))
        path.lineTo(pt(9.5, 7))
        path.lineTo(pt(18, 7))
        path.lineTo(pt(18, 16))
        path.lineTo(pt(2, 16))
        path.closeSubpath()
        p.drawPath(path)
    elif name == "archive":
        p.drawRoundedRect(rect(2.5, 3, 15, 4), 1.2 * u, 1.2 * u)
        p.drawRoundedRect(rect(3.5, 7, 13, 10), 1.2 * u, 1.2 * u)
        p.drawLine(pt(8, 11), pt(12, 11))
    elif name == "export":
        p.drawRoundedRect(rect(3, 11, 14, 6), 1.5 * u, 1.5 * u)
        p.drawLine(pt(10, 3), pt(10, 13))
        p.drawLine(pt(6.5, 6.5), pt(10, 3))
        p.drawLine(pt(13.5, 6.5), pt(10, 3))
    elif name == "attach":
        path = QPainterPath()
        path.moveTo(pt(14.5, 8.5))
        path.lineTo(pt(8.5, 14.5))
        path.arcTo(rect(5.5, 11.5, 4.2, 4.2), -45, -180)
        path.lineTo(pt(13.5, 5.5))
        path.arcTo(rect(10.8, 2.8, 5.4, 5.4), 135, -180)
        path.lineTo(pt(9.5, 13.5))
        p.drawPath(path)
    elif name == "search":
        p.drawEllipse(rect(3, 3, 10.5, 10.5))
        p.drawLine(pt(12.2, 12.2), pt(17, 17))
    elif name == "filter":
        path = QPainterPath()
        path.moveTo(pt(2.5, 4))
        path.lineTo(pt(17.5, 4))
        path.lineTo(pt(12, 10.5))
        path.lineTo(pt(12, 16.5))
        path.lineTo(pt(8, 14.5))
        path.lineTo(pt(8, 10.5))
        path.closeSubpath()
        p.drawPath(path)
    elif name in ("star", "star_filled"):
        pts = [
            pt(10, 2.2), pt(12.3, 7.1), pt(17.7, 7.7), pt(13.7, 11.4), pt(14.8, 16.8),
            pt(10, 14.1), pt(5.2, 16.8), pt(6.3, 11.4), pt(2.3, 7.7), pt(7.7, 7.1),
        ]
        path = QPainterPath(pts[0])
        for q in pts[1:]:
            path.lineTo(q)
        path.closeSubpath()
        if name == "star_filled":
            p.setBrush(QBrush(c))
        p.drawPath(path)
    elif name == "tag":
        path = QPainterPath()
        path.moveTo(pt(3, 10))
        path.lineTo(pt(10, 3))
        path.lineTo(pt(17, 3))
        path.lineTo(pt(17, 10))
        path.lineTo(pt(10, 17))
        path.closeSubpath()
        p.drawPath(path)
        p.setBrush(QBrush(c))
        p.drawEllipse(rect(13, 5.5, 1.8, 1.8))
    elif name == "collection":
        p.drawRoundedRect(rect(3, 3, 6, 6), 1.2 * u, 1.2 * u)
        p.drawRoundedRect(rect(11, 3, 6, 6), 1.2 * u, 1.2 * u)
        p.drawRoundedRect(rect(3, 11, 6, 6), 1.2 * u, 1.2 * u)
        p.drawRoundedRect(rect(11, 11, 6, 6), 1.2 * u, 1.2 * u)
    elif name == "duplicates":
        p.drawRoundedRect(rect(3, 6, 10, 11), 1.5 * u, 1.5 * u)
        path = QPainterPath()
        path.moveTo(pt(7, 6))
        path.lineTo(pt(7, 3.5))
        path.lineTo(pt(17, 3.5))
        path.lineTo(pt(17, 14))
        path.lineTo(pt(13, 14))
        p.drawPath(path)
    elif name == "compare":
        p.drawLine(pt(4, 7), pt(16, 7))
        p.drawLine(pt(13, 4), pt(16, 7))
        p.drawLine(pt(13, 10), pt(16, 7))
        p.drawLine(pt(16, 13.5), pt(4, 13.5))
        p.drawLine(pt(7, 10.5), pt(4, 13.5))
        p.drawLine(pt(7, 16.5), pt(4, 13.5))
    elif name == "stats":
        p.drawLine(pt(3, 17), pt(17, 17))
        p.drawRect(rect(4.5, 10, 2.8, 7))
        p.drawRect(rect(8.6, 5, 2.8, 12))
        p.drawRect(rect(12.7, 8, 2.8, 9))
    elif name == "tasks":
        p.drawLine(pt(4, 5.5), pt(16, 5.5))
        p.drawLine(pt(4, 10), pt(16, 10))
        p.drawLine(pt(4, 14.5), pt(12, 14.5))
    elif name == "settings":
        p.drawEllipse(rect(7, 7, 6, 6))
        p.drawEllipse(rect(3, 3, 14, 14))
    elif name == "help":
        p.drawEllipse(rect(2.5, 2.5, 15, 15))
        f = QFont("Segoe UI", max(8, int(size * 0.55)))
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.drawText(rect(2.5, 2.5, 15, 15), Qt.AlignCenter, "?")
    elif name == "theme_dark":
        path = QPainterPath()
        path.addEllipse(rect(4, 3.5, 12.5, 12.5))
        p.drawArc(rect(4, 3.5, 12.5, 12.5), 40 * 16, 230 * 16)
    elif name == "theme_light":
        p.drawEllipse(rect(6.5, 6.5, 7, 7))
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            p.drawLine(pt(10 + dx * 5.2, 10 + dy * 5.2), pt(10 + dx * 7.2, 10 + dy * 7.2))
    elif name == "thread":
        p.drawRoundedRect(rect(2.5, 3.5, 11, 8), 2 * u, 2 * u)
        p.drawRoundedRect(rect(6.5, 9, 11, 7.5), 2 * u, 2 * u)
    elif name == "print":
        p.drawRect(rect(5.5, 3, 9, 4.5))
        p.drawRoundedRect(rect(3, 7.5, 14, 6.5), 1.5 * u, 1.5 * u)
        p.drawRect(rect(6, 12, 8, 5))
    elif name == "shield":
        path = QPainterPath()
        path.moveTo(pt(10, 2.5))
        path.lineTo(pt(16.5, 5))
        path.lineTo(pt(16.5, 10.5))
        path.quadTo(pt(16.5, 15.5), pt(10, 18))
        path.quadTo(pt(3.5, 15.5), pt(3.5, 10.5))
        path.lineTo(pt(3.5, 5))
        path.closeSubpath()
        p.drawPath(path)

    p.end()
    return QIcon(pm)
