"""Finding 165's measure and verdict (repro/new_reconstruction/reader_agreement.py)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("reader_agreement", "reader_agreement_report", "known_text_v5_report", "band_v5_report", "known_text_chance", "known_text_v5", "band_v5_record", "band_v5")  # fmt: skip


@pytest.fixture
def ra(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "repro" / "new_reconstruction"))
    for n in NAMES:
        monkeypatch.delitem(sys.modules, n, raising=False)
    import reader_agreement

    yield reader_agreement
    for n in NAMES:
        sys.modules.pop(n, None)


KEYS = [(f"w{w:03d}", x) for w in range(9, 19) for x in (0, 1300, 2000, 2600)]
HELD = {("w012", 2600): 40000, ("w013", 0): 20000, ("w013", 1300): 900}


def place(held: dict) -> dict:
    out: dict = {}
    for (w, x), n in held.items():
        out.setdefault(w, {"place_cells": 0, "by_window": []})["by_window"].append({"x0": x, "place_cells": n})  # fmt: skip
        out[w]["place_cells"] += n
    return {"windows": out}


def agree(reading: dict, reversed_: float = 0.0) -> dict:
    out: dict = {}
    for w, x in KEYS:
        out.setdefault(w, []).append({"x0": x, "reading": reading[w, x], "reversed": reversed_})  # fmt: skip
    return out


def glyph(value: float) -> dict:
    out: dict = {"missing": [], "windings": {}}
    for i, (w, x) in enumerate(KEYS):
        out["windings"].setdefault(w, []).append({"x0": x, "glyph": value - i / 100})
    return out


def judge(ra, scores: dict, held: dict = HELD, reversed_: float = 0.0) -> dict:
    return ra.judge(agree(scores, reversed_), glyph(2), glyph(1), place(held), glyph(3))


def falling(first: list) -> dict:
    """The windows of `first` get the highest scores, in that order; the others follow along the spiral."""
    rest = [k for k in KEYS if k not in first]
    return {k: 0.9 - i / 100 for i, k in enumerate([*first, *rest])}


def test_letters_on_top_are_found_and_letters_below_are_not(ra):
    top = judge(ra, falling(list(HELD)))
    assert top["verdict"] == "AGREEMENT_FINDS_THE_PLACE"
    # weights 40000, 20000, 900 on ranks 1, 2, 3; no other start of the 40 does as well
    assert top["agreement"]["mean_rank"] == 1.4 and top["agreement"]["p"] == 1 / 40
    assert top["agreement"]["first_with_1000_cells"] == 1
    low = judge(ra, {k: 1 - v for k, v in falling(list(HELD)).items()})
    assert low["verdict"] == "AGREEMENT_DOES_NOT_FIND_THE_PLACE"
    assert low["agreement"]["p"] == 1.0


def test_p_is_the_share_of_starts_that_rank_as_high(ra):
    rng = np.random.default_rng(3)
    scores = dict(zip(KEYS, rng.random(len(KEYS)).tolist(), strict=True))
    order = sorted(KEYS, key=lambda k: -scores[k])
    held = [HELD.get(k, 0) for k in KEYS]
    means = []
    for s in range(len(KEYS)):
        moved = {KEYS[(i + s) % len(KEYS)]: n for i, n in enumerate(held)}
        means.append(sum((order.index(k) + 1) * n for k, n in moved.items()) / sum(held))  # fmt: skip
    got = ra.shift_test(scores, HELD)
    assert got["p"] == round(sum(m <= means[0] + 1e-9 for m in means) / len(KEYS), 4)
    assert got["mean_rank"] == round(means[0], 1) and 0 < got["p"] < 1


def test_the_line_is_met_at_exactly_one_in_twenty(ra):
    # the letters are one window: its rank is its share of the 40 starts
    one = {("w012", 0): 5000}
    others = [k for k in KEYS if k != ("w012", 0)]
    for ahead, verdict in ((1, "AGREEMENT_FINDS_THE_PLACE"), (2, "AGREEMENT_DOES_NOT_FIND_THE_PLACE")):  # fmt: skip
        got = judge(ra, falling([*others[:ahead], ("w012", 0)]), one)
        assert (got["agreement"]["p"], got["verdict"]) == ((ahead + 1) / 40, verdict)


def test_a_read_that_cannot_answer_says_so(ra):
    scores = falling(list(HELD))
    middle = float(np.median(list(scores.values())))
    assert judge(ra, scores, reversed_=middle + 0.01)["verdict"] == "NOT_READ"
    lost = judge(ra, scores, HELD | {("w013", 9999): 1000})
    assert lost["verdict"] == "NOT_READ"
    assert lost["windows_of_the_letters_not_scored"] == [["w013", 9999]]
    assert judge(ra, scores, HELD | {("w013", 9999): 999})["verdict"] == "AGREEMENT_FINDS_THE_PLACE"  # fmt: skip
    with pytest.raises(SystemExit, match="not of the same windows"):
        ra.judge({"w009": agree(scores)["w009"]}, glyph(2), glyph(1), place(HELD), glyph(3))  # fmt: skip


def test_a_window_without_a_score_comes_last_and_ties_go_by_place(ra):
    got = ra.ranks({("w101", 0): 0.5, ("w020", 1300): 0.5, ("w020", 0): None, ("w009", 0): 0.1})  # fmt: skip
    assert got == {("w020", 1300): 1, ("w101", 0): 2, ("w009", 0): 3, ("w020", 0): 4}


def test_each_window_gets_its_own_r_over_the_sheet_only(ra):
    rng = np.random.default_rng(0)
    studio = rng.random((20, 650)).repeat(8, 0).repeat(8, 1)  # 160 x 5200 pixels
    ours, sheet = studio.copy(), np.ones(studio.shape, bool)
    ours[:, 2600:] = 1 - studio[:, 2600:]
    ours[:80, :2600] = 0.3  # off the sheet: must not count
    sheet[:80, :2600] = False
    assert ra.windows_agree(ours, studio, sheet, [0, 2600]) == [1.0, -1.0]
    sheet[:, :2600] = False
    assert ra.windows_agree(ours, studio, sheet, [0, 2600]) == [None, -1.0]
    ours[:] = 0.5
    assert ra.windows_agree(ours, studio, sheet, [2600]) == [None]


def test_measure_reads_the_windows_the_glyph_network_scored(ra, tmp_path):
    import zarr

    rng, there = np.random.default_rng(1), np.ones((160, 3200), bool)
    studio = rng.random((20, 400)).repeat(8, 0).repeat(8, 1)
    for order, m in (("reading", studio), ("reversed", 1 - studio), ("studio", studio)):
        (tmp_path / order / "maps").mkdir(parents=True)
        np.save(tmp_path / order / "maps" / "w011.npy", m.astype(np.float16))
    level = zarr.open_group(str(tmp_path / "sheet" / "w011_2.zarr"), mode="w").create_dataset("0", shape=(2, *there.shape), chunks=(2, 64, 64), dtype="u1")  # fmt: skip
    level[:] = 1
    (tmp_path / "windings.txt").write_text("w011\n")
    listed = [{"x0": 0, "glyph": 1.0}, {"x0": 600, "glyph": 0.5}, {"x0": 5, "glyph": None}]  # fmt: skip
    record = {"missing": [], "windings": {"w011": listed}}
    (tmp_path / "reading" / "glyph.json").write_text(json.dumps(record))
    assert ra.main(["measure", str(tmp_path), str(tmp_path / "a.json")]) == 0
    assert json.loads((tmp_path / "a.json").read_text()) == {"w011": [{"x0": x, "reading": 1.0, "reversed": -1.0} for x in (0, 600)]}  # fmt: skip
    np.save(tmp_path / "studio" / "maps" / "w011.npy", studio[:, :-8])
    with pytest.raises(SystemExit, match="Studio's map is"):
        ra.measure_one(tmp_path, ("w011", [0]))
    (tmp_path / "windings.txt").write_text("w011\nw012\n")
    with pytest.raises(SystemExit, match="1 of 2 windings"):
        ra.measure(tmp_path)


def test_the_scroll_is_turned_like_the_other_awarded_one(ra):
    import band_v5

    assert {"PHerc0211", "PHerc0358"} == band_v5.TURNED
    assert band_v5.transform_of(Path("h"), "PHerc0358") == Path("h/transforms/PHerc0358/20261223203033-to-20250821151737/transform.json")  # fmt: skip


def test_the_usage(ra):
    with pytest.raises(SystemExit, match="reader_agreement.py measure OUT"):
        ra.main(["judge", "OUT"])


def test_the_report_scores_the_predictions(ra, tmp_path, capsys):
    import reader_agreement_report as rr

    run = tmp_path / rr.RUN
    run.mkdir(parents=True)
    (run / "windings.txt").write_text("w011\nw012\n")
    (run / "record.json").write_text(json.dumps({"windings": 2}))

    def came_true(verdict: str, first: int, ranking: str = rr.WITHIN) -> set[str]:
        v = {"verdict": verdict, "agreement": {"windows": 886, "first_with_1000_cells": first},
             "described": {"finding_164s_verdict": {"verdict": ranking}}}  # fmt: skip
        (run / "verdict.json").write_text(json.dumps(v))
        assert rr.main([str(tmp_path), "abc"]) == 0
        got = json.loads(capsys.readouterr().out)
        assert got["what_follows"] == rr.FOLLOWS[verdict]
        return {k for k, p in got["predictions"].items() if p["came_true"]}

    first = "a_window_of_the_place_ranks_in_the_first_5_percent"
    assert came_true("AGREEMENT_FINDS_THE_PLACE", 45) == {"AGREEMENT_FINDS_THE_PLACE", first, rr.WITHIN}  # fmt: skip
    assert came_true("NOT_READ", 46, rr.MISSES) == {"NOT_READ", rr.MISSES}
    (run / "record.json").write_text(json.dumps({"windings": 1}))
    with pytest.raises(SystemExit, match="1 of 2 windings"):
        rr.report(tmp_path, "abc")
