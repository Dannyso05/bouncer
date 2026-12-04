"""Refuse to let secrets or personal data into the repository.

    python scripts/check_secrets.py              # scan every tracked file
    python scripts/check_secrets.py --staged     # scan what is about to be committed (pre-commit hook)
    python scripts/check_secrets.py --history    # scan every commit ever made, messages included (CI)

Exit code 1 and a list of findings if anything matches. Values are never
printed in full. A false alarm can be allowed by adding the exact string to
.secrets-allowlist (one per line); review those additions carefully.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWLIST = ROOT / ".secrets-allowlist"

PATTERNS = [
    ("Firecrawl API key", r"\bfc-[A-Za-z0-9]{20,}"),
    ("Tavily API key", r"\btvly-[A-Za-z0-9_-]{20,}"),
    ("Anthropic API key", r"\bsk-ant-[A-Za-z0-9_-]{20,}"),
    ("OpenAI-style API key", r"\bsk-(proj-)?[A-Za-z0-9_-]{32,}"),
    ("GitHub token", r"\b(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})"),
    ("AWS access key", r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("Google API key", r"\bAIza[0-9A-Za-z_-]{35}\b"),
    ("Slack token", r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    ("Private key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("Bearer token", r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{20,}"),
    (
        "Hard-coded secret",
        r"(?i)\b(api[_-]?key|secret|token|passw(or)?d)\s*[:=]\s*['\"][^'\"\s]{12,}['\"]",
    ),
    ("Firecrawl account URL", r"firecrawl\.dev/app/t/[A-Za-z0-9-]{6,}"),
    ("Email address", r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
]
# Addresses that are never personal.
EMAIL_OK = re.compile(
    r"@(users\.noreply\.github\.com|example\.(com|org|net)|[a-z0-9-]+\.example)$"
    r"|^41898282\+github-actions|^noreply@github\.com$",  # GitHub's own merge/web commits
    re.I,
)
SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf", ".zip", ".gz", ".whl", ".plugin"}
COMPILED = [(name, re.compile(rx)) for name, rx in PATTERNS]
# actions/checkout for pull_request builds refs/pull/<n>/merge. That commit is
# not on the branch; GitHub authors it with the opener's primary email and
# the subject "Merge <sha> into <sha>".
_SYNTHETIC_PR_MERGE = re.compile(r"^Merge [0-9a-f]{7,40} into [0-9a-f]{7,40}$")


def allowlist() -> set:
    if not ALLOWLIST.exists():
        return set()
    return {
        line.strip()
        for line in ALLOWLIST.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    }


def mask(s: str) -> str:
    return s if len(s) <= 8 else s[:4] + "…" + s[-2:]


def scan_text(text: str, where: str, allowed: set) -> list:
    hits = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for name, rx in COMPILED:
            for m in rx.finditer(line):
                val = m.group(0)
                if val in allowed:
                    continue
                if name == "Email address" and EMAIL_OK.search(val):
                    continue
                hits.append(f"{where}:{lineno}: {name}: {mask(val)}")
    return hits


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    ).stdout


def history_text() -> str:
    """Every real commit, including messages and patches.

    GitHub's synthetic pull-request merge commit is left out. A merge a person
    actually created (any other subject) is still scanned.
    """
    skip = set()
    for row in git("log", "--all", "--format=%H%x1f%P%x1f%s").splitlines():
        if not row.strip():
            continue
        sha, parents, subject = row.split("\x1f", 2)
        if len(parents.split()) >= 2 and _SYNTHETIC_PR_MERGE.fullmatch(subject):
            skip.add(sha)
    shas = [sha for sha in git("rev-list", "--all").split() if sha not in skip]
    if not shas:
        return ""
    return git("log", "--no-walk=sorted", "-p", "--format=commit %H%n%an <%ae>%n%B", *shas)


def main() -> int:
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--staged", action="store_true")
    mode.add_argument("--history", action="store_true")
    args = ap.parse_args()
    allowed = allowlist()
    hits: list = []

    if args.history:
        hits += scan_text(history_text(), "history", allowed)
    else:
        files = (
            git("diff", "--cached", "--name-only", "--diff-filter=ACM")
            if args.staged
            else git("ls-files")
        )
        for rel in filter(None, files.splitlines()):
            if Path(rel).suffix.lower() in SKIP_SUFFIXES or rel == ".secrets-allowlist":
                continue
            try:
                text = (
                    git("show", f":{rel}")
                    if args.staged
                    else (ROOT / rel).read_text(encoding="utf-8", errors="replace")
                )
            except (subprocess.CalledProcessError, OSError):
                continue
            hits += scan_text(text, rel, allowed)

    if hits:
        print("Possible secrets or personal data found. Nothing should contain these:\n")
        print("\n".join(sorted(set(hits))))
        print("\nRemove them (or, for a false alarm, add the exact string to .secrets-allowlist).")
        return 1
    print("No secrets or personal data found.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
