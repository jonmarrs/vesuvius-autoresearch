"""Finding 164's report says what its records hold, and finding 163's report and the strategy say what follows from it."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def words(path: str) -> str:
    return " ".join((ROOT / path).read_text().replace("**", "").split())


RECORD = json.loads((ROOT / "reports/known_text_v5.json").read_text())
AGREE = json.loads((ROOT / "reports/known_text_v5_agreement.json").read_text())
REPORT, BANDS, STRATEGY = (words(p) for p in ("reports/known_text_v5.md", "reports/band_reads_v5.md", "docs/RESEARCH_STRATEGY.md"))  # fmt: skip
RESULT, LUCK = RECORD["result"], RECORD["against_luck"]


def test_the_verdict_and_the_best_window():
    best = RESULT["best_place_window"]
    assert f"Verdict: `{RESULT['verdict']}`" in REPORT
    assert f"ranks {RESULT['its_rank']}th of {RESULT['windows']}, but it scores {best['glyph']} and the best window of the reversed read {RESULT['largest_reversed']}" in REPORT  # fmt: skip
    assert best["winding"] == "w032" and "The window that ranks 6th is on w032" in REPORT  # fmt: skip
    assert RESULT["windows_above_every_reversed_one"] == 0
    assert f"none of its {RESULT['windows']} windows scores above every reversed one" in REPORT  # fmt: skip
    assert f"6th or better in {LUCK['luck_of_the_best_window']:.0%} of draws" in REPORT


def test_the_test_against_luck():
    test = LUCK["reading"]
    ranks = sorted(r for w in test["ranks"].values() for r in w)
    assert test["p"] > LUCK["line"] and not LUCK["the_order_has_support"]
    assert f"p = {test['p']:.3f}, and {LUCK['line']} was needed" in REPORT
    assert f"rank {', '.join(map(str, ranks[:-1]))} and {ranks[-1]}, a mean of {test['mean_rank']}" in REPORT  # fmt: skip
    assert f"Of {test['pairs_elsewhere']:,} pairs of like windings elsewhere in the band, {test['p']:.1%} rank as high or higher" in REPORT  # fmt: skip


def test_what_follows_is_said_in_all_three_places():
    assert not any(RECORD["what_follows"].values())
    assert "The order of the look-first pages has no support" in REPORT
    assert "A low count above the control is no evidence against text" in REPORT
    assert "one that known text does not reach here" in REPORT
    assert "not by the first ten" in BANDS and "not by the first ten" in STRATEGY
    assert "The counts above the control are no evidence against text" in BANDS
    assert "That is no evidence against text" in STRATEGY
    for text in (BANDS, STRATEGY):
        assert f"p = {LUCK['reading']['p']:.3f}" in text


def test_the_predictions():
    said = [line for line in REPORT.split("## Predictions")[1].split("## ")[0].split("| ") if "%" in line or line.strip() in ("yes", "no")]  # fmt: skip
    pairs = [(int(a.strip()[:-1]) / 100, b.strip() == "yes") for a, b in zip(said[::2], said[1::2], strict=True)]  # fmt: skip
    assert pairs == [(p["given"], p["came_true"]) for p in RECORD["predictions"].values()]  # fmt: skip


def test_the_shares_of_ink():
    ink = RECORD["read"]["share_at_half_or_more"]
    a, b = (f"{ink[o]['median']:.1%}" for o in ("reading", "reversed"))
    assert f"marks {a} as ink in the reading order and {b} reversed" in REPORT
    assert f"marks {a} and {b}" in BANDS
    other = RECORD["ink_share_of_finding_163s_bands"]["PHerc0257"]
    assert f"PHerc. 0257's {other['reading']['median']:.1%} against {other['reversed']['median']:.1%}" in REPORT  # fmt: skip


def test_the_agreement_is_called_a_lead():
    r = AGREE["r_with_studio"]
    a, b = r["letters"]["w033"], r["letters"]["w035"]
    assert AGREE["registered"] is False
    assert f"r {a['value']:.3f} on w033 and {b['value']:.3f} on w035, against a median of {r['median']} over the {r['windings']} windings" in REPORT  # fmt: skip
    assert (a["rank"], b["rank"]) == (3, 6) and "They come 3rd and 6th" in REPORT
    assert "rank 3rd and 6th of 80" in STRATEGY
    assert f"in {r['luck_that_all_rank_this_high']:.1%} of draws" in REPORT
    others = [v["luck_that_all_rank_this_high"] for k, v in AGREE.items() if isinstance(v, dict) and k != "r_with_studio"]  # fmt: skip
    assert len(others) == 3 and min(others) > 0.1
    assert "I tried four such numbers, and the other three do not" in REPORT
    assert "not a result" in REPORT


def test_the_registration():
    assert (ROOT / RECORD["registration"]).exists()
    for commit in (RECORD["registration_commit"], RECORD["amendment_commit"]):
        assert f"`{commit}`" in REPORT
