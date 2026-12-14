"""Application services: source lifecycle, indexing, message loading, tools."""

from __future__ import annotations

import logging
import os
import tempfile
import threading
from collections import OrderedDict
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from mailscope.domain.contracts import CancelToken, SourceReader
from mailscope.domain.exceptions import IndexingError, OperationCancelled, SourceNotFoundError
from mailscope.domain.models import EmailMessage, SourceInfo
from mailscope.infrastructure.database.db import Database
from mailscope.infrastructure.parsers.registry import SUPPORTED_EXTENSIONS, detect, expand_embedded

log = logging.getLogger(__name__)
BATCH = 500


def app_data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    p = Path(base) / "MailScope"
    p.mkdir(parents=True, exist_ok=True)
    return p


@dataclass(slots=True)
class IndexResult:
    source_id: int
    count: int
    warnings: int
    format: str
    extension_mismatch: bool


class Library:
    """Facade used by the UI. Thread-safe for concurrent reads + one writer per source."""

    def __init__(self, db_path: Path | None = None, temporary: bool = False):
        self.temporary = temporary
        if temporary:
            fd, tmp = tempfile.mkstemp(prefix="mailscope-session-", suffix=".db")
            os.close(fd)
            db_path = Path(tmp)
        self.db_path = db_path or (app_data_dir() / "index.db")
        self.db = Database(self.db_path)
        self._readers: OrderedDict[int, SourceReader] = OrderedDict()
        self._readers_lock = threading.RLock()
        self._msg_cache: OrderedDict[int, EmailMessage] = OrderedDict()
        self.max_open_readers = 8
        self.max_cached_messages = 64

    def close(self) -> None:
        with self._readers_lock:
            for r in self._readers.values():
                try:
                    r.close()
                except Exception:  # noqa: BLE001
                    pass
            self._readers.clear()
        self.db.close()
        if self.temporary:
            for suffix in ("", "-wal", "-shm"):
                try:
                    Path(str(self.db_path) + suffix).unlink(missing_ok=True)
                except OSError:
                    pass

    # ---- sources -----------------------------------------------------------
    @staticmethod
    def expand_paths(paths: list[Path]) -> list[Path]:
        out: list[Path] = []
        for p in paths:
            if p.is_dir():
                for root, _dirs, files in os.walk(p):
                    for f in files:
                        fp = Path(root) / f
                        if fp.suffix.lower() in SUPPORTED_EXTENSIONS:
                            out.append(fp)
            else:
                out.append(p)
        return out

    def register(self, path: Path) -> tuple[int, SourceInfo, bool]:
        """Detect format and register the source. Returns (id, info, needs_index)."""
        path = path.resolve()
        d = detect(path)
        st = path.stat()
        info = SourceInfo(path=str(path), format=d.format, display_name=path.name, size=st.st_size,
                          mtime=st.st_mtime, detected_by=d.factory.label, extension_mismatch=d.extension_mismatch)
        if d.factory.format.value == "pst" and path.suffix.lower() == ".ost":
            from mailscope.domain.models import SourceFormat

            info.format = SourceFormat.OST
        existing = self.db.conn.execute("SELECT id, size, mtime, status FROM sources WHERE path=?", (str(path),)).fetchone()
        sid = self.db.upsert_source(info)
        needs = not (existing and existing["status"] == "indexed" and existing["size"] == st.st_size
                     and abs((existing["mtime"] or 0) - st.st_mtime) < 1e-3)
        return sid, info, needs

    def reader(self, source_id: int) -> SourceReader:
        with self._readers_lock:
            r = self._readers.get(source_id)
            if r is not None:
                self._readers.move_to_end(source_id)
                return r
            row = self.db.source(source_id)
            if row is None:
                raise SourceNotFoundError(f"Origem {source_id} não registrada.")
            path = Path(row["path"])
            if not path.exists():
                self.db.set_source_status(source_id, "missing", "Arquivo movido ou excluído.")
                raise SourceNotFoundError(f"Arquivo movido ou excluído: {path}")
            r = detect(path).factory.open(path)
            self._readers[source_id] = r
            while len(self._readers) > self.max_open_readers:
                _, old = self._readers.popitem(last=False)
                old.close()
            return r

    def release_reader(self, source_id: int) -> None:
        with self._readers_lock:
            r = self._readers.pop(source_id, None)
            if r:
                r.close()

    def remove_source(self, source_id: int) -> None:
        self.release_reader(source_id)
        self._msg_cache.clear()
        self.db.remove_source(source_id)

    def index_source(self, source_id: int, cancel: CancelToken | None = None,
                     progress: Callable[[int, int | None], None] | None = None) -> IndexResult:
        row = self.db.source(source_id)
        self.db.clear_source(source_id)
        self.db.set_source_status(source_id, "indexing")
        reader = self.reader(source_id)
        count = warnings = 0
        batch: list[EmailMessage] = []
        try:
            self.db.save_folders(source_id, reader.folders())
            for m in reader.iter_messages(cancel=cancel, progress=progress):
                batch.append(m)
                count += 1
                warnings += len(m.warnings)
                if len(batch) >= BATCH:
                    self.db.insert_batch(source_id, batch)
                    batch.clear()
            self.db.insert_batch(source_id, batch)
        except OperationCancelled:
            self.db.insert_batch(source_id, batch)
            self.db.set_source_status(source_id, "partial", "Indexação cancelada pelo usuário.")
            raise
        except Exception as exc:
            self.db.insert_batch(source_id, batch)
            self.db.set_source_status(source_id, "partial" if count else "error", str(exc))
            if count:
                raise IndexingError(f"Indexação parcial ({count} mensagens): {exc}") from exc
            raise
        self.db.set_source_status(source_id, "indexed")
        return IndexResult(source_id, count, warnings, row["format"], bool(row["extension_mismatch"]))

    # ---- messages ------------------------------------------------------------
    def load_message(self, message_db_id: int) -> EmailMessage:
        m = self._msg_cache.get(message_db_id)
        if m is not None:
            self._msg_cache.move_to_end(message_db_id)
            return m
        row = self.db.message(message_db_id)
        if row is None:
            raise SourceNotFoundError("Mensagem não encontrada no índice.")
        m = self.reader(row["source_id"]).get_message(row["source_ref"])
        if not m.folder_path:
            m.folder_path = row["folder_path"] or ""
        expand_embedded(m)
        self._msg_cache[message_db_id] = m
        while len(self._msg_cache) > self.max_cached_messages:
            self._msg_cache.popitem(last=False)
        return m

    def iter_loaded(self, ids: list[int], cancel: CancelToken | None = None) -> Iterator[EmailMessage]:
        for i in ids:
            if cancel:
                cancel.check()
            try:
                yield self.load_message(i)
            except Exception as exc:  # noqa: BLE001
                log.warning("Falha ao carregar mensagem %s: %s", i, type(exc).__name__)

    # ---- professional tools (RF-010, RF-011, RF-012) ---------------------------
    def duplicates(self, source_ids: list[int] | None = None) -> list[dict]:
        where, params = "1", []
        if source_ids:
            where = f"m.source_id IN ({','.join('?' * len(source_ids))})"
            params = list(source_ids)
        c = self.db.conn
        groups = []
        for r in c.execute(
            f"SELECT content_hash, COUNT(*) n, GROUP_CONCAT(id) ids FROM messages m WHERE {where} AND content_hash IS NOT NULL "
            "GROUP BY content_hash HAVING n>1 ORDER BY n DESC LIMIT 5000", params):
            groups.append({"kind": "exata", "key": r["content_hash"][:16], "ids": [int(x) for x in r["ids"].split(",")]})
        seen = {i for g in groups for i in g["ids"]}
        for r in c.execute(
            f"SELECT lower(message_id) k, COUNT(*) n, GROUP_CONCAT(id) ids FROM messages m WHERE {where} AND message_id IS NOT NULL "
            "AND message_id<>'' GROUP BY k HAVING n>1 LIMIT 5000", params):
            ids = [int(x) for x in r["ids"].split(",")]
            if not set(ids) <= seen:
                groups.append({"kind": "possível (Message-ID)", "key": r["k"], "ids": ids})
        return groups

    def compare_sources(self, a: int, b: int) -> dict:
        c = self.db.conn

        def keys(sid):
            return {(r[0] or r[1]): r[2] for r in c.execute(
                "SELECT lower(message_id), content_hash, id FROM messages WHERE source_id=?", (sid,))}

        def atts(sid):
            return {(r[0], r[1]) for r in c.execute(
                "SELECT lower(a.filename), COALESCE(a.size, -1) FROM attachments a "
                "JOIN messages m ON m.id=a.message_id WHERE m.source_id=?", (sid,))}

        ka, kb = keys(a), keys(b)
        aa, ab = atts(a), atts(b)
        common = ka.keys() & kb.keys()
        return {"common": len(common), "only_a": [ka[k] for k in ka.keys() - kb.keys()],
                "only_b": [kb[k] for k in kb.keys() - ka.keys()],
                "folders_a": {r[0] for r in c.execute("SELECT path FROM folders WHERE source_id=?", (a,))},
                "folders_b": {r[0] for r in c.execute("SELECT path FROM folders WHERE source_id=?", (b,))},
                "attachments_common": len(aa & ab),
                "attachments_only_a": len(aa - ab),
                "attachments_only_b": len(ab - aa)}

    def thread_ids(self, message_db_id: int) -> list[int]:
        row = self.db.message(message_db_id)
        if row is None or not row["thread_key"]:
            return [message_db_id]
        keys = {row["thread_key"]}
        if row["message_id"]:
            keys.add(row["message_id"].lower())
        q = ",".join("?" * len(keys))
        return [r[0] for r in self.db.conn.execute(
            f"SELECT id FROM messages WHERE thread_key IN ({q}) OR lower(message_id) IN ({q}) ORDER BY date_ts",
            [*keys, *keys])]

    def statistics(self, source_id: int | None = None) -> dict:
        where, params = ("WHERE source_id=?", [source_id]) if source_id else ("", [])
        c = self.db.conn
        r = c.execute(f"SELECT COUNT(*), SUM(attachment_count), MIN(date_ts), MAX(date_ts), SUM(warnings) FROM messages {where}", params).fetchone()
        top = c.execute(f"SELECT COALESCE(sender_addr, sender_name) s, COUNT(*) n FROM messages {where} GROUP BY s ORDER BY n DESC LIMIT 10", params).fetchall()
        return {"messages": r[0], "attachments": r[1] or 0, "first": r[2], "last": r[3], "warnings": r[4] or 0,
                "top_senders": [(t[0] or "—", t[1]) for t in top]}

    def wipe_all(self) -> None:
        """Remove every index entry (privacy). Note: not a forensic erase."""
        with self._readers_lock:
            for sid in list(self._readers):
                self.release_reader(sid)
        self._msg_cache.clear()
        with self.db._write_lock, self.db.conn as c:
            for t in ("messages_fts", "collection_messages", "collections", "message_tags", "bookmarks", "notes",
                      "attachments", "message_recipients", "messages", "folders", "sources", "tags", "saved_searches",
                      "import_jobs", "export_jobs"):
                c.execute(f"DELETE FROM {t}")
        self.db.vacuum()
