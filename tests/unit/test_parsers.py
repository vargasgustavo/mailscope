import hashlib

import pytest

from mailscope.domain.exceptions import InvalidFileError, UnsupportedFormatError
from mailscope.domain.models import SourceFormat
from mailscope.infrastructure.parsers.registry import detect, expand_embedded, open_source


def test_detect_by_content(samples):
    assert detect(samples["eml"]).format is SourceFormat.EML
    assert detect(samples["mbox"]).format is SourceFormat.MBOX
    assert detect(samples["tnef"]).format is SourceFormat.TNEF
    assert detect(samples["olm"]).format is SourceFormat.OLM


def test_wrong_extension_reported(samples):
    d = detect(samples["wrong"])
    assert d.format is SourceFormat.EML and d.extension_mismatch


def test_empty_and_unknown(tmp_path):
    e = tmp_path / "vazio.eml"
    e.write_bytes(b"")
    with pytest.raises(InvalidFileError):
        detect(e)
    u = tmp_path / "x.msg"
    u.write_bytes(b"\x00garbage" * 100)
    with pytest.raises(UnsupportedFormatError):
        detect(u)


def test_eml_full(samples):
    r, _ = open_source(samples["eml"])
    m = expand_embedded(r.get_message(""))
    assert m.subject == "Relatório mensal ✓"
    assert m.sender.address == "projetos@example.com"
    assert [a.address for a in m.to] == ["ana@example.com", "bruno@example.com"]
    assert m.cc[0].name == "José"
    assert m.date.year == 2026 and m.message_id == "<abc123@example.com>"
    assert "relatório" in m.body_text and "<script>" in m.body_html
    names = [a.filename for a in m.attachments]
    assert "Relatorio.pdf" in names and "winmail.dat" in names
    cid = [a for a in m.attachments if a.content_id == "logo1"]
    assert cid and cid[0].inline
    nested = [a for a in m.attachments if a.embedded_message is not None and a.mime_type == "message/rfc822"]
    assert nested and nested[0].embedded_message.subject == "Mensagem original"
    tnef = [a for a in m.attachments if a.filename == "winmail.dat"][0]
    assert tnef.embedded_message is not None
    assert tnef.embedded_message.attachments[0].filename == "planilha.xlsx"
    assert m.mime_tree.content_type == "multipart/mixed"
    assert m.bcc == []  # present-but-empty (not unavailable)


def test_eml_without_subject_or_sender(tmp_path):
    p = tmp_path / "min.eml"
    p.write_bytes(b"To: a@example.com\nDate: invalid\nMIME-Version: 1.0\n\ncorpo")
    m = open_source(p)[0].get_message("")
    assert m.subject is None and m.sender is None and m.date is None
    assert any(w.code == "date" for w in m.warnings)


def test_mbox(samples):
    r, _ = open_source(samples["mbox"])
    msgs = list(r.iter_messages())
    assert [m.subject for m in msgs] == [f"MBOX {i}" for i in range(5)]
    again = r.get_message(msgs[3].source_ref)
    assert again.subject == "MBOX 3"
    assert "From here" in again.body_text  # mboxo escaping preserved body line
    r.close()


def test_tnef(samples):
    r, _ = open_source(samples["tnef"])
    m = r.get_message("")
    assert m.subject == "Assunto TNEF"
    assert [(a.filename, a.read()) for a in m.attachments] == [("a.txt", b"hello"), ("b.bin", b"\x00\x01")]
    assert m.attachments[0].sha256() == hashlib.sha256(b"hello").hexdigest()


def test_tnef_malformed(tmp_path):
    from mailscope.domain.exceptions import CorruptedFileError
    from mailscope.infrastructure.parsers.tnef import parse_tnef_bytes

    with pytest.raises(CorruptedFileError):
        parse_tnef_bytes(b"\x78\x9f\x3e\x22\x00\x00\x01\xff\xff\xff\xff\xff\xff")


def test_olm(samples):
    r, _ = open_source(samples["olm"])
    folders = r.folders()
    assert folders[0].name == "Caixa de Entrada" and folders[0].item_count == 3
    msgs = list(r.iter_messages())
    assert len(msgs) == 3
    m = msgs[1]
    assert m.subject == "Mensagem OLM 1 – ação" and m.sender.address == "mac@example.com"
    assert m.body_html == "<p>Corpo 1</p>" and m.message_id == "<olm1@example.com>"
    assert m.attachments[0].read() == b"anexo 1"
    assert r.get_message(m.source_ref).subject == m.subject
    r.close()


def test_original_unchanged(samples):
    before = {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in samples.items() if k != "dir"}
    for k in before:
        r, _ = open_source(samples[k])
        for m in r.iter_messages():
            for a in m.attachments:
                if a.loader:
                    a.read()
        r.close()
    after = {k: hashlib.sha256(samples[k].read_bytes()).hexdigest() for k in before}
    assert before == after


def test_pst_and_msg_factories_probe_and_corrupt(tmp_path):
    from mailscope.domain.exceptions import CorruptedFileError
    from mailscope.infrastructure.parsers.msg import CFB_SIGNATURE, MsgFactory
    from mailscope.infrastructure.parsers.pst import PST_SIGNATURE, PstFactory

    pst_f = PstFactory()
    msg_f = MsgFactory()
    assert pst_f.available()[0] is True
    assert msg_f.available()[0] is True

    fake_pst = tmp_path / "broken.pst"
    fake_pst.write_bytes(PST_SIGNATURE + b"\x00" * 512)
    assert detect(fake_pst).format is SourceFormat.PST
    with pytest.raises(CorruptedFileError):
        pst_f.open(fake_pst)

    fake_msg = tmp_path / "broken.msg"
    fake_msg.write_bytes(CFB_SIGNATURE + b"\x00" * 512)
    assert msg_f.probe(fake_msg, fake_msg.read_bytes()) > 0
    with pytest.raises(CorruptedFileError):
        msg_f.open(fake_msg).get_message("")


def test_msg_txt_strips_trailing_nul_bytes():
    from types import SimpleNamespace

    from mailscope.infrastructure.parsers.msg import _txt, msg_to_email

    assert _txt("IPM.Note\x00") == "IPM.Note"
    assert _txt(b"image/png\x00") == "image/png"
    fake = SimpleNamespace(
        classType="IPM.Note\x00",
        subject="Aviso\x00",
        sender="Remetente <rem@example.com>\x00",
        header=None,
        messageId="<m1@example.com>\x00",
        recipients=[],
        to="dest@example.com\x00",
        cc="",
        date=None,
        receivedTime=None,
        body="texto\x00",
        htmlBody=b"<img src='cid:img1@x'>\x00",
        rtfBody=None,
        importance=None,
        priority=None,
        isRead=True,
        categories=None,
        conversationTopic=None,
        attachments=[SimpleNamespace(longFilename="foto.png\x00", shortFilename=None, data=b"PNG", mimetype="image/png\x00", cid="img1@x\x00", contentId=None)],
    )
    m = msg_to_email(fake)
    assert m.subject == "Aviso"
    assert m.mapi_properties == {"MessageClass": "IPM.Note"}
    assert m.attachments[0].filename == "foto.png"
    assert m.attachments[0].mime_type == "image/png"
    assert m.attachments[0].content_id == "img1@x"
