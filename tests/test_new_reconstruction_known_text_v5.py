"""Finding 164 (repro/new_reconstruction/known_text_v5.py) and band_v5.py's guard of the layer order: made-up scores only."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("known_text_v5", "band_v5_record", "band_v5", "surface", "ct_store")


@pytest.fixture
def modules(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "repro" / "new_reconstruction"))
    for n in NAMES:
        monkeypatch.delitem(sys.modules, n, raising=False)
    import band_v5
    import known_text_v5
    import surface

    yield known_text_v5, band_v5, surface
    for n in NAMES:
        sys.modules.pop(n, None)


def glyphs(scores: dict[int, float | None]) -> dict:
    """One window for each winding number."""
    return {"windings": {f"w{w:03d}": [{"x0": 0, "glyph": g}] for w, g in scores.items()}}  # fmt: skip


def place(cells: dict[int, int]) -> dict:
    return {"windows": {f"w{w:03d}": {"by_window": [{"x0": 0, "place_cells": c}]} for w, c in cells.items()}}  # fmt: skip


def judged(kt, rank: int, control: float, count: int = 400) -> dict:
    """`count` windows scoring count, count - 1, ...; the place is in the window at `rank`."""
    ours = {w: float(count - w) for w in range(count)}
    return kt.judge(glyphs(ours), glyphs(dict.fromkeys(ours, control)), place({rank - 1: 1000, rank: 999}), glyphs(ours))  # fmt: skip


@pytest.mark.parametrize(
    ("rank", "control", "expected"),
    [
        (20, 380.5, "RANKING_FINDS_IT_ABOVE_THE_CONTROL"),
        (20, 381.0, "RANKING_FINDS_IT_WITHIN_THE_CONTROL"),  # a tie is not above
        (21, 0.0, "RANKING_MISSES_THE_TEXT"),
    ],
)
def test_the_verdict_at_its_lines(modules, rank, control, expected):
    r = judged(modules[0], rank, control)
    assert (r["its_rank"], r["verdict"]) == (rank, expected)
    assert r["windows_holding_the_place"] == 1  # 999 cells do not hold it


def test_the_first_ten_count_in_a_short_band(modules):
    assert judged(modules[0], 10, 0.0, 40)["verdict"] == "RANKING_FINDS_IT_ABOVE_THE_CONTROL"  # fmt: skip
    assert judged(modules[0], 11, 0.0, 40)["verdict"] == "RANKING_MISSES_THE_TEXT"


@pytest.mark.parametrize(("control", "above", "stands"), [(395.0, 5, True), (396.0, 4, False)])  # fmt: skip
def test_five_windows_above_every_reversed_one_stand_above_the_control(modules, control, above, stands):  # fmt: skip
    r = judged(modules[0], 3, control)
    assert (r["windows_above_every_reversed_one"], r["stands_above_the_control"]) == (above, stands)  # fmt: skip
    assert r["of_them_holding_the_place"] == 1


def test_the_best_window_of_the_place_counts_and_ties_go_by_winding(modules):
    kt = modules[0]
    ours = {11: 5.0, 9: 5.0, 10: 5.0, 3: 1.0, 4: None}
    r = kt.judge(glyphs(ours), glyphs(ours), place({10: 2000, 3: 5000, 4: 9000}), glyphs({10: 1.0, 3: 2.0, 4: None}))  # fmt: skip
    assert (r["its_rank"], r["best_place_window"]["winding"], r["windows"]) == (2, "w010", 4)  # fmt: skip
    assert r["windows_holding_the_place"] == 2  # the unscored one is not counted
    assert r["described"]["rank_in_studios_maps_of_the_old_volume"] == 1
    assert [p["rank"] for p in r["described"]["place_windows"]] == [2, 4]


def test_unequal_windows_or_no_place_stop_it(modules):
    kt = modules[0]
    with pytest.raises(SystemExit, match="same windows"):
        kt.judge(glyphs({1: 1.0}), glyphs({2: 1.0}), place({1: 1000}), glyphs({1: 1.0}))
    with pytest.raises(SystemExit, match="holds the place"):
        kt.judge(glyphs({1: 1.0}), glyphs({1: 1.0}), place({1: 999}), glyphs({1: 1.0}))


def test_it_reads_the_run_folder(modules, tmp_path):
    for order in ("reading", "reversed"):
        (tmp_path / order).mkdir()
        (tmp_path / order / "glyph.json").write_text(json.dumps(glyphs({1: 2.0 if order == "reading" else 1.0})))  # fmt: skip
    (tmp_path / "p.json").write_text(json.dumps(place({1: 1000})))
    (tmp_path / "s.json").write_text(json.dumps(glyphs({1: 0.0})))
    assert modules[0].main([str(tmp_path), str(tmp_path / "p.json"), str(tmp_path / "s.json")]) == 0  # fmt: skip
    assert json.loads((tmp_path / "verdict.json").read_text())["verdict"] == "RANKING_FINDS_IT_ABOVE_THE_CONTROL"  # fmt: skip


def cylinder(turned: bool) -> np.ndarray:
    """Nodes (rows down z, columns round the axis at y 500, x 600) of a winding of radius 100."""
    angle = np.linspace(0, 2, 30) * (1 if turned else -1)
    z = np.arange(100, 400, 20.0)
    return np.stack([np.repeat(z[:, None], 30, 1), *(np.repeat(v[None], len(z), 0) for v in (500 + 100 * np.sin(angle), 600 + 100 * np.cos(angle)))], -1)  # fmt: skip


def test_the_share_of_normals_that_point_at_the_axis(modules):
    _, band_v5, surface = modules
    axis = [{"z": 1000, "y": 500, "x": 600}, {"z": 0, "y": 500, "x": 600}]
    shares = [band_v5.share_inward(s.nodes, s.normals, axis) for s in map(surface.Surface, (cylinder(True), cylinder(False)))]  # fmt: skip
    assert sorted(shares) == [0.0, 1.0]


@pytest.mark.parametrize(("scroll", "inward", "passes"), [("PHerc0125", True, True), ("PHerc0125", False, False),
                                                          ("PHerc0211", False, True), ("PHerc0211", True, False)])  # fmt: skip
def test_a_scroll_that_would_be_read_the_wrong_way_round_is_refused(modules, monkeypatch, tmp_path, scroll, inward, passes):  # fmt: skip
    _, band_v5, surface = modules
    axis = [{"z": 0, "y": 500, "x": 600}, {"z": 1000, "y": 500, "x": 600}]
    (tmp_path / "dataset").mkdir()
    (tmp_path / "dataset" / "umbilicus.json").write_text(json.dumps({"control_points": axis}))  # fmt: skip
    made = {band_v5.share_inward(s.nodes, s.normals, axis) > 0.5: s for s in map(surface.Surface, (cylinder(True), cylinder(False)))}  # fmt: skip
    monkeypatch.setattr(surface, "Surface", lambda path: made[inward])
    monkeypatch.setattr(band_v5, "windings", lambda band: ["w010"])
    if passes:
        assert band_v5.check_order(tmp_path, scroll) == float(inward)
    else:
        with pytest.raises(SystemExit, match="wrong way round"):
            band_v5.check_order(tmp_path, scroll)


def test_turned_layers_are_the_same_layers_the_other_way_round(modules, tmp_path):
    _, band_v5, _ = modules

    class Flat:
        canvas = (4, 6)

        def layers(self, vol, row, col, h, w, layers):
            return np.repeat(np.arange(1, layers + 1, dtype=np.uint8)[:, None, None], h * w, 1).reshape(layers, h, w)  # fmt: skip

    shares = [band_v5.draw_winding(Flat(), None, tmp_path / f"{t}.npy", turned=t) for t in (False, True)]  # fmt: skip
    a, b = (np.load(tmp_path / f"{t}.npy") for t in (False, True))
    assert shares == [1.0, 1.0] and a[0, 0, 0] == 1
    np.testing.assert_array_equal(a[::-1], b)
