"""Qt background workers (QThreadPool) with progress and cooperative cancellation."""

from __future__ import annotations

import itertools
import traceback
from collections.abc import Callable

from PySide6.QtCore import QObject, QRunnable, Signal

from mailscope.domain.contracts import CancelToken
from mailscope.domain.exceptions import MailScopeError, OperationCancelled

_ids = itertools.count(1)


class JobSignals(QObject):
    progress = Signal(int, int, int)  # job_id, done, total(-1 = indeterminate)
    finished = Signal(int, object)  # job_id, result
    failed = Signal(int, str, str)  # job_id, user message, technical detail
    cancelled = Signal(int)


class Job(QRunnable):
    """Runs ``fn(cancel, progress)`` in the pool. ``progress(done, total|None)``."""

    def __init__(self, title: str, fn: Callable[[CancelToken, Callable[[int, int | None], None]], object]):
        super().__init__()
        self.id = next(_ids)
        self.title = title
        self.fn = fn
        self.cancel = CancelToken()
        self.signals = JobSignals()
        self.setAutoDelete(False)

    def run(self) -> None:  # executed in worker thread
        def progress(done: int, total: int | None) -> None:
            self.signals.progress.emit(self.id, int(done), -1 if total is None else int(total))

        try:
            result = self.fn(self.cancel, progress)
        except OperationCancelled:
            self.signals.cancelled.emit(self.id)
        except MailScopeError as exc:
            self.signals.failed.emit(self.id, f"{exc.user_message} {exc.detail if exc.detail != exc.user_message else ''}".strip(),
                                     traceback.format_exc())
        except Exception as exc:  # noqa: BLE001 - surfaced to the user with diagnostics
            self.signals.failed.emit(self.id, f"Erro inesperado: {exc}", traceback.format_exc())
        else:
            self.signals.finished.emit(self.id, result)
