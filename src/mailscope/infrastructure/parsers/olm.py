"""OLM (Outlook for Mac export) reader: ZIP/ZIP64 container + XML records.

Only message XML members are parsed (with ``defusedxml``); attachments are read
from the container on demand. ``source_ref`` = ``"<zip member>#<email index>"``.
"""

from __future__ import annotations

import logging
import re
import threading
import zipfile
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path, PurePosixPath

from mailscope.domain.contracts import CancelToken, ProgressCallback, ReaderFactory, SourceReader
from mailscope.domain.exceptions import (
    CorruptedFileError,
    DependencyMissingError,
    InvalidFileError,
    SecurityLimitExceeded,
)
from mailscope.domain.models import EmailAddress, EmailAttachment, EmailFolder, EmailMessage, SourceFormat
from mailscope.infrastructure.security.limits import LIMITS

log = logging.getLogger(__name__)
_MSG_DIR = "com.microsoft.__Messages"
_MSG_FILE = re.compile(r"message_\d+\.xml$", re.I)


def check_zip_member(info: zipfile.ZipInfo, max_size: int = LIMITS.max_zip_member_size) -> None:
    if info.file_size > max_size:
        raise SecurityLimitExceeded(f"Membro ZIP grande demais: {info.filename}")
    if info.compress_size and info.file_size / max(info.compress_size, 1) > LIMITS.max_zip_ratio and info.file_size > 10 * 1024 * 1024:
        raise SecurityLimitExceeded(f"Taxa de compressão suspeita (ZIP bomb): {info.filename}")
    p = PurePosixPath(info.filename.replace("\\", "/"))
    if p.is_absolute() or ".." in p.parts:
        raise SecurityLimitExceeded(f"Caminho interno inseguro: {info.filename}")


def _parse_dt(v: str | None) -> datetime | None:
    if not v:
        return None
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return None


def _addresses(el) -> list[EmailAddress]:
    out = []
    if el is None:
        return out
    for a in el.iter("emailAddress"):
        out.append(EmailAddress(name=a.get("OPFContactEmailAddressName", "") or "",
                                address=a.get("OPFContactEmailAddressAddress", "") or ""))
    return out


