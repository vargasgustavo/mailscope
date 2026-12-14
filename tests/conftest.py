"""Synthetic fixtures (no real personal data)."""

from __future__ import annotations

import struct
import zipfile
import zlib
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path

import pytest


def _make_png_1px() -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0)
    idat = zlib.compress(b"\x00\x25\x63\xeb\xff")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


PNG_1PX = _make_png_1px()


def make_tnef(files: list[tuple[str, bytes]], subject: str | None = "Assunto TNEF") -> bytes:
    def attr(level: int, name: int, data: bytes) -> bytes:
        return struct.pack("<BII", level, name, len(data)) + data + struct.pack("<H", sum(data) & 0xFFFF)

    out = b"\x78\x9f\x3e\x22" + struct.pack("<H", 0x1234)
    out += attr(1, 0x00089006, struct.pack("<I", 0x00010000))  # attTnefVersion
    if subject is not None:
        out += attr(1, 0x00018004, subject.encode() + b"\x00")  # attSubject
    for name, data in files:
        out += attr(2, 0x00069002, b"\x00" * 14)  # attAttachRendData
        out += attr(2, 0x00018010, name.encode() + b"\x00")  # attAttachTitle
        out += attr(2, 0x0006800F, data)  # attAttachData
    return out


def make_eml(subject="Relatório mensal ✓", with_tnef=False, with_nested=True, html=True,
             msg_id="<abc123@example.com>") -> bytes:
    m = EmailMessage(policy=SMTP)
    m["From"] = "Equipe de Projetos <projetos@example.com>"
    m["To"] = "Ana <ana@example.com>, bruno@example.com"
    m["Cc"] = "=?utf-8?q?Jos=C3=A9?= <jose@example.com>"
    m["Subject"] = subject
    m["Date"] = "Mon, 05 Jan 2026 10:30:00 -0300"
    m["Message-ID"] = msg_id
    m["Received"] = "from mx.example.com by mx2.example.net; Mon, 05 Jan 2026 10:30:05 -0300"
    m["Authentication-Results"] = "mx2.example.net; spf=pass smtp.mailfrom=example.com; dkim=pass header.d=example.com; dmarc=pass"
    m.set_content("Olá, equipe.\nSegue o relatório atualizado.\n")
    if html:
        m.add_alternative(
            "<html><body><p>Olá, <b>equipe</b>.</p><script>alert(1)</script>"
            "<img src='https://tracker.example/p.gif'><img src='cid:logo1'>"
            "<a href='javascript:alert(1)'>x</a><a href='https://example.com'>site</a>"
            "<iframe src='file:///C:/Windows/win.ini'></iframe></body></html>", subtype="html")
        m.get_payload()[1].add_related(PNG_1PX, maintype="image", subtype="png", cid="<logo1>")
    m.add_attachment(b"%PDF-1.4 fake", maintype="application", subtype="pdf", filename="Relatorio.pdf")
    if with_tnef:
        m.add_attachment(make_tnef([("planilha.xlsx", b"PK-data")]), maintype="application", subtype="ms-tnef", filename="winmail.dat")
    if with_nested:
        inner = EmailMessage(policy=SMTP)
        inner["From"] = "x@example.org"
        inner["Subject"] = "Mensagem original"
        inner.set_content("conteúdo interno")
        m.add_attachment(inner)
    return m.as_bytes()


def make_olm(path: Path, n: int = 3) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        base = "Accounts/conta@example.com/com.microsoft.__Messages/Caixa de Entrada"
        for i in range(n):
            xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<emails><email>
<OPFMessageCopySubject>Mensagem OLM {i} – ação</OPFMessageCopySubject>
<OPFMessageCopySenderAddress><emailAddress OPFContactEmailAddressAddress="mac@example.com" OPFContactEmailAddressName="Usuário Mac"/></OPFMessageCopySenderAddress>
<OPFMessageCopyToAddresses><emailAddress OPFContactEmailAddressAddress="dest@example.com" OPFContactEmailAddressName="Dest"/></OPFMessageCopyToAddresses>
<OPFMessageCopySentTime>2026-02-0{i + 1}T12:00:00</OPFMessageCopySentTime>
<OPFMessageCopyMessageID>&lt;olm{i}@example.com&gt;</OPFMessageCopyMessageID>
<OPFMessageCopyHTMLBody>&lt;p&gt;Corpo {i}&lt;/p&gt;</OPFMessageCopyHTMLBody>
<OPFMessageCopyAttachmentList><messageAttachment OPFAttachmentName="doc{i}.txt" OPFAttachmentURL="Accounts/conta@example.com/com.microsoft.__Attachments/doc{i}.txt" OPFAttachmentContentType="text/plain"/></messageAttachment></OPFMessageCopyAttachmentList>
</email></emails>"""
            xml = xml.replace("/></messageAttachment>", "/>")
            z.writestr(f"{base}/message_{i:05d}.xml", xml.encode())
            z.writestr(f"Accounts/conta@example.com/com.microsoft.__Attachments/doc{i}.txt", f"anexo {i}".encode())
    return path


@pytest.fixture
def samples(tmp_path: Path) -> dict[str, Path]:
    eml = tmp_path / "relatorio.eml"
    eml.write_bytes(make_eml(with_tnef=True))
    wrong = tmp_path / "mensagem.txt"
    wrong.write_bytes(make_eml(subject="Extensão errada", with_nested=False))
    mbox = tmp_path / "caixa.mbox"
    parts = []
    for i in range(5):
        raw = make_eml(subject=f"MBOX {i}", with_nested=False, html=False, msg_id=f"<mbox-{i}@example.com>").replace(b"\r\n", b"\n")
        raw = raw.replace(b"Segue o", b"From here\nSegue o")
        parts.append(b"From sender@example.com Mon Jan  5 10:30:00 2026\n" + raw + b"\n")
    mbox.write_bytes(b"".join(parts))
    tnef = tmp_path / "winmail.dat"
    tnef.write_bytes(make_tnef([("a.txt", b"hello"), ("b.bin", b"\x00\x01")]))
    olm = make_olm(tmp_path / "export.olm")
    return {"eml": eml, "wrong": wrong, "mbox": mbox, "tnef": tnef, "olm": olm, "dir": tmp_path}
