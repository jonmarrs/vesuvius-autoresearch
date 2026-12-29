"""The picture of finding 158 (repro/new_reconstruction/side_by_side.py) chooses by rule: no map is read here."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def side(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "repro" / "new_reconstruction"))
    monkeypatch.delitem(sys.modules, "side_by_side", raising=False)
    import side_by_side

    yield side_by_side
    sys.modules.pop("side_by_side", None)


def test_the_surface_is_the_median_gain_not_the_best(side):
    rows = [{"surface": s, "change": c} for s, c in (("a", 0.3), ("b", -0.1), ("c", 0.1), ("d", 0.2))]  # fmt: skip
    assert side.median_surface(rows)["surface"] == "c"
    assert side.median_surface(rows[:3])["surface"] == "c"


def test_the_report_quotes_the_scores_of_the_surfaces_drawn(side):
    record = json.loads((ROOT / "reports/new_reconstruction_ink.json").read_text())
    report = " ".join((ROOT / "reports/new_reconstruction_ink.md").read_text().split())
    rows = record["corrected"]["readers"]["ink9um"]["by_surface"]
    quoted = []
    for scroll in ("0009B", "0343P"):
        r = side.median_surface([w for w in rows if w["scroll"] == f"PHerc{scroll}"])
        quoted.append(f"{r['old']:.4f} to {r['new']:.4f} ({scroll})")
    assert f"Those surfaces score {quoted[0]} and {quoted[1]}." in report


def test_the_crop_is_where_the_key_is_brightest_on_the_papyrus(side):
    key, there = np.zeros((200, 300)), np.ones((200, 300), bool)
    key[100:140, 200:260] = 1
    key[:60, :60] = 5  # brighter, but off the sheet
    there[:60, :60] = False
    assert side.brightest_window(key, there, (40, 60)) == (100, 200)
    with pytest.raises(SystemExit, match="no window"):
        side.brightest_window(key, np.zeros_like(there), (40, 60))


def test_the_two_maps_share_one_grey_scale(side):
    there = np.ones((10, 100), bool)
    low = np.tile(np.linspace(0, 1, 100), (10, 1))
    a, b = side.grey([low, low * 2], there)
    assert (
        a.min() > 0.4 and b.min() == 0
    )  # the weaker map is not stretched to look as strong
