"""Whitelist-based HTML sanitizer.

Removes scripts, styles with URLs, forms, iframes, objects, event handlers and every
remote / local resource reference. Only ``cid:`` images (resolved by the restricted
viewer from the message's own attachments) and ``data:image/*`` are kept. Links are
kept as text targets but are never followed automatically (viewer decides).
"""

from __future__ import annotations

import html
import re
from html.parser import HTMLParser

from mailscope.infrastructure.security.limits import LIMITS

ALLOWED_TAGS = {
    "a", "abbr", "b", "blockquote", "br", "caption", "center", "code", "col", "colgroup",
    "dd", "del", "div", "dl", "dt", "em", "font", "h1", "h2", "h3", "h4", "h5", "h6", "hr",
    "i", "img", "ins", "li", "ol", "p", "pre", "q", "s", "small", "span", "strike",
    "strong", "sub", "sup", "table", "tbody", "td", "tfoot", "th", "thead", "tr", "tt",
    "u", "ul",
}
# Content of these tags is dropped entirely.
DROP_CONTENT = {"script", "style", "iframe", "object", "embed", "applet", "noscript",
                "template", "svg", "math", "frameset", "frame", "title", "head", "form",
                "select", "textarea", "button", "video", "audio", "canvas"}
VOID = {"br", "hr", "img", "col"}
ALLOWED_ATTRS = {
    "*": {"align", "valign", "dir", "lang", "title", "style", "width", "height",
          "bgcolor", "color"},
    "a": {"href", "name"},
    "img": {"src", "alt", "border"},
    "font": {"face", "size", "color"},
    "td": {"colspan", "rowspan", "nowrap"},
    "th": {"colspan", "rowspan", "nowrap"},
    "table": {"border", "cellpadding", "cellspacing"},
    "ol": {"start", "type"},
}
_SAFE_LINK = re.compile(r"^(https?:|mailto:|#)", re.I)
_SAFE_IMG = re.compile(r"^(cid:|data:image/(png|gif|jpeg|jpg|webp|bmp);base64,)", re.I)
_BAD_CSS = re.compile(r"(url\s*\(|expression\s*\(|@import|javascript:|behavior\s*:|-moz-binding)", re.I)


class _Sanitizer(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.drop_depth = 0
        self.stack: list[str] = []
        self.blocked_remote = 0
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in DROP_CONTENT:
            if tag not in VOID:
                self.drop_depth += 1
            return
        if self.drop_depth or tag not in ALLOWED_TAGS:
            return
        allowed = ALLOWED_ATTRS["*"] | ALLOWED_ATTRS.get(tag, set())
        parts = [tag]
        for name, value in attrs:
            name = (name or "").lower()
            value = value or ""
            if name.startswith("on") or name not in allowed:
                continue
            if name == "style" and _BAD_CSS.search(value):
                continue
            if name == "href":
                v = value.strip()
                if not _SAFE_LINK.match(v):
                    continue
                self.links.append(v)
            if name == "src":
                v = value.strip()
                if not _SAFE_IMG.match(v):
                    self.blocked_remote += 1
                    parts.append('alt="[imagem externa bloqueada]"')
                    continue
            parts.append(f'{name}="{html.escape(value, quote=True)}"')
        if tag == "img" and not any(p.startswith("src=") for p in parts):
            # Do not emit an <img> without a safe source.
            self.out.append("<span>[imagem bloqueada]</span>")
            return
        self.out.append("<" + " ".join(parts) + ">")
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag.lower() not in VOID and self.stack and self.stack[-1] == tag.lower():
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in DROP_CONTENT:
            if self.drop_depth:
                self.drop_depth -= 1
            return
        if self.drop_depth or tag not in ALLOWED_TAGS or tag in VOID:
            return
        if tag in self.stack:
            while self.stack:
                t = self.stack.pop()
                self.out.append(f"</{t}>")
                if t == tag:
                    break

    def handle_data(self, data):
        if not self.drop_depth:
            self.out.append(html.escape(data, quote=False))

    def result(self) -> str:
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        return "".join(self.out)


class SanitizedHtml(str):
    blocked_remote: int = 0


def sanitize_html(raw: str) -> SanitizedHtml:
    if len(raw) > LIMITS.max_html_render_size:
        raw = raw[: LIMITS.max_html_render_size]
    p = _Sanitizer()
    try:
        p.feed(raw)
        p.close()
    except Exception:  # noqa: BLE001 - malformed html: fall back to escaped text
        return SanitizedHtml("<pre>" + html.escape(html_to_text(raw)) + "</pre>")
    s = SanitizedHtml(p.result())
    s.blocked_remote = p.blocked_remote
    return s


class _Text(HTMLParser):
    BLOCK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "hr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in DROP_CONTENT:
            self.skip += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in DROP_CONTENT and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_to_text(raw: str) -> str:
    p = _Text()
    try:
        p.feed(raw)
        p.close()
    except Exception:  # noqa: BLE001
        return re.sub(r"<[^>]+>", " ", raw)
    text = "".join(p.parts)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def text_to_html(text: str) -> str:
    esc = html.escape(text)
    esc = re.sub(r"(https?://[^\s<>&\"]+)", r'<a href="\1">\1</a>', esc)
    return f'<pre style="white-space: pre-wrap; font-family: Segoe UI, sans-serif;">{esc}</pre>'
