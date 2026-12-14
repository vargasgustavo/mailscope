"""Restricted message viewer and Modern Outlook-style reading pane (RF-002, RF-013, section 21)."""

from __future__ import annotations

import base64
import hashlib
import html
import re
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QByteArray, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mailscope.domain.models import EmailAttachment, EmailMessage, ItemKind, MimeNode
from mailscope.infrastructure.security.paths import is_dangerous
from mailscope.infrastructure.security.sanitizer import sanitize_html, text_to_html
from mailscope.presentation.themes import theme
from mailscope.presentation.themes.icons import avatar_pixmap, make_icon


def human_size(n: int | None) -> str:
    if n is None:
        return "—"
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return str(n)


class SafeBrowser(QTextBrowser):
    """QTextBrowser that never loads remote or local-file resources.

    Only images referenced by ``cid:`` that belong to the displayed message, or
    inline ``data:image`` URIs, are resolved. Links are never followed automatically.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.setSearchPaths([])
        self.document().setDocumentMargin(16)
        self._cid: dict[str, EmailAttachment] = {}
        self.blocked_requests: list[str] = []
        self.link_policy: str = "ask"  # "ask" | "block"
        self.anchorClicked.connect(self._on_link)

    def set_resources(self, attachments: list[EmailAttachment]) -> None:
        self._cid = {a.content_id.lower(): a for a in attachments if a.content_id}
        self.blocked_requests = []

    def _fit_image(self, img: QImage) -> QImage:
        max_w = max(560, self.viewport().width() - 48)
        if img.width() > max_w:
            return img.scaledToWidth(max_w, Qt.SmoothTransformation)
        return img

    def loadResource(self, rtype: int, url: QUrl):  # noqa: N802 - Qt override
        scheme = url.scheme().lower()
        if scheme == "cid":
            key = (url.path() or url.toString()[4:]).strip().rstrip("\x00").lower()
            att = self._cid.get(key)
            if att is not None:
                try:
                    img = QImage.fromData(QByteArray(att.read()))
                    if not img.isNull():
                        return self._fit_image(img)
                except Exception:  # noqa: BLE001
                    return None
            return None
        if scheme == "data":
            m = re.match(r"data:image/[a-z]+;base64,(.*)", url.toString(), re.S | re.I)
            if m:
                try:
                    img = QImage.fromData(QByteArray(base64.b64decode(m.group(1))))
                    return self._fit_image(img) if not img.isNull() else None
                except Exception:  # noqa: BLE001
                    return None
            return None
        self.blocked_requests.append(url.toString())
        return None  # file:, http:, https:, qrc:, anything else → blocked

    def _on_link(self, url: QUrl) -> None:
        scheme = url.scheme().lower()
        if scheme not in ("http", "https", "mailto"):
            self.blocked_requests.append(url.toString())
            QMessageBox.information(self, "Link bloqueado", f"Links do tipo '{scheme or 'relativo'}' não são abertos.")
            return
        if self.link_policy == "block":
            self.blocked_requests.append(url.toString())
            QMessageBox.information(
                self, "Link externo bloqueado",
                f"A abertura de links externos está bloqueada nas Configurações (Privacidade).\n\nDestino: {url.toString()}",
            )
            return
        r = QMessageBox.question(
            self, "Abrir link externo",
            f"Este link será aberto no navegador padrão:\n\n{url.toString()}\n\nDeseja continuar?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if r == QMessageBox.StandardButton.Yes:
            QDesktopServices.openUrl(url)


def _addr_list(lst) -> str:
    return "; ".join(a.display() for a in lst) if lst else ""


def _addr_compact(lst, limit: int = 4) -> str:
    if not lst:
        return ""
    shown = "; ".join(a.display() for a in lst[:limit])
    extra = len(lst) - limit
    return f"{shown} (+{extra} outros)" if extra > 0 else shown


def _ext_tag(filename: str) -> str:
    ext = Path(filename).suffix.lstrip(".").upper()
    return ext[:5] if ext else "ARQ"


class MessageView(QWidget):
    favoriteToggled = Signal()
    exportRequested = Signal()
    printRequested = Signal()
    extractRequested = Signal(list)  # list[EmailAttachment] (empty = all)
    openEmbedded = Signal(object)  # EmailMessage
    tagsChanged = Signal(list)
    noteChanged = Signal(str)
    analyzedToggled = Signal(bool)
    threadRequested = Signal()

    def __init__(self, parent=None, standalone: bool = False):
        super().__init__(parent, objectName="readingOuter")
        self.message: EmailMessage | None = None
        self._zoom = 0
        self._tokens = theme.LIGHT
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(0)

        self.card = QFrame(objectName="readingCard")
        lay = QVBoxLayout(self.card)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        outer.addWidget(self.card, 1)

        # ---- Subject + Action bar ----
        self.header = QFrame(objectName="messageHeader")
        hl = QVBoxLayout(self.header)
        hl.setContentsMargins(18, 14, 18, 12)
        hl.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(6)
        self.subject = QLabel(objectName="subject", wordWrap=True)
        self.subject.setTextInteractionFlags(Qt.TextSelectableByMouse)
        top.addWidget(self.subject, 1)

        self.btn_fav = QToolButton(objectName="actionPill", toolTip="Favoritar (Ctrl+D)", checkable=True)
        self.btn_fav.setAccessibleName("Favoritar mensagem")
        self.btn_thread = QToolButton(objectName="actionPill", text="Conversa", toolTip="Mostrar mensagens da mesma conversa")
        self.btn_thread.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_export = QToolButton(objectName="actionPill", text="Exportar", toolTip="Exportar esta mensagem (Ctrl+E)")
        self.btn_export.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_print = QToolButton(objectName="actionPill", toolTip="Imprimir (Ctrl+P)")
        for b in (self.btn_fav, self.btn_thread, self.btn_export, self.btn_print):
            b.setIconSize(QSize(15, 15))
            top.addWidget(b)
        if standalone:
            self.btn_fav.hide()
            self.btn_thread.hide()
            self.btn_print.hide()
        hl.addLayout(top)

        # ---- Sender row with Outlook-style circular avatar ----
        sender_row = QHBoxLayout()
        sender_row.setSpacing(12)
        self.avatar = QLabel()
        self.avatar.setFixedSize(40, 40)
        self.avatar.setAlignment(Qt.AlignCenter)
        sender_row.addWidget(self.avatar, 0, Qt.AlignTop)

        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        name_line = QHBoxLayout()
        name_line.setSpacing(8)
        self.sender_label = QLabel(objectName="senderName")
        self.sender_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.origin_pill = QLabel(objectName="originPill")
        self.date_label = QLabel(objectName="dateBadge")
        name_line.addWidget(self.sender_label)
        name_line.addWidget(self.origin_pill)
        name_line.addStretch(1)
        name_line.addWidget(self.date_label)
        info_col.addLayout(name_line)

        self.meta = QLabel(objectName="muted", wordWrap=True)
        self.meta.setTextFormat(Qt.RichText)
        self.meta.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._show_all_recips = False
        self.btn_more_recips = QToolButton(objectName="searchFilterBtn", text="Ver todos os destinatários")
        self.btn_more_recips.hide()
        self.btn_more_recips.clicked.connect(self._toggle_recips)
        info_col.addWidget(self.meta)
        info_col.addWidget(self.btn_more_recips, 0, Qt.AlignLeft)
        sender_row.addLayout(info_col, 1)
        hl.addLayout(sender_row)

        # ---- Security / warnings banner ----
        self.banner = QLabel(objectName="banner", wordWrap=True)
        self.banner.hide()
        hl.addWidget(self.banner)

        # ---- Attachment pill chips ----
        self.att_list = QListWidget(objectName="attChips")
        self.att_list.setFlow(QListWidget.LeftToRight)
        self.att_list.setWrapping(True)
        self.att_list.setResizeMode(QListWidget.Adjust)
        self.att_list.setMaximumHeight(68)
        self.att_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.att_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.att_list.setAccessibleName("Anexos")
        self.att_list.customContextMenuRequested.connect(self._att_menu)
        self.att_list.itemDoubleClicked.connect(self._att_double)
        hl.addWidget(self.att_list)
        lay.addWidget(self.header)

        # ---- Body / Technical Tabs ----
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setUsesScrollButtons(True)
        self.browser = SafeBrowser()
        self.text = QPlainTextEdit(readOnly=True)
        self.text.document().setDocumentMargin(16)
        self.headers = QPlainTextEdit(readOnly=True)
        self.headers.document().setDocumentMargin(12)
        self.headers.setStyleSheet("font-family: Consolas, monospace;")
        self.mime = QTreeWidget()
        self.mime.setHeaderLabels(["Tipo", "Arquivo", "Charset", "Codificação", "Tamanho"])
        self.inspector = QTextBrowser()
        self.inspector.document().setDocumentMargin(16)
        self.inspector.setOpenLinks(False)
        self.source_view = QPlainTextEdit(readOnly=True)
        self.source_view.document().setDocumentMargin(12)
        self.source_view.setStyleSheet("font-family: Consolas, monospace;")
        self._source_loaded = False
        self.metadata = QTableWidget(0, 2)
        self.metadata.setHorizontalHeaderLabels(["Campo", "Valor"])
        self.metadata.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.metadata.verticalHeader().hide()
        self.metadata.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.org = self._build_org()
        self.tabs.addTab(self.browser, "Mensagem")
        self.tabs.addTab(self.text, "Texto")
        self.tabs.addTab(self.headers, "Cabeçalhos")
        self.tabs.addTab(self.mime, "Estrutura")
        self.tabs.addTab(self.inspector, "Inspetor")
        self.tabs.addTab(self.metadata, "Metadados")
        self.tabs.addTab(self.source_view, "Código-fonte")
        if not standalone:
            self.tabs.addTab(self.org, "Organização")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        lay.addWidget(self.tabs, 1)

        self.btn_fav.clicked.connect(self.favoriteToggled.emit)
        self.btn_export.clicked.connect(self.exportRequested.emit)
        self.btn_thread.clicked.connect(self.threadRequested.emit)
        self.btn_print.clicked.connect(self.printRequested.emit)
        for seq, fn in ((QKeySequence.ZoomIn, lambda: self.zoom(1)), ("Ctrl+=", lambda: self.zoom(1)),
                        (QKeySequence.ZoomOut, lambda: self.zoom(-1)), ("Ctrl+0", lambda: self.zoom(0, reset=True))):
            QShortcut(QKeySequence(seq), self, fn, context=Qt.WidgetWithChildrenShortcut)
        self.apply_theme(self._tokens)
        self.clear()

    def apply_theme(self, t: theme.Tokens) -> None:
        self._tokens = t
        self._refresh_icons()
        if self.message is not None:
            av_key = (self.message.sender.name or self.message.sender.address) if self.message.sender else "?"
            self.avatar.setPixmap(avatar_pixmap(av_key, 40, dark=t.is_dark))

    def _refresh_icons(self) -> None:
        t = self._tokens
        fav = self.btn_fav.isChecked()
        self.btn_fav.setIcon(make_icon("star_filled" if fav else "star", t.warning if fav else t.text2, 16))
        self.btn_thread.setIcon(make_icon("thread", t.text2, 16))
        self.btn_export.setIcon(make_icon("export", t.text2, 16))
        self.btn_print.setIcon(make_icon("print", t.text2, 16))

    def _build_org(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(8)
        v.addWidget(QLabel("Tags (separadas por vírgula)"))
        self.tags_edit = QLineEdit(placeholderText="ex.: financeiro, auditoria")
        self.tags_edit.setAccessibleName("Tags")
        v.addWidget(self.tags_edit)
        v.addWidget(QLabel("Anotação"))
        self.note_edit = QPlainTextEdit(placeholderText="Anotações internas (não alteram o arquivo original)")
        v.addWidget(self.note_edit, 1)
        row = QHBoxLayout()
        self.analyzed = QPushButton("Marcar como analisada", checkable=True)
        save = QPushButton("Salvar", default=True)
        row.addWidget(self.analyzed)
        row.addStretch(1)
        row.addWidget(save)
        v.addLayout(row)
        save.clicked.connect(lambda: (self.tagsChanged.emit(self.tags_edit.text().split(",")),
                                      self.noteChanged.emit(self.note_edit.toPlainText())))
        self.analyzed.toggled.connect(self.analyzedToggled.emit)
        return w

    # ------------------------------------------------------------------
    def clear(self, text: str = "Selecione uma mensagem para visualizar.") -> None:
        self.message = None
        self.subject.setText("")
        self.sender_label.setText("")
        self.origin_pill.hide()
        self.date_label.setText("")
        self.avatar.hide()
        self.meta.setText(f"<span>{html.escape(text)}</span>")
        self.btn_more_recips.hide()
        self._show_all_recips = False
        self.banner.hide()
        self.att_list.clear()
        self.att_list.hide()
        self.browser.clear()
        self.text.clear()
        self.headers.clear()
        self.mime.clear()
        self.inspector.clear()
        self.source_view.clear()
        self._source_loaded = False
        self.metadata.setRowCount(0)
        for b in (self.btn_fav, self.btn_export, self.btn_thread, self.btn_print):
            b.setEnabled(False)

    def set_org(self, favorite: bool, tags: list[str], note: str, analyzed: bool) -> None:
        self.btn_fav.setChecked(favorite)
        self._refresh_icons()
        self.tags_edit.setText(", ".join(tags))
        self.note_edit.setPlainText(note)
        self.analyzed.blockSignals(True)
        self.analyzed.setChecked(analyzed)
        self.analyzed.blockSignals(False)

    def show_message(self, m: EmailMessage, highlight: list[str] | None = None) -> None:
        self.message = m
        for b in (self.btn_fav, self.btn_export, self.btn_thread, self.btn_print):
            b.setEnabled(True)
        self.subject.setText(m.subject if m.subject else "(sem assunto)")

        sender_disp = m.sender.display() if m.sender else "(remetente indisponível)"
        av_key = (m.sender.name or m.sender.address) if m.sender else "?"
        self.sender_label.setText(sender_disp)
        self.avatar.setPixmap(avatar_pixmap(av_key, 40, dark=self._tokens.is_dark))
        self.avatar.show()

        origin_txt = m.original_format.value.upper() + (f" · {m.folder_path.rsplit('/', 1)[-1]}" if m.folder_path else "")
        self.origin_pill.setText(origin_txt)
        self.origin_pill.setToolTip(m.folder_path or origin_txt)
        self.origin_pill.show()

        date_str = (
            m.date.strftime("%d/%m/%Y %H:%M") + (f" ({m.date.strftime('%z')})" if m.date.tzinfo else "")
            if m.date else "(sem data)"
        )
        self.date_label.setText(date_str)

        self._show_all_recips = False
        self._render_recipients(m)

        # attachments as clean Outlook tiles
        self.att_list.clear()
        visible = [a for a in m.attachments if not (a.inline and a.content_id and m.body_html and a.content_id in (m.body_html or ""))]
        for a in visible:
            danger = "⚠ " if is_dangerous(a.filename) else ""
            tag = _ext_tag(a.filename)
            label = f"{danger}[{tag}]  {a.filename}  ·  {human_size(a.size)}"
            it = QListWidgetItem(label)
            it.setData(Qt.UserRole, a)
            tip = a.mime_type + ("\nArquivo potencialmente perigoso: nunca é executado automaticamente." if danger else "")
            if a.embedded_message is not None:
                tip += "\nDuplo clique para abrir a mensagem incorporada."
            else:
                tip += "\nDuplo clique para pré-visualizar (se seguro) ou salvar."
            it.setToolTip(tip)
            self.att_list.addItem(it)
        self.att_list.setVisible(bool(visible))

        # body
        self.browser.set_resources(m.attachments)
        notes = []
        if m.body_html:
            safe = sanitize_html(m.body_html)
            body = safe
            if safe.blocked_remote:
                notes.append(f"{safe.blocked_remote} imagem(ns)/recurso(s) externo(s) bloqueado(s) para proteger sua privacidade.")
        elif m.body_text is not None:
            body = text_to_html(m.body_text)
        else:
            body = "<p style='color:gray'>(mensagem sem corpo)</p>"
        if highlight:
            body = _highlight(body, highlight)
        self.browser.setHtml(body)
        self._apply_zoom()
        self.text.setPlainText(m.best_text())
        self.headers.setPlainText(m.raw_headers if m.raw_headers else "(cabeçalhos de transporte indisponíveis neste formato/item)")
        if m.kind is not ItemKind.MESSAGE:
            notes.append(f"Item do tipo '{m.kind.value}': exibição genérica, compatibilidade parcial.")
        if m.warnings:
            notes.append(f"{len(m.warnings)} aviso(s) de interpretação — veja a aba Inspetor.")
        self.banner.setText("  ".join(notes))
        self.banner.setVisible(bool(notes))
        self._fill_mime(m.mime_tree)
        self.inspector.setHtml(inspector_html(m))
        self._fill_metadata(m)
        self.source_view.clear()
        self._source_loaded = False
        if self.tabs.currentWidget() is self.source_view:
            self._load_source_view()

    def _toggle_recips(self) -> None:
        self._show_all_recips = not self._show_all_recips
        if self.message is not None:
            self._render_recipients(self.message)

    def _render_recipients(self, m: EmailMessage) -> None:
        fmt = _addr_list if self._show_all_recips else _addr_compact
        lines = [f"<b>Para:</b> {html.escape(fmt(m.to) or '—')}"]
        if m.cc:
            lines.append(f"<b>Cc:</b> {html.escape(fmt(m.cc))}")
        if m.bcc:
            lines.append(f"<b>Cco:</b> {html.escape(fmt(m.bcc))}")
        self.meta.setText("  ·  ".join(lines))
        total_recips = len(m.to) + len(m.cc) + len(m.bcc or [])
        has_overflow = len(m.to) > 4 or len(m.cc) > 4 or len(m.bcc or []) > 4
        self.btn_more_recips.setVisible(has_overflow)
        if has_overflow:
            self.btn_more_recips.setText(
                "Recolher destinatários" if self._show_all_recips else f"Ver todos os {total_recips} destinatários"
            )

    def _on_tab_changed(self, _index: int) -> None:
        if self.tabs.currentWidget() is self.source_view and not self._source_loaded:
            self._load_source_view()

    def _load_source_view(self) -> None:
        self._source_loaded = True
        m = self.message
        if m is None:
            return
        if m.raw_loader is None:
            self.source_view.setPlainText("(código-fonte bruto indisponível para este formato ou item)")
            return
        try:
            raw = m.raw_loader()
        except Exception as exc:  # noqa: BLE001
            self.source_view.setPlainText(f"(erro ao ler conteúdo original: {exc})")
            return
        max_bytes = 512 * 1024
        truncated = len(raw) > max_bytes
        sample = raw[:max_bytes]
        if b"\x00" in sample[:4096]:
            lines = [f"Conteúdo binário ({len(raw):,} bytes) — prévia hexadecimal dos primeiros {min(len(sample), 4096)} bytes:\n"]
            chunk = sample[:4096]
            for off in range(0, len(chunk), 16):
                part = chunk[off:off + 16]
                hx = " ".join(f"{b:02X}" for b in part)
                asc = "".join(chr(b) if 32 <= b < 127 else "." for b in part)
                lines.append(f"{off:08X}  {hx:<47}  {asc}")
            self.source_view.setPlainText("\n".join(lines))
            return
        text = sample.decode("utf-8", "replace")
        if truncated:
            text += f"\n\n--- [truncado em {max_bytes // 1024} KB de {len(raw):,} bytes totais] ---"
        self.source_view.setPlainText(text)

    def _fill_mime(self, node: MimeNode | None) -> None:
        self.mime.clear()
        if node is None:
            self.mime.addTopLevelItem(QTreeWidgetItem(["(estrutura MIME indisponível para este formato)"]))
            return

        def add(n: MimeNode, parent):
            it = QTreeWidgetItem([n.content_type, n.filename or "", n.charset or "", n.encoding or "", human_size(n.size) if n.size else ""])
            (parent.addChild(it) if isinstance(parent, QTreeWidgetItem) else self.mime.addTopLevelItem(it))
            for c in n.children:
                add(c, it)

        add(node, None)
        self.mime.expandAll()
        self.mime.resizeColumnToContents(0)

    def _fill_metadata(self, m: EmailMessage) -> None:
        def v(x):
            return "(indisponível no formato)" if x is None else (str(x) if str(x) != "" else "(vazio)")

        rows = [
            ("Formato original", m.original_format.value.upper()), ("Tipo de item", m.kind.value),
            ("Message-ID", v(m.message_id)), ("In-Reply-To", v(m.in_reply_to)),
            ("Tópico da conversa", v(m.conversation_topic)), ("Data de envio", v(m.date_sent)),
            ("Data de recebimento", v(m.date_received)), ("Reply-To", _addr_list(m.reply_to) or "(vazio)"),
            ("Prioridade", v(m.priority)), ("Importância", v(m.importance)),
            ("Lida (original)", v(m.read_status)), ("Categorias", ", ".join(m.categories) or "(vazio)"),
            ("Tamanho", human_size(m.size)), ("Anexos", str(len(m.attachments))),
            ("Hash normalizado (SHA-256)", m.content_hash()), ("Referência interna", m.source_ref or "(arquivo)"),
        ]
        for k, val in sorted((m.mapi_properties or {}).items()):
            rows.append((f"MAPI {k}", val))
        self.metadata.setRowCount(len(rows))
        for i, (k, val) in enumerate(rows):
            self.metadata.setItem(i, 0, QTableWidgetItem(k))
            self.metadata.setItem(i, 1, QTableWidgetItem(val))
        self.metadata.resizeColumnToContents(0)

    # ---- attachments --------------------------------------------------
    def _selected_atts(self) -> list[EmailAttachment]:
        return [it.data(Qt.UserRole) for it in self.att_list.selectedItems()]

    def _att_menu(self, pos) -> None:
        if self.message is None:
            return
        from mailscope.presentation.dialogs.preview import AttachmentPreviewDialog, preview_kind

        menu = QMenu(self)
        sel = self._selected_atts()
        a_preview = None
        if len(sel) == 1 and preview_kind(sel[0]) is not None:
            a_preview = menu.addAction("Pré-visualizar (somente leitura)")
        a_save = menu.addAction("Salvar selecionados…")
        a_save.setEnabled(bool(sel))
        a_all = menu.addAction("Salvar todos os anexos…")
        a_open = None
        if len(sel) == 1 and sel[0].embedded_message is not None:
            a_open = menu.addAction("Abrir mensagem incorporada")
        chosen = menu.exec(self.att_list.mapToGlobal(pos))
        if a_preview is not None and chosen is a_preview:
            AttachmentPreviewDialog(sel[0], self).exec()
        elif chosen is a_save:
            self.extractRequested.emit(sel)
        elif chosen is a_all:
            self.extractRequested.emit([])
        elif a_open is not None and chosen is a_open:
            self.openEmbedded.emit(sel[0].embedded_message)

    def _att_double(self, item: QListWidgetItem) -> None:
        from mailscope.presentation.dialogs.preview import AttachmentPreviewDialog, preview_kind

        a: EmailAttachment = item.data(Qt.UserRole)
        if a.embedded_message is not None:
            self.openEmbedded.emit(a.embedded_message)
        elif preview_kind(a) is not None:
            AttachmentPreviewDialog(a, self).exec()
        else:
            self.extractRequested.emit([a])  # never executes: only saves

    # ---- zoom -----------------------------------------------------------
    def zoom(self, step: int, reset: bool = False) -> None:
        self._zoom = 0 if reset else max(-5, min(10, self._zoom + step))
        self._apply_zoom()

    def _apply_zoom(self) -> None:
        f = self.browser.font()
        f.setPointSizeF(max(6.0, 10.0 + self._zoom))
        self.browser.document().setDefaultFont(f)


def _highlight(body: str, terms: list[str]) -> str:
    for t in terms:
        t = t.strip('"').strip()
        if len(t) < 2:
            continue
        pattern = re.compile(r"(?![^<]*>)(" + re.escape(html.escape(t, quote=False)) + ")", re.I)
        body = pattern.sub(r"<span style='background-color:#FDE68A;color:#20242B'>\1</span>", body)
    return body


def inspector_html(m: EmailMessage) -> str:
    """Technical inspector. Distinguishes *recorded* data from verified results."""
    e = html.escape
    out = ["<h3>Inspetor técnico</h3>",
           "<p style='color:gray'>As informações SPF/DKIM/DMARC abaixo são <b>registradas nos cabeçalhos</b> "
           "por servidores intermediários; o MailScope <b>não as verificou</b> e elas não comprovam autenticidade.</p>"]

    def section(title, items):
        out.append(f"<h4>{e(title)}</h4>")
        if not items:
            out.append("<p style='color:gray'>(não registrado)</p>")
        else:
            out.append("<ul>" + "".join(f"<li><code>{e(i)}</code></li>" for i in items) + "</ul>")

    section("Message-ID", [m.message_id] if m.message_id else [])
    section("Return-Path", m.header("Return-Path"))
    auth = m.header("Authentication-Results") + m.header("ARC-Authentication-Results")
    results = []
    for a in auth:
        for mech in ("spf", "dkim", "dmarc"):
            for mm in re.finditer(rf"\b{mech}=(\w+)", a, re.I):
                results.append(f"{mech.upper()} registrado: {mm.group(1)}")
    section("Resultados de autenticação registrados", results)
    section("Received-SPF", m.header("Received-SPF"))
    section("DKIM-Signature (domínios)", [re.search(r"d=([^;\s]+)", d).group(1) for d in m.header("DKIM-Signature") if re.search(r"d=([^;\s]+)", d)])
    received = m.header("Received")
    out.append(f"<h4>Cadeia Received ({len(received)} saltos, do mais recente ao mais antigo)</h4>")
    if received:
        out.append("<ol>" + "".join(f"<li><code>{e(' '.join(r.split()))}</code></li>" for r in received) + "</ol>")
    else:
        out.append("<p style='color:gray'>(não registrado ou indisponível no formato)</p>")
    if m.raw_loader is not None:
        try:
            raw = m.raw_loader()
            out.append(f"<h4>Hashes do conteúdo original</h4><p><code>SHA-256: {hashlib.sha256(raw).hexdigest()}</code><br>"
                       f"<code>Tamanho: {len(raw)} bytes</code></p>")
        except Exception:  # noqa: BLE001
            pass
    if m.attachments:
        out.append("<h4>Anexos</h4><table cellpadding='3'>")
        for a in m.attachments:
            try:
                h = a.sha256()
            except Exception:  # noqa: BLE001
                h = "(indisponível)"
            out.append(f"<tr><td>{e(a.filename)}</td><td>{e(a.mime_type)}</td><td>{human_size(a.size)}</td><td><code>{h}</code></td></tr>")
        out.append("</table>")
    section("Avisos do parser", [f"[{w.code}] {w.message}" for w in m.warnings])
    return "".join(out)


ResolveFn = Callable[[], None]
