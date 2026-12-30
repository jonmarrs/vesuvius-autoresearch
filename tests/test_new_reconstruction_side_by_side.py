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


# --- review of #1304: each crop rule alone, the mean, the tie-break and white off the sheet ---


def _windows(*fills):
    """Three 20 by 20 windows side by side, at the corners the scan visits."""
    key, there = np.zeros((20, 60)), np.zeros((20, 60), bool)
    for w, (value, cells) in enumerate(fills):
        window = np.s_[:, 20 * w : 20 * (w + 1)]
        there[window].flat[:cells] = True
        key[window].flat[:cells] = value
    return key, there


def test_bright_cells_off_the_sheet_do_not_count_in_a_covered_window(side):
    key, there = _windows((0, 399), (1, 400), (0, 400))
    key[19, 19] = 1000  # the one off-sheet cell of the first window
    assert side.brightest_window(key, there, (20, 20)) == (0, 20)


def test_a_window_mostly_off_the_sheet_is_not_chosen(side):
    key, there = _windows((10, 10), (1, 400), (0, 400))
    assert side.brightest_window(key, there, (20, 20)) == (0, 20)


def test_the_crop_ranks_by_mean_not_by_sum(side):
    # 390 cells at 1 sum to less than 400 at 0.98, but their mean is higher.
    key, there = _windows((1, 390), (0.98, 400), (0, 400))
    assert side.brightest_window(key, there, (20, 20)) == (0, 0)


def test_a_window_at_exactly_95_percent_cover_is_eligible(side):
    key, there = _windows((1, 380), (0.5, 400), (0, 400))
    assert side.brightest_window(key, there, (20, 20)) == (0, 0)


def test_equal_gains_are_ordered_by_surface_name(side):
    rows = [{"surface": s, "change": 0.1} for s in "bac"]
    for order in (rows, rows[::-1], rows[1:] + rows[:1]):
        assert side.median_surface(order)["surface"] == "b"


def test_cells_off_the_sheet_are_drawn_white(side):
    there = np.ones((10, 10), bool)
    there[0, 0] = False
    (picture,) = side.grey([np.arange(100.0).reshape(10, 10)], there)
    assert picture[0, 0] == 1
