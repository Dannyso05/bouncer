"""`bouncer` command line.

bouncer report bouncer.jsonl
bouncer report bouncer.jsonl --credit-price 0.00083 --llm-price 3.0
bouncer check page.html --url https://example.com
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from ..core import check

# Rough rule of thumb for English-ish text; override with --chars-per-token.
DEFAULT_CHARS_PER_TOKEN = 4.0


def _load(path: Path):
    rows = []
    with path.open(encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                print(f"skipping bad line {n}", file=sys.stderr)
    return rows


def build_report(
    rows, credit_price: float, llm_price_per_mtok: float, chars_per_token: float
) -> dict:
    total = len(rows)
    flagged = [r for r in rows if r.get("flagged")]
    blocked = [r for r in rows if not r.get("ok", True)]
    by_cat = Counter(r.get("category") for r in flagged)
    by_source = Counter((r.get("source") or "unknown") for r in flagged)
    by_domain = Counter((r.get("domain") or "unknown") for r in flagged)
    # Tokens the LLM did not have to read because bouncer withheld the response.
    saved_chars = sum(r.get("raw_chars") or r.get("chars") or 0 for r in blocked)
    saved_tokens = saved_chars / chars_per_token
    return {
        "checked": total,
        "flagged": len(flagged),
        "flagged_pct": (100.0 * len(flagged) / total) if total else 0.0,
        "blocked": len(blocked),
        "by_category": by_cat.most_common(),
        "by_source": by_source.most_common(),
        "top_domains": by_domain.most_common(10),
        "wasted_credits_usd": len(flagged) * credit_price,
        "tokens_avoided": int(saved_tokens),
        "llm_usd_avoided": saved_tokens / 1_000_000 * llm_price_per_mtok,
    }


def _print_report(rep: dict) -> None:
    print(f"Checked:  {rep['checked']:,}")
    print(
        f"Flagged:  {rep['flagged']:,} ({rep['flagged_pct']:.1f}%)   withheld from LLM: {rep['blocked']:,}"
    )
    if rep["by_category"]:
        print("\nBy category:")
        for cat, n in rep["by_category"]:
            print(f"  {cat:<14}{n:>8,}")
    if rep["by_source"]:
        print("\nBy source:")
        for src, n in rep["by_source"]:
            print(f"  {src:<14}{n:>8,}")
    if rep["top_domains"]:
        print("\nTop domains:")
        for dom, n in rep["top_domains"]:
            print(f"  {dom:<32}{n:>6,}")
    print(f"\nPaid for junk (est.):     ${rep['wasted_credits_usd']:,.2f}")
    print(
        f"LLM tokens avoided (est.): {rep['tokens_avoided']:,}  (~${rep['llm_usd_avoided']:,.2f})"
    )
    print("\nEstimates use the prices you passed; see `bouncer report --help`.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="bouncer")
    sub = ap.add_subparsers(dest="cmd", required=True)

    rp = sub.add_parser("report", help="summarize a bouncer log file")
    rp.add_argument("log", type=Path)
    rp.add_argument(
        "--credit-price",
        type=float,
        default=0.00083,
        help="USD per scrape call (default: Firecrawl Standard, ~$0.00083/credit)",
    )
    rp.add_argument(
        "--llm-price", type=float, default=3.0, help="USD per million input tokens (default 3.0)"
    )
    rp.add_argument("--chars-per-token", type=float, default=DEFAULT_CHARS_PER_TOKEN)
    rp.add_argument("--json", action="store_true", help="print JSON instead of text")

    cp = sub.add_parser("check", help="check one saved response file")
    cp.add_argument("file", type=Path)
    cp.add_argument("--url")
    cp.add_argument("--status", type=int)

    args = ap.parse_args(argv)
    if args.cmd == "report":
        if not args.log.exists():
            print(f"no such file: {args.log}", file=sys.stderr)
            return 2
        rep = build_report(_load(args.log), args.credit_price, args.llm_price, args.chars_per_token)
        if args.json:
            print(json.dumps(rep, indent=2))
        else:
            _print_report(rep)
        return 0
    if args.cmd == "check":
        v = check(
            args.file.read_text(encoding="utf-8", errors="replace"),
            url=args.url,
            status_code=args.status,
        )
        print(v)
        return 0 if v.ok else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
