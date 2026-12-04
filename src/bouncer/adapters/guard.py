"""@guard: wrap a tool so junk never reaches the model.

Works for sync and async functions. String results are checked directly.
With ``structured=True``, Firecrawl-style documents and search-hit lists are
checked too. Anything else is returned unchanged unless the caller passes
``content_getter``.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from typing import Any

from ..core import check
from ..verdict import Verdict

# Fields that carry a fetched page, most complete first. Document fields match
# Firecrawl; the rest show up on search hits and generic fetch tools.
_DOC_FIELDS = ("markdown", "html", "raw_html", "rawHtml")
_SNIPPET_FIELDS = ("content", "text", "body")


def _default_message(v: Verdict) -> str:
    return (
        f"[bouncer] The fetched content was withheld: {v.category} ({v.reason}). "
        "Do not retry the same request; try another source."
    )


def _looks_like_url(value: Any) -> bool:
    return isinstance(value, str) and value.startswith("http")


def _find_url(args: tuple, kwargs: dict, url_arg: str | None) -> str | None:
    """URL for site rules: the named argument, else the first http URL we can see."""
    if url_arg:
        named = kwargs.get(url_arg)
        if isinstance(named, str):
            return named
    for arg in args:
        if _looks_like_url(arg):
            return arg
    preferred: str | None = None
    fallback: str | None = None
    for key, value in kwargs.items():
        if key == url_arg or not _looks_like_url(value):
            continue
        if preferred is None and "url" in key.lower():
            preferred = value
        elif fallback is None:
            fallback = value
    return preferred or fallback


def _field(obj: Any, name: str) -> Any:
    if obj is None:
        return None
    if isinstance(obj, dict):
        return obj.get(name)
    return getattr(obj, name, None)


def _string_field(obj: Any, name: str) -> str | None:
    val = _field(obj, name)
    return val if isinstance(val, str) else None


def _metadata(obj: Any) -> Any:
    val = _field(obj, "metadata")
    if val is None or isinstance(val, (str, bytes, int, float, bool, list, tuple)):
        return None
    return val


def _status_code(meta: Any) -> int | None:
    for name in ("statusCode", "status_code"):
        val = _field(meta, name)
        if val is None or isinstance(val, bool):
            continue
        try:
            return int(val)
        except (TypeError, ValueError):
            continue
    return None


def _extract_text(obj: Any) -> tuple[str, bool] | None:
    """Return ``(text, is_snippet)`` when ``obj`` looks like a fetched page.

    A snippet is the short ``content`` / ``text`` / ``body`` blurb search APIs
    return when they did not include the full page. Empty document fields still
    count: an empty scrape is itself a finding.
    """
    for name in _DOC_FIELDS:
        val = _string_field(obj, name)
        if val is not None:
            return val, False
    raw = _string_field(obj, "raw_content")
    if raw:
        return raw, False
    for name in _SNIPPET_FIELDS:
        val = _string_field(obj, name)
        if val is not None:
            return val, True
    if raw is not None:
        return raw, False
    return None


def _describe(obj: Any, fallback_url: str | None) -> dict | None:
    extracted = _extract_text(obj)
    if extracted is None:
        return None
    text, snippet = extracted
    meta = _metadata(obj)
    title = _string_field(meta, "title")
    if title and "<title" not in text[:2000].lower():
        # Markdown drops <title>, same as the Firecrawl adapter.
        text = f"<title>{title}</title>\n{text}"
    asked = _string_field(meta, "sourceURL") or _string_field(meta, "source_url")
    landed = _string_field(meta, "url")
    item_url = _string_field(obj, "url")
    final = landed if asked and landed and landed != asked else None
    return {
        "text": text,
        "url": asked or landed or item_url or fallback_url,
        "status_code": _status_code(meta),
        "final_url": final,
        "snippet": snippet,
    }


def _as_page(obj: Any, fallback_url: str | None) -> dict | None:
    if isinstance(obj, dict):
        data = obj.get("data")
        if isinstance(data, dict):
            described = _describe(data, fallback_url)
            if described is not None:
                return described
    return _describe(obj, fallback_url)


def _check_page(page: dict, kw: dict) -> Verdict:
    params = dict(kw)
    # Snippets are short on purpose. Don't treat that as an empty page.
    if page["snippet"]:
        params.setdefault("min_length", 0)
    if page["status_code"] is not None:
        params.setdefault("status_code", page["status_code"])
    if page["final_url"]:
        params.setdefault("final_url", page["final_url"])
    return check(page["text"], url=page["url"], **params)


def _verdict_for(item: Any, fallback_url: str | None, kw: dict) -> Verdict | None:
    """Verdict for one list element, or None when the element isn't a page."""
    if isinstance(item, str):
        return check(item, url=fallback_url, **kw)
    page = _as_page(item, fallback_url)
    if page is None:
        return None
    return _check_page(page, kw)


