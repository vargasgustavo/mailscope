"""Dialogs: export, advanced search, settings, help, tools, attachments center."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QDate, QSettings, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from mailscope.infrastructure.exporters.exporters import COMPATIBILITY
from mailscope.presentation.widgets.message_view import human_size

EXPORT_FORMATS = [("eml", "EML — mensagens individuais"), ("pdf", "PDF — representação visual"),
                  ("html", "HTML seguro"), ("txt", "Texto (TXT)"), ("mbox", "MBOX — arquivo único"),
                  ("csv", "CSV — metadados"), ("json", "JSON — metadados")]


def settings() -> QSettings:
    return QSettings("MailScope", "MailScope")


class ExportDialog(QDialog):
    def __init__(self, n_selected: int, n_list: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Exportar mensagens")
        self.setMinimumWidth(560)
        v = QVBoxLayout(self)
        form = QFormLayout()
        self.scope = QComboBox()
        self.scope.addItem(f"Mensagens selecionadas ({n_selected})", "selected")
        self.scope.addItem(f"Todas as mensagens da lista atual ({n_list})", "list")
        if n_selected == 0:
            self.scope.setCurrentIndex(1)
        self.fmt = QComboBox()
        for key, label in EXPORT_FORMATS:
            self.fmt.addItem(label, key)
        last = settings().value("export/format", "eml")
        self.fmt.setCurrentIndex(max(0, [k for k, _ in EXPORT_FORMATS].index(last) if last in dict(EXPORT_FORMATS) else 0))
        dest_row = QHBoxLayout()
        self.dest = QLineEdit(settings().value("export/dir", str(Path.home() / "Documents" / "MailScope")))
        browse = QPushButton("Procurar…")
        browse.clicked.connect(self._browse)
        dest_row.addWidget(self.dest, 1)
        dest_row.addWidget(browse)
        self.keep = QCheckBox("Preservar estrutura de pastas da origem")
        self.keep.setChecked(True)
        form.addRow("Escopo", self.scope)
        form.addRow("Formato", self.fmt)
        form.addRow("Destino", dest_row)
        form.addRow("", self.keep)
        v.addLayout(form)
        v.addWidget(QLabel("Compatibilidade do formato escolhido:", objectName="muted"))
        self.matrix = QTableWidget(0, 2)
        self.matrix.horizontalHeader().hide()
        self.matrix.verticalHeader().hide()
        self.matrix.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.matrix.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.matrix.setMaximumHeight(190)
        v.addWidget(self.matrix)
        self.note = QLabel(objectName="muted", wordWrap=True)
        v.addWidget(self.note)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Exportar")
        bb.button(QDialogButtonBox.Cancel).setText("Cancelar")
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.fmt.currentIndexChanged.connect(self._update)
        self._update()

    def _update(self) -> None:
        comp = COMPATIBILITY[self.fmt.currentData()]
        self.matrix.setRowCount(len(comp))
        for i, (k, val) in enumerate(comp.items()):
            self.matrix.setItem(i, 0, QTableWidgetItem(k))
            self.matrix.setItem(i, 1, QTableWidgetItem(val))
        self.matrix.resizeColumnToContents(0)
        self.note.setText("A conversão pode não preservar todas as propriedades do original. "
                          "Arquivos existentes nunca são sobrescritos; um relatório é gerado no destino."
                          + (" O PDF é uma representação visual, não uma cópia integral." if self.fmt.currentData() == "pdf" else ""))

    def _browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Escolher destino", self.dest.text())
        if d:
            self.dest.setText(d)

    def _accept(self) -> None:
        p = Path(self.dest.text().strip())
        if not self.dest.text().strip() or (p.exists() and not p.is_dir()):
            QMessageBox.warning(self, "Destino inválido", "Escolha um diretório válido.")
            return
        settings().setValue("export/format", self.fmt.currentData())
        settings().setValue("export/dir", str(p))
        self.accept()

    def values(self) -> tuple[str, str, Path, bool]:
        return self.scope.currentData(), self.fmt.currentData(), Path(self.dest.text().strip()), self.keep.isChecked()


class AdvancedSearchDialog(QDialog):
    def __init__(self, parent=None, formats: list[str] | None = None):
        super().__init__(parent)
        self.setWindowTitle("Pesquisa avançada")
        form = QFormLayout(self)
        self.words = QLineEdit(placeholderText="palavras em qualquer campo")
        self.from_ = QLineEdit()
        self.to = QLineEdit()
        self.subject = QLineEdit()
        self.body = QLineEdit()
        self.att = QLineEdit(placeholderText="nome ou extensão, ex.: pdf")
        self.has_att = QCheckBox("Somente com anexos")
        self.fav = QCheckBox("Somente favoritas")
        self.use_after = QCheckBox("Após")
        self.after = QDateEdit(QDate.currentDate().addYears(-1), calendarPopup=True)
        self.use_before = QCheckBox("Antes de")
        self.before = QDateEdit(QDate.currentDate(), calendarPopup=True)
        self.fmt = QComboBox()
        self.fmt.addItem("Qualquer formato", "")
        for f in formats or ["eml", "msg", "pst", "ost", "olm", "tnef", "mbox"]:
            self.fmt.addItem(f.upper(), f)
        self.tag = QLineEdit()
        for label, w in (("Contém", self.words), ("De", self.from_), ("Para", self.to), ("Assunto", self.subject),
                         ("Corpo", self.body), ("Anexo", self.att), ("Tag", self.tag), ("Formato", self.fmt)):
            form.addRow(label, w)
        dr = QHBoxLayout()
        for w in (self.use_after, self.after, self.use_before, self.before):
            dr.addWidget(w)
        form.addRow("Período", dr)
        form.addRow("", self.has_att)
        form.addRow("", self.fav)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Pesquisar")
        bb.button(QDialogButtonBox.Cancel).setText("Cancelar")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)

    def query(self) -> str:
        def q(v: str) -> str:
            return f'"{v}"' if " " in v else v

        parts = []
        if self.words.text().strip():
            parts.append(self.words.text().strip())
        for key, w in (("from", self.from_), ("to", self.to), ("subject", self.subject), ("body", self.body),
                       ("attachment", self.att), ("tag", self.tag)):
            if w.text().strip():
                parts.append(f"{key}:{q(w.text().strip())}")
        if self.fmt.currentData():
            parts.append(f"format:{self.fmt.currentData()}")
        if self.use_after.isChecked():
            parts.append(f"after:{self.after.date().toString('yyyy-MM-dd')}")
        if self.use_before.isChecked():
            parts.append(f"before:{self.before.date().toString('yyyy-MM-dd')}")
        if self.has_att.isChecked():
            parts.append("has:attachment")
        if self.fav.isChecked():
            parts.append("is:favorite")
        return " ".join(parts)


class SettingsDialog(QDialog):
    themeChanged = Signal()
    wipeRequested = Signal()
    maintenanceRequested = Signal(str)

    def __init__(self, parent=None, data_dir: Path | None = None):
        super().__init__(parent)
        self.setWindowTitle("Configurações")
        self.resize(680, 420)
        s = settings()
        root = QVBoxLayout(self)
        h = QHBoxLayout()
        root.addLayout(h, 1)
        nav = QListWidget(objectName="settingsNav")
        nav.setFixedWidth(170)
        stack = QStackedWidget()
        h.addWidget(nav)
        h.addWidget(stack, 1)

        def page(title: str) -> QFormLayout:
            w = QWidget()
            f = QFormLayout(w)
            nav.addItem(title)
            stack.addWidget(w)
            return f

        f = page("Aparência")
        self.theme = QComboBox()
        for k, label in (("auto", "Automático (sistema)"), ("light", "Claro"), ("dark", "Escuro")):
            self.theme.addItem(label, k)
        self.theme.setCurrentIndex(["auto", "light", "dark"].index(s.value("ui/theme", "auto")))
        self.density = QComboBox()
        for k, label in (("compact", "Compacta"), ("normal", "Normal"), ("comfortable", "Confortável")):
            self.density.addItem(label, k)
        self.density.setCurrentIndex(["compact", "normal", "comfortable"].index(s.value("ui/density", "normal")))
        self.font_size = QSpinBox(minimum=8, maximum=16, value=int(s.value("ui/font_pt", 10)))
        self.language = QComboBox()
        self.language.addItem("Português (Brasil)", "pt_BR")
        f.addRow("Tema", self.theme)
        f.addRow("Densidade", self.density)
        f.addRow("Tamanho da fonte", self.font_size)
        f.addRow("Idioma", self.language)

        f = page("Privacidade")
        self.persist = QCheckBox("Manter índice persistente entre sessões")
        self.persist.setChecked(s.value("privacy/persistent_index", True, type=bool))
        self.history = QCheckBox("Guardar histórico de arquivos recentes")
        self.history.setChecked(s.value("privacy/history", True, type=bool))
        self.restore = QCheckBox("Restaurar origens abertas ao iniciar")
        self.restore.setChecked(s.value("session/restore", True, type=bool))
        self.links = QComboBox()
        self.links.addItem("Perguntar antes de abrir (padrão)", "ask")
        self.links.addItem("Bloquear todos os links externos", "block")
        self.links.setCurrentIndex(0 if s.value("privacy/link_policy", "ask") != "block" else 1)
        self.pst_probe = QCheckBox("Validar arquivos PST/OST em subprocesso isolado (proteção contra falhas do libpff)")
        self.pst_probe.setChecked(s.value("privacy/pst_subprocess_probe", True, type=bool))
        f.addRow(self.persist)
        f.addRow(self.history)
        f.addRow(self.restore)
        f.addRow(self.pst_probe)
        f.addRow("Links externos", self.links)
        warn = QLabel("O índice local contém trechos das mensagens (assunto, remetentes e corpo) e pode conter "
                      "informações sensíveis. Desativar o índice persistente usa uma sessão temporária, "
                      "descartada ao fechar. A alteração vale a partir do próximo início.", wordWrap=True, objectName="muted")
        f.addRow(warn)

        f = page("Exportação")
        self.export_dir = QLineEdit(s.value("export/dir", str(Path.home() / "Documents" / "MailScope")))
        f.addRow("Diretório padrão", self.export_dir)

        f = page("Dados locais")
        self.cache = QSpinBox(minimum=8, maximum=1024, value=int(s.value("cache/messages", 64)), suffix=" mensagens")
        f.addRow("Cache de mensagens", self.cache)
        if data_dir:
            f.addRow("Diretório de dados", QLabel(str(data_dir), textInteractionFlags=Qt.TextSelectableByMouse))
        for label, action in (("Otimizar índice de pesquisa", "rebuild"), ("Limpar registros órfãos", "orphans"),
                              ("Compactar banco (VACUUM)", "vacuum")):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, a=action: self.maintenanceRequested.emit(a))
            f.addRow(b)
        wipe = QPushButton("Apagar índices, favoritos, tags e histórico…")
        wipe.clicked.connect(self._wipe)
        f.addRow(wipe)
        f.addRow(QLabel("A exclusão convencional não garante eliminação forense dos dados no disco.",
                        wordWrap=True, objectName="muted"))

        f = page("Associações")
        f.addRow(QLabel(
            "Registra o MailScope no Windows 10 e Windows 11 (escopo do usuário HKCU, sem privilégios "
            "administrativos) para aparecer em “Abrir com” e em “Aplicativos padrão”.\n"
            "Após registrar, clique em “Definir como padrão no Windows…” para que anexos abertos a partir "
            "de outros programas (Teams, WhatsApp, navegador, ERP) abram diretamente no MailScope.",
            wordWrap=True,
        ))
        self.assoc_status = QLabel(objectName="muted")
        self._refresh_assoc_status()
        f.addRow("Status", self.assoc_status)
        self.assoc_ctx = QCheckBox("Incluir opção “Abrir com MailScope” no menu de contexto do Explorer")
        self.assoc_ctx.setChecked(True)
        f.addRow(self.assoc_ctx)
        reg_row = QHBoxLayout()
        btn_reg = QPushButton("Registrar no Windows")
        btn_reg.setProperty("primary", True)
        btn_def = QPushButton("Definir como padrão no Windows…")
        btn_unreg = QPushButton("Remover")
        btn_reg.clicked.connect(self._register_assoc)
        btn_def.clicked.connect(self._open_default_apps)
        btn_unreg.clicked.connect(self._unregister_assoc)
        reg_row.addWidget(btn_reg)
        reg_row.addWidget(btn_def)
        reg_row.addWidget(btn_unreg)
        f.addRow(reg_row)

        nav.currentRowChanged.connect(stack.setCurrentIndex)
        nav.setCurrentRow(0)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Salvar")
        bb.button(QDialogButtonBox.Cancel).setText("Cancelar")
        bb.accepted.connect(self._save)
        bb.rejected.connect(self.reject)
        root.addWidget(bb)

    def _refresh_assoc_status(self) -> None:
        from mailscope.infrastructure.filesystem.windows_assoc import is_registered, is_windows

        if not is_windows():
            self.assoc_status.setText("Disponível apenas no Windows 10/11")
        elif is_registered():
            self.assoc_status.setText("Registrado no Windows (visível em “Abrir com” e “Aplicativos padrão”)")
        else:
            self.assoc_status.setText("Não registrado")

    def _register_assoc(self) -> None:
        from mailscope.infrastructure.filesystem.windows_assoc import (
            is_windows,
            open_default_apps_settings,
            register_associations,
        )

        if not is_windows():
            QMessageBox.information(self, "Associações", "Associação automática disponível apenas no Windows 10/11.")
            return
        r = QMessageBox.question(
            self, "Confirmar registro no Windows",
            "Deseja registrar o MailScope em “Abrir com”, “Aplicativos padrão” (e menu de contexto, se marcado) "
            "para o usuário atual (Windows 10/11)?\n"
            "Nenhum padrão atual é sobrescrito e a alteração pode ser removida aqui a qualquer momento.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if r != QMessageBox.Yes:
            return
        try:
            exts = register_associations(add_context_menu=self.assoc_ctx.isChecked())
        except OSError as exc:
            QMessageBox.warning(self, "Erro ao registrar", str(exc))
            return
        self._refresh_assoc_status()
        ans = QMessageBox.question(
            self, "MailScope registrado no Windows",
            f"Extensões registradas: {', '.join(exts)}.\n\n"
            "O Windows 10/11 exige que você confirme o aplicativo padrão nas Configurações do sistema.\n"
            "Deseja abrir “Aplicativos padrão” agora para definir o MailScope?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes,
        )
        if ans == QMessageBox.Yes:
            open_default_apps_settings()

    def _open_default_apps(self) -> None:
        from mailscope.infrastructure.filesystem.windows_assoc import (
            is_registered,
            is_windows,
            open_default_apps_settings,
        )

        if not is_windows():
            QMessageBox.information(self, "Associações", "Disponível apenas no Windows 10/11.")
            return
        if not is_registered():
            QMessageBox.information(
                self, "Registre primeiro",
                "Clique em “Registrar no Windows” primeiro para que o MailScope apareça na lista de Aplicativos padrão.",
            )
            return
        open_default_apps_settings()

    def _unregister_assoc(self) -> None:
        from mailscope.infrastructure.filesystem.windows_assoc import is_windows, unregister_associations

        if not is_windows():
            return
        try:
            unregister_associations()
        except OSError as exc:
            QMessageBox.warning(self, "Erro ao remover", str(exc))
        else:
            self._refresh_assoc_status()
            QMessageBox.information(self, "Associações removidas", "As entradas do MailScope foram removidas do usuário atual.")

    def _wipe(self) -> None:
        r = QMessageBox.warning(self, "Apagar dados locais",
                                "Todos os índices, favoritos, tags, anotações, pesquisas salvas e o histórico serão apagados. "
                                "Os arquivos de origem não são afetados.\n\nContinuar?",
                                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r == QMessageBox.Yes:
            settings().remove("recent")
            self.wipeRequested.emit()

    def _save(self) -> None:
        s = settings()
        s.setValue("ui/theme", self.theme.currentData())
        s.setValue("ui/density", self.density.currentData())
        s.setValue("ui/font_pt", self.font_size.value())
        s.setValue("privacy/persistent_index", self.persist.isChecked())
        s.setValue("privacy/history", self.history.isChecked())
        s.setValue("privacy/link_policy", self.links.currentData())
        s.setValue("privacy/pst_subprocess_probe", self.pst_probe.isChecked())
        s.setValue("session/restore", self.restore.isChecked())
        s.setValue("export/dir", self.export_dir.text())
        s.setValue("cache/messages", self.cache.value())
        if not self.history.isChecked():
            s.remove("recent")
        self.themeChanged.emit()
        self.accept()


HELP = {
    "Início": """<h3>MailScope</h3><p>Visualizador de arquivos de e-mail offline e somente leitura.
