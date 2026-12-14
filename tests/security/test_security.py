import zipfile

import pytest

from mailscope.domain.exceptions import InvalidFileError, SecurityLimitExceeded
from mailscope.infrastructure.parsers.olm import _OlmReader, check_zip_member
from mailscope.infrastructure.security.paths import safe_join, sanitize_filename, unique_path, write_new_file
from mailscope.infrastructure.security.sanitizer import sanitize_html


def test_sanitizer_blocks_active_and_remote_content():
    raw = ("<p onclick='x()'>oi</p><script>alert(1)</script><style>body{background:url(http://t)}</style>"
           "<img src='http://tracker/x.gif'><img src='file:///C:/secret.png'><img src='cid:ok'>"
           "<iframe src='https://evil'></iframe><form action='http://x'><input name=a></form>"
           "<a href='javascript:alert(1)'>j</a><a href='https://ok.example'>ok</a>"
           "<div style='background:url(http://t)'>d</div><object data='x.swf'></object>")
    out = sanitize_html(raw)
    low = out.lower()
    for bad in ("script", "onclick", "iframe", "<form", "javascript:", "http://tracker", "file:", "url(", "<object", "<style"):
        assert bad not in low, bad
    assert 'src="cid:ok"' in out and 'href="https://ok.example"' in out
    assert out.blocked_remote == 2


def test_sanitizer_malformed():
    assert "x" in sanitize_html("<p><b>x</p></div></span><<<")


@pytest.mark.parametrize("name,expected", [
    ("../../etc/passwd", "passwd"), ("C:\\Windows\\a.exe", "a.exe"), ("CON.txt", "_CON.txt"),
    ('a<>:"|?*.pdf', "a_______.pdf"), ("", "anexo"), ("...", "anexo"),
])
def test_sanitize_filename(name, expected):
    assert sanitize_filename(name) == expected


def test_safe_join_and_no_overwrite(tmp_path):
    p = safe_join(tmp_path, "..", "..", "x.txt")
    assert p.parent == tmp_path.resolve()
    f1 = write_new_file(tmp_path / "a.txt", b"1")
    f2 = write_new_file(tmp_path / "a.txt", b"2")
    assert f1.read_bytes() == b"1" and f2.name == "a (1).txt"
    assert unique_path(tmp_path / "a.txt").name == "a (2).txt"


def test_zip_bomb_and_traversal_guard(tmp_path):
    p = tmp_path / "bomb.olm"
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Accounts/a/com.microsoft.__Messages/Inbox/message_00000.xml", b"\x00" * (60 * 1024 * 1024))
        z.writestr("../evil.txt", b"x")
    with zipfile.ZipFile(p) as z:
        infos = {i.filename: i for i in z.infolist()}
    with pytest.raises(SecurityLimitExceeded):
        check_zip_member(infos["Accounts/a/com.microsoft.__Messages/Inbox/message_00000.xml"])
    with pytest.raises(SecurityLimitExceeded):
        check_zip_member(infos["../evil.txt"])
    r = _OlmReader(p)
    with pytest.raises(SecurityLimitExceeded):
        list(r.iter_messages())
    r.close()


def test_xxe_blocked(tmp_path):
    p = tmp_path / "xxe.olm"
    xml = (b'<?xml version="1.0"?><!DOCTYPE e [<!ENTITY x SYSTEM "file:///C:/Windows/win.ini">]>'
           b"<emails><email><OPFMessageCopySubject>&x;</OPFMessageCopySubject></email></emails>")
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("Accounts/a/com.microsoft.__Messages/Inbox/message_00000.xml", xml)
    r = _OlmReader(p)
    msgs = list(r.iter_messages())
    assert msgs[0].subject is None and msgs[0].warnings  # record rejected, not resolved
    r.close()


def test_plain_zip_is_not_olm(tmp_path):
    p = tmp_path / "x.olm"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("readme.txt", "x")
    with pytest.raises(InvalidFileError):
        _OlmReader(p)


def test_logging_redacts_email_addresses():
    import logging

    from mailscope.infrastructure.logging_setup import RedactingFilter

    flt = RedactingFilter()
    rec = logging.LogRecord("mailscope", logging.INFO, "", 0, "Erro ao ler de %s para joao@empresa.com", ("ana@corp.br",), None)
    assert flt.filter(rec)
    assert "joao@empresa.com" not in rec.msg
    assert "ana@corp.br" not in str(rec.args)
    assert "<email>" in rec.msg and "<email>" in str(rec.args)


def test_pst_guard_handles_corrupt_crash_timeout_and_protected(tmp_path, monkeypatch):
    import subprocess
    from types import SimpleNamespace

    from mailscope.domain.exceptions import CorruptedFileError, ProtectedFileError
    from mailscope.infrastructure.parsers import pst_guard

    p = tmp_path / "broken.pst"
    p.write_bytes(b"!BDN" + b"\x00" * 512)

    # Real subprocess probe on a corrupt PST cleanly raises CorruptedFileError
    with pytest.raises(CorruptedFileError):
        pst_guard.probe_pst_isolated(p, timeout=10.0)

    # Simulated native segfault / Windows access violation (0xC0000005)
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=3221225477, stdout="", stderr=""))
    with pytest.raises(CorruptedFileError, match="libpff"):
        pst_guard.probe_pst_isolated(p)

    # Simulated encrypted/protected message
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=2, stdout="", stderr='{"error":"file is encrypted"}'))
    with pytest.raises(ProtectedFileError):
        pst_guard.probe_pst_isolated(p)

    # Simulated timeout
    def _timeout(*a, **kw):
        raise subprocess.TimeoutExpired("cmd", 1.0)

    monkeypatch.setattr(subprocess, "run", _timeout)
    with pytest.raises(CorruptedFileError, match="Tempo limite"):
        pst_guard.probe_pst_isolated(p)