def _partition(items: list, fallback_url: str | None, kw: dict) -> tuple[list, list] | None:
    kept: list = []
    blocked: list[Verdict] = []
    saw = False
    for item in items:
        verdict = _verdict_for(item, fallback_url, kw)
        if verdict is None:
            kept.append(item)
            continue
        saw = True
        if verdict.ok:
            kept.append(item)
        else:
            blocked.append(verdict)
    if not saw:
        return None
    return kept, blocked


def _strongest(verdicts: list[Verdict]) -> Verdict:
    return max(verdicts, key=lambda v: v.confidence)


# Returned by the sequence screener when nothing in the list was a page.
_SKIP = object()


def guard(
    fn: Callable[..., Any] | None = None,
    *,
    url_arg: str | None = "url",
    on_block: Callable = _default_message,
    content_getter: Callable[[Any], str | None] | None = None,
    structured: bool = False,
    **check_kwargs: Any,
):
    """Decorator for a tool whose result may be junk.

    Sync and async functions both work, with or without arguments:

        @guard
        def fetch_page(url: str) -> str: ...

        @guard(mode="warn")
        async def fetch_page(url: str) -> str: ...

    A blocked result is replaced with ``on_block(verdict)`` (by default a short
    note that tells the agent not to retry). A clean result is returned as the
    tool produced it.

    Strings are checked directly. With ``structured=True`` (off by default),
    these non-string shapes are checked too:

    - a Firecrawl-style document: dict or object with ``markdown``, ``html``,
      ``raw_html`` or ``rawHtml``, including a ``{"data": {...}}`` envelope.
      ``metadata`` supplies the title, status code and URL when present.
      A ``data`` list (a crawl batch) is checked item by item.
    - a search response: ``{"results": [...]}`` or a bare list. Each string or
      hit (``raw_content``, else ``content`` / ``text`` / ``body``) is checked.
      Hits that pass are kept. If every checked item is blocked, the note is
      returned instead of an empty list.

    Off by default because any item with a ``content`` / ``text`` / ``body``
    string counts as a page, so short entries of lists that aren't web pages
    (comments, chat messages) could be dropped.

    Any other value is returned unchanged. Pass ``content_getter`` to pull text
    out of a custom shape. It receives the tool result and should return the
    text to check, or ``None`` to skip the check. On a pass, the original
    result is what the caller gets back.

    url_arg      -- argument that holds the URL. Also accepted: the first
                    positional ``http`` URL, then any keyword whose value is an
                    ``http`` URL (names containing ``url`` win).
    on_block     -- ``function(verdict) -> replacement``. Default: a short note.
    content_getter -- ``function(result) -> str | None`` for custom shapes.
    structured   -- also check documents and search-hit lists (see above).
    check_kwargs -- passed through to ``bouncer.check`` (mode, min_length, ...).
    """

    def _decide(verdict: Verdict, original: Any) -> Any:
        return original if verdict.ok else on_block(verdict)

    def _screen(func: Callable[..., Any], result: Any, args: tuple, kwargs: dict) -> Any:
        url = _find_url(args, kwargs, url_arg)
        kw = {"source": func.__name__, **check_kwargs}

        if isinstance(result, str):
            return _decide(check(result, url=url, **kw), result)

        if content_getter is not None:
            extracted = content_getter(result)
            if not isinstance(extracted, str):
                return result
            return _decide(check(extracted, url=url, **kw), result)

        if not structured:
            return result

        def screen_items(original: Any, items: list, rebuild: Callable[[list], Any]) -> Any:
            parted = _partition(items, url, kw)
            if parted is None:
                return _SKIP
            kept, blocked = parted
            if not blocked:
                return original
            if not kept:
                return on_block(_strongest(blocked))
            return rebuild(kept)

        if isinstance(result, dict):
            for key in ("results", "data"):
                seq = result.get(key)
                if not isinstance(seq, list):
                    continue

                def rebuild_dict(kept: list, key: str = key) -> dict:
                    return {**result, key: kept}

                screened = screen_items(result, seq, rebuild_dict)
                if screened is not _SKIP:
                    return screened

        if isinstance(result, list):
            screened = screen_items(result, result, lambda kept: kept)
            if screened is not _SKIP:
                return screened

        page = _as_page(result, url)
        if page is None:
            return result
        return _decide(_check_page(page, kw), result)

    def wrap(func: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_inner(*args: Any, **kwargs: Any) -> Any:
                result = await func(*args, **kwargs)
                return _screen(func, result, args, kwargs)

            return async_inner

        @functools.wraps(func)
        def inner(*args: Any, **kwargs: Any) -> Any:
            result = func(*args, **kwargs)
            return _screen(func, result, args, kwargs)

        return inner

    return wrap(fn) if fn is not None else wrap
