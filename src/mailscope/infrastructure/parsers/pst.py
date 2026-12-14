"""PST / OST reader using libpff (``libpff-python``, LGPL-3.0, alpha status).

Messages are enumerated incrementally folder by folder; bodies and attachments are
only read on demand via ``get_message``. ``source_ref`` = ``"<folder idx path>|<msg idx>"``.
"""

from __future__ import annotations

import email
import email.policy
import logging
import threading
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from mailscope.domain.contracts import CancelToken, ProgressCallback, ReaderFactory, SourceReader
from mailscope.domain.exceptions import CorruptedFileError, DependencyMissingError
from mailscope.domain.models import EmailAddress, EmailAttachment, EmailFolder, EmailMessage, ItemKind, SourceFormat
from mailscope.infrastructure.parsers.eml import decode_str, parse_addresses, parse_date
from mailscope.infrastructure.parsers.msg import _kind
from mailscope.infrastructure.parsers.pst_guard import probe_pst_isolated

log = logging.getLogger(__name__)
PST_SIGNATURE = b"!BDN"

# MAPI property tags
PR_MESSAGE_CLASS = 0x001A
PR_SENDER_EMAIL = 0x0C1F
PR_SENDER_SMTP = 0x5D01
PR_SENDER_NAME = 0x0C1A
PR_DISPLAY_TO = 0x0E04
PR_DISPLAY_CC = 0x0E03
PR_MESSAGE_SIZE = 0x0E08
PR_MESSAGE_FLAGS = 0x0E07
PR_IMPORTANCE = 0x0017
PR_INTERNET_MESSAGE_ID = 0x1035
PR_RECIPIENT_TYPE = 0x0C15
PR_DISPLAY_NAME = 0x3001
PR_EMAIL_ADDRESS = 0x3003
PR_SMTP_ADDRESS = 0x39FE
PR_ATTACH_LONG_FILENAME = 0x3707
PR_ATTACH_FILENAME = 0x3704
PR_ATTACH_MIME_TAG = 0x370E
PR_ATTACH_CONTENT_ID = 0x3712


def _entries(item, index: int = 0) -> dict[int, object]:
    out: dict[int, object] = {}
    try:
        rs = item.get_record_set(index)
    except Exception:  # noqa: BLE001
        return out
    for i in range(rs.number_of_entries):
        try:
            e = rs.get_entry(i)
            tag = e.entry_type
            try:
                val = e.get_data_as_string()
            except Exception:  # noqa: BLE001
                try:
                    val = e.get_data_as_integer()
                except Exception:  # noqa: BLE001
                    val = e.data
            out[tag] = val
        except Exception:  # noqa: BLE001
            continue
    return out


def _dt(v) -> datetime | None:
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=UTC)
    return None


