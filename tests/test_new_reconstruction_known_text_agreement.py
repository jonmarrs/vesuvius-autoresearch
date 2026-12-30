"""The order of the windings by one number (repro/new_reconstruction/known_text_agreement.py)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("known_text_agreement", "known_text_chance", "known_text_v5", "band_v5_record")  # fmt: skip


@pytest.fixture
def ka(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "repro" / "new_reconstruction"))
    for n in NAMES:
        monkeypatch.delitem(sys.modules, n, raising=False)
    import known_text_agreement

    yield known_text_agreement
    for n in NAMES:
        sys.modules.pop(n, None)


def test_the_ranks_and_the_luck(ka):
    got = ka.standing({"w001": 0.9, "w002": 0.8, "w003": None, "w004": 0.8, "w005": 0.1}, ["w001", "w004"])  # fmt: skip
    assert got["windings"] == 4 and got["median"] == 0.8
    assert got["letters"] == {"w001": {"value": 0.9, "rank": 1}, "w004": {"value": 0.8, "rank": 3}}  # fmt: skip
    assert got["luck_that_all_rank_this_high"] == 0.5  # 3 of the 6 pairs lie within the first three  # fmt: skip


def test_the_usage(ka):
    with pytest.raises(SystemExit, match="known_text_agreement.py OUT"):
        ka.main(["OUT"])
