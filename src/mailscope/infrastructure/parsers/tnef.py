"""TNEF (winmail.dat) decoder based on ``tnefparse`` (LGPL-3.0)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from mailscope.domain.contracts import ReaderFactory, SourceReader
from mailscope.domain.exceptions import CorruptedFileError, DependencyMissingError, SecurityLimitExceeded
from mailscope.domain.models import EmailAttachment, EmailMessage, SourceFormat
from mailscope.infrastructure.security.limits import LIMITS

TNEF_SIGNATURE = b"\x78\x9f\x3e\x22"


def is_tnef(data: bytes) -> bool:
    return data[:4] == TNEF_SIGNATURE


def parse_tnef_bytes(data: bytes, ref: str = "", depth: int = 0) -> EmailMessage:
    try:
        from tnefparse import TNEF
    except ImportError as exc:  # pragma: no cover
        raise DependencyMissingError("tnefparse") from exc
    if len(data) < 6 or not is_tnef(data):
        raise CorruptedFileError("Assinatura TNEF ausente ou arquivo truncado.")
    if len(data) > LIMITS.max_tnef_size:
        raise SecurityLimitExceeded("Arquivo TNEF maior que o limite.")
    if depth > LIMITS.max_nesting_depth:
        raise SecurityLimitExceeded("Profundidade máxima de TNEF aninhado excedida.")
    _validate_tnef_framing(data)
    warn_cp = False
    try:
        t = TNEF(data, do_checksum=False)
    except TypeError:
        # Streams without attOemCodepage: assume Windows-1252 (documented as a parse warning).
        try:
            t = TNEF(_with_default_codepage(data), do_checksum=False)
            warn_cp = True
        except Exception as exc:  # noqa: BLE001
            raise CorruptedFileError(f"TNEF inválido: {exc}") from exc
    except Exception as exc:  # noqa: BLE001 - library raises various types
        raise CorruptedFileError(f"TNEF inválido: {exc}") from exc

    m = EmailMessage(original_format=SourceFormat.TNEF, source_ref=ref, size=len(data))
    if warn_cp:
        m.warn("tnef-codepage", "TNEF sem página de código; assumido Windows-1252.")
    m.raw_loader = lambda d=data: d
    obj_by_id = {o.name: o.data for o in (getattr(t, "objects", None) or [])}
    m.subject = _s(obj_by_id.get(TNEF.ATTSUBJECT)) or _s(getattr(t, "subject", None))
    msg_id = _s(obj_by_id.get(TNEF.ATTMESSAGEID))
    if msg_id:
        m.message_id = msg_id
    for attr_id, field_name in ((TNEF.ATTDATESENT, "date_sent"), (TNEF.ATTDATERECD, "date_received")):
        dt_val = obj_by_id.get(attr_id)
        if hasattr(dt_val, "year"):
            setattr(m, field_name, dt_val)
    try:
        m.body_text = _s(t.body) if getattr(t, "body", None) else None
        html = getattr(t, "htmlbody", None)
        m.body_html = _s(html) if html else None
        rtf = getattr(t, "rtfbody", None)
        if rtf:
            m.body_rtf = rtf if isinstance(rtf, bytes) else str(rtf).encode()
            if not m.body_text and not m.body_html:
                m.body_text = rtf_to_text(m.body_rtf)
    except Exception as exc:  # noqa: BLE001
        m.warn("tnef-body", f"Corpo não interpretável: {exc}")
    props = {}
    for p in getattr(t, "mapiprops", []) or []:
        try:
            props[f"0x{p.name:04X}"] = str(p.data)[:300]
            if p.name == 0x0037 and not m.subject:  # PR_SUBJECT
                m.subject = _s(p.data)
        except Exception:  # noqa: BLE001
            continue
    m.mapi_properties = props or None
    for i, a in enumerate(getattr(t, "attachments", []) or []):
        if i >= LIMITS.max_attachments_per_message:
            m.warn("limit", "Limite de anexos atingido.")
            break
        raw = a.data or b""
        name = _s(a.long_filename()) if hasattr(a, "long_filename") else None
        name = name or _s(getattr(a, "name", None)) or f"anexo-{i + 1}.bin"
        att = EmailAttachment(filename=name.strip("\x00"), size=len(raw), loader=lambda b=raw: b)
        att.mime_type = _guess_mime(att.filename)
        if is_tnef(raw):
            try:
                att.embedded_message = parse_tnef_bytes(raw, depth=depth + 1)
            except Exception as exc:  # noqa: BLE001
                m.warn("tnef-nested", str(exc))
        m.attachments.append(att)
    if not m.attachments and not m.body_text and not m.body_html:
        m.warn("tnef-empty", "TNEF válido, mas sem anexos ou corpo identificáveis.")
    return m


def _validate_tnef_framing(data: bytes) -> None:
    """Validate basic TNEF TLV framing (MS-OXTNEF) to reject truncated/corrupt streams."""
    import struct

    pos = 6  # 4-byte signature + 2-byte legacy key
    n = len(data)
    if pos == n:
        return
    objs = 0
    while pos < n:
        if pos + 9 > n:
            raise CorruptedFileError("Cabeçalho de atributo TNEF truncado.")
        level = data[pos]
        if level not in (1, 2):
            raise CorruptedFileError(f"Nível de atributo TNEF inválido: {level}.")
        length = struct.unpack_from("<I", data, pos + 5)[0]
        end = pos + 9 + length + 2  # payload + 2-byte checksum
        if end > n:
            raise CorruptedFileError("Tamanho de atributo TNEF excede o tamanho do arquivo.")
        pos = end
        objs += 1
    if objs == 0:
        raise CorruptedFileError("Nenhum atributo TNEF encontrado.")


def _with_default_codepage(data: bytes, codepage: int = 1252) -> bytes:
    import struct

    payload = struct.pack("<II", codepage, 0)
    attr = struct.pack("<BII", 1, 0x00069007, len(payload)) + payload + struct.pack("<H", sum(payload) & 0xFFFF)
    return data[:6] + attr + data[6:]


def _s(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, bytes):
        for cs in ("utf-8", "windows-1252", "latin-1"):
            try:
                return v.decode(cs).rstrip("\x00")
            except UnicodeDecodeError:
                continue
    return str(v).rstrip("\x00")


def _guess_mime(name: str) -> str:
    import mimetypes

    return mimetypes.guess_type(name)[0] or "application/octet-stream"


def rtf_to_text(rtf: bytes) -> str:
    """Very conservative RTF → text (strips control words). Used only as fallback."""
    import re

    s = rtf.decode("latin-1", "replace")
    s = re.sub(r"\\par[d]?", "\n", s)
    s = re.sub(r"\\'([0-9a-fA-F]{2})", lambda mm: bytes([int(mm.group(1), 16)]).decode("cp1252", "replace"), s)
    s = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", s)
    s = re.sub(r"[{}]", "", s)
    return s.strip()


class _TnefReader(SourceReader):
    format = SourceFormat.TNEF

    def iter_messages(self, cancel=None, progress=None) -> Iterator[EmailMessage]:
        yield self.get_message("")

    def get_message(self, ref: str) -> EmailMessage:
        m = parse_tnef_bytes(self.path.read_bytes(), ref=ref)
        if not m.subject:
            m.subject = None
        return m


class TnefFactory(ReaderFactory):
    format = SourceFormat.TNEF
    extensions = (".dat", ".tnef")
    label = "Winmail.dat (TNEF)"

    def probe(self, path: Path, head: bytes) -> float:
        return 1.0 if is_tnef(head) else 0.0

    def open(self, path: Path) -> SourceReader:
        return _TnefReader(path)
