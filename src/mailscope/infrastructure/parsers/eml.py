"""EML (RFC 5322 / MIME) parser built on the standard library ``email`` package."""

from __future__ import annotations

import email
import email.policy
import email.utils
from collections.abc import Iterator
from datetime import datetime
from email.header import decode_header, make_header
from email.message import Message
from pathlib import Path

from mailscope.domain.contracts import CancelToken, ProgressCallback, ReaderFactory, SourceReader
from mailscope.domain.exceptions import InvalidFileError, SecurityLimitExceeded, SourceNotFoundError
from mailscope.domain.models import (
    EmailAddress,
    EmailAttachment,
    EmailMessage,
    MimeNode,
    SourceFormat,
)
from mailscope.infrastructure.security.limits import LIMITS

_HEADER_NAMES = (b"from:", b"to:", b"subject:", b"date:", b"message-id:", b"received:",
                 b"mime-version:", b"return-path:", b"delivered-to:", b"x-", b"content-type:")


def decode_str(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        return str(make_header(decode_header(str(value))))
    except Exception:  # noqa: BLE001
        return str(value)


def parse_addresses(values: list[str]) -> list[EmailAddress]:
    out = []
    for name, addr in email.utils.getaddresses([decode_str(v) or "" for v in values]):
        if name or addr:
            out.append(EmailAddress(name=name.strip(), address=addr.strip()))
    return out


def parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        return None


def _decode_payload(part: Message) -> str:
    payload = part.get_payload(decode=True) or b""
    charsets = [part.get_content_charset(), "utf-8", "windows-1252", "latin-1"]
    for cs in charsets:
        if not cs:
            continue
        try:
            return payload.decode(cs)
        except (LookupError, UnicodeDecodeError):
            continue
    return payload.decode("utf-8", "replace")


def _mime_tree(part: Message, depth: int = 0) -> MimeNode:
    node = MimeNode(
        content_type=part.get_content_type(),
        filename=decode_str(part.get_filename()),
        charset=part.get_content_charset(),
        encoding=part.get("Content-Transfer-Encoding"),
    )
    if part.is_multipart() and depth < LIMITS.max_nesting_depth * 4:
        payload = part.get_payload()
        if isinstance(payload, list):
            node.children = [_mime_tree(p, depth + 1) for p in payload]
    else:
        raw = part.get_payload()
        node.size = len(raw) if isinstance(raw, (str, bytes)) else None
    return node


def message_from_email(msg: Message, fmt: SourceFormat, ref: str = "", depth: int = 0,
                       raw: bytes | None = None) -> EmailMessage:
    """Normalize a stdlib ``email.message.Message`` into ``EmailMessage``."""
    if depth > LIMITS.max_nesting_depth:
        raise SecurityLimitExceeded("Profundidade máxima de mensagens aninhadas excedida.")
    m = EmailMessage(original_format=fmt, source_ref=ref)
    m.headers = [(k, decode_str(v) or "") for k, v in msg.items()]
    m.raw_headers = "".join(f"{k}: {v}\n" for k, v in msg.items())
    m.subject = decode_str(msg.get("Subject"))
    froms = parse_addresses(msg.get_all("From", []))
    m.sender = froms[0] if froms else None
    m.to = parse_addresses(msg.get_all("To", []))
    m.cc = parse_addresses(msg.get_all("Cc", []))
    bcc = msg.get_all("Bcc")
    m.bcc = parse_addresses(bcc) if bcc else []
    m.reply_to = parse_addresses(msg.get_all("Reply-To", []))
    m.message_id = (msg.get("Message-ID") or "").strip() or None
    m.in_reply_to = (msg.get("In-Reply-To") or "").strip() or None
    m.references = (msg.get("References") or "").split()
    m.date_sent = parse_date(msg.get("Date"))
    if m.date_sent is None and msg.get("Date"):
        m.warn("date", f"Data não interpretável: {msg.get('Date')!r}")
    received = msg.get_all("Received", [])
    if received:
        m.date_received = parse_date(received[0].rsplit(";", 1)[-1].strip())
    m.priority = msg.get("X-Priority")
    m.importance = msg.get("Importance")
    cats = msg.get("Keywords") or msg.get("X-Categories")
    if cats:
        m.categories = [c.strip() for c in cats.split(",") if c.strip()]
    m.mime_tree = _mime_tree(msg)
    if raw is not None:
        m.size = len(raw)
        m.raw_loader = lambda r=raw: r
    for d in getattr(msg, "defects", []) or []:
        m.warn("mime-defect", type(d).__name__)

    text_parts: list[str] = []
    html_parts: list[str] = []
    count = 0

    def _collect(part: Message) -> None:
        nonlocal count
        ctype = part.get_content_type()
        if ctype == "message/rfc822":
            count += 1
            if count > LIMITS.max_attachments_per_message:
                m.warn("limit", "Quantidade de anexos excede o limite; anexos restantes ignorados.")
                return
            filename = decode_str(part.get_filename())
            inner = part.get_payload()
            inner_msg = inner[0] if isinstance(inner, list) and inner else (inner if isinstance(inner, Message) else None)
            raw_inner = inner_msg.as_bytes() if inner_msg is not None else b""
            att = EmailAttachment(
                filename=filename or f"{decode_str(inner_msg.get('Subject')) if inner_msg else 'mensagem'}.eml",
                size=len(raw_inner), mime_type=ctype, loader=lambda b=raw_inner: b,
            )
            if inner_msg is not None:
                try:
                    att.embedded_message = message_from_email(inner_msg, fmt, depth=depth + 1, raw=raw_inner)
                except SecurityLimitExceeded as exc:
                    m.warn("limit", str(exc))
            m.attachments.append(att)
            return
        if part.is_multipart():
            payload = part.get_payload()
            if isinstance(payload, list):
                for sub in payload:
                    if isinstance(sub, Message):
                        _collect(sub)
            return
        disp = (part.get("Content-Disposition") or "").split(";")[0].strip().lower()
        filename = decode_str(part.get_filename())
        cid = (part.get("Content-ID") or "").strip().strip("<>") or None
        is_body = disp != "attachment" and not filename and ctype in ("text/plain", "text/html")
        if is_body:
            (text_parts if ctype == "text/plain" else html_parts).append(_decode_payload(part))
            return
        count += 1
        if count > LIMITS.max_attachments_per_message:
            m.warn("limit", "Quantidade de anexos excede o limite; anexos restantes ignorados.")
            return
        data = part.get_payload(decode=True) or b""
        if not filename:
            ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/gif": ".gif",
                   "text/calendar": ".ics", "application/pdf": ".pdf"}.get(ctype, ".bin")
            filename = f"{'inline' if cid else 'anexo'}-{count}{ext}"
        m.attachments.append(EmailAttachment(
            filename=filename, size=len(data), mime_type=ctype, content_id=cid,
            inline=disp == "inline" or (cid is not None and disp != "attachment"),
            loader=lambda b=data: b,
        ))

    _collect(msg)
    m.body_text = "\n".join(text_parts) if text_parts else None
    m.body_html = "\n".join(html_parts) if html_parts else None
    return m


