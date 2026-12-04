"""@guard: wrap any tool function that returns text, so junk never reaches the model."""

from __future__ import annotations

import functools
from collections.abc import Callable
from typing import Any

from ..core import check


def _default_message(v) -> str:
    return (
        f"[bouncer] The fetched content was withheld: {v.category} ({v.reason}). "
        "Do not retry the same request; try another source."
    )


def guard(
    fn: Callable[..., Any] | None = None,
    *,
    url_arg: str | None = "url",
    on_block: Callable = _default_message,
    **check_kwargs,
):
    """Decorator for tool functions that return a string.

    If the result is flagged and blocked, the agent gets a short message instead
    of the junk, which saves tokens and tells it not to retry the same call.

        @guard
        def fetch_page(url: str) -> str: ...

    url_arg     -- name of the argument holding the URL (used for site rules and logs).
    on_block    -- function(verdict) -> what to return instead. Default: a short note.
    check_kwargs-- passed through to bouncer.check (mode, min_length, source, ...).
    """

    def wrap(f):
        @functools.wraps(f)
        def inner(*args, **kwargs):
            result = f(*args, **kwargs)
            if not isinstance(result, str):
                return result
            url = kwargs.get(url_arg) if url_arg else None
            if url is None and args and isinstance(args[0], str) and args[0].startswith("http"):
                url = args[0]
            kw = {"source": f.__name__, **check_kwargs}
            v = check(result, url=url, **kw)
            return result if v.ok else on_block(v)

        return inner

    return wrap(fn) if fn is not None else wrap
