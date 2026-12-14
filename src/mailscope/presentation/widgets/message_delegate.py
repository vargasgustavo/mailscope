"""Modern Outlook-style virtualized 3-line message card delegate (Qt Model/View)."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

from mailscope.infrastructure.database.db import MessageRow
from mailscope.presentation.themes import theme
from mailscope.presentation.themes.icons import avatar_colors, initials_of
from mailscope.presentation.widgets.message_model import ROLE_ROW
from mailscope.presentation.widgets.message_view import human_size


def _short_date(ts: float | None) -> str:
    if ts is None:
        return "—"
    dt = datetime.fromtimestamp(ts)
    now = datetime.now()
    if dt.date() == now.date():
        return dt.strftime("%H:%M")
    if dt.year == now.year:
        return dt.strftime("%d/%m %H:%M")
    return dt.strftime("%d/%m/%Y")


class MessageCardDelegate(QStyledItemDelegate):
    """Paints an Outlook-style 3-line message row with avatar, format badge and metadata."""

    def __init__(self, tokens: theme.Tokens, density: str = "normal", parent=None):
        super().__init__(parent)
        self.tokens = tokens
        self.density = density

    def set_theme(self, tokens: theme.Tokens, density: str = "normal") -> None:
        self.tokens = tokens
        self.density = density

    def row_height(self) -> int:
        return {"compact": 64, "normal": 76, "comfortable": 84}.get(self.density, 76)

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return QSize(option.rect.width(), self.row_height())

    def paint(self, painter: QPainter, option, index) -> None:
        row: MessageRow | None = index.data(ROLE_ROW)
        if row is None:
            return
        t = self.tokens
        rect = option.rect
        selected = bool(option.state & QStyle.State_Selected)
        hovered = bool(option.state & QStyle.State_MouseOver)

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)

        # ---- Background & Fluent left selection accent ----
        if selected:
            card = QRectF(rect.adjusted(4, 2, -4, -2))
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(QColor(t.primary_soft)))
            painter.drawRoundedRect(card, 6, 6)
            bar = QRectF(rect.left() + 4, rect.top() + 8, 3.2, rect.height() - 16)
            painter.setBrush(QBrush(QColor(t.primary)))
            painter.drawRoundedRect(bar, 1.5, 1.5)
        elif hovered:
            card = QRectF(rect.adjusted(4, 2, -4, -2))
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(QColor(t.hover)))
            painter.drawRoundedRect(card, 6, 6)
        else:
            painter.fillRect(rect, QColor(t.surface))

        # Subtle divider inset past avatar
        if not selected:
            painter.setPen(QPen(QColor(t.divider), 1))
            painter.drawLine(rect.left() + 58, rect.bottom(), rect.right() - 10, rect.bottom())

        # ---- Sender initials avatar ----
        av_size = 34 if self.density == "compact" else 36
        av_x = rect.left() + 14
        av_y = rect.top() + (rect.height() - av_size) / 2
        sender = row.sender or "(sem remetente)"
        av_bg, av_fg = avatar_colors(sender, dark=t.is_dark)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(av_bg))
        painter.drawEllipse(QRectF(av_x, av_y, av_size, av_size))
        f_av = QFont("Segoe UI", 9)
        f_av.setWeight(QFont.DemiBold)
        painter.setFont(f_av)
        painter.setPen(av_fg)
        painter.drawText(QRectF(av_x, av_y, av_size, av_size), Qt.AlignCenter, initials_of(sender))

        # ---- Content geometry ----
        left = int(av_x + av_size + 12)
        right = rect.right() - 12
        top = rect.top() + (7 if self.density == "compact" else 10)
        line_h = 18 if self.density == "compact" else 20

        # ---- Right-side metadata on row 1: date + format pill + attachment + star ----
        f_meta = QFont("Segoe UI", 8)
        fm_meta = QFontMetrics(f_meta)
        date_str = _short_date(row.date_ts)
        date_w = fm_meta.horizontalAdvance(date_str) + 2
        cursor_r = right

        painter.setFont(f_meta)
        painter.setPen(QColor(t.primary if selected else t.text2))
        painter.drawText(QRectF(cursor_r - date_w, top, date_w, line_h), Qt.AlignRight | Qt.AlignVCenter, date_str)
        cursor_r -= date_w + 6

        # Format pill (EML, OLM, PST, MSG, MBOX, TNEF)
        fmt_str = row.format.upper()
        f_pill = QFont("Segoe UI", 7)
        f_pill.setWeight(QFont.DemiBold)
        fm_pill = QFontMetrics(f_pill)
        pill_w = fm_pill.horizontalAdvance(fmt_str) + 10
        pill_rect = QRectF(cursor_r - pill_w, top + (line_h - 15) / 2, pill_w, 15)
        painter.setPen(QPen(QColor(t.border), 1))
        painter.setBrush(QBrush(QColor(t.bg)))
        painter.drawRoundedRect(pill_rect, 4, 4)
        painter.setFont(f_pill)
        painter.setPen(QColor(t.text2))
        painter.drawText(pill_rect, Qt.AlignCenter, fmt_str)
        cursor_r -= pill_w + 5

        # Attachment badge
        if row.attachment_count:
            att_str = f"📎{row.attachment_count}" if row.attachment_count > 1 else "📎"
            att_w = fm_meta.horizontalAdvance(att_str) + 4
            painter.setFont(f_meta)
            painter.setPen(QColor(t.text2))
            painter.drawText(QRectF(cursor_r - att_w, top, att_w, line_h), Qt.AlignCenter, att_str)
            cursor_r -= att_w + 2

        # Favorite star
        if row.favorite:
            star_w = 16
            f_star = QFont("Segoe UI", 10)
            painter.setFont(f_star)
            painter.setPen(QColor(t.warning))
            painter.drawText(QRectF(cursor_r - star_w, top - 1, star_w, line_h), Qt.AlignCenter, "★")
            cursor_r -= star_w + 2

        # ---- Row 1 left: Sender ----
        f_sender = QFont("Segoe UI", 10)
        f_sender.setWeight(QFont.DemiBold)
        painter.setFont(f_sender)
        painter.setPen(QColor(t.text))
        avail_sender = max(40, int(cursor_r - left - 6))
        elided_sender = QFontMetrics(f_sender).elidedText(sender, Qt.ElideRight, avail_sender)
        painter.drawText(QRectF(left, top, avail_sender, line_h), Qt.AlignLeft | Qt.AlignVCenter, elided_sender)

        # ---- Row 2: Subject ----
        subj = row.subject if row.subject else "(sem assunto)"
        f_subj = QFont("Segoe UI", 9)
        if (row.importance or "").lower() in ("high", "2"):
            f_subj.setWeight(QFont.DemiBold)
        painter.setFont(f_subj)
        painter.setPen(QColor(t.primary if selected else t.text))
        avail_full = max(40, right - left)
        elided_subj = QFontMetrics(f_subj).elidedText(subj, Qt.ElideRight, avail_full)
        painter.drawText(QRectF(left, top + line_h, avail_full, line_h - 1), Qt.AlignLeft | Qt.AlignVCenter, elided_subj)

        # ---- Row 3: Folder / recipients / size ----
        parts = []
        if row.folder:
            parts.append(row.folder.rsplit("/", 1)[-1])
        if row.recipients:
            parts.append(f"Para: {row.recipients}")
        if row.size:
            parts.append(human_size(row.size))
        snippet = "  ·  ".join(parts) or "Sem detalhes adicionais"
        f_snip = QFont("Segoe UI", 8)
        painter.setFont(f_snip)
        painter.setPen(QColor(t.text2))
        elided_snip = QFontMetrics(f_snip).elidedText(snippet, Qt.ElideRight, avail_full)
        painter.drawText(QRectF(left, top + line_h * 2 - 2, avail_full, line_h - 2), Qt.AlignLeft | Qt.AlignVCenter, elided_snip)

        painter.restore()
