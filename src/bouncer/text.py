"""Helpers to turn raw HTML or markdown into the visible text a reader would see."""

from __future__ import annotations

import re
from html.parser import HTMLParser

_TAG_RE = re.compile(r"<\s*(html|body|div|head|script|meta|p|span)\b", re.I)
_MD_NOISE_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)|\[([^\]]*)\]\([^)]*\)|[#*_>`|-]{1,}")


def looks_like_html(raw: str) -> bool:
    return len(_TAG_RE.findall(raw[:20000])) >= 2


class _Visible(HTMLParser):
    _SKIP = {"script", "style", "noscript", "template", "svg", "head"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.scripts = 0
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._SKIP:
            self._skip_depth += 1
        if tag == "script":
            self.scripts += 1

    def handle_endtag(self, tag):
        if tag in self._SKIP and self._skip_depth:
            self._skip_depth -= 1

    def handle_data(self, data):
        if not self._skip_depth:
            self.parts.append(data)


def visible_text(raw: str) -> tuple[str, int]:
    """Return (visible_text, script_tag_count). Works on HTML, markdown or plain text."""
    if not raw:
        return "", 0
    if looks_like_html(raw):
        p = _Visible()
        try:
            p.feed(raw)
            p.close()
        except Exception:  # malformed HTML should never crash a check
            pass
        text = " ".join(p.parts)
        scripts = p.scripts
    else:
        # markdown: keep link text, drop link targets, images and formatting marks
        text = _MD_NOISE_RE.sub(lambda m: m.group(1) or " ", raw)
        scripts = 0
    return re.sub(r"\s+", " ", text).strip(), scripts
