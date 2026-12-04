"""Optional local logging. Off by default; never stores response content."""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

_lock = threading.Lock()
_path: Optional[Path] = None


def configure(log_path: Optional[str] = None) -> None:
    """Start (or stop, with None) writing one JSON line per check to log_path.

    The env var BOUNCER_LOG does the same without code changes.
    """
    global _path
    _path = Path(log_path) if log_path else None


def _target() -> Optional[Path]:
    if _path is not None:
        return _path
    env = os.environ.get("BOUNCER_LOG")
    return Path(env) if env else None


def record(verdict, *, url, source, chars, raw_chars) -> None:
    path = _target()
    if path is None:
        return
    row = {
        "ts": round(time.time(), 3),
        "domain": urlparse(url).netloc if url else None,
        "source": source,
        "ok": verdict.ok,
        "flagged": verdict.flagged,
        "category": verdict.category,
        "rule_id": verdict.rule_id,
        "confidence": verdict.confidence,
        "chars": chars,          # visible characters (what an LLM would read)
        "raw_chars": raw_chars,  # raw size, for token estimates
    }
    line = json.dumps(row, ensure_ascii=False)
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
