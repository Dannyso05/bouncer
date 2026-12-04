"""Empty or near-empty responses."""

from __future__ import annotations

from typing import Optional

from ..verdict import Finding
from . import Response


def detect(r: Response, min_length: int = 50) -> Optional[Finding]:
    if r.visible_len == 0:
        return Finding("empty", "no visible text", 1.0, "empty/zero")
    if r.visible_len < min_length:
        # Short is suspicious but can be legitimate (a one-line answer), so lower confidence.
        return Finding("empty", f"only {r.visible_len} characters of visible text", 0.6, "empty/short")
    return None
