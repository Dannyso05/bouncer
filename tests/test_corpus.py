"""Every labeled sample must get the decision its label says."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))
from eval_corpus import evaluate  # noqa: E402

ROWS = evaluate()


@pytest.mark.parametrize("rel,want,got", [(r[0], r[1], r[2]) for r in ROWS], ids=[r[0] for r in ROWS])
def test_sample(rel, want, got):
    assert got == want