def parse_eml_bytes(raw: bytes, fmt: SourceFormat = SourceFormat.EML, ref: str = "") -> EmailMessage:
    if len(raw) > LIMITS.max_eml_size:
        raise SecurityLimitExceeded("Mensagem maior que o limite permitido.")
    msg = email.message_from_bytes(raw, policy=email.policy.compat32)
    return message_from_email(msg, fmt, ref=ref, raw=raw)


def looks_like_rfc822(head: bytes) -> bool:
    sample = head[:4096].lstrip().lower()
    if not sample:
        return False
    hits = sum(1 for h in _HEADER_NAMES if sample.startswith(h) or b"\n" + h in sample)
    return hits >= 2


class _EmlReader(SourceReader):
    format = SourceFormat.EML

    def iter_messages(self, cancel: CancelToken | None = None,
                      progress: ProgressCallback | None = None) -> Iterator[EmailMessage]:
        yield self.get_message("")
        if progress:
            progress(1, 1)

    def get_message(self, ref: str) -> EmailMessage:
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError as exc:
            raise SourceNotFoundError(str(self.path)) from exc
        if not raw.strip():
            raise InvalidFileError("Arquivo EML vazio.")
        return parse_eml_bytes(raw, ref=ref)


class EmlFactory(ReaderFactory):
    format = SourceFormat.EML
    extensions = (".eml", ".mht", ".mhtml")
    label = "Mensagem EML"

    def probe(self, path: Path, head: bytes) -> float:
        if head.startswith(b"From ") and path.suffix.lower() != ".eml":
            return 0.2  # more likely mbox
        return 0.8 if looks_like_rfc822(head) else 0.0

    def open(self, path: Path) -> SourceReader:
        return _EmlReader(path)
