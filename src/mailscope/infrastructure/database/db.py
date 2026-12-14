"""SQLite + FTS5 persistence. Stores references to sources, never copies of files."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from mailscope.domain.models import EmailFolder, EmailMessage, SourceInfo
from mailscope.infrastructure.security.limits import LIMITS

MIGRATIONS: list[str] = [
    # v1
    """
    CREATE TABLE sources(
        id INTEGER PRIMARY KEY, path TEXT NOT NULL UNIQUE, format TEXT NOT NULL,
        display_name TEXT NOT NULL, size INTEGER, mtime REAL, status TEXT NOT NULL DEFAULT 'new',
        message_count INTEGER DEFAULT 0, indexed_at REAL, extension_mismatch INTEGER DEFAULT 0,
        error TEXT
    );
    CREATE TABLE folders(
        id INTEGER PRIMARY KEY, source_id INTEGER NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
        path TEXT NOT NULL, name TEXT NOT NULL, item_count INTEGER,
        UNIQUE(source_id, path)
    );
    CREATE TABLE messages(
        id INTEGER PRIMARY KEY, source_id INTEGER NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
        folder_id INTEGER REFERENCES folders(id) ON DELETE SET NULL,
        source_ref TEXT NOT NULL, kind TEXT, message_id TEXT, in_reply_to TEXT, thread_key TEXT,
        subject TEXT, sender_name TEXT, sender_addr TEXT, recipients TEXT, date_ts REAL,
        size INTEGER, attachment_count INTEGER DEFAULT 0, priority TEXT, importance TEXT,
        categories TEXT, content_hash TEXT, warnings INTEGER DEFAULT 0,
        analyzed INTEGER DEFAULT 0
    );
    CREATE INDEX ix_messages_source ON messages(source_id, folder_id);
    CREATE INDEX ix_messages_date ON messages(date_ts);
    CREATE INDEX ix_messages_msgid ON messages(message_id);
    CREATE INDEX ix_messages_hash ON messages(content_hash);
    CREATE INDEX ix_messages_thread ON messages(thread_key);
    CREATE TABLE attachments(
        id INTEGER PRIMARY KEY, message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
        idx INTEGER NOT NULL, filename TEXT, size INTEGER, mime TEXT, content_id TEXT, inline INTEGER
    );
    CREATE INDEX ix_att_msg ON attachments(message_id);
    CREATE TABLE message_recipients(
        message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
        kind TEXT NOT NULL, name TEXT, address TEXT
    );
    CREATE INDEX ix_rcpt_msg ON message_recipients(message_id);
    CREATE TABLE tags(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, color TEXT);
    CREATE TABLE message_tags(
        message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
        tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
        PRIMARY KEY(message_id, tag_id)
    );
    CREATE TABLE bookmarks(message_id INTEGER PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE, created REAL);
    CREATE TABLE notes(message_id INTEGER PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE, text TEXT, updated REAL);
    CREATE TABLE saved_searches(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, query TEXT NOT NULL);
    CREATE TABLE import_jobs(id INTEGER PRIMARY KEY, source_id INTEGER, status TEXT, started REAL, finished REAL, detail TEXT);
    CREATE TABLE export_jobs(id INTEGER PRIMARY KEY, kind TEXT, status TEXT, started REAL, finished REAL, detail TEXT);
    CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT);
    CREATE VIRTUAL TABLE messages_fts USING fts5(
        subject, sender, recipients, body, attachments,
        tokenize='unicode61 remove_diacritics 2'
    );
    """,
    # v2 — virtual collections (RF-009)
    """
    CREATE TABLE collections(
        id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, created REAL
    );
    CREATE TABLE collection_messages(
        collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
        message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
        PRIMARY KEY(collection_id, message_id)
    );
    """,
]


@dataclass(slots=True)
class MessageRow:
    id: int
    source_id: int
    source_ref: str
    subject: str | None
    sender: str
    recipients: str
    date_ts: float | None
    size: int | None
    attachment_count: int
    format: str
    folder: str
    favorite: bool
    importance: str | None


def thread_key(m: EmailMessage) -> str:
    if m.references:
        return m.references[0].lower()
    if m.in_reply_to:
        return m.in_reply_to.lower()
    if m.message_id:
        return m.message_id.lower()
    subj = (m.conversation_topic or m.subject or "").strip().lower()
    import re

    subj = re.sub(r"^((re|res|fw|fwd|enc|rv|tr)\s*:\s*)+", "", subj)
    return f"subj:{subj}"


class Database:
    def __init__(self, path: Path | str):
        self.path = str(path)
        self._local = threading.local()
        self._write_lock = threading.Lock()
        self._conns: list[sqlite3.Connection] = []
        self.migrate()

    # One connection per thread (tracked so close() releases every handle on Windows).
    @property
    def conn(self) -> sqlite3.Connection:
        c = getattr(self._local, "conn", None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=30, check_same_thread=False)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA synchronous=NORMAL")
            self._local.conn = c
            with self._write_lock:
                self._conns.append(c)
        return c

    def close(self) -> None:
        with self._write_lock:
            for c in self._conns:
                try:
                    c.close()
                except Exception:  # noqa: BLE001
                    pass
            self._conns.clear()
        self._local.conn = None

    def migrate(self) -> None:
        c = self.conn
        c.execute("CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, applied_at REAL)")
        current = c.execute("SELECT COALESCE(MAX(version),0) FROM schema_migrations").fetchone()[0]
        for v, sql in enumerate(MIGRATIONS, 1):
            if v > current:
                with c:
                    c.executescript(sql)
                    c.execute("INSERT INTO schema_migrations VALUES(?,?)", (v, time.time()))

    # ---- sources ---------------------------------------------------------
    def upsert_source(self, info: SourceInfo) -> int:
        with self._write_lock, self.conn as c:
            row = c.execute("SELECT id FROM sources WHERE path=?", (info.path,)).fetchone()
            if row:
                c.execute("UPDATE sources SET format=?, display_name=?, size=?, mtime=?, extension_mismatch=? WHERE id=?",
                          (info.format.value, info.display_name, info.size, info.mtime, int(info.extension_mismatch), row[0]))
                return row[0]
            cur = c.execute(
                "INSERT INTO sources(path, format, display_name, size, mtime, extension_mismatch) VALUES(?,?,?,?,?,?)",
                (info.path, info.format.value, info.display_name, info.size, info.mtime, int(info.extension_mismatch)))
            return cur.lastrowid

    def source(self, source_id: int) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM sources WHERE id=?", (source_id,)).fetchone()

    def sources(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM sources ORDER BY display_name").fetchall()

    def set_source_status(self, source_id: int, status: str, error: str | None = None) -> None:
        with self._write_lock, self.conn as c:
            c.execute(
                "UPDATE sources SET status=?, error=?, indexed_at=CASE WHEN ?='indexed' THEN ? ELSE indexed_at END,"
                " message_count=(SELECT COUNT(*) FROM messages WHERE source_id=?) WHERE id=?",
                (status, error, status, time.time(), source_id, source_id))

    def clear_source(self, source_id: int) -> None:
        with self._write_lock, self.conn as c:
            c.execute("DELETE FROM messages_fts WHERE rowid IN (SELECT id FROM messages WHERE source_id=?)", (source_id,))
            c.execute("DELETE FROM messages WHERE source_id=?", (source_id,))
            c.execute("DELETE FROM folders WHERE source_id=?", (source_id,))

    def remove_source(self, source_id: int) -> None:
        self.clear_source(source_id)
        with self._write_lock, self.conn as c:
            c.execute("DELETE FROM sources WHERE id=?", (source_id,))

    # ---- folders ---------------------------------------------------------
    def ensure_folder(self, source_id: int, path: str, name: str | None = None, count: int | None = None) -> int:
        c = self.conn
        row = c.execute("SELECT id FROM folders WHERE source_id=? AND path=?", (source_id, path)).fetchone()
        if row:
            if count is not None:
                c.execute("UPDATE folders SET item_count=? WHERE id=?", (count, row[0]))
            return row[0]
        return c.execute("INSERT INTO folders(source_id, path, name, item_count) VALUES(?,?,?,?)",
                         (source_id, path, name or path.rsplit("/", 1)[-1] or path, count)).lastrowid

    def save_folders(self, source_id: int, folders: Iterable[EmailFolder]) -> None:
        with self._write_lock, self.conn:
            for f in folders:
                self.ensure_folder(source_id, f.path, f.name, f.item_count)

    def folders(self, source_id: int) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT f.*, (SELECT COUNT(*) FROM messages m WHERE m.folder_id=f.id) AS indexed "
            "FROM folders f WHERE source_id=? ORDER BY path", (source_id,)).fetchall()

    # ---- messages --------------------------------------------------------
    def insert_batch(self, source_id: int, batch: list[EmailMessage]) -> None:
        if not batch:
            return
        with self._write_lock, self.conn as c:
            folder_ids: dict[str, int] = {}
            for m in batch:
                fid = folder_ids.get(m.folder_path)
                if fid is None:
                    fid = folder_ids[m.folder_path] = self.ensure_folder(source_id, m.folder_path, m.folder_path.rsplit("/", 1)[-1] or "(raiz)")
                recips = m.to + m.cc + (m.bcc or [])
                rtext = "; ".join(a.display() for a in recips)
                cur = c.execute(
                    "INSERT INTO messages(source_id, folder_id, source_ref, kind, message_id, in_reply_to, thread_key,"
                    " subject, sender_name, sender_addr, recipients, date_ts, size, attachment_count, priority,"
                    " importance, categories, content_hash, warnings) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (source_id, fid, m.source_ref, m.kind.value, m.message_id, m.in_reply_to, thread_key(m),
                     m.subject, m.sender.name if m.sender else None, m.sender.address if m.sender else None,
                     rtext, m.date.timestamp() if m.date else None, m.size, len(m.attachments), m.priority,
                     m.importance, json.dumps(m.categories) if m.categories else None, m.content_hash(),
                     len(m.warnings)))
                mid = cur.lastrowid
                c.executemany("INSERT INTO message_recipients VALUES(?,?,?,?)",
                              [(mid, k, a.name, a.address) for k, lst in (("to", m.to), ("cc", m.cc), ("bcc", m.bcc or [])) for a in lst])
                c.executemany("INSERT INTO attachments(message_id, idx, filename, size, mime, content_id, inline) VALUES(?,?,?,?,?,?,?)",
                              [(mid, i, a.filename, a.size, a.mime_type, a.content_id, int(a.inline)) for i, a in enumerate(m.attachments)])
                c.execute("INSERT INTO messages_fts(rowid, subject, sender, recipients, body, attachments) VALUES(?,?,?,?,?,?)",
                          (mid, m.subject or "", m.sender.display() if m.sender else "", rtext,
                           m.best_text()[: LIMITS.max_index_body_chars], " ".join(a.filename for a in m.attachments)))

    def message(self, mid: int) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT m.*, s.path AS source_path, s.format AS format, f.path AS folder_path "
            "FROM messages m JOIN sources s ON s.id=m.source_id LEFT JOIN folders f ON f.id=m.folder_id WHERE m.id=?",
            (mid,)).fetchone()

    def query_messages(self, where: str, params: list, order: str = "m.date_ts DESC", limit: int = 500,
                       offset: int = 0) -> list[MessageRow]:
        sql = (
            "SELECT m.id, m.source_id, m.source_ref, m.subject, COALESCE(NULLIF(m.sender_name,''), m.sender_addr, '') AS sender,"
            " COALESCE(m.recipients,'') AS recipients, m.date_ts, m.size, m.attachment_count, s.format, COALESCE(f.path,'') AS folder,"
            " EXISTS(SELECT 1 FROM bookmarks b WHERE b.message_id=m.id) AS favorite, m.importance "
            "FROM messages m JOIN sources s ON s.id=m.source_id LEFT JOIN folders f ON f.id=m.folder_id "
            f"WHERE {where or '1'} ORDER BY {order} LIMIT ? OFFSET ?"
        )
        rows = self.conn.execute(sql, [*params, limit, offset]).fetchall()
        return [MessageRow(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9], r[10], bool(r[11]), r[12]) for r in rows]

    def count_messages(self, where: str, params: list) -> int:
        return self.conn.execute(
            f"SELECT COUNT(*) FROM messages m JOIN sources s ON s.id=m.source_id LEFT JOIN folders f ON f.id=m.folder_id WHERE {where or '1'}",
            params).fetchone()[0]

    def attachments_of(self, mid: int) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM attachments WHERE message_id=? ORDER BY idx", (mid,)).fetchall()

    # ---- organization ----------------------------------------------------
    def toggle_bookmark(self, mid: int) -> bool:
        with self._write_lock, self.conn as c:
            if c.execute("SELECT 1 FROM bookmarks WHERE message_id=?", (mid,)).fetchone():
                c.execute("DELETE FROM bookmarks WHERE message_id=?", (mid,))
                return False
            c.execute("INSERT INTO bookmarks VALUES(?,?)", (mid, time.time()))
            return True

    def set_analyzed(self, mid: int, value: bool) -> None:
        with self._write_lock, self.conn as c:
            c.execute("UPDATE messages SET analyzed=? WHERE id=?", (int(value), mid))

    def set_note(self, mid: int, text: str) -> None:
        with self._write_lock, self.conn as c:
            if text.strip():
                c.execute("INSERT INTO notes VALUES(?,?,?) ON CONFLICT(message_id) DO UPDATE SET text=excluded.text, updated=excluded.updated",
                          (mid, text, time.time()))
            else:
                c.execute("DELETE FROM notes WHERE message_id=?", (mid,))

    def note(self, mid: int) -> str:
        r = self.conn.execute("SELECT text FROM notes WHERE message_id=?", (mid,)).fetchone()
        return r[0] if r else ""

    def tags(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT t.*, (SELECT COUNT(*) FROM message_tags mt WHERE mt.tag_id=t.id) AS n FROM tags t ORDER BY name").fetchall()

    def tags_of(self, mid: int) -> list[str]:
        return [r[0] for r in self.conn.execute(
            "SELECT t.name FROM tags t JOIN message_tags mt ON mt.tag_id=t.id WHERE mt.message_id=? ORDER BY t.name", (mid,))]

    def set_tags(self, mid: int, names: list[str]) -> None:
        with self._write_lock, self.conn as c:
            c.execute("DELETE FROM message_tags WHERE message_id=?", (mid,))
            for n in {x.strip() for x in names if x.strip()}:
                c.execute("INSERT OR IGNORE INTO tags(name) VALUES(?)", (n,))
                tid = c.execute("SELECT id FROM tags WHERE name=?", (n,)).fetchone()[0]
                c.execute("INSERT OR IGNORE INTO message_tags VALUES(?,?)", (mid, tid))

    def saved_searches(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM saved_searches ORDER BY name").fetchall()

    def save_search(self, name: str, query: str) -> None:
        with self._write_lock, self.conn as c:
            c.execute("INSERT INTO saved_searches(name, query) VALUES(?,?) ON CONFLICT(name) DO UPDATE SET query=excluded.query", (name, query))

    def delete_search(self, sid: int) -> None:
        with self._write_lock, self.conn as c:
            c.execute("DELETE FROM saved_searches WHERE id=?", (sid,))

    # ---- virtual collections (RF-009) -------------------------------------
    def collections(self) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT c.*, (SELECT COUNT(*) FROM collection_messages cm WHERE cm.collection_id=c.id) AS n "
            "FROM collections c ORDER BY c.name"
        ).fetchall()

    def create_collection(self, name: str) -> int:
        with self._write_lock, self.conn as c:
            c.execute("INSERT OR IGNORE INTO collections(name, created) VALUES(?,?)", (name.strip(), time.time()))
            return c.execute("SELECT id FROM collections WHERE name=?", (name.strip(),)).fetchone()[0]

    def delete_collection(self, cid: int) -> None:
        with self._write_lock, self.conn as c:
            c.execute("DELETE FROM collections WHERE id=?", (cid,))

    def add_to_collection(self, cid: int, message_ids: Iterable[int]) -> int:
        with self._write_lock, self.conn as c:
            rows = [(cid, int(mid)) for mid in message_ids]
            c.executemany("INSERT OR IGNORE INTO collection_messages(collection_id, message_id) VALUES(?,?)", rows)
            return len(rows)

    def remove_from_collection(self, cid: int, message_ids: Iterable[int]) -> None:
        with self._write_lock, self.conn as c:
            c.executemany("DELETE FROM collection_messages WHERE collection_id=? AND message_id=?",
                          [(cid, int(mid)) for mid in message_ids])

    # ---- jobs --------------------------------------------------------------
    def log_job(self, table: str, status: str, detail: str, source_id: int | None = None) -> None:
        assert table in ("import_jobs", "export_jobs")
        with self._write_lock, self.conn as c:
            if table == "import_jobs":
                c.execute("INSERT INTO import_jobs(source_id, status, started, finished, detail) VALUES(?,?,?,?,?)",
                          (source_id, status, time.time(), time.time(), detail))
            else:
                c.execute("INSERT INTO export_jobs(kind, status, started, finished, detail) VALUES(?,?,?,?,?)",
                          (detail.split(":")[0], status, time.time(), time.time(), detail))

    # ---- maintenance ------------------------------------------------------
    def rebuild_fts(self) -> None:
        with self._write_lock, self.conn as c:
            c.execute("INSERT INTO messages_fts(messages_fts) VALUES('optimize')")

    def cleanup_orphans(self) -> int:
        with self._write_lock, self.conn as c:
            n = c.execute("DELETE FROM messages_fts WHERE rowid NOT IN (SELECT id FROM messages)").rowcount
            n += c.execute("DELETE FROM tags WHERE id NOT IN (SELECT tag_id FROM message_tags)").rowcount
            return n

    def vacuum(self) -> None:
        with self._write_lock:
            self.conn.execute("VACUUM")
