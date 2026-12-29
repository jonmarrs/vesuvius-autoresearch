"""Finding 163's committed record (repro/new_reconstruction/band_v5_report.py), on made-up records."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PLACE = {"measured": 40, "matched": 40, "miss_median": 0.03, "miss_p90": 0.07, "rows": [[1, 2, 3]]}  # fmt: skip


@pytest.fixture
def rep(monkeypatch):
    names = ("band_v5_report", "band_v5_record")
    monkeypatch.syspath_prepend(str(ROOT / "repro" / "new_reconstruction"))
    for n in names:
        monkeypatch.delitem(sys.modules, n, raising=False)
    import band_v5_report

    yield band_v5_report
    for n in names:
        sys.modules.pop(n, None)


def put(
    root: Path, scroll: str, above: int | None = None, r: float | None = 0.4, **place
):
    out = root / f"pherc{scroll}_band" / "work" / "v5_new_volume"
    out.mkdir(parents=True, exist_ok=True)
    (out / "place.json").write_text(json.dumps(PLACE | place))
    if above is not None:
        studio = {"n": 0} if r is None else {"n": 5, "median": r}
        (out / "record.json").write_text(json.dumps({"windows_above_every_reversed_one": above, "map_r_with_studio_old_volume": studio}))  # fmt: skip


def came_true(report: dict) -> list:
    return [p["came_true"] for p in report["predictions"].values()]


def test_nothing_is_settled_before_the_scrolls_are_read(rep, tmp_path):
    assert came_true(rep.report(tmp_path, "c")) == [None, None, None]
    put(tmp_path, "0125", above=4)
    report = rep.report(tmp_path, "c")
    assert came_true(report) == [None, None, True]
    assert [s["state"] for s in report["scrolls"].values()] == ["READ"] + ["NOT_STARTED"] * 3  # fmt: skip


def test_five_windows_stand_above_the_control_and_four_do_not(rep, tmp_path):
    for s in ("0125", "0257", "0813", "0191"):
        put(tmp_path, s, above=4)
    assert came_true(rep.report(tmp_path, "c")) == [True, False, True]
    put(tmp_path, "0813", above=5)
    assert came_true(rep.report(tmp_path, "c")) == [True, True, True]


def test_a_scroll_that_missed_its_placement_settles_the_first_prediction(rep, tmp_path):
    put(tmp_path, "0191", miss_median=0.6)
    report = rep.report(tmp_path, "c")
    assert report["scrolls"]["PHerc0191"]["state"] == "NOT_PLACED"
    assert came_true(report)[0] is False


@pytest.mark.parametrize(("r", "expected"), [(0.19, False), (0.2, True), (0.6, True), (0.61, False), (None, None)])  # fmt: skip
def test_the_range_given_for_the_agreement_with_studio(rep, tmp_path, r, expected):
    put(tmp_path, "0125", above=0, r=r)
    assert came_true(rep.report(tmp_path, "c"))[2] is expected


def test_no_place_of_a_tile_is_in_the_record(rep, tmp_path):
    put(tmp_path, "0125")
    report = rep.report(tmp_path, "c")
    assert report["scrolls"]["PHerc0125"]["state"] == "NOT_READ"
    assert "rows" not in json.dumps(report)
