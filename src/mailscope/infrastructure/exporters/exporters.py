"""Converters / exporters (RF-007, RF-008). All writes go to new files only."""

from __future__ import annotations

import csv
import html
import io
import json
import time
from collections.abc import Iterable
from email.message import EmailMessage as MimeMessage
from email.policy import SMTP
from email.utils import format_datetime, formataddr
from pathlib import Path

from mailscope.domain.models import EmailAddress, EmailMessage, SourceFormat
from mailscope.infrastructure.security.paths import safe_join, sanitize_filename, unique_path, write_new_file
from mailscope.infrastructure.security.sanitizer import sanitize_html, text_to_html

# Compatibility matrix shown in the export dialog (RF-007).
COMPATIBILITY = {
    "eml": {"Cabeçalhos": "Sim (original quando EML/MBOX; reconstruídos nos demais)", "Corpo": "Sim",
            "Anexos": "Sim", "Metadados MAPI": "Não", "Hierarquia": "Opcional (pastas)", "Formatação": "Sim"},
    "mbox": {"Cabeçalhos": "Sim", "Corpo": "Sim", "Anexos": "Sim", "Metadados MAPI": "Não",
             "Hierarquia": "Não (arquivo único)", "Formatação": "Sim"},
    "html": {"Cabeçalhos": "Principais", "Corpo": "Sim (sanitizado)", "Anexos": "Somente lista",
             "Metadados MAPI": "Não", "Hierarquia": "Opcional", "Formatação": "Parcial"},
    "txt": {"Cabeçalhos": "Principais", "Corpo": "Texto simples", "Anexos": "Somente lista",
            "Metadados MAPI": "Não", "Hierarquia": "Opcional", "Formatação": "Não"},
    "pdf": {"Cabeçalhos": "Principais", "Corpo": "Representação visual", "Anexos": "Somente lista",
            "Metadados MAPI": "Não", "Hierarquia": "Opcional", "Formatação": "Parcial"},
    "csv": {"Cabeçalhos": "Campos-chave", "Corpo": "Não", "Anexos": "Contagem/nomes",
            "Metadados MAPI": "Não", "Hierarquia": "Caminho da pasta", "Formatação": "Não"},
    "json": {"Cabeçalhos": "Todos disponíveis", "Corpo": "Não", "Anexos": "Lista com tamanho/tipo",
             "Metadados MAPI": "Parcial", "Hierarquia": "Caminho da pasta", "Formatação": "Não"},
}


def _addr(a: EmailAddress) -> str:
    return formataddr((a.name, a.address)) if a.address else a.name


def to_mime_bytes(m: EmailMessage) -> bytes:
    """Return RFC 5322 bytes. Original bytes are used when the source already is MIME."""
    if m.original_format in (SourceFormat.EML, SourceFormat.MBOX) and m.raw_loader is not None:
        return m.raw_loader()
    mm = MimeMessage(policy=SMTP)
    if m.subject:
        mm["Subject"] = m.subject.replace("\r", " ").replace("\n", " ")
    if m.sender:
        mm["From"] = _addr(m.sender)
    if m.to:
        mm["To"] = ", ".join(_addr(a) for a in m.to)
    if m.cc:
        mm["Cc"] = ", ".join(_addr(a) for a in m.cc)
    if m.date:
        mm["Date"] = format_datetime(m.date)
    if m.message_id:
        mm["Message-ID"] = m.message_id
    if m.in_reply_to:
        mm["In-Reply-To"] = m.in_reply_to
    if m.references:
        mm["References"] = " ".join(m.references)
    mm["X-MailScope-Converted-From"] = m.original_format.value
    text = m.body_text or ("" if m.body_html else "")
    mm.set_content(text or " ")
    if m.body_html:
        mm.add_alternative(m.body_html, subtype="html")
    for a in m.attachments:
        try:
            data = a.read()
        except Exception:  # noqa: BLE001
            continue
        maintype, _, subtype = (a.mime_type or "application/octet-stream").partition("/")
        if maintype in ("message", "multipart") or not subtype:
            maintype, subtype = "application", "octet-stream"
        mm.add_attachment(data, maintype=maintype, subtype=subtype, filename=a.filename,
                          cid=f"<{a.content_id}>" if a.content_id else None)
    return mm.as_bytes()


