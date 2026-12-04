"""@guard: async tools, structured results, and the existing string path."""

import asyncio
import inspect

from bouncer import guard

CF = "<html><head><title>Just a moment...</title></head><body>Checking your browser before accessing site.com</body></html>"
GOOD = (
    "A long and perfectly useful paragraph about how sourdough starters work and how to feed them. "
    * 5
)
# Long enough to not look empty, and only the LinkedIn site rule blocks it.
LINKEDIN = "join linkedin authwall " * 10


def _blocked(value) -> bool:
    return isinstance(value, str) and value.startswith("[bouncer]") and "Do not retry" in value


def test_guard_async_blocks_challenge_and_keeps_clean_page():
    @guard
    async def fetch(url: str) -> str:
        """Fetch a page."""
        return CF if "bad" in url else GOOD

    assert inspect.iscoroutinefunction(fetch)
    assert fetch.__name__ == "fetch"
    assert fetch.__doc__ == "Fetch a page."
    sig = inspect.signature(fetch)
    assert list(sig.parameters) == ["url"]
    assert sig.return_annotation is str

    assert asyncio.run(fetch("https://good.example")) == GOOD
    out = asyncio.run(fetch(url="https://bad.example"))
    assert _blocked(out) and "blocked" in out
    assert CF not in out


def test_guard_parentheses_and_kwargs_preserve_async_signature():
    @guard(mode="block")
    async def fetch(url: str, timeout: int = 5) -> str:
        """Load it."""
        return CF

    assert inspect.iscoroutinefunction(fetch)
    assert fetch.__doc__ == "Load it."
    sig = inspect.signature(fetch)
    assert list(sig.parameters) == ["url", "timeout"]
    assert sig.parameters["timeout"].default == 5
    assert _blocked(asyncio.run(fetch("https://bad.example")))

    @guard()
    async def clean(url: str) -> str:
        return GOOD

    assert asyncio.run(clean("https://good.example")) == GOOD


def test_guard_async_warn_mode_returns_the_page():
    @guard(mode="warn")
    async def fetch(url: str) -> str:
        return CF

    assert asyncio.run(fetch("https://bad.example")) == CF


def test_guard_sync_signature_and_custom_on_block():
    @guard(on_block=lambda v: {"withheld": v.category})
    def fetch(url: str, timeout: int = 5) -> str:
        """Sync fetch."""
        return CF if "bad" in url else GOOD

    assert not inspect.iscoroutinefunction(fetch)
    assert fetch.__name__ == "fetch"
    assert fetch.__doc__ == "Sync fetch."
    sig = inspect.signature(fetch)
    assert list(sig.parameters) == ["url", "timeout"]
    assert fetch("https://good.example") == GOOD
    assert fetch("https://bad.example") == {"withheld": "blocked"}


def test_guard_url_from_later_positional_method_and_keyword():
    @guard
    def fetch(query: str, page: str) -> str:
        return LINKEDIN

    assert _blocked(fetch("sourdough", "https://www.linkedin.com/in/someone"))
    assert "login_wall" in fetch("sourdough", "https://www.linkedin.com/in/someone")
    # No URL anywhere: the site rule must not fire, and the text is not otherwise junk.
    assert fetch("sourdough", "not-a-url") == LINKEDIN

    class Client:
        @guard
        def fetch(self, page: str) -> str:
            return LINKEDIN

    assert _blocked(Client().fetch("https://www.linkedin.com/in/someone"))

    @guard
    def via_keyword(page_url: str, callback: str) -> str:
        return LINKEDIN

    blocked = via_keyword(
        page_url="https://www.linkedin.com/in/someone",
        callback="https://example.com/hook",
    )
    assert _blocked(blocked) and "login_wall" in blocked
    # The example.com URL is not LinkedIn, so preferring page_url is what blocked it.
    assert (
        via_keyword(page_url="https://example.com/hook", callback="https://example.com/hook")
        == LINKEDIN
    )

    @guard
    def callback_only(callback: str) -> str:
        return LINKEDIN

    assert _blocked(callback_only(callback="https://www.linkedin.com/in/someone"))


def test_guard_firecrawl_document_dict_and_object():
    @guard(structured=True)
    def scrape(url: str):
        if "bad" in url:
            return {
                "success": True,
                "data": {
                    "markdown": "please wait",
                    "metadata": {"title": "Just a moment...", "sourceURL": url},
                },
            }
        if "denied" in url:
            return {"markdown": GOOD, "metadata": {"statusCode": 403, "sourceURL": url}}
        return {"markdown": GOOD, "metadata": {"statusCode": 200, "sourceURL": url, "url": url}}

    clean = scrape("https://good.example")
    assert clean["markdown"] == GOOD
    bad = scrape("https://bad.example")
    assert _blocked(bad) and "blocked" in bad
    denied = scrape("https://denied.example")
    assert _blocked(denied) and "blocked" in denied

    class Meta:
        statusCode = 200
        sourceURL = "https://good.example"

    class Doc:
        markdown = GOOD
        metadata = Meta()

    doc = Doc()

    @guard(structured=True)
    def scrape_obj(url: str):
        return doc

    assert scrape_obj("https://good.example") is doc

    class BlockedMeta:
        statusCode = 403
        sourceURL = "https://bad.example"

    class BlockedDoc:
        markdown = ""
        metadata = BlockedMeta()

    @guard(structured=True)
    def scrape_blocked(url: str):
        return BlockedDoc()

    assert _blocked(scrape_blocked("https://bad.example"))


