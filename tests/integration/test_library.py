import json
import time
from datetime import UTC

import pytest

from mailscope.application.search import parse_query
from mailscope.application.services import Library
from mailscope.domain.contracts import CancelToken
from mailscope.domain.exceptions import OperationCancelled, SearchSyntaxError
from mailscope.infrastructure.exporters.exporters import Exporter, extract_attachments
from mailscope.infrastructure.parsers.eml import parse_eml_bytes


@pytest.fixture
def lib(tmp_path):
    lb = Library(db_path=tmp_path / "idx.db")
    yield lb
    lb.close()


def _open(lib, path):
    sid, info, needs = lib.register(path)
    if needs:
        lib.index_source(sid)
    return sid


def search(lib, q):
    w, p = parse_query(q).sql()
    return lib.db.query_messages(w, p)


def test_index_and_search(lib, samples):
    for k in ("eml", "mbox", "olm", "tnef"):
        _open(lib, samples[k])
    assert lib.db.count_messages("1", []) == 1 + 5 + 3 + 1
    assert len(search(lib, "from:projetos@example.com")) == 6
    assert len(search(lib, "format:olm")) == 3
    assert len(search(lib, "relatorio")) >= 1  # diacritics-insensitive FTS
    assert len(search(lib, "has:attachment attachment:pdf")) == 6
    assert len(search(lib, "after:2026-02-02 format:olm")) == 2
    assert len(search(lib, "before:2026-02-01 format:olm")) == 1
    assert len(search(lib, "subject:\"MBOX 2\"")) == 1
    assert len(search(lib, "-format:mbox")) == 5
    assert len(search(lib, "to:dest@example.com")) == 3


def test_reopen_reuses_index(lib, samples):
    sid = _open(lib, samples["eml"])
    _, _, needs = lib.register(samples["eml"])
    assert not needs
    m = lib.load_message(lib.db.query_messages("m.source_id=?", [sid])[0].id)
    assert m.subject.startswith("Relatório")


@pytest.mark.parametrize("q", ["foo:bar", "after:2026-99-99", "has:xyz", "format:doc", "\"unclosed", "from:"])
def test_search_errors(q):
    with pytest.raises(SearchSyntaxError):
        parse_query(q)


def test_organization(lib, samples):
    _open(lib, samples["mbox"])
    mid = lib.db.query_messages("1", [])[0].id
    assert lib.db.toggle_bookmark(mid)
    lib.db.set_tags(mid, ["auditoria", "Financeiro"])
    lib.db.set_note(mid, "verificar")
    assert len(search(lib, "is:favorite")) == 1
    assert len(search(lib, "tag:auditoria")) == 1
    assert lib.db.note(mid) == "verificar"
    lib.db.save_search("pdfs", "attachment:pdf")
    assert lib.db.saved_searches()[0]["query"] == "attachment:pdf"
    cid = lib.db.create_collection("Auditoria 2026")
    lib.db.add_to_collection(cid, [mid])
    assert len(search(lib, 'collection:"Auditoria 2026"')) == 1
    lib.db.remove_from_collection(cid, [mid])
    assert len(search(lib, 'collection:"Auditoria 2026"')) == 0
    lib.db.delete_collection(cid)
    assert not lib.db.collections()


def test_duplicates_and_compare(lib, samples, tmp_path):
    copy = tmp_path / "copia.eml"
    copy.write_bytes(samples["eml"].read_bytes())
    a = _open(lib, samples["eml"])
    b = _open(lib, copy)
    c = _open(lib, samples["mbox"])
    groups = lib.duplicates()
    assert any(g["kind"] == "exata" and len(g["ids"]) == 2 for g in groups)
    res = lib.compare_sources(a, c)
    assert res["common"] == 0 and len(res["only_b"]) == 5
    assert lib.compare_sources(a, b)["common"] == 1


def test_cancel_index(lib, samples):
    sid, _, _ = lib.register(samples["mbox"])
    tok = CancelToken()
    tok.cancel()
    with pytest.raises(OperationCancelled):
        lib.index_source(sid, cancel=tok)
    assert lib.db.source(sid)["status"] == "partial"


