import json

import bouncer
from bouncer import guard
from bouncer.adapters.firecrawl import check_document
from bouncer.adapters.tavily import filter_results
from bouncer.report.cli import build_report, main

CF = "<html><head><title>Just a moment...</title></head><body>Checking your browser before accessing site.com</body></html>"
GOOD = (
    "A long and perfectly useful paragraph about how sourdough starters work and how to feed them. "
    * 5
)


def test_guard_replaces_junk_and_keeps_good():
    @guard
    def fetch(url: str) -> str:
        return CF if "bad" in url else GOOD

    assert fetch("https://good.example") == GOOD
    out = fetch(url="https://bad.example")
    assert out.startswith("[bouncer]") and "blocked" in out


def test_guard_ignores_non_strings():
    @guard(mode="block")
    def fetch(url):
        return {"not": "text"}

    assert fetch("https://x") == {"not": "text"}


def test_firecrawl_dict_and_object_shapes():
    raw = {
        "success": True,
        "data": {"markdown": "", "metadata": {"statusCode": 403, "sourceURL": "https://x.com"}},
    }
    v = check_document(raw)
    assert v.category == "blocked"

    class Meta:
        statusCode = 200
        sourceURL = "https://y.com"

    class Doc:
        markdown = GOOD
        metadata = Meta()

    assert check_document(Doc()).ok


def test_tavily_filter():
    resp = {
        "results": [
            {"url": "https://a.com", "content": "Short snippet that is fine.", "raw_content": None},
            {"url": "https://b.com", "content": "x", "raw_content": CF},
            {"url": "https://c.com", "content": "y", "raw_content": GOOD},
        ]
    }
    kept, dropped = filter_results(resp)
    assert [k["url"] for k in kept] == ["https://a.com", "https://c.com"]
    assert dropped[0][0]["url"] == "https://b.com" and dropped[0][1].category == "blocked"


def test_report_numbers(tmp_path):
    log = tmp_path / "log.jsonl"
    bouncer.configure(str(log))
    try:
        for _ in range(3):
            bouncer.check(CF, url="https://site.com/p", source="firecrawl")
        bouncer.check(GOOD, url="https://ok.com", source="firecrawl")
    finally:
        bouncer.configure(None)
    rows = [json.loads(line) for line in log.read_text().splitlines()]
    rep = build_report(rows, credit_price=0.001, llm_price_per_mtok=3.0, chars_per_token=4.0)
    assert rep["checked"] == 4 and rep["flagged"] == 3 and rep["blocked"] == 3
    assert rep["by_category"] == [("blocked", 3)]
    assert abs(rep["wasted_credits_usd"] - 0.003) < 1e-9
    assert rep["tokens_avoided"] == int(3 * len(CF) / 4)


def test_cli_report_and_check(tmp_path, capsys):
    log = tmp_path / "log.jsonl"
    log.write_text(
        json.dumps(
            {
                "ok": False,
                "flagged": True,
                "category": "captcha",
                "raw_chars": 4000,
                "source": "firecrawl",
                "domain": "a.com",
            }
        )
        + "\n"
    )
    assert main(["report", str(log)]) == 0
    out = capsys.readouterr().out
    assert "captcha" in out and "Flagged:  1" in out

    page = tmp_path / "p.html"
    page.write_text(CF)
    assert main(["check", str(page)]) == 1
    assert main(["report", str(tmp_path / "missing.jsonl")]) == 2