def test_guard_redirect_metadata_does_not_block_a_real_page():
    @guard(structured=True)
    def scrape(url: str):
        return {
            "markdown": GOOD,
            "metadata": {
                "statusCode": 200,
                "sourceURL": "https://shop.example/a",
                "url": "https://other.example/b",
            },
        }

    out = scrape("https://shop.example/a")
    assert out["markdown"] == GOOD


def test_guard_search_hits_filtered_and_all_blocked_replaced():
    response = {
        "query": "sourdough",
        "results": [
            {"url": "https://a.com", "content": "Fine.", "raw_content": None},
            {"url": "https://b.com", "content": GOOD, "raw_content": CF},
            {"url": "https://c.com", "content": "y", "raw_content": GOOD},
        ],
    }

    @guard(structured=True)
    def search(query: str):
        return response

    out = search("sourdough")
    assert out["query"] == "sourdough"
    assert [hit["url"] for hit in out["results"]] == ["https://a.com", "https://c.com"]
    assert [hit["url"] for hit in response["results"]] == [
        "https://a.com",
        "https://b.com",
        "https://c.com",
    ]

    @guard(structured=True)
    def search_all_junk(query: str):
        hits = [{"url": "https://b.com", "content": "x", "raw_content": CF}]
        return hits

    assert _blocked(search_all_junk("sourdough"))

    pages = [GOOD, CF]

    @guard(structured=True)
    def pages_of(url: str):
        return pages

    assert pages_of("https://example.com") == [GOOD]
    assert pages == [GOOD, CF]

    batch = {
        "success": True,
        "data": [
            {"markdown": GOOD, "metadata": {"sourceURL": "https://good.example"}},
            {"markdown": CF, "metadata": {"sourceURL": "https://bad.example"}},
        ],
    }

    @guard(structured=True)
    def crawl(url: str):
        return batch

    crawled = crawl("https://example.com")
    assert [item["markdown"] for item in crawled["data"]] == [GOOD]
    assert len(batch["data"]) == 2


def test_guard_async_document_is_checked():
    @guard(structured=True)
    async def scrape(url: str):
        return {"markdown": CF, "metadata": {"sourceURL": url}}

    assert _blocked(asyncio.run(scrape("https://bad.example")))

    @guard(structured=True)
    async def search(query: str):
        return [{"url": "https://c.com", "raw_content": GOOD, "content": "y"}]

    out = asyncio.run(search("sourdough"))
    assert out[0]["url"] == "https://c.com"


def test_guard_content_getter_checks_custom_shape_and_none_skips():
    @guard(content_getter=lambda page: page["payload"]["html"])
    def fetch(url: str):
        html = CF if "bad" in url else GOOD
        return {"payload": {"html": html}, "n": 1}

    assert fetch("https://good.example") == {"payload": {"html": GOOD}, "n": 1}
    assert _blocked(fetch("https://bad.example"))

    @guard(content_getter=lambda page: None)
    def skip(url: str):
        return {"markdown": CF}

    assert skip("https://bad.example") == {"markdown": CF}

    async def fetch_async(url: str):
        return {"payload": CF}

    wrapped = guard(content_getter=lambda page: page["payload"])(fetch_async)
    assert inspect.iscoroutinefunction(wrapped)
    assert _blocked(asyncio.run(wrapped("https://bad.example")))


def test_guard_unknown_shape_passes_through_unchanged():
    payload = {"not": "text"}

    @guard(mode="block")
    def fetch(url: str):
        return payload

    assert fetch("https://x") is payload

    @guard
    def numbers(url: str):
        return [1, 2, 3]

    assert numbers("https://x") == [1, 2, 3]


def test_guard_structured_results_untouched_by_default():
    hits = {
        "results": [
            {"url": "https://a.example", "content": "Page not found"},
            {"url": "https://b.example", "content": "Short comment: access denied, lol"},
        ]
    }
    comments = [{"body": "Too many requests"}, {"body": "Nice post"}]

    @guard
    def search(q: str) -> dict:
        return hits

    @guard
    def load_comments(url: str) -> list:
        return comments

    # Off by default: lists of short items that aren't web pages stay intact.
    assert search("x") is hits
    assert load_comments("https://forum.example/t/1") is comments
