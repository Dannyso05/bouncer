"""HTTP status codes and well-known block headers."""

from __future__ import annotations

from typing import Optional

from ..verdict import Finding
from . import Response


def detect(r: Response) -> Optional[Finding]:
    # Cloudflare sets this header on challenge responses, whatever the status.
    if r.headers.get("cf-mitigated", "").lower() == "challenge":
        return Finding("blocked", "Cloudflare challenge (cf-mitigated header)", 0.99, "status/cf-mitigated")

    code = r.status_code
    if code is None or 200 <= code < 400:
        return None
    if code == 429:
        return Finding("rate_limited", "HTTP 429 Too Many Requests", 0.99, "status/429")
    if code in (401, 403):
        return Finding("blocked", f"HTTP {code}", 0.95, f"status/{code}")
    if code in (404, 410):
        return Finding("not_found", f"HTTP {code}", 0.99, f"status/{code}")
    return Finding("http_error", f"HTTP {code}", 0.95, f"status/{code}")
