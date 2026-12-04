"""Detectors. Each takes a Response and returns a Finding or None."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from ..text import visible_text


@dataclass
class Response:
    """Everything a detector may look at. Built once per check() call."""

    raw: str
    url: str | None
    status_code: int | None
    headers: Mapping[str, str]
    final_url: str | None = None

    def __post_init__(self) -> None:
        self.raw = self.raw or ""
        self.raw_lower = self.raw.lower()
        self.visible, self.script_count = visible_text(self.raw)
        self.visible_lower = self.visible.lower()
        self.visible_len = len(self.visible)
        # Site rules match the site the content actually came from.
        self.url_lower = (self.final_url or self.url or "").lower()
        self.headers = {str(k).lower(): str(v) for k, v in (self.headers or {}).items()}
