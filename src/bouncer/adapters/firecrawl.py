"""Firecrawl: check a scrape result (SDK object or raw API JSON).

    from firecrawl import Firecrawl
    from bouncer.adapters.firecrawl import check_document

    doc = Firecrawl(api_key=...).scrape(url, formats=["markdown"])
    v = check_document(doc)
"""

from __future__ import annotations

from typing import Any

from ..core import check
from ..verdict import Verdict


def _get(obj: Any, *names: str):
    for n in names:
        if isinstance(obj, dict):
            if obj.get(n) is not None:
                return obj[n]
        elif getattr(obj, n, None) is not None:
            return getattr(obj, n)
    return None


def check_document(doc: Any, **kwargs) -> Verdict:
    """Accepts a Firecrawl Document, its dict form, or the raw API response {"data": {...}}."""
    if isinstance(doc, dict) and "data" in doc and isinstance(doc["data"], dict):
        doc = doc["data"]
    content = _get(doc, "markdown", "html", "raw_html", "rawHtml") or ""
    meta = _get(doc, "metadata") or {}
    status = _get(meta, "statusCode", "status_code")
    url = _get(meta, "sourceURL", "source_url", "url")
    kwargs.setdefault("source", "firecrawl")
    return check(
        content,
        url=url,
        status_code=int(status) if status is not None else None,
        **kwargs,
    )
