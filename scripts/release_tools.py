"""Small helpers for the release workflows.

python scripts/release_tools.py samples            # labeled samples in corpus/
python scripts/release_tools.py samples-at v0.1.0  # same, at a git tag
python scripts/release_tools.py version            # current version
python scripts/release_tools.py bump patch         # 0.1.0 -> 0.1.1 everywhere
python scripts/release_tools.py set 0.2.0
python scripts/release_tools.py notes 0.1.0        # that version's CHANGELOG section
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = ROOT / "pyproject.toml"
INIT = ROOT / "src" / "bouncer" / "__init__.py"
PLUGIN = ROOT / "plugin" / ".claude-plugin" / "plugin.json"
CHANGELOG = ROOT / "CHANGELOG.md"
LABELS = "corpus/labels.yaml"


def count_samples(text: str) -> int:
    data = yaml.safe_load(text) or {}
    return len(data)


def version() -> str:
    return re.search(r'^version = "([^"]+)"', PYPROJECT.read_text(), re.M).group(1)


def set_version(new: str) -> None:
    if not re.fullmatch(r"\d+\.\d+\.\d+", new):
        raise SystemExit(f"bad version {new!r}")
    PYPROJECT.write_text(
        re.sub(
            r'^version = "[^"]+"', f'version = "{new}"', PYPROJECT.read_text(), count=1, flags=re.M
        )
    )
    INIT.write_text(
        re.sub(r'__version__ = "[^"]+"', f'__version__ = "{new}"', INIT.read_text(), count=1)
    )
    data = json.loads(PLUGIN.read_text())
    data["version"] = new
    PLUGIN.write_text(json.dumps(data, indent=2) + "\n")


def bump(part: str) -> str:
    major, minor, patch = map(int, version().split("."))
    new = {
        "major": f"{major + 1}.0.0",
        "minor": f"{major}.{minor + 1}.0",
        "patch": f"{major}.{minor}.{patch + 1}",
    }[part]
    set_version(new)
    return new


def notes(v: str) -> str:
    text = CHANGELOG.read_text() if CHANGELOG.exists() else ""
    m = re.search(rf"^## \[?{re.escape(v)}\]?.*?\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return (m.group(1).strip() if m else "") or "See the commit history."


def main(argv) -> int:
    cmd, *rest = argv or ["version"]
    if cmd == "samples":
        print(count_samples((ROOT / LABELS).read_text()))
    elif cmd == "samples-at":
        out = subprocess.run(
            ["git", "show", f"{rest[0]}:{LABELS}"], cwd=ROOT, capture_output=True, text=True
        )
        print(count_samples(out.stdout) if out.returncode == 0 else 0)
    elif cmd == "version":
        print(version())
    elif cmd == "bump":
        print(bump(rest[0] if rest else "patch"))
    elif cmd == "set":
        set_version(rest[0])
        print(rest[0])
    elif cmd == "notes":
        print(notes(rest[0]))
    else:
        raise SystemExit(f"unknown command {cmd!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
