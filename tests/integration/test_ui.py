from PySide6.QtCore import Qt, QUrl

from mailscope.infrastructure.parsers.eml import parse_eml_bytes
from mailscope.presentation.widgets.message_view import MessageView, SafeBrowser


def test_safe_browser_blocks_local_and_remote(qtbot, samples):
    b = SafeBrowser()
    qtbot.addWidget(b)
    m = parse_eml_bytes(samples["eml"].read_bytes())
    b.set_resources(m.attachments)
    assert b.loadResource(2, QUrl("file:///C:/Windows/win.ini")) is None
    assert b.loadResource(2, QUrl("https://tracker.example/p.gif")) is None
    assert b.loadResource(2, QUrl("qrc:/x.png")) is None
    assert len(b.blocked_requests) == 3
    img = b.loadResource(2, QUrl("cid:logo1"))
    assert img is not None and not img.isNull()


def test_message_view_renders(qtbot, samples):
    v = MessageView()
    qtbot.addWidget(v)
    m = parse_eml_bytes(samples["eml"].read_bytes())
    v.show_message(m, highlight=["equipe"])
    assert v.subject.text() == m.subject
    assert "imagem" in v.banner.text()
    html = v.browser.toHtml()
    assert "alert" not in html and "tracker" not in html
    assert v.att_list.count() >= 2
    assert "SPF registrado: pass" in v.inspector.toPlainText()


def test_main_window_open_and_search(qtbot, samples, tmp_path, monkeypatch):
    from PySide6.QtCore import QSettings

    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "cfg"))
    from mailscope.application.services import Library
    from mailscope.presentation.windows.main_window import MainWindow

    lib = Library(db_path=tmp_path / "ui.db")
    w = MainWindow(lib)
    qtbot.addWidget(w)
    w.open_paths([samples["mbox"], samples["olm"]])
    qtbot.waitUntil(lambda: not w.jobs and w.model.total == 8, timeout=15000)
    w.search.setText("format:olm")
    w.run_search()
    assert w.model.total == 3
    w.table.selectRow(0)
    qtbot.waitUntil(lambda: w.view.message is not None, timeout=5000)
    assert w.view.message.original_format.value == "olm"
    w.search.setText("foo:bar")
    w.run_search()
    assert w.search.property("error") is True
    w.toggle_favorite()
    assert lib.db.conn.execute("SELECT COUNT(*) FROM bookmarks").fetchone()[0] == 1
    w.close()
    lib.close()
    _ = Qt


def test_pdf_export_and_preview_and_source_tab(qtbot, samples, tmp_path):
    from mailscope.domain.models import EmailAttachment
    from mailscope.infrastructure.exporters.exporters import Exporter
    from mailscope.presentation.dialogs.preview import AttachmentPreviewDialog, preview_kind
    from mailscope.presentation.themes import theme
    from mailscope.presentation.windows.main_window import render_pdf

    m = parse_eml_bytes(samples["eml"].read_bytes())
    png_bytes = next(a.read() for a in m.attachments if a.content_id == "logo1")
    # PDF export
    with Exporter("pdf", tmp_path / "pdf", pdf_renderer=render_pdf) as ex:
        ex.add(m)
    assert not ex.report.failures
    pdf_file = ex.report.written[0]
    assert pdf_file.exists() and pdf_file.read_bytes().startswith(b"%PDF-")

    # Safe preview whitelisting
    img_att = EmailAttachment("foto.png", len(png_bytes), "image/png", loader=lambda: png_bytes)
    txt_att = EmailAttachment("notas.txt", 5, "text/plain", loader=lambda: b"hello")
    exe_att = EmailAttachment("setup.exe", 4, "application/octet-stream", loader=lambda: b"MZ\x90\x00")
    html_att = EmailAttachment("page.html", 12, "text/html", loader=lambda: b"<script>1</script>")
    assert preview_kind(img_att) == "image"
    assert preview_kind(txt_att) == "text"
    assert preview_kind(exe_att) is None
    assert preview_kind(html_att) is None
    for a in (img_att, txt_att, exe_att):
        dlg = AttachmentPreviewDialog(a)
        qtbot.addWidget(dlg)

    # Raw source tab lazy load
    v = MessageView()
    qtbot.addWidget(v)
    v.show_message(m)
    v.tabs.setCurrentWidget(v.source_view)
    assert "Message-ID: <abc123@example.com>" in v.source_view.toPlainText()

    # Themes
    for mode in ("light", "dark"):
        t = theme.resolve(mode)
        assert t.primary in theme.stylesheet(t)


def test_v1_readiness_ico_link_policy_attachments_dups_and_threads(qtbot, samples, tmp_path, monkeypatch):
    import struct
    from pathlib import Path

    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QMessageBox

    from mailscope.application.services import Library
    from mailscope.main import _app_icon
    from mailscope.presentation.dialogs.dialogs import attachments_rows
    from mailscope.presentation.windows.main_window import MainWindow

    # 1. Valid multi-resolution Windows ICO resource
    ico_path = Path("src/mailscope/resources/icons/mailscope.ico")
    assert ico_path.exists()
    reserved, ico_type, count = struct.unpack("<HHH", ico_path.read_bytes()[:6])
    assert (reserved, ico_type) == (0, 1) and count >= 6
    assert not _app_icon().isNull()

    # 2. SafeBrowser link_policy == "block" blocks external https links without opening browser
    b = SafeBrowser()
    qtbot.addWidget(b)
    b.link_policy = "block"
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **kw: QMessageBox.Ok)
    b._on_link(QUrl("https://example.com/phish"))
    assert "https://example.com/phish" in b.blocked_requests

    # 3. Attachments Center duplicate detection + Conversations quick filter + Ctrl+C summary copy
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "cfg"))
    lib = Library(db_path=tmp_path / "v1.db")
    w = MainWindow(lib)
    qtbot.addWidget(w)
    w.open_paths([samples["mbox"]])
    qtbot.waitUntil(lambda: not w.jobs and w.model.total == 5, timeout=15000)

    all_rows, _, _ = attachments_rows(lib.db, None, "")
    dup_rows, dup_ids, dup_idxs = attachments_rows(lib.db, None, "", only_duplicates=True)
    assert len(all_rows) >= 5 and len(dup_rows) >= 5
    assert "duplicado" in dup_rows[0][3]
    assert dup_ids[0] > 0 and dup_idxs[0] >= 0

    w._set_quick_filter("threads")
    assert w.model.total == 5  # 5 distinct subjects in synthetic mbox
    w.table.selectRow(0)
    w.copy_selected_summary()
    assert "MBOX" in QApplication.clipboard().text()
    w.close()
    lib.close()
