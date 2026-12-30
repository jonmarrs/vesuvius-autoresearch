"""Finding 164's record (repro/new_reconstruction/known_text_v5_report.py) says what the registration says follows."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("known_text_v5_report", "known_text_chance", "known_text_v5", "band_v5_report", "band_v5_record")  # fmt: skip
COUNT, ORDER, FIVE = (
    "a_low_count_above_the_control_is_weak_evidence_against_such_text",
    "the_order_of_the_look_first_pages_has_support",
    "known_text_reaches_the_line_of_five_windows",
)


@pytest.fixture
def kr(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "repro" / "new_reconstruction"))
    for n in NAMES:
        monkeypatch.delitem(sys.modules, n, raising=False)
    import known_text_v5_report

    yield known_text_v5_report
    for n in NAMES:
        sys.modules.pop(n, None)


@pytest.mark.parametrize(
    ("verdict", "p", "count", "order"),
    [
        ("RANKING_FINDS_IT_ABOVE_THE_CONTROL", 0.05, True, True),
        ("RANKING_FINDS_IT_ABOVE_THE_CONTROL", 0.051, True, False),
        ("RANKING_FINDS_IT_WITHIN_THE_CONTROL", 0.05, False, True),
        ("RANKING_FINDS_IT_WITHIN_THE_CONTROL", 0.051, False, False),
        ("RANKING_MISSES_THE_TEXT", 0.001, False, False),
    ],
)
def test_what_follows_is_the_registration_s(kr, verdict, p, count, order):
    assert kr.follows(verdict, True, p) == {COUNT: count, ORDER: order, FIVE: True}
    assert kr.follows(verdict, False, p)[FIVE] is False


def test_an_unknown_verdict_stops_it(kr):
    with pytest.raises(SystemExit, match="unknown verdict"):
        kr.follows("RANKING_FINDS_IT", True, 0.01)


def test_the_predictions_are_the_registered_ones(kr):
    text = " ".join((ROOT / "docs/preregistration/2026-12-29_known_text_v5.md").read_text().split())  # fmt: skip
    for line in ("within the first 10: 50%; within the line of the verdict: 70%", "stands above the control (5 or more): 40%", "p at most 0.05: 65%",
                 "`RANKING_FINDS_IT_ABOVE_THE_CONTROL`: 45%; `RANKING_FINDS_IT_WITHIN_THE_CONTROL`: 25%; `RANKING_MISSES_THE_TEXT`: 30%"):  # fmt: skip
        assert line in text, line
    got = kr.predictions({"its_rank": 11, "verdict": kr.WITHIN, "stands_above_the_control": False}, 0.05)  # fmt: skip
    assert {k: (v["given"], v["came_true"]) for k, v in got.items()} == {
        "the_place_ranks_in_the_first_ten": (0.50, False), "the_place_ranks_within_the_line": (0.70, True),
        kr.ABOVE: (0.45, False), kr.WITHIN: (0.25, True), kr.MISSES: (0.30, False),
        "the_band_stands_above_the_control": (0.40, False), "p_is_at_most_0.05": (0.65, True),
    }  # fmt: skip


def run_folder(kr, root: Path, windings: int = 12) -> None:
    out = root / kr.RUN
    names = [f"w{w:03d}" for w in range(windings)]
    held = {"w004": 5000, "w006": 5000}
    for order in ("reading", "reversed"):
        (out / order).mkdir(parents=True)
        g = {"missing": [], "windings": {n: [{"x0": 0, "glyph": float(i) + 100 * (n in held and order == "reading")}] for i, n in enumerate(names)}}  # fmt: skip
        (out / order / "glyph.json").write_text(json.dumps(g))
    (out / "windings.txt").write_text("\n".join(names))
    (out / "verdict.json").write_text(json.dumps({"verdict": kr.ABOVE, "its_rank": 1, "stands_above_the_control": False}))  # fmt: skip
    (out / "record.json").write_text(json.dumps({"windings": windings}))
    (root / kr.PLACE).parent.mkdir(parents=True)
    (root / kr.PLACE).write_text(json.dumps({"windows": {n: {"place_cells": held.get(n, 0), "by_window": [{"x0": 0, "place_cells": held.get(n, 0)}]} for n in names}}))  # fmt: skip
    band = root / "pherc0125_band/work/v5_new_volume"
    band.mkdir(parents=True)
    (band / "record.json").write_text(json.dumps({"share_at_half_or_more": {"reading": {"n": 1}}}))  # fmt: skip


def test_it_puts_the_run_together(kr, tmp_path, capsys):
    run_folder(kr, tmp_path)
    assert kr.main([str(tmp_path), "aaa", "bbb"]) == 0
    r = json.loads(capsys.readouterr().out)
    assert (r["registration_commit"], r["amendment_commit"]) == ("aaa", "bbb")
    assert r["against_luck"]["reading"]["mean_rank"] == 1.5
    assert r["against_luck"]["reading"]["p"] == round(1 / 46, 5)  # 10 other windings: 45 pairs  # fmt: skip
    assert r["what_follows"] == {COUNT: True, ORDER: True, FIVE: False}
    assert r["ink_share_of_finding_163s_bands"] == {"PHerc0125": {"reading": {"n": 1}}, "PHerc0257": None, "PHerc0813": None, "PHerc0191": None}  # fmt: skip


def test_a_record_that_lacks_a_winding_stops_it(kr, tmp_path):
    run_folder(kr, tmp_path)
    (tmp_path / kr.RUN / "record.json").write_text(json.dumps({"windings": 11}))
    with pytest.raises(SystemExit, match="11 of 12"):
        kr.report(tmp_path, "a", "b")