def header_block_html(m: EmailMessage) -> str:
    def row(k: str, v: str | None) -> str:
        return f"<tr><td style='color:#626A76;padding-right:12px;vertical-align:top'>{k}</td><td>{html.escape(v or '—')}</td></tr>" if v is not None else ""

    rows = [
        row("De", m.sender.display() if m.sender else None),
        row("Para", "; ".join(a.display() for a in m.to) or "—"),
        row("Cc", "; ".join(a.display() for a in m.cc)) if m.cc else "",
        row("Data", m.date.strftime("%d/%m/%Y %H:%M:%S %z") if m.date else "—"),
        row("Anexos", ", ".join(a.filename for a in m.attachments)) if m.attachments else "",
    ]
    subj = html.escape(m.subject or "(sem assunto)")
    return f"<h2 style='font-family:Segoe UI,sans-serif;margin:0 0 8px 0'>{subj}</h2><table style='font-family:Segoe UI,sans-serif;font-size:10pt;margin-bottom:12px'>{''.join(rows)}</table><hr>"


def to_html_document(m: EmailMessage, embed_note: bool = True) -> str:
    body = sanitize_html(m.body_html) if m.body_html else text_to_html(m.body_text or "")
    note = ("<p style='color:#626A76;font-size:8pt'>Representação visual gerada pelo MailScope; "
            "não é cópia integral do arquivo original. Recursos externos foram removidos.</p>") if embed_note else ""
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; img-src data: cid:; style-src 'unsafe-inline'\">"
            f"<title>{html.escape(m.subject or 'mensagem')}</title></head><body>"
            f"{header_block_html(m)}{body}{note}</body></html>")


def to_text(m: EmailMessage) -> str:
    lines = [
        f"Assunto: {m.subject or '(sem assunto)'}",
        f"De: {m.sender.display() if m.sender else '—'}",
        f"Para: {'; '.join(a.display() for a in m.to) or '—'}",
    ]
    if m.cc:
        lines.append(f"Cc: {'; '.join(a.display() for a in m.cc)}")
    lines.append(f"Data: {m.date.isoformat() if m.date else '—'}")
    if m.attachments:
        lines.append("Anexos: " + ", ".join(a.filename for a in m.attachments))
    lines += ["", m.best_text()]
    return "\n".join(lines)


def metadata_dict(m: EmailMessage) -> dict:
    def addrs(lst):
        return [{"name": a.name, "address": a.address} for a in lst] if lst is not None else None

    return {
        "format": m.original_format.value, "folder": m.folder_path, "kind": m.kind.value,
        "message_id": m.message_id, "subject": m.subject,
        "from": addrs([m.sender])[0] if m.sender else None, "to": addrs(m.to), "cc": addrs(m.cc),
        "bcc": addrs(m.bcc), "date_sent": m.date_sent.isoformat() if m.date_sent else None,
        "date_received": m.date_received.isoformat() if m.date_received else None,
        "importance": m.importance, "priority": m.priority, "categories": m.categories,
        "size": m.size, "content_hash": m.content_hash(),
        "attachments": [{"filename": a.filename, "size": a.size, "mime": a.mime_type} for a in m.attachments],
        "warnings": [w.message for w in m.warnings],
    }


def message_basename(m: EmailMessage, index: int) -> str:
    date = m.date.strftime("%Y%m%d-%H%M") if m.date else "sem-data"
    return sanitize_filename(f"{index:05d} {date} {(m.subject or 'sem assunto')[:80]}", default=f"{index:05d}")


class ExportReport:
    def __init__(self) -> None:
        self.written: list[Path] = []
        self.failures: list[tuple[str, str]] = []
        self.started = time.time()

    def summary(self) -> str:
        s = f"{len(self.written)} arquivo(s) gerado(s)"
        if self.failures:
            s += f", {len(self.failures)} falha(s)"
        return s


