"""Single-instance IPC (native Windows Named Pipes / Unix sockets) and CLI path normalization.

When an external application (WhatsApp, Teams, browsers, ERPs, Windows Explorer)
opens an .msg/.eml/.pst/.olm/.mbox/winmail.dat attachment with MailScope while an
instance is already running, the new process forwards the file path(s) to the
active window and exits cleanly — avoiding duplicate windows and SQLite contention.
"""

from __future__ import annotations

import getpass
import hashlib
import json
import sys
import tempfile
import threading
from multiprocessing.connection import Client, Listener
from pathlib import Path
from urllib.parse import unquote, urlparse

from PySide6.QtCore import QObject, Signal


def default_server_name() -> str:
    try:
        user = getpass.getuser()
    except Exception:  # noqa: BLE001
        user = "default"
    digest = hashlib.sha256(user.lower().encode("utf-8", "replace")).hexdigest()[:12]
    return f"MailScope-IPC-{digest}"


def _endpoint(server_name: str) -> tuple[str, bytes]:
    if sys.platform == "win32":
        addr = rf"\\.\pipe\{server_name}"
    else:
        addr = str(Path(tempfile.gettempdir()) / f"{server_name}.sock")
    authkey = hashlib.sha256(f"mailscope:{server_name}".encode()).digest()
    return addr, authkey


def normalize_cli_paths(args: list[str]) -> list[Path]:
    """Convert raw CLI arguments (including ``file:///`` URIs) into local Paths."""
    out: list[Path] = []
    for raw in args:
        if not raw or raw.startswith("--"):
            continue
        item = raw.strip().strip('"')
        if not item:
            continue
        if item.lower().startswith("file:"):
            parsed = urlparse(item)
            path_str = unquote(parsed.path or "")
            # Windows file:///C:/foo -> C:/foo ; UNC file://server/share -> //server/share
            if parsed.netloc and parsed.netloc.lower() != "localhost":
                path_str = f"//{parsed.netloc}{path_str}"
            elif len(path_str) >= 3 and path_str[0] == "/" and path_str[2] == ":":
                path_str = path_str[1:]
            if path_str:
                out.append(Path(path_str))
            continue
        out.append(Path(item))
    return out


def send_to_running(paths: list[Path], server_name: str | None = None, timeout_ms: int = 400) -> bool:
    """Forward ``paths`` to an already-running MailScope instance, if one exists."""
    _ = timeout_ms
    addr, authkey = _endpoint(server_name or default_server_name())
    try:
        with Client(addr, authkey=authkey) as conn:
            conn.send_bytes(json.dumps({"paths": [str(p) for p in paths]}, ensure_ascii=False).encode("utf-8"))
        return True
    except OSError:
        return False


class SingleInstanceServer(QObject):
    pathsReceived = Signal(list)  # list[Path]

    def __init__(self, server_name: str | None = None, parent=None):
        super().__init__(parent)
        self.name = server_name or default_server_name()
        self._addr, self._authkey = _endpoint(self.name)
        self._listener: Listener | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.listening = False

    def start(self) -> bool:
        if sys.platform != "win32":
            Path(self._addr).unlink(missing_ok=True)
        try:
            self._listener = Listener(self._addr, authkey=self._authkey)
        except OSError:
            return False
        self.listening = True
        self._stop.clear()
        self._thread = threading.Thread(target=self._serve, name="mailscope-ipc", daemon=True)
        self._thread.start()
        return True

    def _serve(self) -> None:
        assert self._listener is not None
        while not self._stop.is_set():
            try:
                conn = self._listener.accept()
            except (OSError, EOFError):
                break
            try:
                raw = conn.recv_bytes(1024 * 1024)
            except (OSError, EOFError):
                continue
            finally:
                try:
                    conn.close()
                except OSError:
                    pass
            if self._stop.is_set():
                break
            try:
                data = json.loads(raw.decode("utf-8", "replace"))
            except ValueError:
                continue
            raw_paths = data.get("paths")
            if isinstance(raw_paths, list):
                self.pathsReceived.emit([Path(str(p)) for p in raw_paths if p])

    def close(self) -> None:
        if not self.listening:
            return
        self._stop.set()
        self.listening = False
        # Wake blocking accept() on Windows named pipe cleanly
        try:
            with Client(self._addr, authkey=self._authkey) as conn:
                conn.send_bytes(b"{}")
        except OSError:
            pass
        if self._listener is not None:
            try:
                self._listener.close()
            except OSError:
                pass
            self._listener = None
        if self._thread is not None:
            self._thread.join(timeout=1.5)
            self._thread = None