class _PstReader(SourceReader):
    def __init__(self, path: Path, fmt: SourceFormat):
        super().__init__(path)
        self.format = fmt
        try:
            import pypff
        except ImportError as exc:  # pragma: no cover
            raise DependencyMissingError("libpff-python") from exc
        probe_pst_isolated(path)
        self._lock = threading.RLock()  # libpff handles are not thread-safe
        self._file = pypff.file()
        try:
            self._file.open(str(path), "r")
        except Exception as exc:  # noqa: BLE001
            raise CorruptedFileError(f"Não foi possível abrir o PST/OST: {exc}") from exc
        self._folder_cache: dict[str, object] = {}

    def close(self) -> None:
        with self._lock:
            try:
                self._file.close()
            except Exception:  # noqa: BLE001
                pass

    # ---- folders -------------------------------------------------------
    def _walk(self, folder, idx_path: str, name_path: str) -> Iterator[tuple[str, str, object]]:
        yield idx_path, name_path, folder
        try:
            n = folder.number_of_sub_folders
        except Exception:  # noqa: BLE001
            n = 0
        for i in range(n):
            try:
                sub = folder.get_sub_folder(i)
            except Exception as exc:  # noqa: BLE001
                log.warning("Pasta %s/%d ilegível: %s", idx_path, i, exc)
                continue
            sub_name = (sub.name or f"Pasta {i}").strip()
            yield from self._walk(sub, f"{idx_path}/{i}" if idx_path else str(i), f"{name_path}/{sub_name}" if name_path else sub_name)

    def folders(self) -> list[EmailFolder]:
        with self._lock:
            out = []
            for idx, name, f in self._walk(self._file.get_root_folder(), "", ""):
                if not idx:
                    continue
                self._folder_cache[idx] = f
                try:
                    count = f.number_of_sub_messages
                except Exception:  # noqa: BLE001
                    count = None
                out.append(EmailFolder(path=name, name=name.rsplit("/", 1)[-1], item_count=count))
            return out

    def _folder_by_idx(self, idx: str):
        f = self._folder_cache.get(idx)
        if f is None:
            f = self._file.get_root_folder()
            for part in filter(None, idx.split("/")):
                f = f.get_sub_folder(int(part))
            self._folder_cache[idx] = f
        return f

    # ---- messages ------------------------------------------------------
    def iter_messages(self, cancel: CancelToken | None = None,
                      progress: ProgressCallback | None = None) -> Iterator[EmailMessage]:
        with self._lock:
            walk = list(self._walk(self._file.get_root_folder(), "", ""))
            total = 0
            for _, _, f in walk:
                try:
                    total += f.number_of_sub_messages
                except Exception:  # noqa: BLE001
                    pass
        done = 0
        for idx, name, folder in walk:
            try:
                n = folder.number_of_sub_messages
            except Exception:  # noqa: BLE001
                continue
            for i in range(n):
                ReaderFactory._check(cancel)
                with self._lock:
                    try:
                        m = self._convert(folder.get_sub_message(i), f"{idx}|{i}", name, full=True)
                    except Exception as exc:  # noqa: BLE001 - corruption: skip item, keep going
                        log.warning("Mensagem %s|%d ilegível: %s", idx, i, exc)
                        m = EmailMessage(original_format=self.format, source_ref=f"{idx}|{i}", folder_path=name)
                        m.warn("corrupt-item", f"Item ilegível: {exc}")
                done += 1
                if progress and done % 50 == 0:
                    progress(done, total)
                yield m
        if progress:
            progress(done, total)

    def get_message(self, ref: str) -> EmailMessage:
        idx, _, i = ref.partition("|")
        with self._lock:
            folder = self._folder_by_idx(idx)
            name = folder.name or ""
            return self._convert(folder.get_sub_message(int(i)), ref, name, full=True)

    def _convert(self, item, ref: str, folder_name: str, full: bool) -> EmailMessage:
        m = EmailMessage(original_format=self.format, source_ref=ref, folder_path=folder_name)
        props = _entries(item)
        m.kind = _kind(str(props.get(PR_MESSAGE_CLASS) or ""))
        m.subject = item.subject
        headers_raw = None
        try:
            headers_raw = item.transport_headers
        except Exception:  # noqa: BLE001
            pass
        if headers_raw:
            h = email.message_from_string(headers_raw, policy=email.policy.compat32)
            m.headers = [(k, decode_str(v) or "") for k, v in h.items()]
            m.raw_headers = headers_raw
            m.message_id = (h.get("Message-ID") or "").strip() or None
            m.in_reply_to = (h.get("In-Reply-To") or "").strip() or None
            m.references = (h.get("References") or "").split()
            m.date_sent = parse_date(h.get("Date"))
        m.message_id = m.message_id or (str(props.get(PR_INTERNET_MESSAGE_ID) or "").strip() or None)
        smtp = str(props.get(PR_SENDER_SMTP) or props.get(PR_SENDER_EMAIL) or "")
        if smtp.upper().startswith("/O="):
            smtp = ""
        sender_name = item.sender_name or str(props.get(PR_SENDER_NAME) or "")
        if sender_name or smtp:
            m.sender = EmailAddress(name=sender_name, address=smtp)
        m.date_sent = m.date_sent or _dt(item.client_submit_time)
        m.date_received = _dt(item.delivery_time)
        m.conversation_topic = item.conversation_topic
        m.importance = {0: "low", 1: "normal", 2: "high"}.get(props.get(PR_IMPORTANCE)) if isinstance(props.get(PR_IMPORTANCE), int) else None
        flags = props.get(PR_MESSAGE_FLAGS)
        m.read_status = bool(flags & 0x1) if isinstance(flags, int) else None
        size = props.get(PR_MESSAGE_SIZE)
        m.size = size if isinstance(size, int) else None
        m.mapi_properties = {f"0x{k:04X}": str(v)[:200] for k, v in props.items() if not isinstance(v, bytes)}

        to, cc, bcc = self._recipients(item)
        if not to and not cc and m.headers:
            to = parse_addresses([v for k, v in m.headers if k.lower() == "to"])
            cc = parse_addresses([v for k, v in m.headers if k.lower() == "cc"])
        if not to and props.get(PR_DISPLAY_TO):
            to = [EmailAddress(name=n.strip()) for n in str(props[PR_DISPLAY_TO]).split(";") if n.strip()]
        m.to, m.cc, m.bcc = to, cc, bcc

        if full:
            try:
                m.body_text = item.plain_text_body.decode("utf-8", "replace") if item.plain_text_body else None
            except Exception:  # noqa: BLE001
                m.warn("body", "Corpo texto ilegível.")
            try:
                html = item.html_body
                if html:
                    m.body_html = html.decode("utf-8", "replace") if isinstance(html, bytes) else str(html)
            except Exception:  # noqa: BLE001
                m.warn("body", "Corpo HTML ilegível.")
            try:
                rtf = item.rtf_body
                if rtf:
                    m.body_rtf = rtf
                    if not m.body_text and not m.body_html:
                        from mailscope.infrastructure.parsers.tnef import rtf_to_text

                        m.body_text = rtf_to_text(rtf)
            except Exception:  # noqa: BLE001
                pass
            self._attachments(item, m, ref)
        return m

    def _recipients(self, item):
        to, cc, bcc = [], [], []
        try:
            rec = item.recipients
        except Exception:  # noqa: BLE001
            return to, cc, bcc
        if rec is None:
            return to, cc, bcc
        try:
            n = rec.number_of_record_sets
        except Exception:  # noqa: BLE001
            return to, cc, bcc
        for i in range(n):
            e = _entries(rec, i)
            addr = str(e.get(PR_SMTP_ADDRESS) or e.get(PR_EMAIL_ADDRESS) or "")
            if addr.upper().startswith("/O="):
                addr = ""
            a = EmailAddress(name=str(e.get(PR_DISPLAY_NAME) or ""), address=addr)
            t = e.get(PR_RECIPIENT_TYPE)
            (cc if t == 2 else bcc if t == 3 else to).append(a)
        return to, cc, bcc

    def _attachments(self, item, m: EmailMessage, ref: str) -> None:
        try:
            n = item.number_of_attachments
        except Exception:  # noqa: BLE001
            return
        for i in range(n):
            try:
                a = item.get_attachment(i)
                e = _entries(a)
                name = None
                try:
                    name = a.long_filename
                except Exception:  # noqa: BLE001
                    pass
                name = name or str(e.get(PR_ATTACH_LONG_FILENAME) or e.get(PR_ATTACH_FILENAME) or f"anexo-{i + 1}")
                size = None
                try:
                    size = a.size
                except Exception:  # noqa: BLE001
                    pass
                cid = str(e.get(PR_ATTACH_CONTENT_ID) or "").strip("<>") or None
                att = EmailAttachment(filename=name, size=size, mime_type=str(e.get(PR_ATTACH_MIME_TAG) or "application/octet-stream"),
                                      content_id=cid, inline=bool(cid))
                att.loader = self._make_loader(ref, i)
                m.attachments.append(att)
            except Exception as exc:  # noqa: BLE001
                m.warn("attachment", f"Anexo {i} ilegível: {exc}")

    def _make_loader(self, ref: str, att_index: int):
        def load() -> bytes:
            idx, _, i = ref.partition("|")
            with self._lock:
                a = self._folder_by_idx(idx).get_sub_message(int(i)).get_attachment(att_index)
                size = a.size or 0
                a.seek_offset(0)
                return a.read_buffer(size) if size else b""
        return load


class PstFactory(ReaderFactory):
    format = SourceFormat.PST
    extensions = (".pst", ".ost")
    label = "Arquivo de dados do Outlook (PST/OST)"

    def probe(self, path: Path, head: bytes) -> float:
        return 1.0 if head[:4] == PST_SIGNATURE else 0.0

    def open(self, path: Path) -> SourceReader:
        fmt = SourceFormat.OST if path.suffix.lower() == ".ost" else SourceFormat.PST
        return _PstReader(path, fmt)

    def available(self) -> tuple[bool, str]:
        try:
            import pypff  # noqa: F401
        except ImportError:
            return False, "libpff-python não instalado"
        return True, ""


_ = ItemKind  # re-exported for type checkers