class Exporter:
    """Writes one file per message (eml/html/txt/pdf) or a single file (mbox/csv/json)."""

    SINGLE_FILE = {"mbox", "csv", "json"}

    def __init__(self, fmt: str, dest: Path, keep_folders: bool = True, pdf_renderer=None):
        self.fmt = fmt
        self.dest = dest
        self.keep_folders = keep_folders
        self.pdf_renderer = pdf_renderer  # callable(html:str, path:Path) provided by the UI (Qt)
        self.report = ExportReport()
        self._csv_rows: list[dict] = []
        self._json: list[dict] = []
        self._mbox = None
        self._n = 0

    def __enter__(self):
        self.dest.mkdir(parents=True, exist_ok=True)
        if self.fmt == "mbox":
            p = unique_path(self.dest / "exportacao.mbox")
            self._mbox = open(p, "xb")  # noqa: SIM115
            self.report.written.append(p)
        return self

    def add(self, m: EmailMessage) -> None:
        self._n += 1
        try:
            self._add(m)
        except Exception as exc:  # noqa: BLE001 - partial export, collect error
            self.report.failures.append((m.subject or "(sem assunto)", str(exc)))

    def _target_dir(self, m: EmailMessage) -> Path:
        if self.keep_folders and m.folder_path:
            d = safe_join(self.dest, *m.folder_path.split("/"))
            d.mkdir(parents=True, exist_ok=True)
            return d
        return self.dest

    def _add(self, m: EmailMessage) -> None:
        f = self.fmt
        if f == "csv":
            d = metadata_dict(m)
            self._csv_rows.append({
                "data": d["date_sent"] or d["date_received"] or "", "assunto": d["subject"] or "",
                "de": m.sender.display() if m.sender else "", "para": "; ".join(a.display() for a in m.to),
                "cc": "; ".join(a.display() for a in m.cc), "pasta": m.folder_path, "formato": d["format"],
                "message_id": d["message_id"] or "", "anexos": "; ".join(a.filename for a in m.attachments),
                "tamanho": d["size"] or "", "hash": d["content_hash"],
            })
            return
        if f == "json":
            self._json.append(metadata_dict(m))
            return
        if f == "mbox":
            raw = to_mime_bytes(m).replace(b"\r\n", b"\n")
            import re

            raw = re.sub(rb"^(>*From )", rb">\1", raw, flags=re.M)
            sender = (m.sender.address if m.sender and m.sender.address else "MAILER-DAEMON")
            stamp = (m.date or __import__("datetime").datetime.now()).strftime("%a %b %d %H:%M:%S %Y")
            self._mbox.write(f"From {sender} {stamp}\n".encode() + raw.rstrip(b"\n") + b"\n\n")
            return
        base = self._target_dir(m) / message_basename(m, self._n)
        if f == "eml":
            self.report.written.append(write_new_file(base.with_suffix(".eml"), to_mime_bytes(m)))
        elif f == "html":
            self.report.written.append(write_new_file(base.with_suffix(".html"), to_html_document(m).encode("utf-8")))
        elif f == "txt":
            self.report.written.append(write_new_file(base.with_suffix(".txt"), to_text(m).encode("utf-8")))
        elif f == "pdf":
            if self.pdf_renderer is None:
                raise RuntimeError("Renderizador PDF indisponível.")
            p = unique_path(base.with_suffix(".pdf"))
            self.pdf_renderer(to_html_document(m), p)
            self.report.written.append(p)
        else:
            raise ValueError(f"Formato de exportação desconhecido: {f}")

    def __exit__(self, *exc):
        if self._mbox:
            self._mbox.close()
        if self.fmt == "csv" and self._csv_rows:
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=list(self._csv_rows[0].keys()), delimiter=";")
            w.writeheader()
            w.writerows(self._csv_rows)
            self.report.written.append(write_new_file(self.dest / "metadados.csv", buf.getvalue().encode("utf-8-sig")))
        if self.fmt == "json":
            self.report.written.append(write_new_file(self.dest / "metadados.json",
                                                      json.dumps(self._json, ensure_ascii=False, indent=2).encode("utf-8")))
        report = {"formato": self.fmt, "arquivos": [str(p) for p in self.report.written],
                  "falhas": [{"mensagem": s, "erro": e} for s, e in self.report.failures],
                  "compatibilidade": COMPATIBILITY.get(self.fmt, {})}
        write_new_file(self.dest / "relatorio-exportacao.json", json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8"))
        return False


def extract_attachments(messages: Iterable[EmailMessage], dest: Path, keep_folders: bool = False,
                        only_names: set[str] | None = None) -> ExportReport:
    """Extract attachments to new files (never executed). Duplicate names get ' (n)'."""
    report = ExportReport()
    dest.mkdir(parents=True, exist_ok=True)
    for m in messages:
        target = safe_join(dest, *m.folder_path.split("/")) if keep_folders and m.folder_path else dest
        target.mkdir(parents=True, exist_ok=True)
        for a in m.attachments:
            if only_names is not None and a.filename not in only_names:
                continue
            try:
                p = write_new_file(target / sanitize_filename(a.filename), a.read())
                report.written.append(p)
            except Exception as exc:  # noqa: BLE001
                report.failures.append((a.filename, str(exc)))
    return report
