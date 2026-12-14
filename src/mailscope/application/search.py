"""Search syntax (RF-004) → parameterized SQL.

Supported operators::

    from:  to:  subject:  body:  attachment:  has:attachment  has:favorite
    after:YYYY-MM-DD  before:YYYY-MM-DD  format:pst  folder:  msgid:  tag:
    category:  is:favorite  is:analyzed  size>N  size<N  (N in bytes, KB or MB)

Free words / "quoted phrases" are full-text matched (FTS5) across subject, sender,
recipients, body and attachment names. Prefix ``-`` negates an operator.
"""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from mailscope.domain.exceptions import SearchSyntaxError
from mailscope.domain.models import SourceFormat

KNOWN = {"from", "to", "subject", "body", "attachment", "has", "after", "before", "format", "folder",
         "msgid", "tag", "category", "is", "kind", "collection"}
_SIZE = re.compile(r"^size([<>])(\d+(?:\.\d+)?)(kb|mb|gb|b)?$", re.I)


@dataclass
class ParsedQuery:
    where: list[str] = field(default_factory=list)
    params: list = field(default_factory=list)
    fts_terms: list[str] = field(default_factory=list)
    highlight: list[str] = field(default_factory=list)

    def sql(self) -> tuple[str, list]:
        where = list(self.where)
        params = list(self.params)
        if self.fts_terms:
            where.insert(0, "m.id IN (SELECT rowid FROM messages_fts WHERE messages_fts MATCH ?)")
            params.insert(0, " AND ".join(self.fts_terms))
        return " AND ".join(where) or "1", params


def _fts_quote(term: str) -> str:
    return '"' + term.replace('"', '""') + '"'


def _date(v: str, key: str) -> float:
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y-%m", "%Y"):
        try:
            return datetime.strptime(v, fmt).timestamp()
        except ValueError:
            continue
    raise SearchSyntaxError(f"Data inválida em '{key}:{v}'. Use AAAA-MM-DD ou DD/MM/AAAA.")


def parse_query(text: str) -> ParsedQuery:
    q = ParsedQuery()
    try:
        tokens = shlex.split(text, posix=True)
    except ValueError as exc:
        raise SearchSyntaxError("Aspas não fechadas na pesquisa.") from exc
    for tok in tokens:
        neg = tok.startswith("-") and len(tok) > 1
        body = tok[1:] if neg else tok
        msize = _SIZE.match(body)
        if msize:
            op, num, unit = msize.groups()
            mult = {"kb": 1024, "mb": 1024**2, "gb": 1024**3}.get((unit or "b").lower(), 1)
            q.where.append(f"{'NOT ' if neg else ''}COALESCE(m.size,0) {op} ?")
            q.params.append(float(num) * mult)
            continue
        key, sep, val = body.partition(":")
        key = key.lower()
        if not sep or key not in KNOWN:
            if sep and key.isalpha() and len(key) < 12 and not val.startswith("//"):
                raise SearchSyntaxError(f"Operador desconhecido '{key}:'. Operadores: {', '.join(sorted(KNOWN))}.")
            if neg:
                q.fts_terms.append(f"NOT {_fts_quote(body)}")
            else:
                q.fts_terms.append(_fts_quote(tok))
                q.highlight.append(tok)
            continue
        if not val:
            raise SearchSyntaxError(f"Valor ausente para '{key}:'.")
        clause, params = _operator(key, val)
        q.where.append(f"NOT ({clause})" if neg else clause)
        q.params.extend(params)
        if key in ("subject", "body", "from", "to") and not neg:
            q.highlight.append(val)
    return q


def _operator(key: str, val: str) -> tuple[str, list]:
    like = f"%{val}%"
    lv = val.lower()
    if key == "from":
        return "(m.sender_addr LIKE ? OR m.sender_name LIKE ?)", [like, like]
    if key == "to":
        return "m.id IN (SELECT message_id FROM message_recipients WHERE address LIKE ? OR name LIKE ?)", [like, like]
    if key == "subject":
        return "m.subject LIKE ?", [like]
    if key == "body":
        return "m.id IN (SELECT rowid FROM messages_fts WHERE messages_fts MATCH ?)", [f"body:{_fts_quote(val)}"]
    if key == "attachment":
        if re.fullmatch(r"\.?[a-z0-9]{1,6}", lv):
            ext = lv.lstrip(".")
            return "m.id IN (SELECT message_id FROM attachments WHERE lower(filename) LIKE ?)", [f"%.{ext}"]
        return "m.id IN (SELECT message_id FROM attachments WHERE filename LIKE ?)", [like]
    if key == "has":
        if lv in ("attachment", "anexo", "attachments"):
            return "m.attachment_count > 0", []
        if lv in ("favorite", "favorito"):
            return "m.id IN (SELECT message_id FROM bookmarks)", []
        if lv in ("note", "nota"):
            return "m.id IN (SELECT message_id FROM notes)", []
        raise SearchSyntaxError(f"'has:{val}' inválido. Use has:attachment, has:favorite ou has:note.")
    if key == "is":
        if lv in ("favorite", "favorito"):
            return "m.id IN (SELECT message_id FROM bookmarks)", []
        if lv in ("analyzed", "analisado", "analisada"):
            return "m.analyzed = 1", []
        if lv in ("unanalyzed", "pendente"):
            return "m.analyzed = 0", []
        raise SearchSyntaxError(f"'is:{val}' inválido. Use is:favorite ou is:analyzed.")
    if key == "after":
        return "m.date_ts >= ?", [_date(val, key)]
    if key == "before":
        return "m.date_ts < ?", [_date(val, key) + (timedelta(days=1).total_seconds() if len(val) >= 8 else 0)]
    if key == "format":
        valid = {f.value for f in SourceFormat}
        if lv not in valid:
            raise SearchSyntaxError(f"Formato '{val}' desconhecido. Válidos: {', '.join(sorted(valid))}.")
        return "s.format = ?", [lv]
    if key == "folder":
        return "f.path LIKE ?", [like]
    if key == "msgid":
        return "m.message_id LIKE ?", [like]
    if key == "tag":
        return ("m.id IN (SELECT mt.message_id FROM message_tags mt JOIN tags t ON t.id=mt.tag_id WHERE t.name = ? COLLATE NOCASE)", [val])
    if key == "collection":
        return ("m.id IN (SELECT cm.message_id FROM collection_messages cm JOIN collections c ON c.id=cm.collection_id WHERE c.name = ? COLLATE NOCASE)", [val])
    if key == "category":
        return "m.categories LIKE ?", [like]
    if key == "kind":
        return "m.kind = ?", [lv]
    raise SearchSyntaxError(f"Operador '{key}' não suportado.")  # pragma: no cover
