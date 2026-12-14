"""Reader registry and content-based format detection (section 8)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from mailscope.domain.contracts import ReaderFactory, SourceReader
from mailscope.domain.exceptions import (
    DependencyMissingError,
    InvalidFileError,
    SourceNotFoundError,
    UnsupportedFormatError,
)
from mailscope.domain.models import EmailMessage, SourceFormat
from mailscope.infrastructure.parsers.eml import EmlFactory
from mailscope.infrastructure.parsers.mbox import MboxFactory
from mailscope.infrastructure.parsers.msg import MsgFactory
from mailscope.infrastructure.parsers.olm import OlmFactory
from mailscope.infrastructure.parsers.pst import PstFactory
from mailscope.infrastructure.parsers.tnef import TnefFactory, is_tnef, parse_tnef_bytes

FACTORIES: list[ReaderFactory] = [PstFactory(), MsgFactory(), TnefFactory(), OlmFactory(), MboxFactory(), EmlFactory()]
SUPPORTED_EXTENSIONS = sorted({e for f in FACTORIES for e in f.extensions})


@dataclass(slots=True)
class Detection:
    factory: ReaderFactory
    confidence: float
    extension_mismatch: bool

    @property
    def format(self) -> SourceFormat:
        return self.factory.format


def detect(path: Path) -> Detection:
    if not path.exists():
        raise SourceNotFoundError(str(path))
    if not path.is_file():
        raise InvalidFileError(f"Não é um arquivo: {path}")
    if path.stat().st_size == 0:
        raise InvalidFileError("Arquivo vazio.")
    with open(path, "rb") as fh:
        head = fh.read(8192)
    best: tuple[float, ReaderFactory] | None = None
    for f in FACTORIES:
        try:
            c = f.probe(path, head)
        except Exception:  # noqa: BLE001 - a broken probe must not block others
            c = 0.0
        if c > 0 and (best is None or c > best[0]):
            best = (c, f)
    if best is None or best[0] < 0.3:
        raise UnsupportedFormatError(f"Formato não reconhecido pelo conteúdo: {path.name}")
    conf, factory = best
    ok, why = factory.available()
    if not ok:
        raise DependencyMissingError(why)
    ext = path.suffix.lower()
    mismatch = bool(ext) and ext not in factory.extensions
    return Detection(factory, conf, mismatch)


def open_source(path: Path) -> tuple[SourceReader, Detection]:
    d = detect(path)
    return d.factory.open(path), d


def expand_embedded(m: EmailMessage) -> EmailMessage:
    """Decode winmail.dat attachments carried by any message (section 14)."""
    for att in m.attachments:
        if att.embedded_message is not None or att.loader is None:
            continue
        name = att.filename.lower()
        if name.endswith("winmail.dat") or att.mime_type == "application/ms-tnef" or name.endswith(".dat"):
            try:
                data = att.read()
            except Exception:  # noqa: BLE001
                continue
            if is_tnef(data):
                try:
                    att.embedded_message = parse_tnef_bytes(data)
                except Exception as exc:  # noqa: BLE001
                    m.warn("tnef-embedded", f"Winmail.dat incorporado ilegível: {exc}")
    return m