class _OlmReader(SourceReader):
    format = SourceFormat.OLM

    def __init__(self, path: Path):
        super().__init__(path)
        try:
            import defusedxml.ElementTree  # noqa: F401
        except ImportError as exc:  # pragma: no cover
            raise DependencyMissingError("defusedxml") from exc
        try:
            self._zip = zipfile.ZipFile(path, "r")
        except zipfile.BadZipFile as exc:
            raise CorruptedFileError(f"Container OLM inválido: {exc}") from exc
        self._lock = threading.RLock()
        infos = self._zip.infolist()
        if len(infos) > LIMITS.max_zip_members:
            raise SecurityLimitExceeded("Quantidade de itens no container excede o limite.")
        self._names = {i.filename: i for i in infos}
        self._message_members = sorted(n for n in self._names if _MSG_DIR in n and _MSG_FILE.search(n))
        if not self._message_members and not any("com.microsoft" in n for n in self._names):
            raise InvalidFileError("O ZIP não possui a estrutura de um arquivo OLM.")

    def close(self) -> None:
        with self._lock:
            self._zip.close()

    @staticmethod
    def _folder_of(member: str) -> str:
        parts = member.split("/")
        try:
            i = parts.index(_MSG_DIR)
        except ValueError:
            return ""
        account = parts[i - 1] if i >= 1 else ""
        folder = "/".join(parts[i + 1:-1])
        return f"{account}/{folder}" if account and account != "Accounts" else folder

    def folders(self) -> list[EmailFolder]:
        counts: dict[str, int] = {}
        for mbr in self._message_members:
            f = self._folder_of(mbr)
            counts[f] = counts.get(f, 0) + 1  # one XML ~ one message in common exports
        return [EmailFolder(path=f, name=f.rsplit("/", 1)[-1], item_count=c) for f, c in sorted(counts.items())]

    def _read_member(self, name: str, max_size: int) -> bytes:
        info = self._names.get(name)
        if info is None:
            raise InvalidFileError(f"Item inexistente no container: {name}")
        check_zip_member(info, max_size)
        with self._lock, self._zip.open(info) as fh:
            data = fh.read(max_size + 1)
        if len(data) > max_size:
            raise SecurityLimitExceeded(f"Item excede o limite: {name}")
        return data

    def _emails(self, member: str):
        from defusedxml.ElementTree import fromstring

        data = self._read_member(member, LIMITS.max_xml_size)
        root = fromstring(data, forbid_dtd=True)
        return root.findall(".//email") if root.tag != "email" else [root]

    def iter_messages(self, cancel: CancelToken | None = None,
                      progress: ProgressCallback | None = None) -> Iterator[EmailMessage]:
        total = len(self._message_members)
        for n, member in enumerate(self._message_members, 1):
            ReaderFactory._check(cancel)
            try:
                for i, el in enumerate(self._emails(member)):
                    yield self._convert(el, f"{member}#{i}", member)
            except SecurityLimitExceeded:
                raise
            except Exception as exc:  # noqa: BLE001 - keep importing other records
                log.warning("Registro OLM ilegível %s: %s", member, exc)
                m = EmailMessage(original_format=self.format, source_ref=f"{member}#0", folder_path=self._folder_of(member))
                m.warn("corrupt-item", f"Registro ilegível: {exc}")
                yield m
            if progress and (n % 25 == 0 or n == total):
                progress(n, total)

    def get_message(self, ref: str) -> EmailMessage:
        member, _, idx = ref.rpartition("#")
        return self._convert(self._emails(member)[int(idx or 0)], ref, member)

    def _convert(self, el, ref: str, member: str) -> EmailMessage:
        def t(tag: str) -> str | None:
            x = el.find(tag)
            return x.text if x is not None and x.text is not None else None

        m = EmailMessage(original_format=self.format, source_ref=ref, folder_path=self._folder_of(member))
        m.subject = t("OPFMessageCopySubject")
        senders = _addresses(el.find("OPFMessageCopySenderAddress")) or _addresses(el.find("OPFMessageCopyFromAddresses"))
        m.sender = senders[0] if senders else None
        m.to = _addresses(el.find("OPFMessageCopyToAddresses"))
        m.cc = _addresses(el.find("OPFMessageCopyCCAddresses"))
        bcc = el.find("OPFMessageCopyBCCAddresses")
        m.bcc = _addresses(bcc) if bcc is not None else None
        m.reply_to = _addresses(el.find("OPFMessageCopyReplyToAddresses"))
        m.date_sent = _parse_dt(t("OPFMessageCopySentTime"))
        m.date_received = _parse_dt(t("OPFMessageCopyReceivedTime"))
        m.message_id = t("OPFMessageCopyMessageID")
        m.in_reply_to = t("OPFMessageCopyInReplyTo")
        refs = t("OPFMessageCopyReferences")
        m.references = refs.split() if refs else []
        m.body_html = t("OPFMessageCopyHTMLBody")
        m.body_text = t("OPFMessageCopyBody")
        m.priority = t("OPFMessageGetPriority")
        read = t("OPFMessageIsRead")
        m.read_status = (read == "1") if read is not None else None
        cats = el.find("OPFMessageCopyCategoryList")
        if cats is not None:
            m.categories = [c.get("OPFCategoryCopyName", "") for c in cats.iter("category") if c.get("OPFCategoryCopyName")]
        m.mapi_properties = {child.tag: (child.text or "")[:200] for child in el if len(child) == 0 and child.text and "Body" not in child.tag}
        al = el.find("OPFMessageCopyAttachmentList")
        if al is not None:
            for a in al.iter("messageAttachment"):
                url = a.get("OPFAttachmentURL", "")
                name = a.get("OPFAttachmentName") or PurePosixPath(url).name or "anexo"
                size = a.get("OPFAttachmentContentFileSize")
                cid = (a.get("OPFAttachmentContentID") or "").strip("<>") or None
                att = EmailAttachment(filename=name, size=int(size) if size and size.isdigit() else None,
                                      mime_type=a.get("OPFAttachmentContentType") or "application/octet-stream",
                                      content_id=cid, inline=bool(cid))
                member_name = url.lstrip("/")
                if member_name in self._names:
                    att.loader = lambda n=member_name: self._read_member(n, LIMITS.max_zip_member_size)
                    if att.size is None:
                        att.size = self._names[member_name].file_size
                else:
                    m.warn("attachment", f"Arquivo do anexo '{name}' não encontrado no container.")
                m.attachments.append(att)
        return m


class OlmFactory(ReaderFactory):
    format = SourceFormat.OLM
    extensions = (".olm",)
    label = "Exportação Outlook para Mac (OLM)"

    def probe(self, path: Path, head: bytes) -> float:
        if head[:4] != b"PK\x03\x04":
            return 0.0
        try:
            with zipfile.ZipFile(path) as z:
                for i, name in enumerate(z.namelist()):
                    if "com.microsoft.__" in name:
                        return 0.98
                    if i > 5000:
                        break
        except zipfile.BadZipFile:
            return 0.0
        return 0.1 if path.suffix.lower() == ".olm" else 0.0

    def open(self, path: Path) -> SourceReader:
        return _OlmReader(path)
