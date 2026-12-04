"""Tavily: drop junk results from a search or extract response.

    from tavily import TavilyClient
    from bouncer.adapters.tavily import filter_results

    resp = TavilyClient(api_key=...).search("...", include_raw_content=True)
    good, dropped = filter_results(resp)
"""

from __future__ import annotations

from typing import Any, List, Tuple

from ..core import check
from ..verdict import Verdict


def filter_results(response: Any, **kwargs) -> Tuple[List[dict], List[Tuple[dict, Verdict]]]:
    """Return (kept_results, [(dropped_result, verdict), ...]).

    Checks raw_content when present (it is the full page), otherwise the snippet.
    Snippets are short by nature, so the emptiness check is skipped for them.
    """
    results = response.get("results", []) if isinstance(response, dict) else list(response)
    kwargs.setdefault("source", "tavily")
    kept, dropped = [], []
    for item in results:
        raw = item.get("raw_content")
        text = raw if raw else item.get("content", "")
        kw = dict(kwargs)
        if not raw:
            kw.setdefault("min_length", 0)
        v = check(text, url=item.get("url"), **kw)
        (kept if v.ok else dropped).append(item if v.ok else (item, v))
    return kept, dropped
