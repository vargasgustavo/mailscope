"""Reader contract shared by every format parser (section 8)."""

from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from pathlib import Path

from mailscope.domain.exceptions import OperationCancelled
from mailscope.domain.models import EmailFolder, EmailMessage, SourceFormat

ProgressCallback = Callable[[int, int | None], None]  # (done, total or None)


class CancelToken:
    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        self._event.set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def check(self) -> None:
        if self._event.is_set():
            raise OperationCancelled()


class SourceReader(ABC):
    """An opened, read-only source. Use as a context manager to release handles."""

    format: SourceFormat

    def __init__(self, path: Path):
        self.path = path

    def __enter__(self) -> SourceReader:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:  # noqa: B027 - optional hook
        pass

    def folders(self) -> list[EmailFolder]:
        return [EmailFolder(path="", name=self.path.name)]

    @abstractmethod
    def iter_messages(
        self, cancel: CancelToken | None = None, progress: ProgressCallback | None = None
    ) -> Iterator[EmailMessage]:
        """Yield messages incrementally (never load an entire mailbox in memory)."""

    @abstractmethod
    def get_message(self, ref: str) -> EmailMessage:
        """Re-read a single message on demand, by its ``source_ref``."""


class ReaderFactory(ABC):
    format: SourceFormat
    extensions: tuple[str, ...] = ()
    label: str = ""

    @abstractmethod
    def probe(self, path: Path, head: bytes) -> float:
        """Return confidence 0..1 that ``path`` is this format (content-based)."""

    @abstractmethod
    def open(self, path: Path) -> SourceReader: ...

    def available(self) -> tuple[bool, str]:
        return True, ""

    @staticmethod
    def _check(cancel: CancelToken | None) -> None:
        if cancel is not None and cancel.cancelled:
            raise OperationCancelled()
