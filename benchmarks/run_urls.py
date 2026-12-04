"""Measure how much junk a scraping API returns for a list of URLs.

This is the "measure first" experiment: feed it URLs sampled from a fixed
source (not hand-picked), and it scrapes each one through Firecrawl, runs
bouncer on the result, and prints the same report as `bouncer report`.

    export FIRECRAWL_API_KEY=fc-...
    python benchmarks/run_urls.py urls.txt --out runs/2026-12-05 --limit 500

Each raw response is saved under --out so you can label misses and add them
to corpus/. Costs one Firecrawl credit per URL. Uses only the standard library.
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from hashlib import sha1
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import bouncer  # noqa: E402
from bouncer.adapters.firecrawl import check_document  # noqa: E402
from bouncer.report.cli import _load, _print_report, build_report  # noqa: E402

API = "https://api.firecrawl.dev/v2/scrape"


def _post(url: str, key: str, timeout: float) -> tuple:
    req = urllib.request.Request(
        API,
        data=json.dumps({"url": url, "formats": ["markdown"]}).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8")), {}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        return (
            e.code,
            {"success": False, "http_status": e.code, "error": _redact(body[:500], key)},
            dict(e.headers),
        )
    except Exception as e:  # network errors: record and move on
        return 0, {"success": False, "error": _redact(type(e).__name__ + ": " + str(e), key)}, {}


def scrape(url: str, key: str, timeout: float = 90.0, retries: int = 3) -> dict:
    """POST to Firecrawl; on 429 (rate limit) wait and try again."""
    for attempt in range(retries + 1):
        code, data, headers = _post(url, key, timeout)
        if code != 429 or attempt == retries:
            return data
        wait = 60.0
        with contextlib.suppress(ValueError):
            wait = max(5.0, float(headers.get("Retry-After") or headers.get("retry-after") or 60))
        print(f"    rate limited; waiting {wait:.0f}s and retrying", flush=True)
        time.sleep(wait)
    return data


def _redact(text: str, key: str) -> str:
    """Never let any part of the API key reach a log or a saved file."""
    text = text.replace(key, "fc-***")
    return re.sub(r"fc-\S+", "fc-***", text)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", type=Path, help="text file, one URL per line")
    ap.add_argument("--out", type=Path, default=Path("runs") / time.strftime("%Y%m%d-%H%M%S"))
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument(
        "--delay",
        type=float,
        default=6.5,
        help="seconds between calls (default 6.5: Firecrawl's free plan allows about 10 a minute)",
    )
    ap.add_argument("--resume", action="store_true", help="skip URLs already saved in --out")
    args = ap.parse_args()

    key = (os.environ.get("FIRECRAWL_API_KEY") or "").strip()
    if not key:
        print("Set FIRECRAWL_API_KEY first.", file=sys.stderr)
        return 2
    if not re.fullmatch(r"fc-[A-Za-z0-9_-]+", key):
        # A key pasted while a non-English input method was on comes through garbled.
        print(
            "FIRECRAWL_API_KEY doesn't look like a Firecrawl key (fc- followed by letters and digits).",
            file=sys.stderr,
        )
        print("Copy it again from the Firecrawl dashboard; nothing was sent.", file=sys.stderr)
        return 2

    urls = [
        u.strip() for u in args.urls.read_text().splitlines() if u.strip() and not u.startswith("#")
    ]
    urls = urls[: args.limit] if args.limit else urls
    (args.out / "raw").mkdir(parents=True, exist_ok=True)
    log = args.out / "bouncer.jsonl"
    bouncer.configure(str(log))

    errors = 0
    verdict_lines = []
    print(
        f"{len(urls)} URLs, about {len(urls) * args.delay / 60:.0f} min at one call every {args.delay}s",
        flush=True,
    )
    for i, url in enumerate(urls, 1):
        name = sha1(url.encode()).hexdigest()[:12]
        saved = args.out / "raw" / f"{name}.json"
        if args.resume and saved.exists():
            data = json.loads(saved.read_text(encoding="utf-8"))["response"]
            if data.get("success"):
                bouncer.configure(None)  # already in the log from the earlier run
                v = check_document(data)
                bouncer.configure(str(log))
                verdict_lines.append(
                    f"{'OK' if not v.flagged else v.category} {url} {name} {v.rule_id or ''}".rstrip()
                )
                continue
        data = scrape(url, key)
        (args.out / "raw" / f"{name}.json").write_text(
            json.dumps({"url": url, "response": data}, ensure_ascii=False), encoding="utf-8"
        )
        if not data.get("success"):
            errors += 1
            print(f"[{i}/{len(urls)}] API ERROR {url}: {str(data.get('error'))[:80]}")
            verdict_lines.append(f"API_ERROR {url} {name}")
        else:
            v = check_document(data)
            print(f"[{i}/{len(urls)}] {v} {url}")
            verdict_lines.append(
                f"{'OK' if not v.flagged else v.category} {url} {name} {v.rule_id or ''}".rstrip()
            )
        time.sleep(args.delay)

    bouncer.configure(None)
    import contextlib
    import io

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        print(f"URLs: {len(urls)}   API errors (not charged, not in the report): {errors}\n")
        if log.exists():
            _print_report(build_report(_load(log), 0.00083, 3.0, 4.0))
        print("\nPer URL:")
        for line in verdict_lines:
            print(line)
    summary = buf.getvalue()
    (args.out / "summary.txt").write_text(summary, encoding="utf-8")
    print()
    print(summary.split("\nPer URL:")[0])
    print(f"\nSummary saved to {args.out / 'summary.txt'}; raw responses in {args.out / 'raw'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
