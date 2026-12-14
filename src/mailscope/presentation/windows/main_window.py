"""Main application window — Modern Outlook / Fluent Design layout (sections 19, 20, 25)."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QMarginsF, QSize, Qt, QThreadPool, QTimer
from PySide6.QtGui import QAction, QKeySequence, QPageLayout, QPageSize, QPdfWriter, QShortcut, QTextDocument
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QComboBox,
    QDialog,
    QDockWidget,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTableView,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mailscope import __version__
from mailscope.application.search import parse_query
from mailscope.application.services import Library
from mailscope.application.workers import Job
from mailscope.domain.exceptions import MailScopeError
from mailscope.domain.models import EmailMessage
from mailscope.infrastructure.exporters.exporters import Exporter, extract_attachments
from mailscope.infrastructure.parsers.registry import SUPPORTED_EXTENSIONS
from mailscope.presentation.dialogs.dialogs import (
    AdvancedSearchDialog,
    ExportDialog,
    HelpDialog,
    ProcessingCenter,
    SettingsDialog,
    TableDialog,
    attachments_rows,
    settings,
)
from mailscope.presentation.themes import theme
from mailscope.presentation.themes.icons import make_icon
from mailscope.presentation.widgets.message_delegate import MessageCardDelegate
from mailscope.presentation.widgets.message_model import MessageTableModel
from mailscope.presentation.widgets.message_view import MessageView, human_size

log = logging.getLogger(__name__)
ROLE_KIND = Qt.UserRole
ROLE_VALUE = Qt.UserRole + 1

SORT_OPTIONS = [
    ("Mais recentes", 4, Qt.DescendingOrder),
    ("Mais antigos", 4, Qt.AscendingOrder),
    ("Remetente (A–Z)", 2, Qt.AscendingOrder),
    ("Assunto (A–Z)", 3, Qt.AscendingOrder),
    ("Maior tamanho", 5, Qt.DescendingOrder),
    ("Mais anexos", 1, Qt.DescendingOrder),
]


def render_pdf(html: str, path: Path) -> None:
    doc = QTextDocument()
    doc.setHtml(html)
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.A4))
    writer.setPageMargins(QMarginsF(15, 15, 15, 15), QPageLayout.Millimeter)
    writer.setTitle("MailScope — representação visual da mensagem")
    writer.setCreator(f"MailScope {__version__}")
    doc.print_(writer)


class DropFrame(QFrame):
    def __init__(self, on_drop, parent=None):
        super().__init__(parent, objectName="dropZone")
        self.on_drop = on_drop
        self.setAcceptDrops(True)

    def dragEnterEvent(self, e):  # noqa: N802
        if e.mimeData().hasUrls():
            self.setProperty("active", True)
            self.style().polish(self)
            e.acceptProposedAction()

    def dragLeaveEvent(self, e):  # noqa: N802
        self.setProperty("active", False)
        self.style().polish(self)

    def dropEvent(self, e):  # noqa: N802
        self.dragLeaveEvent(e)
        self.on_drop([Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()])


class MainWindow(QMainWindow):
    def __init__(self, library: Library):
        super().__init__()
        self.lib = library
        self.pool = QThreadPool.globalInstance()
        self.jobs: dict[int, Job] = {}
        self.current_id: int | None = None
        self._load_seq = 0
        self.highlight: list[str] = []
        self._search_from_sidebar = False
        self._quick_filter = "all"  # all | attachments | favorites
        self._tokens = theme.LIGHT
        self.scope_where, self.scope_params = "0", []
        self.session: list[int] = [int(x) for x in (settings().value("session/open", []) or []) if str(x).isdigit()]
        self.setWindowTitle("MailScope")
        self.setAcceptDrops(True)
        self.resize(1380, 840)

        self._build_actions()
        self._build_ui()
        self.apply_theme()
        self._restore_geometry()
        self._init_session()

    # ================================================================== UI
    def _act(self, text, slot, shortcut=None, tip=None) -> QAction:
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        a.setToolTip(f"{tip or text}" + (f" ({QKeySequence(shortcut).toString()})" if shortcut else ""))
        a.triggered.connect(slot)
        self.addAction(a)
        return a

    def _build_actions(self) -> None:
        self.a_open = self._act("Abrir arquivo", self.open_files_dialog, QKeySequence.Open, "Abrir arquivos de e-mail")
        self.a_open_dir = self._act("Abrir pasta", self.open_dir_dialog, "Ctrl+Shift+O", "Abrir diretório")
        self.a_export = self._act("Exportar", self.export_dialog, "Ctrl+E", "Exportar mensagens")
        self.a_extract = self._act("Extrair anexos", self.extract_selected_messages, None, "Extrair anexos das mensagens selecionadas")
        self.a_print = self._act("Imprimir…", self.print_message, QKeySequence.Print)
        self.a_close_src = self._act("Fechar origem", self.close_current_source, "Ctrl+W")
        self.a_next_src = self._act("Alternar origem", self.next_source, "Ctrl+Tab")
        self.a_fav = self._act("Favoritar", self.toggle_favorite, "Ctrl+D")
        self.a_search = self._act("Pesquisar", lambda: (self.search.setFocus(), self.search.selectAll()), QKeySequence.Find)
        self.a_adv = self._act("Pesquisa avançada", self.advanced_search, "Ctrl+Shift+F")
        self.a_refresh = self._act("Atualizar", self.refresh_all, "F5")
        self.a_help = self._act("Ajuda", lambda: HelpDialog(self).exec(), "F1")
        self.a_settings = self._act("Configurações", self.open_settings, "Ctrl+,")
        self.a_cancel = self._act("Cancelar tarefas", self.cancel_all, None)
        QShortcut(QKeySequence("Esc"), self, self.cancel_all, context=Qt.WindowShortcut)

    def _build_ui(self) -> None:
        # ---- Menu Bar (integrated into top header palette) ----
        mb = self.menuBar()
        m = mb.addMenu("&Arquivo")
        m.addActions([self.a_open, self.a_open_dir])
        self.recent_menu = m.addMenu("Arquivos recentes")
        self.recent_menu.aboutToShow.connect(self._fill_recent)
        m.addSeparator()
        m.addActions([self.a_export, self.a_extract, self.a_print])
        m.addSeparator()
        m.addAction(self.a_close_src)
        m.addAction(self._act("Sair", self.close, QKeySequence.Quit))
        v = mb.addMenu("&Exibir")
        self.view_menu = v
        mt = mb.addMenu("&Ferramentas")
        mt.addAction(self._act("Central de anexos", self.attachments_center))
        mt.addAction(self._act("Duplicatas", self.show_duplicates))
        mt.addAction(self._act("Comparar origens…", self.compare_sources))
        mt.addAction(self._act("Estatísticas", self.show_statistics))
        mt.addSeparator()
        mt.addAction(self._act("Nova coleção virtual…", self.create_collection))
        mt.addAction(self._act("Salvar pesquisa atual…", self.save_search))
        mt.addAction(self._act("Reindexar origem selecionada", self.reindex_current))
        mt.addSeparator()
        mt.addAction(self.a_settings)
        mh = mb.addMenu("Aj&uda")
        mh.addAction(self.a_help)
        mh.addAction(self._act("Sobre", self.about))

        # ---- Root Shell: AppHeader + CommandRibbon + (NavRail | ContentStack) ----
        root = QWidget(objectName="central")
        root_lay = QVBoxLayout(root)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)
        self.setCentralWidget(root)

        root_lay.addWidget(self._build_app_header())
        root_lay.addWidget(self._build_command_ribbon())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_nav_rail())

        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        root_lay.addLayout(body, 1)

        self.stack.addWidget(self._welcome())
        self.stack.addWidget(self._build_workspace())

        # ---- Processing Center Dock ----
        self.proc = ProcessingCenter()
        self.proc.cancelRequested.connect(self.cancel_job)
        self.dock = QDockWidget("Central de processamento", self)
        self.dock.setObjectName("procDock")
        self.dock.setWidget(self.proc)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.dock)
        self.dock.hide()
        self.btn_proc.toggled.connect(self.dock.setVisible)
        self.dock.visibilityChanged.connect(self.btn_proc.setChecked)

        # ---- Status Bar ----
        sb = self.statusBar()
        self.progress = QProgressBar(maximumWidth=180, visible=False)
        self.progress.setTextVisible(False)
        self.cancel_btn = QPushButton("Cancelar", visible=False)
        self.cancel_btn.clicked.connect(self.cancel_all)
        sb.addPermanentWidget(self.progress)
        sb.addPermanentWidget(self.cancel_btn)
        self.badge_offline = QLabel("Offline · Somente leitura")
        sb.addPermanentWidget(self.badge_offline)

    def _build_app_header(self) -> QFrame:
        bar = QFrame(objectName="appHeader")
        bar.setFixedHeight(48)
        hl = QHBoxLayout(bar)
        hl.setContentsMargins(14, 6, 12, 6)
        hl.setSpacing(10)

        self.brand_icon = QLabel()
        self.brand_icon.setFixedSize(22, 22)
        brand_lbl = QLabel("MailScope", objectName="brandTitle")
        hl.addWidget(self.brand_icon)
        hl.addWidget(brand_lbl)
        hl.addStretch(1)

        # Centered Outlook-style rounded search box
        search_box = QFrame(objectName="searchBox")
        search_box.setMinimumWidth(420)
        search_box.setMaximumWidth(620)
        sl = QHBoxLayout(search_box)
        sl.setContentsMargins(10, 0, 6, 0)
        sl.setSpacing(4)
        self.search_icon = QLabel()
        self.search_icon.setFixedSize(16, 16)
        sl.addWidget(self.search_icon)
        self.search = QLineEdit(objectName="globalSearch",
                                placeholderText="Pesquisar  (ex.: from:ana has:attachment after:2026-01-01)")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Pesquisa global")
        self._debounce = QTimer(self, singleShot=True, interval=300)
        self._debounce.timeout.connect(self.run_search)
        self.search.textChanged.connect(self._on_search_edited)
        self.search.returnPressed.connect(self.run_search)
        sl.addWidget(self.search, 1)
        self.btn_filter = QToolButton(objectName="searchFilterBtn", text="Filtros", toolTip="Pesquisa avançada (Ctrl+Shift+F)")
        self.btn_filter.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.btn_filter.setIconSize(QSize(14, 14))
        self.btn_filter.clicked.connect(self.advanced_search)
        sl.addWidget(self.btn_filter)
        hl.addWidget(search_box, 2)
        hl.addStretch(1)

        # Right utility buttons
        self.btn_proc = QToolButton(objectName="headerBtn", checkable=True, toolTip="Central de processamento")
        self.btn_theme = QToolButton(objectName="headerBtn", toolTip="Alternar tema claro / escuro")
        self.btn_theme.clicked.connect(self.toggle_theme)
        self.btn_cfg = QToolButton(objectName="headerBtn", toolTip="Configurações (Ctrl+,)")
        self.btn_cfg.clicked.connect(self.open_settings)
        self.btn_hlp = QToolButton(objectName="headerBtn", toolTip="Ajuda (F1)")
        self.btn_hlp.clicked.connect(lambda: HelpDialog(self).exec())
        for b in (self.btn_proc, self.btn_theme, self.btn_cfg, self.btn_hlp):
            b.setIconSize(QSize(17, 17))
            hl.addWidget(b)
        return bar

    def _build_command_ribbon(self) -> QFrame:
        rib = QFrame(objectName="commandBar")
        rib.setFixedHeight(44)
        hl = QHBoxLayout(rib)
        hl.setContentsMargins(12, 5, 12, 5)
        hl.setSpacing(4)

        def btn(obj: str, text: str, slot, tip: str = "") -> QToolButton:
            b = QToolButton(objectName=obj, text=text, toolTip=tip or text)
            b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            b.setIconSize(QSize(16, 16))
            b.clicked.connect(slot)
            hl.addWidget(b)
            return b

        def sep() -> None:
            s = QFrame(objectName="ribbonSep")
            s.setFixedHeight(22)
            hl.addWidget(s)

        self.rb_open = btn("ribbonPrimary", "Abrir arquivo", self.open_files_dialog, "Abrir arquivos de e-mail (Ctrl+O)")
        self.rb_folder = btn("ribbonBtn", "Abrir pasta", self.open_dir_dialog, "Abrir diretório (Ctrl+Shift+O)")
        sep()
        self.rb_export = btn("ribbonBtn", "Exportar", self.export_dialog, "Exportar mensagens (Ctrl+E)")
        self.rb_extract = btn("ribbonBtn", "Extrair anexos", self.extract_selected_messages, "Extrair anexos das mensagens selecionadas")
        self.rb_att = btn("ribbonBtn", "Anexos", self.attachments_center, "Central de anexos")
        sep()
        self.rb_dups = btn("ribbonBtn", "Duplicatas", self.show_duplicates, "Identificar duplicatas")
        self.rb_cmp = btn("ribbonBtn", "Comparar", self.compare_sources, "Comparar duas origens")
        self.rb_stats = btn("ribbonBtn", "Estatísticas", self.show_statistics, "Estatísticas sob demanda")
        self.rb_coll = btn("ribbonBtn", "Nova coleção", self.create_collection, "Criar coleção virtual")
        hl.addStretch(1)
        return rib

    def _build_nav_rail(self) -> QFrame:
        rail = QFrame(objectName="navRail")
        rail.setFixedWidth(48)
        vl = QVBoxLayout(rail)
        vl.setContentsMargins(0, 8, 0, 8)
        vl.setSpacing(2)

        def rbtn(tip: str, slot, checkable: bool = False) -> QToolButton:
            b = QToolButton(objectName="railBtn", toolTip=tip, checkable=checkable)
            b.setFixedSize(48, 42)
            b.setIconSize(QSize(19, 19))
            b.clicked.connect(slot)
            vl.addWidget(b)
            return b

        self.rail_mail = rbtn("Todas as mensagens", lambda: self._select_sidebar("all", None), checkable=True)
        self.rail_mail.setChecked(True)
        self.rail_fav = rbtn("Favoritos", lambda: self._select_sidebar("query", "is:favorite"), checkable=True)
        self.rail_att = rbtn("Central de anexos", self.attachments_center)
        self.rail_dups = rbtn("Duplicatas", self.show_duplicates)
        self.rail_cmp = rbtn("Comparar origens", self.compare_sources)
        self.rail_stats = rbtn("Estatísticas", self.show_statistics)
        vl.addStretch(1)
        self.rail_cfg = rbtn("Configurações", self.open_settings)
        return rail

    def _build_workspace(self) -> QSplitter:
        self.splitter = QSplitter(Qt.Horizontal)

        # ---- Left Sidebar (Folders & Sources) ----
        self.tree = QTreeWidget(objectName="sidebar")
        self.tree.setHeaderHidden(True)
        self.tree.setColumnCount(2)
        self.tree.setIconSize(QSize(15, 15))
        self.tree.setIndentation(16)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tree.setAccessibleName("Origens e pastas")
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._tree_menu)
        self.tree.currentItemChanged.connect(self._tree_changed)

        # ---- Middle Pane (Outlook-style header + quick filters + card list) ----
        mid = QWidget()
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.setSpacing(0)

        lh = QFrame(objectName="listHeader")
        lhl = QVBoxLayout(lh)
        lhl.setContentsMargins(14, 10, 10, 0)
        lhl.setSpacing(4)
        top_row = QHBoxLayout()
        self.list_title = QLabel("Todas as mensagens", objectName="listTitle")
        self.list_count = QLabel("", objectName="muted")
        self.sort_combo = QComboBox(objectName="sortCombo")
        self.sort_combo.setAccessibleName("Ordenação")
        for label, col, order in SORT_OPTIONS:
            self.sort_combo.addItem(label, (col, order))
        self.sort_combo.currentIndexChanged.connect(self._sort_changed)
        top_row.addWidget(self.list_title)
        top_row.addWidget(self.list_count)
        top_row.addStretch(1)
        top_row.addWidget(self.sort_combo)
        lhl.addLayout(top_row)

        # Quick filter pills (like Outlook Focused / Other tabs)
        pills = QHBoxLayout()
        pills.setSpacing(2)
        self._pill_group = QButtonGroup(self)
        self._pill_group.setExclusive(True)
        for key, label in (("all", "Todas"), ("attachments", "Com anexos"), ("favorites", "Favoritas"), ("threads", "Conversas")):
            b = QToolButton(objectName="filterPill", text=label, checkable=True)
            b.setChecked(key == "all")
            b.clicked.connect(lambda _=False, k=key: self._set_quick_filter(k))
            self._pill_group.addButton(b)
            pills.addWidget(b)
        pills.addStretch(1)
        lhl.addLayout(pills)
        ml.addWidget(lh)

        self.model = MessageTableModel(self.lib.db, self)
        self.delegate = MessageCardDelegate(self._tokens, "normal", self)
        self.table = QTableView(objectName="messageList")
        self.table.setModel(self.model)
        self.table.setItemDelegateForColumn(0, self.delegate)
        self.table.setMouseTracking(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.horizontalHeader().hide()
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(self.delegate.row_height())
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setAccessibleName("Lista de mensagens")
        for col in range(1, 8):
            self.table.setColumnHidden(col, True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.selectionModel().currentRowChanged.connect(self._row_changed)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._table_menu)
        QShortcut(QKeySequence.Copy, self.table, self.copy_selected_summary, context=Qt.WidgetShortcut)
        ml.addWidget(self.table, 1)
        self.empty = QLabel("Nenhuma mensagem encontrada.", alignment=Qt.AlignCenter, objectName="muted")
        self.empty.hide()
        ml.addWidget(self.empty, 1)

        # ---- Right Pane (Elevated Reading Card) ----
        self.view = MessageView()
        self.view.favoriteToggled.connect(self.toggle_favorite)
        self.view.exportRequested.connect(lambda: self.export_dialog(only_current=True))
        self.view.printRequested.connect(self.print_message)
        self.view.extractRequested.connect(self.extract_from_current)
        self.view.openEmbedded.connect(self.open_embedded)
        self.view.tagsChanged.connect(self._save_tags)
        self.view.noteChanged.connect(self._save_note)
        self.view.analyzedToggled.connect(self._save_analyzed)
        self.view.threadRequested.connect(self.show_thread)

        for w in (self.tree, mid, self.view):
            self.splitter.addWidget(w)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 0)
        self.splitter.setStretchFactor(2, 1)
        self.splitter.setSizes([235, 385, 710])
        self.splitter.setChildrenCollapsible(True)

        for name, w in (("Painel de origens", self.tree), ("Lista de mensagens", mid), ("Painel de visualização", self.view)):
            a = QAction(name, self, checkable=True, checked=True)
            a.toggled.connect(w.setVisible)
            self.view_menu.addAction(a)
        self.view_menu.addSeparator()
        for key, label in (("auto", "Tema automático"), ("light", "Tema claro"), ("dark", "Tema escuro")):
            self.view_menu.addAction(self._act(label, lambda _=False, k=key: (settings().setValue("ui/theme", k), self.apply_theme())))

        return self.splitter

    def _welcome(self) -> QWidget:
        w = QWidget(objectName="central")
        outer = QVBoxLayout(w)
        outer.addStretch(1)
        box = QVBoxLayout()
        box.setSpacing(6)
        self.welcome_logo = QLabel(alignment=Qt.AlignCenter)
        box.addWidget(self.welcome_logo)
        box.addWidget(QLabel("MailScope", objectName="welcomeTitle", alignment=Qt.AlignCenter))
        box.addWidget(QLabel("Visualizador universal de arquivos de e-mail — offline, rápido e somente leitura.",
                             objectName="muted", alignment=Qt.AlignCenter))

        chips = QHBoxLayout()
        chips.setSpacing(6)
        chips.addStretch(1)
        for fmt in ("EML", "MSG", "PST", "OLM", "MBOX", "Winmail.dat"):
            chips.addWidget(QLabel(fmt, objectName="formatChip"))
        chips.addStretch(1)
        box.addSpacing(4)
        box.addLayout(chips)

        drop = DropFrame(self.open_paths)
        drop.setMinimumSize(540, 175)
        dl = QVBoxLayout(drop)
        dl.setContentsMargins(24, 24, 24, 24)
        dl.setSpacing(12)
        dl.addWidget(QLabel("Arraste arquivos ou pastas de e-mail para cá", alignment=Qt.AlignCenter))
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addStretch(1)
        b1 = QPushButton("Abrir arquivos…", default=True)
        b1.setProperty("primary", True)
        b2 = QPushButton("Abrir pasta…")
        b1.clicked.connect(self.open_files_dialog)
        b2.clicked.connect(self.open_dir_dialog)
        row.addWidget(b1)
        row.addWidget(b2)
        row.addStretch(1)
        dl.addLayout(row)
        h = QHBoxLayout()
        h.addStretch(1)
        h.addWidget(drop)
        h.addStretch(1)
        box.addSpacing(14)
        box.addLayout(h)

        self.recent_box = QVBoxLayout()
        self.recent_box.setSpacing(4)
        box.addSpacing(12)
        box.addLayout(self.recent_box)
        outer.addLayout(box)
        outer.addStretch(2)
        return w

    def _fill_welcome_recent(self) -> None:
        while self.recent_box.count():
            it = self.recent_box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        recent = self._recent()[:6]
        if recent:
            self.recent_box.addWidget(QLabel("Arquivos recentes", objectName="muted", alignment=Qt.AlignCenter))
        for p in recent:
            b = QPushButton(Path(p).name, flat=True, toolTip=p)
            b.clicked.connect(lambda _=False, x=p: self.open_paths([Path(x)]))
            self.recent_box.addWidget(b, alignment=Qt.AlignCenter)

    # ============================================================== theme
    def toggle_theme(self) -> None:
        nxt = "light" if self._tokens.is_dark else "dark"
        settings().setValue("ui/theme", nxt)
        self.apply_theme()

    def apply_theme(self) -> None:
        s = settings()
        density = s.value("ui/density", "normal")
        t = theme.resolve(s.value("ui/theme", "auto"))
        self._tokens = t
        app = QApplication.instance()
        app.setStyle("Fusion")
        app.setPalette(theme.palette(t))
        app.setStyleSheet(theme.stylesheet(t, int(s.value("ui/font_pt", 10)), density))
        self.lib.max_cached_messages = int(s.value("cache/messages", 64))
        self.view.browser.link_policy = s.value("privacy/link_policy", "ask")
        from mailscope.infrastructure.parsers import pst_guard

        pst_guard.ENABLED = s.value("privacy/pst_subprocess_probe", True, type=bool)

        # Refresh theme-aware vector icons
        self.brand_icon.setPixmap(make_icon("logo", t.header_text if t.is_dark else "#FFFFFF", 22).pixmap(22, 22))
        self.welcome_logo.setPixmap(make_icon("logo", t.primary, 48).pixmap(48, 48))
        self.search_icon.setPixmap(make_icon("search", t.text2, 16).pixmap(16, 16))
        self.btn_filter.setIcon(make_icon("filter", t.text2, 14))
        self.btn_proc.setIcon(make_icon("tasks", t.header_text, 17))
        self.btn_theme.setIcon(make_icon("theme_light" if t.is_dark else "theme_dark", t.header_text, 17))
        self.btn_cfg.setIcon(make_icon("settings", t.header_text, 17))
        self.btn_hlp.setIcon(make_icon("help", t.header_text, 17))

        self.rb_open.setIcon(make_icon("open_file", t.selection_text, 16))
        self.rb_folder.setIcon(make_icon("folder", t.text, 16))
        self.rb_export.setIcon(make_icon("export", t.text, 16))
        self.rb_extract.setIcon(make_icon("attach", t.text, 16))
        self.rb_att.setIcon(make_icon("attach", t.primary, 16))
        self.rb_dups.setIcon(make_icon("duplicates", t.text, 16))
        self.rb_cmp.setIcon(make_icon("compare", t.text, 16))
        self.rb_stats.setIcon(make_icon("stats", t.text, 16))
        self.rb_coll.setIcon(make_icon("collection", t.text, 16))

        self.rail_mail.setIcon(make_icon("mail", t.primary if self.rail_mail.isChecked() else t.text2, 19))
        self.rail_fav.setIcon(make_icon("star", t.primary if self.rail_fav.isChecked() else t.text2, 19))
        self.rail_att.setIcon(make_icon("attach", t.text2, 19))
        self.rail_dups.setIcon(make_icon("duplicates", t.text2, 19))
        self.rail_cmp.setIcon(make_icon("compare", t.text2, 19))
        self.rail_stats.setIcon(make_icon("stats", t.text2, 19))
        self.rail_cfg.setIcon(make_icon("settings", t.text2, 19))

        self.delegate.set_theme(t, density)
        self.table.verticalHeader().setDefaultSectionSize(self.delegate.row_height())
        self.table.viewport().update()
        self.view.apply_theme(t)
        self.refresh_tree()

    def _select_sidebar(self, kind: str, value) -> None:
        self.rail_mail.setChecked(kind == "all")
        self.rail_fav.setChecked(kind == "query" and value == "is:favorite")
        t = self._tokens
        self.rail_mail.setIcon(make_icon("mail", t.primary if self.rail_mail.isChecked() else t.text2, 19))
        self.rail_fav.setIcon(make_icon("star", t.primary if self.rail_fav.isChecked() else t.text2, 19))
        it = self._find_item(kind, value)
        if it is not None:
            self.tree.setCurrentItem(it)

    def _set_quick_filter(self, key: str) -> None:
        self._quick_filter = key
        self.run_search()

    def _sort_changed(self, idx: int) -> None:
        data = self.sort_combo.itemData(idx)
        if data:
            col, order = data
            self.model.sort(col, order)

    # ============================================================ session
    def _init_session(self) -> None:
        if not settings().value("session/restore", True, type=bool):
            self.session = []
        existing = {r["id"]: r for r in self.lib.db.sources()}
        self.session = [sid for sid in self.session if sid in existing]
        for sid in self.session:
            r = existing[sid]
            p = Path(r["path"])
            if not p.exists():
                self.lib.db.set_source_status(sid, "missing", "Arquivo movido ou excluído.")
            elif r["status"] != "indexed" or r["size"] != p.stat().st_size or abs((r["mtime"] or 0) - p.stat().st_mtime) > 1e-3:
                self.toast(f"{p.name} foi modificado; reindexando…")
                self._start_index(sid, p.name)
        self.refresh_tree()
        self._fill_welcome_recent()
        self.stack.setCurrentIndex(1 if self.session else 0)

    def _save_session(self) -> None:
        settings().setValue("session/open", self.session)

    def _recent(self) -> list[str]:
        return [str(x) for x in (settings().value("recent", []) or [])]

    def _add_recent(self, path: Path) -> None:
        if not settings().value("privacy/history", True, type=bool):
            return
        r = [str(path)] + [x for x in self._recent() if x != str(path)]
        settings().setValue("recent", r[:15])

    def _fill_recent(self) -> None:
        self.recent_menu.clear()
        for p in self._recent():
            self.recent_menu.addAction(p, lambda x=p: self.open_paths([Path(x)]))
        if not self._recent():
            self.recent_menu.addAction("(vazio)").setEnabled(False)

    # ============================================================ opening
    def open_files_dialog(self) -> None:
        exts = " ".join(f"*{e}" for e in SUPPORTED_EXTENSIONS)
        files, _ = QFileDialog.getOpenFileNames(self, "Abrir arquivos de e-mail", settings().value("ui/last_dir", ""),
                                                f"Arquivos de e-mail ({exts} winmail.dat);;Todos os arquivos (*)")
        if files:
            settings().setValue("ui/last_dir", str(Path(files[0]).parent))
            self.open_paths([Path(f) for f in files])

    def open_dir_dialog(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Abrir diretório", settings().value("ui/last_dir", ""))
        if d:
            self.open_paths([Path(d)])

    def dragEnterEvent(self, e):  # noqa: N802
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):  # noqa: N802
        self.open_paths([Path(u.toLocalFile()) for u in e.mimeData().urls() if u.isLocalFile()])

    def receive_external_paths(self, paths: list[Path]) -> None:
        """Handle files forwarded by a secondary instance (Explorer or another app)."""
        self.setWindowState((self.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive)
        self.show()
        self.raise_()
        self.activateWindow()
        if paths:
            self.open_paths(paths)

    def open_paths(self, paths: list[Path]) -> None:
        files = Library.expand_paths(paths)
        if not files:
            self.toast("Nenhum arquivo de e-mail suportado encontrado.", error=True)
            return
        errors = []
        opened_sids = []
        for p in files:
            try:
                sid, info, needs = self.lib.register(p)
            except MailScopeError as exc:
                errors.append(f"{p.name}: {exc.user_message} {exc.detail if exc.detail != exc.user_message else ''}")
                continue
            except OSError as exc:
                errors.append(f"{p.name}: {exc}")
                continue
            opened_sids.append(sid)
            if sid not in self.session:
                self.session.append(sid)
            self._add_recent(p)
            label = info.format.value.upper()
            if info.extension_mismatch:
                self.toast(f"{p.name}: extensão não corresponde ao conteúdo; identificado como {label}.")
            if needs:
                self._start_index(sid, p.name)
            else:
                self.toast(f"{p.name} aberto ({label}, índice reutilizado).")
        self._save_session()
        self.stack.setCurrentIndex(1 if self.session else 0)
        if len(opened_sids) > 1:
            self.refresh_tree(select_all=True)
        else:
            self.refresh_tree(select_source=opened_sids[-1] if opened_sids else None)
        if errors:
            QMessageBox.warning(self, "Alguns arquivos não foram abertos", "\n".join(errors[:30]))

    def _start_index(self, sid: int, name: str) -> None:
        job = Job(f"Indexar {name}", lambda cancel, progress: self.lib.index_source(sid, cancel, progress))
        job.source_id = sid
        self.run_job(job, on_done=lambda r: self._index_done(r, name))

    def _index_done(self, r, name: str) -> None:
        msg = f"{name}: {r.count} item(ns) indexado(s)"
        if r.warnings:
            msg += f", {r.warnings} aviso(s)"
        self.toast(msg + ".")
        self.refresh_tree()
        self.run_search()

    # ================================================================ jobs
    def run_job(self, job: Job, on_done=None) -> None:
        self.jobs[job.id] = job
        self.proc.add(job.id, job.title)
        job.signals.progress.connect(self._job_progress, Qt.QueuedConnection)
        job.signals.finished.connect(lambda jid, res: self._job_end(jid, "Concluída", "", on_done, res), Qt.QueuedConnection)
        job.signals.failed.connect(lambda jid, msg, tb: self._job_end(jid, "Erro", msg, None, None, tb), Qt.QueuedConnection)
        job.signals.cancelled.connect(lambda jid: self._job_end(jid, "Cancelada", "Cancelada pelo usuário."), Qt.QueuedConnection)
        self._update_busy()
        self.pool.start(job)

    def _job_progress(self, jid: int, done: int, total: int) -> None:
        self.proc.progress(jid, done, total)
        if total > 0:
            self.progress.setRange(0, 1000)
            self.progress.setValue(int(done * 1000 / max(total, 1)))
        else:
            self.progress.setRange(0, 0)
        if getattr(self.jobs.get(jid), "source_id", None) is not None and done and done % 2000 < 60:
            self.refresh_tree()

    def _job_end(self, jid, state, detail, on_done=None, result=None, tb: str | None = None) -> None:
        job = self.jobs.pop(jid, None)
        self.proc.finish(jid, state, detail)
        if tb:
            log.error("Job %s falhou: %s", job.title if job else jid, tb.splitlines()[-1] if tb else "")
            box = QMessageBox(QMessageBox.Warning, "Falha na tarefa", f"{job.title if job else ''}\n\n{detail}", parent=self)
            box.setDetailedText(tb)
            box.exec()
            if job is not None and getattr(job, "source_id", None):
                self.refresh_tree()
                self.run_search()
        elif state == "Cancelada":
            self.toast(f"{job.title if job else 'Tarefa'} cancelada.")
            self.refresh_tree()
            self.run_search()
        if on_done and result is not None:
            on_done(result)
        self._update_busy()

    def _update_busy(self) -> None:
        busy = bool(self.jobs)
        self.progress.setVisible(busy)
        self.cancel_btn.setVisible(busy)
        if busy:
            self.progress.setRange(0, 0)

    def cancel_job(self, jid: int) -> None:
        j = self.jobs.get(jid)
        if j:
            j.cancel.cancel()
            self.proc.finish(jid, "Em andamento", "Cancelamento solicitado…")

    def cancel_all(self) -> None:
        if not self.jobs:
            return
        for jid in list(self.jobs):
            self.cancel_job(jid)
        self.toast("Cancelamento solicitado.")

    # ============================================================ sidebar
    def refresh_tree(self, select_source: int | None = None, select_all: bool = False) -> None:
        cur = self.tree.currentItem()
        keep = (cur.data(0, ROLE_KIND), cur.data(0, ROLE_VALUE)) if cur else None
        self.tree.blockSignals(True)
        self.tree.clear()
        sources = {r["id"]: r for r in self.lib.db.sources()}
        t = self._tokens

        ic_mail = make_icon("mail", t.primary, 15)
        ic_star = make_icon("star_filled", t.warning, 15)
        ic_arch = make_icon("archive", t.text2, 15)
        ic_fold = make_icon("folder", t.text2, 15)
        ic_tag = make_icon("tag", t.text2, 15)
        ic_coll = make_icon("collection", t.text2, 15)
        ic_find = make_icon("search", t.text2, 15)

        def item(parent, text, kind, value, count="", icon=None) -> QTreeWidgetItem:
            it = QTreeWidgetItem([text, str(count) if count not in ("", None) else ""])
            it.setData(0, ROLE_KIND, kind)
            it.setData(0, ROLE_VALUE, value)
            it.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
            if icon is not None:
                it.setIcon(0, icon)
            (parent.addChild(it) if parent else self.tree.addTopLevelItem(it))
            return it

        def header(title: str) -> QTreeWidgetItem:
            h = item(None, title, "header", None)
            h.setFlags(Qt.ItemIsEnabled)
            f = h.font(0)
            f.setPointSize(max(7, f.pointSize() - 2))
            f.setBold(True)
            h.setFont(0, f)
            return h

        sess = [sid for sid in self.session if sid in sources]
        all_item = None
        if sess:
            ids = ",".join(map(str, sess))
            total = self.lib.db.conn.execute(f"SELECT COUNT(*) FROM messages WHERE source_id IN ({ids})").fetchone()[0]
            all_item = item(None, "Todas as mensagens", "all", None, total, ic_mail)
        favs = self.lib.db.conn.execute("SELECT COUNT(*) FROM bookmarks").fetchone()[0]
        item(None, "Favoritos", "query", "is:favorite", favs, ic_star)

        files = header("ARQUIVOS")
        target = all_item if select_all else None
        for sid in sess:
            r = sources[sid]
            status = {"indexing": " (indexando…)", "partial": " (parcial)", "missing": " (ausente)", "error": " (erro)"}.get(r["status"], "")
            s_it = item(files, f"{r['display_name']}{status}", "source", sid, r["message_count"] or "", ic_arch)
            s_it.setToolTip(0, f"{r['path']}\nFormato: {r['format'].upper()}  ·  {human_size(r['size'])}"
                               + (f"\n{r['error']}" if r["error"] else ""))
            self._add_folders(s_it, sid, item, ic_fold)
            if sid == select_source:
                target = s_it
        files.setExpanded(True)

        tags = self.lib.db.tags()
        if tags:
            t_root = header("TAGS")
            for tg in tags:
                item(t_root, tg["name"], "query", f'tag:"{tg["name"]}"', tg["n"], ic_tag)
            t_root.setExpanded(True)
        colls = self.lib.db.collections()
        if colls:
            c_root = header("COLEÇÕES")
            for col in colls:
                item(c_root, col["name"], "collection", col["id"], col["n"], ic_coll)
            c_root.setExpanded(True)
        saved = self.lib.db.saved_searches()
        if saved:
            s_root = header("PESQUISAS SALVAS")
            for sv in saved:
                it = item(s_root, sv["name"], "saved", sv["query"], "", ic_find)
                it.setData(1, ROLE_VALUE, sv["id"])
                it.setToolTip(0, sv["query"])
            s_root.setExpanded(True)

        self.tree.blockSignals(False)
        if target is None and keep:
            it = self._find_item(*keep)
            target = it
        if target is None and sess and all_item is not None:
            target = all_item
        if target is not None:
            self.tree.setCurrentItem(target)
            if keep is None or (target.data(0, ROLE_KIND), target.data(0, ROLE_VALUE)) != keep:
                self._tree_changed(target, None)

    def _add_folders(self, s_item, sid, item, icon) -> None:
        folders = self.lib.db.folders(sid)
        if len(folders) <= 1 and (not folders or not folders[0]["path"]):
            return
        nodes: dict[str, QTreeWidgetItem] = {}
        for f in folders:
            if not f["path"]:
                continue
            parent_path, _, name = f["path"].rpartition("/")
            parent = nodes.get(parent_path, s_item)
            nodes[f["path"]] = item(parent, name or f["path"], "folder", f["id"], f["indexed"] or "", icon)

    def _find_item(self, kind, value):
        it = self.tree.invisibleRootItem()
        stack = [it.child(i) for i in range(it.childCount())]
        while stack:
            x = stack.pop()
            if x.data(0, ROLE_KIND) == kind and x.data(0, ROLE_VALUE) == value:
                return x
            stack += [x.child(i) for i in range(x.childCount())]
        return None

    def _session_clause(self) -> tuple[str, list]:
        if not self.session:
            return "0", []
        return f"m.source_id IN ({','.join('?' * len(self.session))})", list(self.session)

    def _on_search_edited(self) -> None:
        self._search_from_sidebar = False
        self._debounce.start()

    def _tree_changed(self, cur, _prev) -> None:
        if cur is None:
            return
        kind, value = cur.data(0, ROLE_KIND), cur.data(0, ROLE_VALUE)
        sc, sp = self._session_clause()
        if kind in ("source", "folder", "all", "collection") and self._search_from_sidebar:
            self.search.blockSignals(True)
            self.search.clear()
            self.search.blockSignals(False)
            self._search_from_sidebar = False
        if kind == "source":
            self.scope_where, self.scope_params = "m.source_id = ?", [value]
        elif kind == "folder":
            self.scope_where, self.scope_params = "m.folder_id = ?", [value]
        elif kind == "collection":
            self.scope_where, self.scope_params = "m.id IN (SELECT message_id FROM collection_messages WHERE collection_id = ?)", [value]
        elif kind in ("query", "saved"):
            self.scope_where, self.scope_params = sc, sp
            self.search.blockSignals(True)
            self.search.setText(value)
            self.search.blockSignals(False)
            self._search_from_sidebar = True
        elif kind == "all":
            self.scope_where, self.scope_params = sc, sp
        else:
            return
        self.rail_mail.setChecked(kind == "all")
        self.rail_fav.setChecked(kind == "query" and value == "is:favorite")
        self.list_title.setText(cur.text(0))
        self.run_search()

    def current_source_id(self) -> int | None:
        it = self.tree.currentItem()
        while it is not None:
            if it.data(0, ROLE_KIND) == "source":
                return int(it.data(0, ROLE_VALUE))
            it = it.parent()
        if self.current_id:
            r = self.lib.db.message(self.current_id)
            return r["source_id"] if r else None
        return None

    def _tree_menu(self, pos) -> None:
        it = self.tree.itemAt(pos)
        if it is None:
            return
        kind = it.data(0, ROLE_KIND)
        menu = QMenu(self)
        if kind == "source":
            sid = int(it.data(0, ROLE_VALUE))
            menu.addAction("Reindexar", lambda: self._start_index(sid, it.text(0)))
            menu.addAction("Exportar todas as mensagens…", lambda: (self.tree.setCurrentItem(it), self.export_dialog(force_list=True)))
            menu.addAction("Central de anexos", lambda: self.attachments_center(sid))
            menu.addAction("Estatísticas", lambda: self.show_statistics(sid))
            menu.addSeparator()
            menu.addAction("Fechar origem", lambda: self.close_source(sid))
        elif kind == "collection":
            cid = int(it.data(0, ROLE_VALUE))
            menu.addAction("Excluir coleção virtual", lambda: (self.lib.db.delete_collection(cid), self.refresh_tree()))
        elif kind == "saved":
            sid = it.data(1, ROLE_VALUE)
            menu.addAction("Excluir pesquisa salva", lambda: (self.lib.db.delete_search(int(sid)), self.refresh_tree()))
        else:
            return
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def close_source(self, sid: int) -> None:
        if any(getattr(j, "source_id", None) == sid for j in self.jobs.values()):
            QMessageBox.information(self, "Origem em uso", "Cancele a indexação desta origem antes de fechá-la.")
            return
        self.lib.remove_source(sid)
        self.session = [s for s in self.session if s != sid]
        self._save_session()
        self.view.clear()
        self.current_id = None
        self.refresh_tree()
        self.run_search()
        self.stack.setCurrentIndex(1 if self.session else 0)
        self._fill_welcome_recent()

    def close_current_source(self) -> None:
        sid = self.current_source_id()
        if sid is not None:
            self.close_source(sid)

    def next_source(self) -> None:
        if not self.session:
            return
        cur = self.current_source_id()
        i = (self.session.index(cur) + 1) % len(self.session) if cur in self.session else 0
        it = self._find_item("source", self.session[i])
        if it:
            self.tree.setCurrentItem(it)

    def reindex_current(self) -> None:
        sid = self.current_source_id()
        if sid is not None:
            self._start_index(sid, self.lib.db.source(sid)["display_name"])

    # ============================================================== search
    def run_search(self) -> None:
        text = self.search.text().strip()
        try:
            pq = parse_query(text) if text else None
        except MailScopeError as exc:
            self.search.setProperty("error", True)
            self.search.style().polish(self.search)
            self.search.setToolTip(exc.detail)
            self.statusBar().showMessage(exc.detail, 6000)
            return
        self.search.setProperty("error", False)
        self.search.style().polish(self.search)
        self.search.setToolTip("")
        where, params = self.scope_where, list(self.scope_params)
        if self._quick_filter == "attachments":
            where = f"({where}) AND (m.attachment_count > 0)"
        elif self._quick_filter == "favorites":
            where = f"({where}) AND (m.id IN (SELECT message_id FROM bookmarks))"
        elif self._quick_filter == "threads":
            where = (
                f"({where}) AND m.id IN ("
                "SELECT id FROM (SELECT id, ROW_NUMBER() OVER ("
                "PARTITION BY COALESCE(NULLIF(thread_key,''), CAST(id AS TEXT)) "
                "ORDER BY COALESCE(date_ts, 0) DESC, id DESC) AS rn FROM messages) WHERE rn = 1)"
            )
        if pq is not None:
            w, p = pq.sql()
            where, params = f"({where}) AND ({w})", params + p
            self.highlight = pq.highlight
        else:
            self.highlight = []
        try:
            self.model.set_query(where, params)
        except Exception as exc:  # noqa: BLE001 - e.g. FTS syntax
            self.statusBar().showMessage(f"Pesquisa inválida: {exc}", 6000)
            return
        n = self.model.total
        self.list_count.setText(f"({n})" if n else "")
        self.table.setVisible(n > 0)
        self.empty.setVisible(n == 0)
        self.empty.setText("Nenhum resultado para a pesquisa." if text else "Nenhuma mensagem nesta seleção.")
        self.statusBar().showMessage(f"{n} mensagem(ns)", 4000)
        if n and self.table.currentIndex().row() < 0:
            self.table.selectRow(0)

    def advanced_search(self) -> None:
        d = AdvancedSearchDialog(self)
        if d.exec() == QDialog.Accepted:
            self.search.setText(d.query())
            self.run_search()

    def save_search(self) -> None:
        q = self.search.text().strip()
        if not q:
            self.toast("Digite uma pesquisa antes de salvá-la.", error=True)
            return
        name, ok = QInputDialog.getText(self, "Salvar pesquisa", "Nome:", text=q[:40])
        if ok and name.strip():
            self.lib.db.save_search(name.strip(), q)
            self.refresh_tree()

    def refresh_all(self) -> None:
        self.refresh_tree()
        self.run_search()
        if self.current_id:
            self._load(self.current_id)

    # =========================================================== viewing
    def _row_changed(self, cur, _prev) -> None:
        if not cur.isValid():
            return
        mid = self.model.data(self.model.index(cur.row(), 0), Qt.UserRole)
        if mid != self.current_id:
            self._load(mid)

    def _load(self, mid: int) -> None:
        self.current_id = mid
        self._load_seq += 1
        seq = self._load_seq
        self.view.clear("Carregando…")
        job = Job("Carregar mensagem", lambda c, p: self.lib.load_message(mid))
        job.signals.finished.connect(lambda _j, m: seq == self._load_seq and self._show(mid, m), Qt.QueuedConnection)
        job.signals.failed.connect(lambda _j, msg, _tb: seq == self._load_seq and self.view.clear(f"Não foi possível exibir a mensagem: {msg}"), Qt.QueuedConnection)
        self._loader = job
        self.pool.start(job)

    def _show(self, mid: int, m: EmailMessage) -> None:
        self.view.show_message(m, self.highlight)
        db = self.lib.db
        fav = bool(db.conn.execute("SELECT 1 FROM bookmarks WHERE message_id=?", (mid,)).fetchone())
        row = db.message(mid)
        self.view.set_org(fav, db.tags_of(mid), db.note(mid), bool(row["analyzed"]) if row else False)

    def open_embedded(self, m: EmailMessage) -> None:
        d = QDialog(self)
        d.setWindowTitle(m.subject or "Mensagem incorporada")
        d.resize(900, 700)
        lay = QVBoxLayout(d)
        lay.setContentsMargins(0, 0, 0, 0)
        v = MessageView(d, standalone=True)
        v.apply_theme(self._tokens)
        v.openEmbedded.connect(self.open_embedded)
        v.extractRequested.connect(lambda atts: self._extract_atts(m, atts))
        v.exportRequested.connect(lambda: self._export_messages([m]))
        lay.addWidget(v)
        v.show_message(m)
        d.show()

    def toggle_favorite(self) -> None:
        if self.current_id is None:
            return
        on = self.lib.db.toggle_bookmark(self.current_id)
        self.view.btn_fav.setChecked(on)
        self.view._refresh_icons()
        self.model.refresh()
        self.toast("Adicionada aos favoritos." if on else "Removida dos favoritos.")
        self.refresh_tree()

    def _save_tags(self, tags: list[str]) -> None:
        if self.current_id:
            self.lib.db.set_tags(self.current_id, tags)
            self.refresh_tree()
            self.toast("Organização salva.")

    def _save_note(self, text: str) -> None:
        if self.current_id:
            self.lib.db.set_note(self.current_id, text)

    def _save_analyzed(self, v: bool) -> None:
        if self.current_id:
            self.lib.db.set_analyzed(self.current_id, v)

    def show_thread(self) -> None:
        if not self.current_id:
            return
        ids = self.lib.thread_ids(self.current_id)
        row = self.lib.db.message(self.current_id)
        estimated = (row["thread_key"] or "").startswith("subj:")
        self.list_title.setText(f"Conversa{' (estimada)' if estimated else ''}")
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.scope_where = f"m.id IN ({','.join('?' * len(ids))})"
        self.scope_params = ids
        self.run_search()

    def _table_menu(self, pos) -> None:
        menu = QMenu(self)
        menu.addAction(self.a_fav)
        menu.addAction("Adicionar à coleção virtual…", self.add_selected_to_collection)
        cur_item = self.tree.currentItem()
        if cur_item is not None and cur_item.data(0, ROLE_KIND) == "collection":
            cid = int(cur_item.data(0, ROLE_VALUE))
            menu.addAction("Remover desta coleção", lambda: self._remove_from_collection(cid))
        menu.addAction("Exportar selecionadas…", self.export_dialog)
        menu.addAction("Extrair anexos das selecionadas…", self.extract_selected_messages)
        menu.addAction("Mostrar conversa", self.show_thread)
        menu.addAction("Copiar assunto", lambda: QApplication.clipboard().setText(
            self.view.message.subject or "" if self.view.message else ""))
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def create_collection(self) -> None:
        name, ok = QInputDialog.getText(self, "Nova coleção virtual", "Nome da coleção:")
        if ok and name.strip():
            self.lib.db.create_collection(name.strip())
            self.refresh_tree()
            self.toast(f"Coleção '{name.strip()}' criada.")

    def add_selected_to_collection(self) -> None:
        ids = self.selected_ids()
        if not ids:
            self.toast("Selecione mensagens na lista.", error=True)
            return
        colls = self.lib.db.collections()
        names = [c["name"] for c in colls]
        if names:
            choice, ok = QInputDialog.getItem(self, "Adicionar à coleção", "Coleção (ou digite um novo nome):", names, 0, True)
        else:
            choice, ok = QInputDialog.getText(self, "Adicionar à coleção", "Nome da nova coleção:")
        if not ok or not choice.strip():
            return
        cid = self.lib.db.create_collection(choice.strip())
        n = self.lib.db.add_to_collection(cid, ids)
        self.refresh_tree()
        self.toast(f"{n} mensagem(ns) adicionada(s) à coleção '{choice.strip()}'.")

    def _remove_from_collection(self, cid: int) -> None:
        ids = self.selected_ids()
        if ids:
            self.lib.db.remove_from_collection(cid, ids)
            self.refresh_tree()
            self.run_search()
            self.toast(f"{len(ids)} mensagem(ns) removida(s) da coleção.")

    def copy_selected_summary(self) -> None:
        ids = self.selected_ids()
        if not ids:
            return
        lines = []
        for mid in ids[:200]:
            r = self.lib.db.message(mid)
            if r is None:
                continue
            dt = datetime.fromtimestamp(r["date_ts"]).strftime("%d/%m/%Y %H:%M") if r["date_ts"] else "—"
            sender = r["sender_addr"] or r["sender_name"] or "(sem remetente)"
            lines.append(f"{dt}\t{sender}\t{r['subject'] or '(sem assunto)'}")
        if lines:
            QApplication.clipboard().setText("\n".join(lines))
            self.toast(f"{len(lines)} resumo(s) copiado(s).")

    def selected_ids(self) -> list[int]:
        return [self.model.data(self.model.index(i.row(), 0), Qt.UserRole) for i in self.table.selectionModel().selectedRows()]

    # ========================================================== exporting
    def export_dialog(self, only_current: bool = False, force_list: bool = False) -> None:
        sel = [self.current_id] if only_current and self.current_id else self.selected_ids()
        if force_list:
            sel = []
        d = ExportDialog(len(sel), self.model.total, self)
        if d.exec() != QDialog.Accepted:
            return
        scope, fmt, dest, keep = d.values()
        ids = sel if scope == "selected" else self.model.ids()
        if not ids:
            self.toast("Nenhuma mensagem para exportar.", error=True)
            return
        self._export_ids(ids, fmt, dest, keep)

    def _export_ids(self, ids: list[int], fmt: str, dest: Path, keep: bool) -> None:
        from mailscope.infrastructure.security.paths import ensure_writable_dir

        try:
            ensure_writable_dir(dest, required_bytes=1024 * 1024)
        except MailScopeError as exc:
            QMessageBox.warning(self, "Destino inválido", exc.detail)
            return

        def work(cancel, progress):
            with Exporter(fmt, dest, keep, pdf_renderer=render_pdf if fmt == "pdf" else None) as ex:
                for n, m in enumerate(self.lib.iter_loaded(ids, cancel), 1):
                    ex.add(m)
                    progress(n, len(ids))
            return ex.report

        job = Job(f"Exportar {len(ids)} mensagem(ns) para {fmt.upper()}", work)
        if fmt == "pdf":
            self.proc.add(job.id, job.title)
            from mailscope.domain.contracts import CancelToken

            token = CancelToken()
            self.jobs[job.id] = job
            job.cancel = token
            self._update_busy()
            try:
                def prog(d, t):
                    self._job_progress(job.id, d, t)
                    QApplication.processEvents()

                rep = work(token, prog)
                self._job_end(job.id, "Concluída", rep.summary(), self._export_done, rep)
            except MailScopeError as exc:
                self._job_end(job.id, "Cancelada" if "cancel" in type(exc).__name__.lower() else "Erro", exc.detail)
            return
        self.run_job(job, on_done=self._export_done)

    def _export_messages(self, msgs: list[EmailMessage]) -> None:
        d = ExportDialog(len(msgs), len(msgs), self)
        if d.exec() != QDialog.Accepted:
            return
        _, fmt, dest, keep = d.values()
        with Exporter(fmt, dest, keep, pdf_renderer=render_pdf) as ex:
            for m in msgs:
                ex.add(m)
        self._export_done(ex.report)

    def _export_done(self, rep) -> None:
        self.lib.db.log_job("export_jobs", "partial" if rep.failures else "done", rep.summary())
        if rep.failures:
            QMessageBox.warning(self, "Exportação parcial", rep.summary() + "\n\n" +
                                "\n".join(f"• {s}: {e}" for s, e in rep.failures[:20]))
        else:
            self.toast(f"Exportação concluída: {rep.summary()}.")

    def extract_from_current(self, atts: list) -> None:
        if self.view.message is not None:
            self._extract_atts(self.view.message, atts)

    def _extract_atts(self, m: EmailMessage, atts: list) -> None:
        dest = QFileDialog.getExistingDirectory(self, "Salvar anexos em", settings().value("export/dir", ""))
        if not dest:
            return
        names = {a.filename for a in atts} if atts else None
        rep = extract_attachments([m], Path(dest), only_names=names)
        if rep.failures:
            QMessageBox.warning(self, "Extração parcial", rep.summary() + "\n" + "\n".join(f"• {n}: {e}" for n, e in rep.failures[:20]))
        else:
            self.toast(f"{len(rep.written)} anexo(s) salvo(s) em {dest}. Os arquivos não foram executados.")

    def extract_selected_messages(self) -> None:
        ids = self.selected_ids()
        if not ids:
            self.toast("Selecione mensagens na lista.", error=True)
            return
        self._extract_ids(ids)

    def _extract_ids(self, ids: list[int], keep_folders: bool = True) -> None:
        dest = QFileDialog.getExistingDirectory(self, "Extrair anexos para", settings().value("export/dir", ""))
        if not dest:
            return

        def work(cancel, progress):
            def gen():
                for n, m in enumerate(self.lib.iter_loaded(ids, cancel), 1):
                    progress(n, len(ids))
                    yield m
            return extract_attachments(gen(), Path(dest), keep_folders=keep_folders)

        self.run_job(Job(f"Extrair anexos de {len(ids)} mensagem(ns)", work),
                     on_done=lambda rep: self.toast(f"Extração: {rep.summary()}.") if not rep.failures else
                     QMessageBox.warning(self, "Extração parcial", rep.summary()))

    def print_message(self) -> None:
        if self.view.message is None:
            return
        from PySide6.QtPrintSupport import QPrintDialog, QPrinter

        from mailscope.infrastructure.exporters.exporters import to_html_document

        printer = QPrinter(QPrinter.HighResolution)
        if QPrintDialog(printer, self).exec() == QDialog.Accepted:
            doc = QTextDocument()
            doc.setHtml(to_html_document(self.view.message))
            doc.print_(printer)

    # ============================================================== tools
    def attachments_center(self, source_id: int | None = None) -> None:
        from PySide6.QtWidgets import QCheckBox, QTableWidgetItem

        from mailscope.presentation.dialogs.preview import AttachmentPreviewDialog

        sid = source_id if isinstance(source_id, int) else self.current_source_id()
        rows, ids, idxs = attachments_rows(self.lib.db, sid, "")
        d = TableDialog(
            "Central de anexos",
            ["Arquivo", "Tipo", "Tamanho", "Ocorrências", "Mensagem", "Data", "Origem"],
            rows, self,
            info="Duplo clique abre a mensagem. Use “Pré-visualizar” para formatos seguros ou “Extrair” para salvar sem executar.",
            ids=ids,
        )
        for i, aidx in enumerate(idxs):
            it = d.table.item(i, 0)
            if it is not None:
                it.setData(Qt.UserRole + 1, aidx)

        bar = QHBoxLayout()
        flt = QLineEdit(placeholderText="Filtrar por nome ou tipo…")
        only_dup = QCheckBox("Somente duplicados")
        bar.addWidget(flt, 1)
        bar.addWidget(only_dup)
        d.layout().insertLayout(1, bar)

        def apply():
            r2, i2, idx2 = attachments_rows(self.lib.db, sid, flt.text().strip(), only_duplicates=only_dup.isChecked())
            d.table.setSortingEnabled(False)
            d.table.setRowCount(len(r2))
            for i, row in enumerate(r2):
                for j, val in enumerate(row):
                    it = QTableWidgetItem(str(val))
                    it.setData(Qt.UserRole, i2[i])
                    if j == 0:
                        it.setData(Qt.UserRole + 1, idx2[i])
                    d.table.setItem(i, j, it)
            d.table.setSortingEnabled(True)

        def preview_selected():
            row_idx = d.table.currentRow()
            if row_idx < 0:
                return
            it = d.table.item(row_idx, 0)
            if it is None or not it.data(Qt.UserRole):
                return
            mid = int(it.data(Qt.UserRole))
            aidx = int(it.data(Qt.UserRole + 1) or 0)
            try:
                m = self.lib.load_message(mid)
                att = m.attachments[aidx]
            except Exception as exc:  # noqa: BLE001
                QMessageBox.warning(d, "Anexo indisponível", str(exc))
                return
            AttachmentPreviewDialog(att, d).exec()

        timer = QTimer(d, singleShot=True, interval=250)
        timer.timeout.connect(apply)
        flt.textChanged.connect(lambda: timer.start())
        only_dup.toggled.connect(lambda: apply())
        prev_btn = QPushButton("Pré-visualizar")
        prev_btn.clicked.connect(preview_selected)
        ext = QPushButton("Extrair anexos das mensagens selecionadas…")
        ext.clicked.connect(lambda: self._extract_ids(d.selected_ids(), keep_folders=False) if d.selected_ids() else None)
        d.buttons.insertWidget(0, ext)
        d.buttons.insertWidget(0, prev_btn)
        d.activated.connect(self.reveal_message)
        d.show()

    def reveal_message(self, mid: int) -> None:
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.scope_where, self.scope_params = "m.id = ?", [mid]
        self.list_title.setText("Mensagem selecionada")
        self.run_search()
        self.table.selectRow(0)

    def show_duplicates(self) -> None:
        groups = self.lib.duplicates(self.session or None)
        rows, ids = [], []
        for gi, g in enumerate(groups, 1):
            for mid in g["ids"]:
                r = self.lib.db.message(mid)
                if r is None:
                    continue
                rows.append([gi, g["kind"], r["subject"] or "(sem assunto)", r["sender_addr"] or r["sender_name"] or "",
                             datetime.fromtimestamp(r["date_ts"]).strftime("%d/%m/%Y %H:%M") if r["date_ts"] else "—",
                             f"{Path(r['source_path']).name} / {r['folder_path'] or ''}"])
                ids.append(mid)
        d = TableDialog("Duplicatas", ["Grupo", "Tipo", "Assunto", "Remetente", "Data", "Origem / pasta"], rows, self,
                        info=f"{len(groups)} grupo(s). “Exata” = mesmo conteúdo normalizado (SHA-256); “possível” = mesmo Message-ID "
                             "com conteúdo diferente. Nada é excluído automaticamente.", ids=ids)
        d.activated.connect(self.reveal_message)
        d.show()

    def compare_sources(self) -> None:
        srcs = [r for r in self.lib.db.sources() if r["id"] in self.session]
        if len(srcs) < 2:
            QMessageBox.information(self, "Comparar origens", "Abra pelo menos duas origens para comparar.")
            return
        names = [f"{r['display_name']} (#{r['id']})" for r in srcs]
        a, ok = QInputDialog.getItem(self, "Comparar origens", "Origem A:", names, 0, False)
        if not ok:
            return
        b, ok = QInputDialog.getItem(self, "Comparar origens", "Origem B:", [n for n in names if n != a], 0, False)
        if not ok:
            return
        sa, sb = srcs[names.index(a)], srcs[names.index(b)]
        res = self.lib.compare_sources(sa["id"], sb["id"])
        rows, ids = [], []
        for label, lst in (("Somente em A", res["only_a"]), ("Somente em B", res["only_b"])):
            for mid in lst[:5000]:
                r = self.lib.db.message(mid)
                rows.append([label, r["subject"] or "(sem assunto)", r["sender_addr"] or r["sender_name"] or "",
                             datetime.fromtimestamp(r["date_ts"]).strftime("%d/%m/%Y") if r["date_ts"] else "—", r["folder_path"] or ""])
                ids.append(mid)
        fa, fb = res["folders_a"], res["folders_b"]
        info = (f"A: {sa['display_name']}  ·  B: {sb['display_name']}\nEm comum: {res['common']}  ·  Somente A: {len(res['only_a'])}"
                f"  ·  Somente B: {len(res['only_b'])}\n"
                f"Anexos — Em comum: {res['attachments_common']}  ·  Somente A: {res['attachments_only_a']}  ·  Somente B: {res['attachments_only_b']}\n"
                f"Pastas só em A: {', '.join(sorted(fa - fb)[:10]) or '—'}  ·  "
                f"Pastas só em B: {', '.join(sorted(fb - fa)[:10]) or '—'}\nCorrespondência por Message-ID ou hash normalizado.")
        d = TableDialog("Comparação de origens", ["Situação", "Assunto", "Remetente", "Data", "Pasta"], rows, self, info=info, ids=ids)
        d.activated.connect(self.reveal_message)
        d.show()

    def show_statistics(self, source_id: int | None = None) -> None:
        sid = source_id if isinstance(source_id, int) else None
        st = self.lib.statistics(sid)

        def d(ts):
            return datetime.fromtimestamp(ts).strftime("%d/%m/%Y") if ts else "—"

        rows = [["Mensagens", st["messages"]], ["Anexos", st["attachments"]], ["Primeira mensagem", d(st["first"])],
                ["Última mensagem", d(st["last"])], ["Avisos de interpretação", st["warnings"]]]
        rows += [[f"Remetente frequente #{i}", f"{s} ({n})"] for i, (s, n) in enumerate(st["top_senders"], 1)]
        TableDialog("Estatísticas" + (f" — {self.lib.db.source(sid)['display_name']}" if sid else " — todas as origens"),
                    ["Indicador", "Valor"], rows, self).exec()

    # ============================================================ settings
    def open_settings(self) -> None:
        d = SettingsDialog(self, data_dir=self.lib.db_path.parent)
        d.themeChanged.connect(self.apply_theme)
        d.wipeRequested.connect(self._wipe)
        d.maintenanceRequested.connect(self._maintenance)
        d.exec()

    def _maintenance(self, action: str) -> None:
        if action == "rebuild":
            self.lib.db.rebuild_fts()
            self.toast("Índice de pesquisa otimizado.")
        elif action == "orphans":
            self.toast(f"{self.lib.db.cleanup_orphans()} registro(s) órfão(s) removido(s).")
        elif action == "vacuum":
            self.lib.db.vacuum()
            self.toast("Banco compactado.")

    def _wipe(self) -> None:
        self.cancel_all()
        self.pool.waitForDone(5000)
        self.lib.wipe_all()
        self.session = []
        self._save_session()
        self.view.clear()
        self.refresh_tree()
        self.run_search()
        self._fill_welcome_recent()
        self.stack.setCurrentIndex(0)
        self.toast("Dados locais apagados.")

    def about(self) -> None:
        QMessageBox.about(self, "Sobre o MailScope",
                          f"<b>MailScope {__version__}</b><br>Visualizador universal de arquivos de e-mail.<br>"
                          "Offline, somente leitura, sem telemetria.<br><br>Bibliotecas de terceiros: veja THIRD_PARTY_NOTICES.md.")

    # ============================================================== misc
    def toast(self, text: str, error: bool = False) -> None:
        self.statusBar().showMessage(("⚠ " if error else "") + text, 7000)
        log.info("UI: %s", text if not error else f"(erro) {text}")

    def _restore_geometry(self) -> None:
        s = settings()
        g = s.value("ui/geometry")
        if g is not None:
            self.restoreGeometry(g)
        sp = s.value("ui/splitter")
        if sp is not None:
            self.splitter.restoreState(sp)

    def closeEvent(self, e):  # noqa: N802
        if self.jobs:
            r = QMessageBox.question(self, "Tarefas em andamento", "Há tarefas em andamento. Cancelar e sair?")
            if r != QMessageBox.Yes:
                e.ignore()
                return
            self.cancel_all()
        self.pool.waitForDone(8000)
        s = settings()
        s.setValue("ui/geometry", self.saveGeometry())
        s.setValue("ui/splitter", self.splitter.saveState())
        self._save_session()
        super().closeEvent(e)
