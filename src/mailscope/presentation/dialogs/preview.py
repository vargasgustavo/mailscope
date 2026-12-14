"""Safe, read-only attachment preview dialog (RF-006, section 21).

Only explicitly whitelisted passive formats (raster images and plain UTF-8/Latin-1 text)
are previewed in memory. Executables, scripts, archives, HTML and Office documents are
never executed or rendered dynamically.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QScrollArea,
    QVBoxLayout,
)

from mailscope.domain.models import EmailAttachment
from mailscope.infrastructure.security.paths import is_dangerous

SAFE_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}
SAFE_IMAGE_MIMES = {"image/png", "image/jpeg", "image/gif", "image/bmp", "image/webp"}
SAFE_TEXT_EXTS = {".txt", ".csv", ".json", ".xml", ".md", ".log", ".ini", ".cfg", ".yaml", ".yml", ".tsv"}
SAFE_TEXT_MIMES = {"text/plain", "text/csv", "application/json", "text/xml", "application/xml", "text/markdown"}

MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_TEXT_BYTES = 256 * 1024


def preview_kind(att: EmailAttachment) -> str | None:
    """Return 'image', 'text', or None if the attachment is not safe to preview."""
    if is_dangerous(att.filename):
        return None
    ext = Path(att.filename).suffix.lower()
    mime = (att.mime_type or "").lower().split(";")[0].strip()
    if ext in SAFE_IMAGE_EXTS or mime in SAFE_IMAGE_MIMES:
        return "image"
    if ext in SAFE_TEXT_EXTS or mime in SAFE_TEXT_MIMES:
        return "text"
    return None


class AttachmentPreviewDialog(QDialog):
    def __init__(self, att: EmailAttachment, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Pré-visualização — {att.filename}")
        self.resize(760, 560)
        lay = QVBoxLayout(self)

        kind = preview_kind(att)
        if kind is None:
            lay.addWidget(QLabel(
                f"A pré-visualização não está disponível para '{att.filename}' ({att.mime_type}).\n"
                "Por segurança, apenas imagens comuns e arquivos de texto simples são exibidos internamente.\n"
                "Use “Salvar…” se desejar extrair o arquivo sem executá-lo.",
                wordWrap=True,
            ))
        else:
            try:
                data = att.read()
            except Exception as exc:  # noqa: BLE001
                lay.addWidget(QLabel(f"Não foi possível ler o anexo: {exc}", wordWrap=True))
            else:
                if kind == "image":
                    if len(data) > MAX_IMAGE_BYTES:
                        lay.addWidget(QLabel("Imagem grande demais para pré-visualização segura (limite: 20 MB)."))
                    else:
                        img = QImage.fromData(QByteArray(data))
                        if img.isNull():
                            lay.addWidget(QLabel("Não foi possível decodificar a imagem."))
                        else:
                            info = QLabel(f"{att.filename} · {img.width()}×{img.height()} px · {len(data):,} bytes",
                                          objectName="muted")
                            lay.addWidget(info)
                            scroll = QScrollArea()
                            scroll.setWidgetResizable(True)
                            lbl = QLabel(alignment=Qt.AlignCenter)
                            pix = QPixmap.fromImage(img)
                            if pix.width() > 1400 or pix.height() > 1000:
                                pix = pix.scaled(1400, 1000, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                            lbl.setPixmap(pix)
                            scroll.setWidget(lbl)
                            lay.addWidget(scroll, 1)
                elif kind == "text":
                    truncated = len(data) > MAX_TEXT_BYTES
                    sample = data[:MAX_TEXT_BYTES]
                    text = None
                    for cs in ("utf-8", "windows-1252", "latin-1"):
                        try:
                            text = sample.decode(cs)
                            break
                        except UnicodeDecodeError:
                            continue
                    if truncated:
                        lay.addWidget(QLabel(
                            f"Exibindo apenas os primeiros {MAX_TEXT_BYTES // 1024} KB de {len(data):,} bytes.",
                            objectName="banner",
                        ))
                    edit = QPlainTextEdit(readOnly=True)
                    edit.setPlainText(text or "")
                    edit.setStyleSheet("font-family: Consolas, monospace;")
                    lay.addWidget(edit, 1)

        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        bb.accepted.connect(self.accept)
        lay.addWidget(bb)
