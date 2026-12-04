"""Tavily: drop junk results from a search or extract response.

from tavily import TavilyClient
from bouncer.adapters.tavily import filter_results

resp = TavilyClient(api_key=...).search("...", include_raw_content=True)
good, dropped = filter_results(resp)
"""

from __future__ import annotations

from typing import Any

from ..core import check
from ..verdict import Verdict


def filter_results(
    response: Any, **kwargs: Any
) -> tuple[list[dict[str, Any]], list[tuple[dict[str, Any], Verdict]]]:
    """Return (kept_results, [(dropped_result, verdict), ...]).

    Checks raw_content when present (it is the full page), otherwise the snippet.
    Snippets are short by nature, so the emptiness check is skipped for them.
    """
    results = response.get("results", []) if isinstance(response, dict) else list(response)
    kwargs.setdefault("source", "tavily")
    kept: list[dict[str, Any]] = []
    dropped: list[tuple[dict[str, Any], Verdict]] = []
    for item in results:
        raw = item.get("raw_content")
        text = raw if raw else item.get("content", "")
        kw = dict(kwargs)
        if not raw:
            kw.setdefault("min_length", 0)
        v = check(text, url=item.get("url"), **kw)
        if v.ok:
            kept.append(item)
        else:
            dropped.append((item, v))
    return kept, dropped