def test_exports(samples, tmp_path):
    m = parse_eml_bytes(samples["eml"].read_bytes())
    m.folder_path = "Entrada/Sub"
    for fmt in ("eml", "html", "txt", "mbox", "csv", "json"):
        dest = tmp_path / fmt
        with Exporter(fmt, dest) as ex:
            ex.add(m)
            ex.add(m)
        assert not ex.report.failures, ex.report.failures
        assert (dest / "relatorio-exportacao.json").exists()
    html = next((tmp_path / "html" / "Entrada" / "Sub").glob("*.html")).read_text("utf-8")
    assert "<script" not in html and "tracker.example" not in html
    data = json.loads((tmp_path / "json" / "metadados.json").read_text("utf-8"))
    assert data[0]["subject"] == m.subject and data[0]["attachments"]
    emls = list((tmp_path / "eml" / "Entrada" / "Sub").glob("*.eml"))
    assert len(emls) == 2 and emls[0].read_bytes() == samples["eml"].read_bytes()
    mbox = (tmp_path / "mbox" / "exportacao.mbox").read_bytes()
    assert mbox.count(b"\nFrom ") + mbox.startswith(b"From ") == 2


def test_tnef_mime_roundtrip(samples, tmp_path):
    from mailscope.infrastructure.exporters.exporters import to_mime_bytes
    from mailscope.infrastructure.parsers.tnef import parse_tnef_bytes

    m = parse_tnef_bytes(samples["tnef"].read_bytes())
    back = parse_eml_bytes(to_mime_bytes(m))
    assert back.subject == "Assunto TNEF"
    assert sorted(a.filename for a in back.attachments) == ["a.txt", "b.bin"]
    assert [a.read() for a in back.attachments if a.filename == "a.txt"] == [b"hello"]


def test_extract_attachments_integrity(samples, tmp_path):
    import hashlib

    m = parse_eml_bytes(samples["eml"].read_bytes())
    rep = extract_attachments([m, m], tmp_path / "out")
    assert not rep.failures
    names = sorted(p.name for p in rep.written)
    assert "Relatorio.pdf" in names and "Relatorio (1).pdf" in names
    pdf = [a for a in m.attachments if a.filename == "Relatorio.pdf"][0]
    assert hashlib.sha256((tmp_path / "out" / "Relatorio.pdf").read_bytes()).hexdigest() == pdf.sha256()


def test_temporary_session_removed(samples):
    lb = Library(temporary=True)
    p = lb.db_path
    _open(lb, samples["eml"])
    lb.close()
    assert not p.exists()


def test_search_100k_performance(lib):
    """T08.13: 100k synthetic indexed records; search target ≤ 500 ms."""
    from datetime import datetime, timedelta

    from mailscope.domain.models import EmailAddress, EmailMessage, SourceFormat, SourceInfo

    sid = lib.db.upsert_source(SourceInfo("synthetic://100k", SourceFormat.MBOX, "sintetico", 0, 0))
    base = datetime(2020, 1, 1, tzinfo=UTC)
    words = ["contrato", "fatura", "reunião", "projeto", "relatório", "orçamento", "viagem", "suporte"]
    batch = []
    for i in range(100_000):
        m = EmailMessage(SourceFormat.MBOX, source_ref=str(i), folder_path=f"Pasta{i % 20}",
                         subject=f"{words[i % 8]} {i}", sender=EmailAddress(f"User {i % 500}", f"u{i % 500}@example.com"),
                         to=[EmailAddress("", "dest@example.com")], date_sent=base + timedelta(minutes=i),
                         body_text=f"texto da mensagem {i} sobre {words[(i * 7) % 8]} e {words[(i * 3) % 8]}")
        batch.append(m)
        if len(batch) == 5000:
            lib.db.insert_batch(sid, batch)
            batch = []
    lib.db.insert_batch(sid, batch)
    for q in ("orcamento", "from:u42@example.com", "fatura after:2020-02-01", "subject:viagem"):
        w, p = parse_query(q).sql()
        t0 = time.perf_counter()
        n = lib.db.count_messages(w, p)
        rows = lib.db.query_messages(w, p, limit=400)
        dt = (time.perf_counter() - t0) * 1000
        print(f"query={q!r} hits={n} {dt:.1f} ms")
        assert rows and dt < 1500  # CI-tolerant bound; target documented in PERFORMANCE_BENCHMARKS.md