Abra arquivos pelo botão <b>Abrir</b> (Ctrl+O), por <b>Abrir pasta</b> (Ctrl+Shift+O) ou arrastando-os para a janela.
Os arquivos originais nunca são modificados.</p>""",
    "Formatos": """<table cellpadding=4><tr><th align=left>Formato</th><th align=left>Suporte</th></tr>
<tr><td>EML / MHT</td><td>Completo: MIME, charsets, anexos, imagens CID, mensagens aninhadas</td></tr>
<tr><td>MSG</td><td>Mensagens, anexos, MSG aninhados; outros itens com exibição genérica</td></tr>
<tr><td>PST / OST</td><td>Pastas, mensagens, anexos sob demanda (libpff, estágio alpha). OST: experimental</td></tr>
<tr><td>OLM</td><td>Mensagens e anexos de exportações do Outlook para Mac</td></tr>
<tr><td>Winmail.dat</td><td>Anexos, propriedades e corpo; também quando anexado a outra mensagem</td></tr>
<tr><td>MBOX</td><td>Leitura incremental mboxo/mboxrd</td></tr></table>""",
    "Pesquisa": """<p>Digite palavras livres ou use operadores (combináveis):</p><pre>
from:financeiro@empresa.com     to:joao
subject:relatório               body:"texto exato"
has:attachment                  attachment:pdf
after:2026-01-01                before:2026-12-31
format:pst                      folder:Caixa
tag:auditoria                   is:favorite   is:analyzed
msgid:abc@host                  size>1MB      -from:noreply
</pre><p>Use aspas para frases. O prefixo <b>-</b> exclui resultados.</p>""",
    "Atalhos": """<table cellpadding=3>
