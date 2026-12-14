"""MBOX reader (mboxo/mboxrd). Streams the file and indexes byte offsets."""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

from mailscope.domain.contracts import CancelToken, ProgressCallback, ReaderFactory, SourceReader
from mailscope.domain.exceptions import InvalidFileError
from mailscope.domain.models import EmailMessage, SourceFormat
from mailscope.infrastructure.parsers.eml import looks_like_rfc822, parse_eml_bytes
from mailscope.infrastructure.security.limits import LIMITS

_FROM_ESC = re.compile(rb"^>(>*From )", re.M)


class _MboxReader(SourceReader):
    format = SourceFormat.MBOX

    def __init__(self, path: Path):
        super().__init__(path)
        self._fh = open(path, "rb")  # noqa: SIM115 - released in close()
        self._scan_fh = open(path, "rb")  # noqa: SIM115 - separate handle for enumeration
        import threading

        self._lock = threading.Lock()

    def close(self) -> None:
        self._fh.close()
        self._scan_fh.close()

    def _unescape(self, raw: bytes) -> bytes:
        return _FROM_ESC.sub(rb"\1", raw)

    def _scan(self, cancel: CancelToken | None) -> Iterator[tuple[int, int]]:
        """Yield (start, end) offsets of each message body (after the From_ line)."""
        fh = self._scan_fh
        fh.seek(0)
        start = None
        prev_blank = True
        pos = 0
        for line in iter(fh.readline, b""):
            if line.startswith(b"From ") and prev_blank:
                if start is not None:
                    yield start, pos
                    ReaderFactory._check(cancel)
                start = pos + len(line)
            prev_blank = line in (b"\n", b"\r\n")
            pos += len(line)
        if start is not None:
            yield start, pos

    def iter_messages(self, cancel=None, progress: ProgressCallback | None = None) -> Iterator[EmailMessage]:
        total = self.path.stat().st_size
        found = False
        for start, end in self._scan(cancel):
            found = True
            if end - start > LIMITS.max_eml_size:
                continue
            yield self.get_message(f"{start}:{end}")
            if progress:
                progress(end, total)
        if not found:
            raise InvalidFileError("Nenhuma mensagem MBOX encontrada.")

    def get_message(self, ref: str) -> EmailMessage:
        start, end = (int(x) for x in ref.split(":"))
        with self._lock:
            self._fh.seek(start)
            raw = self._unescape(self._fh.read(end - start))
        return parse_eml_bytes(raw, fmt=SourceFormat.MBOX, ref=ref)


class MboxFactory(ReaderFactory):
    format = SourceFormat.MBOX
    extensions = (".mbox", ".mbx", ".mbs")
    label = "Caixa MBOX"

    def probe(self, path: Path, head: bytes) -> float:
        if head.startswith(b"From ") and looks_like_rfc822(head.split(b"\n", 1)[-1]):
            return 0.95
        return 0.0

    def open(self, path: Path) -> SourceReader:
        return _MboxReader(path)
