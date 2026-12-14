"""Outlook MSG (CFB / MS-OXMSG) reader using ``extract-msg`` (GPL-3.0, see THIRD_PARTY_NOTICES)."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

from mailscope.domain.contracts import ReaderFactory, SourceReader
from mailscope.domain.exceptions import (
    CorruptedFileError,
    DependencyMissingError,
    ProtectedFileError,
    SecurityLimitExceeded,
)
from mailscope.domain.models import EmailAddress, EmailAttachment, EmailMessage, ItemKind, SourceFormat
from mailscope.infrastructure.parsers.eml import decode_str, parse_addresses
from mailscope.infrastructure.security.limits import LIMITS

log = logging.getLogger(__name__)
CFB_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

_KIND_BY_CLASS = {
    "ipm.note": ItemKind.MESSAGE,
    "ipm.contact": ItemKind.CONTACT,
    "ipm.appointment": ItemKind.APPOINTMENT,
    "ipm.schedule": ItemKind.APPOINTMENT,
    "ipm.task": ItemKind.TASK,
    "ipm.stickynote": ItemKind.NOTE,
}


def _kind(message_class: str | None) -> ItemKind:
    mc = (message_class or "").lower()
    for prefix, kind in _KIND_BY_CLASS.items():
        if mc.startswith(prefix):
            return kind
    return ItemKind.MESSAGE if not mc else ItemKind.OTHER


def _txt(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, bytes):
        for cs in ("utf-8", "windows-1252", "latin-1"):
            try:
                return v.decode(cs).rstrip("\x00")
            except UnicodeDecodeError:
                continue
    return str(v).rstrip("\x00")


def _safe(obj, attr, default=None):
    try:
        return getattr(obj, attr)
    except Exception as exc:  # noqa: BLE001 - library raises on malformed properties
        log.debug("MSG property %s unavailable: %s", attr, type(exc).__name__)
        return default


def msg_to_email(msg, ref: str = "", depth: int = 0) -> EmailMessage:
    if depth > LIMITS.max_nesting_depth:
        raise SecurityLimitExceeded("Profundidade máxima de MSG aninhado excedida.")
    m = EmailMessage(original_format=SourceFormat.MSG, source_ref=ref)
    mclass = _txt(_safe(msg, "classType"))
    m.kind = _kind(mclass)
    if m.kind is not ItemKind.MESSAGE:
        m.warn("item-kind", f"Item do tipo '{mclass}': compatibilidade parcial (exibição genérica).")
    m.subject = _txt(_safe(msg, "subject"))
    header = _safe(msg, "header")
    if header is not None:
        try:
            m.headers = [(k, decode_str(v) or "") for k, v in header.items()]
            m.raw_headers = "".join(f"{k}: {v}\n" for k, v in header.items())
            m.message_id = (header.get("Message-ID") or "").strip() or None
            m.in_reply_to = (header.get("In-Reply-To") or "").strip() or None
            m.references = (header.get("References") or "").split()
        except Exception:  # noqa: BLE001
            m.warn("headers", "Cabeçalhos de transporte não interpretáveis.")
    if not m.message_id:
        m.message_id = _txt(_safe(msg, "messageId"))

    # Sender: prefer SMTP address; never invent one for Exchange (X.500) senders.
    sender_raw = _txt(_safe(msg, "sender"))
    parsed = parse_addresses([sender_raw]) if sender_raw else []
    sender = parsed[0] if parsed else None
    if sender and sender.address.upper().startswith("/O="):
        m.warn("exchange-sender", "Remetente Exchange interno sem SMTP disponível.")
        sender = EmailAddress(name=sender.name, address="")
    m.sender = sender

    to, cc, bcc = [], [], []
    recips = _safe(msg, "recipients", []) or []
    for r in recips:
        addr = EmailAddress(name=_txt(_safe(r, "name")) or "", address=_txt(_safe(r, "email")) or "")
        if addr.address.upper().startswith("/O="):
            smtp = _txt(_safe(r, "smtpAddress"))
            addr.address = smtp or ""
        rtype = int(_safe(r, "type", 1) or 1)
        (cc if rtype == 2 else bcc if rtype == 3 else to).append(addr)
    if not recips:
        to = parse_addresses([_txt(_safe(msg, "to")) or ""])
        cc = parse_addresses([_txt(_safe(msg, "cc")) or ""])
    m.to, m.cc, m.bcc = to, cc, bcc

    date = _safe(msg, "date")
    if isinstance(date, datetime):
        m.date_sent = date
    recv = _safe(msg, "receivedTime")
    if isinstance(recv, datetime):
        m.date_received = recv
    m.body_text = _txt(_safe(msg, "body"))
    html = _safe(msg, "htmlBody")
    m.body_html = _txt(html) if html else None
    rtf = _safe(msg, "rtfBody")
    if isinstance(rtf, bytes):
        m.body_rtf = rtf
    m.importance = _txt(_safe(msg, "importance"))
    m.priority = _txt(_safe(msg, "priority"))
    read = _safe(msg, "isRead")
    m.read_status = bool(read) if read is not None else None
    cats = _safe(msg, "categories")
    if cats:
        m.categories = [str(c) for c in cats]
    m.conversation_topic = _txt(_safe(msg, "conversationTopic"))
    m.mapi_properties = {"MessageClass": str(mclass)} if mclass else None

    for i, a in enumerate(_safe(msg, "attachments", []) or []):
        if i >= LIMITS.max_attachments_per_message:
            m.warn("limit", "Limite de anexos atingido.")
            break
        name = _txt(_safe(a, "longFilename")) or _txt(_safe(a, "shortFilename")) or f"anexo-{i + 1}"
        data = _safe(a, "data")
        cid_raw = _txt(_safe(a, "cid")) or _txt(_safe(a, "contentId")) or None
        mime_raw = (_txt(_safe(a, "mimetype")) or "application/octet-stream").strip()
        att = EmailAttachment(filename=name.strip(), mime_type=mime_raw or "application/octet-stream",
                              content_id=cid_raw.strip().strip("<>") if cid_raw else None)
        if att.content_id:
            att.inline = True
        if isinstance(data, bytes):
            att.size = len(data)
            att.loader = lambda b=data: b
        elif data is not None and hasattr(data, "classType"):  # embedded MSG
            att.mime_type = "application/vnd.ms-outlook"
            if not att.filename.lower().endswith(".msg"):
                att.filename += ".msg"
            try:
                att.embedded_message = msg_to_email(data, depth=depth + 1)
                att.embedded_message.original_format = SourceFormat.MSG
            except SecurityLimitExceeded as exc:
                m.warn("limit", str(exc))

            def _export(d=data):
                import io

                buf = io.BytesIO()
                try:
                    d.export(buf)
                    return buf.getvalue()
                except Exception as exc:  # noqa: BLE001
                    from mailscope.domain.exceptions import AttachmentUnavailableError

                    raise AttachmentUnavailableError(f"Não foi possível extrair o MSG aninhado: {exc}") from exc

            att.loader = _export
        else:
            m.warn("attachment", f"Anexo '{name}' sem dados acessíveis (tipo não suportado).")
        m.attachments.append(att)
    return m


class _MsgReader(SourceReader):
    format = SourceFormat.MSG

    def iter_messages(self, cancel=None, progress=None) -> Iterator[EmailMessage]:
        yield self.get_message("")

    def get_message(self, ref: str) -> EmailMessage:
        try:
            import extract_msg
        except ImportError as exc:  # pragma: no cover
            raise DependencyMissingError("extract-msg") from exc
        try:
            msg = extract_msg.openMsg(str(self.path), strict=False, delayAttachments=False)
        except Exception as exc:  # noqa: BLE001
            text = str(exc).lower()
            if "encrypt" in text or "protected" in text:
                raise ProtectedFileError(str(exc)) from exc
            raise CorruptedFileError(f"MSG não interpretável: {exc}") from exc
        try:
            m = msg_to_email(msg, ref=ref)
            m.size = self.path.stat().st_size
            p = self.path
            m.raw_loader = lambda: p.read_bytes()
            return m
        finally:
            try:
                msg.close()
            except Exception:  # noqa: BLE001
                pass


class MsgFactory(ReaderFactory):
    format = SourceFormat.MSG
    extensions = (".msg", ".oft")
    label = "Mensagem Outlook MSG"

    def probe(self, path: Path, head: bytes) -> float:
        if head[:8] != CFB_SIGNATURE:
            return 0.0
        # CFB is also used by .doc/.xls; MSG streams use the __substg1.0_ naming.
        try:
            import olefile

            with olefile.OleFileIO(str(path)) as ole:
                names = ["/".join(e) for e in ole.listdir()]
                if any(n.startswith("__substg1.0_") or n.startswith("__properties") for n in names):
                    return 0.95
                return 0.05
        except Exception:  # noqa: BLE001
            return 0.3

    def open(self, path: Path) -> SourceReader:
        return _MsgReader(path)

    def available(self) -> tuple[bool, str]:
        try:
            import extract_msg  # noqa: F401
        except ImportError:
            return False, "extract-msg não instalado"
        return True, ""