<tr><td>Ctrl+O</td><td>Abrir arquivo</td></tr><tr><td>Ctrl+Shift+O</td><td>Abrir diretório</td></tr>
<tr><td>Ctrl+F</td><td>Pesquisar</td></tr><tr><td>Ctrl+Shift+F</td><td>Pesquisa avançada</td></tr>
<tr><td>Ctrl+E</td><td>Exportar</td></tr><tr><td>Ctrl+P</td><td>Imprimir</td></tr>
<tr><td>Ctrl+W</td><td>Fechar origem atual</td></tr><tr><td>Ctrl+Tab</td><td>Alternar origem</td></tr>
<tr><td>Ctrl+D</td><td>Favoritar mensagem</td></tr><tr><td>Ctrl + / Ctrl - / Ctrl+0</td><td>Zoom</td></tr>
<tr><td>F1</td><td>Ajuda</td></tr><tr><td>F5</td><td>Atualizar</td></tr><tr><td>Esc</td><td>Cancelar tarefa</td></tr></table>""",
    "Anexos e exportação": """<p>Clique com o botão direito em um anexo para salvá-lo. Anexos nunca são executados.
Arquivos potencialmente perigosos são marcados com ⚠. A <b>Central de anexos</b> lista todos os anexos indexados.</p>
<p>Exportação: EML, PDF, HTML, TXT, MBOX, CSV e JSON. Um relatório JSON com a matriz de compatibilidade é gravado no destino.</p>""",
    "Solução de problemas": """<ul><li><b>Formato não reconhecido</b>: o MailScope detecta o formato pelo conteúdo; o arquivo pode estar corrompido.</li>
