"""How Reader V5's layer-order finder is judged: what counts as wrong, and which tiles are looked at."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).parents[1] / "repro" / "new_reconstruction"
sys.path.insert(0, str(HERE))
finder = pytest.importorskip("order_finder")


@pytest.mark.parametrize(("scores", "want"), [((0.66, 0.29), "right"), ((0.17, 0.83), "wrong"), ((0.55, 0.45), "saves_both"), ((0.45, 0.55), "saves_both")])  # fmt: skip
def test_what_the_author_s_command_does(scores, want):
    assert finder.said(*scores) == want


def test_the_nine_places_are_the_author_s_and_the_whole_page_has_no_overlap():
    shape = (1000, 2000)
    nine = finder.tiles_at(shape, every=False)
    assert nine == [(y, x) for y in (0, 308, 616) for x in (0, 808, 1616)]
    whole = finder.tiles_at(shape, every=True)
    assert whole == [(y, x) for y in (0, 384) for x in (0, 384, 768, 1152, 1536)]
    assert finder.tiles_at((100, 100), every=True) == [(0, 0)]


def test_tiles_with_little_papyrus_are_left_out_and_a_small_page_is_filled_up():
    stack = np.zeros((21, 384, 1152), np.uint8)
    stack[:, :, :384], stack[:, :, 384 : 384 + 90] = 9, 7  # the second is 23% full
    assert [t[0, 0, 0] for t in finder.cut(stack, finder.tiles_at(stack.shape[1:], every=True))] == [9]  # fmt: skip
    assert finder.cut(np.ones((21, 200, 384), np.uint8), [(0, 0)])[0].shape == (21, 384, 384)  # fmt: skip


def test_the_second_score_is_of_the_layers_turned_round():
    rising = np.arange(21, dtype=np.uint8)[:, None, None] * np.ones((1, 4, 4), np.uint8)
    f, r = finder.both_ways([rising] * 3, lambda t: t.astype(np.float32), lambda x: x[:, 0, 0, 0, 0], 2)  # fmt: skip
    assert f.tolist() == [0, 0, 0] and r.tolist() == [20, 20, 20]


def test_the_counts(monkeypatch, tmp_path):
    rows = [{"arm": "old", "nine_said": s, "whole_said": "right"} for s in ("right", "wrong", "wrong", "saves_both")]  # fmt: skip
    monkeypatch.setattr(finder, "judge", lambda *a: iter(rows))
    out = tmp_path / "o.json"
    assert finder.main(["judge", "x", str(out)]) == 0
    assert json.loads(out.read_text())["count"]["old"] == {"nine": {"right": 1, "saves_both": 1, "wrong": 2}, "whole": {"right": 4, "saves_both": 0, "wrong": 0}, "pages": 4}  # fmt: skip
    assert finder.main(["judge", "x", str(out)]) == 2  # an answer is not written over


def test_the_held_out_winding_is_not_judged():
    assert "20260206000001" not in (HERE / "order_finder.py").read_text()
    assert finder.ALSO == "20260317000000"
