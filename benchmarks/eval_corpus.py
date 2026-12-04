"""Score bouncer against the labeled samples in corpus/.

python benchmarks/eval_corpus.py              # print a summary
python benchmarks/eval_corpus.py --max-fp 0   # exit 1 if any good page is blocked (used in CI)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bouncer import check  # noqa: E402


def evaluate(corpus: Path = ROOT / "corpus"):
    labels = yaml.safe_load((corpus / "labels.yaml").read_text(encoding="utf-8"))
    rows = []
    for rel, meta in sorted(labels.items()):
        text = (corpus / rel).read_text(encoding="utf-8")
        v = check(
            text,
            url=meta.get("url"),
            final_url=meta.get("final_url"),
            status_code=meta.get("status"),
        )
        got = "ok" if v.ok else v.category
        rows.append((rel, meta["expect"], got, v))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--max-fp", type=float, default=None, help="max allowed false-positive rate, in percent"
    )
    args = ap.parse_args()

    rows = evaluate()
    good = [r for r in rows if r[1] == "ok"]
    bad = [r for r in rows if r[1] != "ok"]
    fp = [r for r in good if r[2] != "ok"]  # good page blocked
    caught = [r for r in bad if r[2] != "ok"]  # junk blocked
    exact = [r for r in bad if r[2] == r[1]]  # junk blocked with the right category

    for rel, want, got, v in rows:
        mark = "PASS" if (want == "ok") == (got == "ok") else "FAIL"
        print(f"{mark}  {rel:<42} want={want:<13} got={got:<13} {v.rule_id or ''}")

    fp_rate = 100.0 * len(fp) / len(good) if good else 0.0
    print()
    print(
        f"junk caught:        {len(caught)}/{len(bad)} ({100.0 * len(caught) / max(len(bad), 1):.0f}%)"
    )
    print(f"right category:     {len(exact)}/{len(bad)}")
    print(f"false positives:    {len(fp)}/{len(good)} ({fp_rate:.1f}%)")

    if args.max_fp is not None and fp_rate > args.max_fp:
        print(f"\nFalse-positive rate {fp_rate:.1f}% is above the limit of {args.max_fp}%")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