<li><b>PST protegido/criptografado</b>: não há quebra de senha; arquivos com criptografia forte não são suportados.</li>
<li><b>Imagens não aparecem</b>: imagens externas são bloqueadas por privacidade.</li>
<li><b>Indexação parcial</b>: itens ilegíveis são ignorados e relatados; veja a Central de processamento.</li>
<li>Os logs ficam no diretório de dados e não contêm corpo, destinatários ou anexos.</li></ul>""",
}


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Ajuda do MailScope")
        self.resize(720, 480)
        v = QVBoxLayout(self)
        tabs = QTabWidget()
        for title, content in HELP.items():
            b = QTextBrowser()
            b.setOpenLinks(False)
            b.setHtml(content)
            tabs.addTab(b, title)
        v.addWidget(tabs)


class TableDialog(QDialog):
    """Generic result table with optional action buttons."""

    activated = Signal(int)

    def __init__(self, title: str, headers: list[str], rows: list[list], parent=None, info: str = "", ids: list | None = None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(820, 480)
        v = QVBoxLayout(self)
        if info:
            v.addWidget(QLabel(info, wordWrap=True, objectName="muted"))
        self.table = QTableWidget(len(rows), len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().hide()
        self.table.setSortingEnabled(False)
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                it = QTableWidgetItem("" if val is None else str(val))
                if ids:
                    it.setData(Qt.UserRole, ids[i])
                self.table.setItem(i, j, it)
        self.table.setSortingEnabled(True)
        self.table.resizeColumnsToContents()
        self.table.itemDoubleClicked.connect(lambda it: it.data(Qt.UserRole) and self.activated.emit(int(it.data(Qt.UserRole))))
        v.addWidget(self.table)
        self._headers = headers
        self.buttons = QHBoxLayout()
        btn_csv = QPushButton("Exportar CSV…")
        btn_json = QPushButton("Exportar JSON…")
        btn_csv.clicked.connect(lambda: self._export("csv"))
        btn_json.clicked.connect(lambda: self._export("json"))
        self.buttons.addWidget(btn_csv)
        self.buttons.addWidget(btn_json)
        self.buttons.addStretch(1)
        close = QPushButton("Fechar")
        close.clicked.connect(self.accept)
        self.buttons.addWidget(close)
        v.addLayout(self.buttons)

    def _export(self, fmt: str) -> None:
        import csv
        import io
        import json

        filt = "CSV (*.csv)" if fmt == "csv" else "JSON (*.json)"
        path, _ = QFileDialog.getSaveFileName(self, f"Exportar {fmt.upper()}", settings().value("export/dir", ""), filt)
        if not path:
            return
        rows = []
        for r in range(self.table.rowCount()):
            rows.append({self._headers[c]: (self.table.item(r, c).text() if self.table.item(r, c) else "")
                         for c in range(self.table.columnCount())})
        try:
            if fmt == "csv":
                buf = io.StringIO()
                w = csv.DictWriter(buf, fieldnames=self._headers, delimiter=";")
                w.writeheader()
                w.writerows(rows)
                Path(path).write_bytes(buf.getvalue().encode("utf-8-sig"))
            else:
                Path(path).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as exc:
            QMessageBox.warning(self, "Erro ao exportar", str(exc))
        else:
            QMessageBox.information(self, "Exportação concluída", f"Resultado salvo em:\n{path}")

    def selected_ids(self) -> list[int]:
        return sorted({int(self.table.item(i.row(), 0).data(Qt.UserRole)) for i in self.table.selectedIndexes()
                       if self.table.item(i.row(), 0).data(Qt.UserRole)})


class ProcessingCenter(QWidget):
    cancelRequested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Tarefa", "Estado", "Progresso", "Detalhes"])
        self.tree.setRootIsDecorated(False)
        self.tree.header().setSectionResizeMode(3, QHeaderView.Stretch)
        v.addWidget(self.tree)
        row = QHBoxLayout()
        self.cancel_btn = QPushButton("Cancelar selecionada")
        self.clear_btn = QPushButton("Limpar concluídas")
        row.addWidget(self.cancel_btn)
        row.addWidget(self.clear_btn)
        row.addStretch(1)
        v.addLayout(row)
        self.items: dict[int, QTreeWidgetItem] = {}
        self.cancel_btn.clicked.connect(self._cancel)
        self.clear_btn.clicked.connect(self._clear)

    def add(self, job_id: int, title: str) -> None:
        it = QTreeWidgetItem([title, "Em andamento", "…", datetime.now().strftime("%H:%M:%S")])
        it.setData(0, Qt.UserRole, job_id)
        self.tree.insertTopLevelItem(0, it)
        self.items[job_id] = it

    def progress(self, job_id: int, done: int, total: int) -> None:
        it = self.items.get(job_id)
        if it:
            it.setText(2, f"{done}/{total} ({done * 100 // max(total, 1)}%)" if total > 0 else f"{done}")

    def finish(self, job_id: int, state: str, detail: str = "") -> None:
        it = self.items.get(job_id)
        if it:
            it.setText(1, state)
            if detail:
                it.setText(3, detail)
                it.setToolTip(3, detail)

    def _cancel(self) -> None:
        it = self.tree.currentItem()
        if it and it.text(1) == "Em andamento":
            self.cancelRequested.emit(int(it.data(0, Qt.UserRole)))

    def _clear(self) -> None:
        for i in reversed(range(self.tree.topLevelItemCount())):
            if self.tree.topLevelItem(i).text(1) != "Em andamento":
                jid = self.tree.topLevelItem(i).data(0, Qt.UserRole)
                self.items.pop(int(jid), None)
                self.tree.takeTopLevelItem(i)


def attachments_rows(
    db, source_id: int | None, text: str, only_duplicates: bool = False
) -> tuple[list[list], list[int], list[int]]:
    where, params = ["1"], []
    if source_id:
        where.append("m.source_id=?")
        params.append(source_id)
    if text:
        where.append("(a.filename LIKE ? OR a.mime LIKE ?)")
        params += [f"%{text}%", f"%{text}%"]
    raw = db.conn.execute(
        "SELECT a.filename, a.mime, a.size, m.subject, m.date_ts, s.display_name, m.id, a.idx FROM attachments a "
        "JOIN messages m ON m.id=a.message_id JOIN sources s ON s.id=m.source_id "
        f"WHERE {' AND '.join(where)} ORDER BY m.date_ts DESC LIMIT 20000", params).fetchall()
    counts: dict[tuple[str, int], int] = {}
    for r in raw:
        key = ((r[0] or "").lower(), r[2] if r[2] is not None else -1)
        counts[key] = counts.get(key, 0) + 1
    out_rows, out_ids, out_idxs = [], [], []
    for r in raw:
        key = ((r[0] or "").lower(), r[2] if r[2] is not None else -1)
        n = counts[key]
        if only_duplicates and n < 2:
            continue
        dup_label = f"{n}× (duplicado)" if n > 1 else "1"
        out_rows.append([
            r[0], r[1], human_size(r[2]), dup_label, r[3] or "(sem assunto)",
            datetime.fromtimestamp(r[4]).strftime("%d/%m/%Y") if r[4] else "—", r[5],
        ])
        out_ids.append(r[6])
        out_idxs.append(r[7])
    return out_rows, out_ids, out_idxs
