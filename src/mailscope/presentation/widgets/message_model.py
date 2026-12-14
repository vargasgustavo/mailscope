"""Virtualized, paged message list model (Qt Model/View, section 24)."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

from mailscope.infrastructure.database.db import Database, MessageRow
from mailscope.presentation.widgets.message_view import human_size

PAGE = 400
ROLE_ROW = Qt.UserRole + 1
COLUMNS = [("★", None), ("📎", "m.attachment_count"), ("De", "sender"), ("Assunto", "m.subject"),
           ("Data", "m.date_ts"), ("Tamanho", "m.size"), ("Pasta", "folder"), ("Formato", "s.format")]


_INVALID = QModelIndex()


class MessageTableModel(QAbstractTableModel):
    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self.rows: list[MessageRow] = []
        self.where = "0"
        self.params: list = []
        self.order = "m.date_ts DESC"
        self.total = 0

    def set_query(self, where: str, params: list) -> None:
        self.beginResetModel()
        self.where, self.params = where, params
        self.total = self.db.count_messages(where, params)
        self.rows = self.db.query_messages(where, params, self.order, PAGE, 0)
        self.endResetModel()

    def refresh(self) -> None:
        self.set_query(self.where, self.params)

    def rowCount(self, parent=_INVALID):  # noqa: N802
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=_INVALID):  # noqa: N802
        return len(COLUMNS)

    def canFetchMore(self, parent=_INVALID):  # noqa: N802
        return not parent.isValid() and len(self.rows) < self.total

    def fetchMore(self, parent=_INVALID):  # noqa: N802
        more = self.db.query_messages(self.where, self.params, self.order, PAGE, len(self.rows))
        if not more:
            self.total = len(self.rows)
            return
        self.beginInsertRows(QModelIndex(), len(self.rows), len(self.rows) + len(more) - 1)
        self.rows.extend(more)
        self.endInsertRows()

    def headerData(self, section, orientation, role=Qt.DisplayRole):  # noqa: N802
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return COLUMNS[section][0]
        if orientation == Qt.Horizontal and role == Qt.ToolTipRole:
            return {0: "Favorito", 1: "Anexos"}.get(section)
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        r = self.rows[index.row()]
        c = index.column()
        if role == Qt.DisplayRole:
            if c == 0:
                return "★" if r.favorite else ""
            if c == 1:
                return str(r.attachment_count) if r.attachment_count else ""
            if c == 2:
                return r.sender or "(sem remetente)"
            if c == 3:
                return r.subject if r.subject else "(sem assunto)"
            if c == 4:
                return datetime.fromtimestamp(r.date_ts).strftime("%d/%m/%Y %H:%M") if r.date_ts else "—"
            if c == 5:
                return human_size(r.size)
            if c == 6:
                return r.folder
            if c == 7:
                return r.format.upper()
        if role == Qt.ToolTipRole and c in (2, 3):
            return f"{r.subject or '(sem assunto)'}\nDe: {r.sender}\nPara: {r.recipients[:300]}"
        if role == Qt.AccessibleTextRole:
            return f"{r.sender}, {r.subject}"
        if role == Qt.TextAlignmentRole and c in (0, 1, 5):
            return int(Qt.AlignCenter if c < 2 else Qt.AlignRight | Qt.AlignVCenter)
        if role == Qt.FontRole and c == 3 and (r.importance or "").lower() in ("high", "2"):
            from PySide6.QtGui import QFont

            f = QFont()
            f.setBold(True)
            return f
        if role == Qt.UserRole:
            return r.id
        if role == ROLE_ROW:
            return r
        return None

    def sort(self, column, order=Qt.AscendingOrder):
        key = COLUMNS[column][1]
        if key is None:
            key = "EXISTS(SELECT 1 FROM bookmarks b WHERE b.message_id=m.id)"
        self.order = f"{key} {'ASC' if order == Qt.AscendingOrder else 'DESC'}, m.id"
        self.refresh()

    def ids(self) -> list[int]:
        return [r.id for r in self.db.query_messages(self.where, self.params, self.order, 10_000_000, 0)]
