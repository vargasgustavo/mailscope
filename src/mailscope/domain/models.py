"""Universal, format-independent e-mail model.

Fields set to ``None`` mean *unavailable in the original format*; empty strings or
empty lists mean *present but empty*. Never invent missing information.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class SourceFormat(StrEnum):
    EML = "eml"
    MSG = "msg"
    PST = "pst"
    OST = "ost"
    OLM = "olm"
    TNEF = "tnef"
    MBOX = "mbox"


class ItemKind(StrEnum):
    MESSAGE = "message"
    CONTACT = "contact"
    APPOINTMENT = "appointment"
    TASK = "task"
    NOTE = "note"
    OTHER = "other"


@dataclass(slots=True)
class EmailAddress:
    name: str = ""
    address: str = ""

    def display(self) -> str:
        if self.name and self.address and self.name != self.address:
            return f"{self.name} <{self.address}>"
        return self.name or self.address

    def __str__(self) -> str:  # pragma: no cover - convenience
        return self.display()


@dataclass(slots=True)
class ParseWarning:
    code: str
    message: str


@dataclass(slots=True)
class EmailAttachment:
    filename: str
    size: int | None = None
    mime_type: str = "application/octet-stream"
    content_id: str | None = None
    inline: bool = False
    loader: Callable[[], bytes] | None = field(default=None, repr=False)
    embedded_message: EmailMessage | None = field(default=None, repr=False)

    def read(self) -> bytes:
        if self.loader is None:
            from mailscope.domain.exceptions import AttachmentUnavailableError

            raise AttachmentUnavailableError(f"Conteúdo do anexo '{self.filename}' indisponível.")
        data = self.loader()
        if self.size is None:
            self.size = len(data)
        return data

    def sha256(self) -> str:
        return hashlib.sha256(self.read()).hexdigest()


@dataclass(slots=True)
class MimeNode:
    content_type: str
    filename: str | None = None
    size: int | None = None
    charset: str | None = None
    encoding: str | None = None
    children: list[MimeNode] = field(default_factory=list)


@dataclass(slots=True)
class EmailMessage:
    original_format: SourceFormat
    source_ref: str = ""  # reader-specific locator for re-reading on demand
    folder_path: str = ""
    kind: ItemKind = ItemKind.MESSAGE
    message_id: str | None = None
    in_reply_to: str | None = None
    references: list[str] = field(default_factory=list)
    conversation_topic: str | None = None
    subject: str | None = None
    sender: EmailAddress | None = None
    to: list[EmailAddress] = field(default_factory=list)
    cc: list[EmailAddress] = field(default_factory=list)
    bcc: list[EmailAddress] | None = None
    reply_to: list[EmailAddress] = field(default_factory=list)
    date_sent: datetime | None = None
    date_received: datetime | None = None
    body_text: str | None = None
    body_html: str | None = None
    body_rtf: bytes | None = field(default=None, repr=False)
    headers: list[tuple[str, str]] | None = None
    raw_headers: str | None = None
    priority: str | None = None
    importance: str | None = None
    read_status: bool | None = None
    categories: list[str] = field(default_factory=list)
    attachments: list[EmailAttachment] = field(default_factory=list)
    mime_tree: MimeNode | None = None
    mapi_properties: dict[str, str] | None = None
    size: int | None = None
    raw_loader: Callable[[], bytes] | None = field(default=None, repr=False)
    warnings: list[ParseWarning] = field(default_factory=list)

    # ---- convenience -------------------------------------------------
    @property
    def date(self) -> datetime | None:
        return self.date_sent or self.date_received

    def warn(self, code: str, message: str) -> None:
        self.warnings.append(ParseWarning(code, message))

    def best_text(self) -> str:
        if self.body_text:
            return self.body_text
        if self.body_html:
            from mailscope.infrastructure.security.sanitizer import html_to_text

            return html_to_text(self.body_html)
        return ""

    def header(self, name: str) -> list[str]:
        if not self.headers:
            return []
        lname = name.lower()
        return [v for k, v in self.headers if k.lower() == lname]

    def content_hash(self) -> str:
        """Normalized content hash, independent of source format (RF-010)."""
        h = hashlib.sha256()
        parts = [
            (self.message_id or "").strip().lower(),
            (self.subject or "").strip(),
            self.sender.address.lower() if self.sender else "",
            ",".join(sorted(a.address.lower() for a in self.to)),
            self.date.isoformat(timespec="seconds") if self.date else "",
            " ".join(self.best_text().split())[:20000],
        ]
        for p in parts:
            h.update(p.encode("utf-8", "replace"))
            h.update(b"\x00")
        return h.hexdigest()


@dataclass(slots=True)
class EmailFolder:
    path: str
    name: str
    item_count: int | None = None


@dataclass(slots=True)
class SourceInfo:
    path: str
    format: SourceFormat
    display_name: str
    size: int
    mtime: float
    detected_by: str = ""
    extension_mismatch: bool = False
    warnings: list[ParseWarning] = field(default_factory=list)
