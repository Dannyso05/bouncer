"""Single-page-app shells: lots of script, almost no text."""

from __future__ import annotations

from typing import Optional

from ..verdict import Finding
from . import Response


def detect(r: Response, max_visible: int = 200) -> Optional[Finding]:
    if r.script_count >= 1 and r.visible_len < max_visible and len(r.raw) > 4 * max(r.visible_len, 1):
        return Finding(
            "js_shell",
            f"{r.script_count} script tag(s) but only {r.visible_len} characters of text",
            0.8,
            "shell/script-heavy",
        )
    return None
