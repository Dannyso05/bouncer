"""Benchmark Bouncer on real pages saved by other open-source projects.

Nothing here is copied into this repo. The script clones each source (shallow)
into .cache/external/ and reads its saved HTML files as data:

  bad pages:  real Cloudflare / Sucuri block and CAPTCHA pages (2015-2021) kept
              as test fixtures by cloudscraper ports (MIT licensed)
  good pages: real web pages kept as test fixtures by Mozilla Readability
              (Apache-2.0), plus one Google page that embeds reCAPTCHA

    python benchmarks/external.py            # summary + every miss
    python benchmarks/external.py --max-fp 2 # exit 1 if false positives > 2%

Labels come from the source projects' own file names, not from Bouncer.
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bouncer import check  # noqa: E402

CACHE = ROOT / ".cache" / "external"
SOURCES = {
    "VeNoMouS_cloudscraper": "https://github.com/VeNoMouS/cloudscraper",
    "Anorov_cloudflare-scrape": "https://github.com/Anorov/cloudflare-scrape",
    "codemanki_cloudscraper": "https://github.com/codemanki/cloudscraper",
    "mozilla_readability": "https://github.com/mozilla/readability",
}
BAD_PREFIXES = (
    "js_challenge",
    "recaptcha_challenge",
    "cf_recaptcha",
    "bfm_",
    "captcha",
    "access_denied",
    "sucuri_waf",
    "invalid_js_challenge",
)
GOOD_NAMES = {"page_with_recaptcha.html"}
SKIP_NAMES = {
    "requested_page.html",
    "page_with_emails.html",
}  # tiny synthetic stubs, not real pages


def fetch_sources() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        dest = CACHE / name
        if not dest.exists():
            print(f"cloning {url} ...", file=sys.stderr)
            subprocess.run(["git", "clone", "-q", "--depth", "1", url, str(dest)], check=True)


def samples():
    seen = set()
    for name in SOURCES:
        base = CACHE / name
        if name == "mozilla_readability":
            files = sorted((base / "test" / "test-pages").glob("*/source.html"))
            labelled = [(f, "ok") for f in files]
        else:
            labelled = []
            for f in sorted(base.rglob("fixtures/*.htm*")):
                low = f.name.lower()
                if f.name in SKIP_NAMES:
                    continue
                if f.name in GOOD_NAMES:
                    labelled.append((f, "ok"))
                elif low.startswith(BAD_PREFIXES):
                    labelled.append((f, "junk"))
        for f, label in labelled:
            raw = f.read_text(encoding="utf-8", errors="replace")
            digest = hashlib.sha1(raw.encode()).hexdigest()
            if digest in seen:  # the ports share many fixtures
                continue
            seen.add(digest)
            yield f.relative_to(CACHE), label, raw


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-fp", type=float, default=None, help="max false-positive rate, percent")
    args = ap.parse_args()
    fetch_sources()

    good = bad = fp = caught = 0
    misses, false_pos = [], []
    for rel, label, raw in samples():
        # Block pages in the wild come back as 403/503; we pass no status on purpose,
        # to measure what the content alone tells Bouncer (the harder case: a scraper
        # API that wraps the page in a 200).
        v = check(raw)
        if label == "ok":
            good += 1
            if not v.ok:
                fp += 1
                false_pos.append((rel, v))
        else:
            bad += 1
            if not v.ok:
                caught += 1
            else:
                misses.append((rel, v))

    for rel, v in misses:
        print(f"MISS  {rel}  ({v})")
    for rel, v in false_pos:
        print(f"FP    {rel}  ({v})")
    fp_rate = 100.0 * fp / good if good else 0.0
    print()
    print(f"real junk pages caught: {caught}/{bad} ({100.0 * caught / max(bad, 1):.0f}%)")
    print(f"real good pages blocked: {fp}/{good} ({fp_rate:.1f}%)")
    if args.max_fp is not None and fp_rate > args.max_fp:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
