"""Corrupt histograms/canvases must be refused, not scored.

A negative histogram count used to report a best F1 above 1, a score of 256
spilled into the next block's histogram as a score of 0, and mismatched
canvas shapes were silently sliced to the score shape.
"""

import numpy as np
import pytest

from scripts.analyse_interp_vs_labels import (
    alignment_peak,
    block_hists,
    metrics_from_hist,
)


def _hist(scores):
    return np.bincount(scores, minlength=256).astype(float)


def test_valid_histograms_score_perfect_separation():
    m = metrics_from_hist(_hist([200, 210]), _hist([10, 20]))
    assert m == {"ap": 1.0, "auc": 1.0, "best_f1": 1.0}


def test_single_class_histograms_are_nan_not_an_error():
    m = metrics_from_hist(_hist([]), _hist([10]))
    assert all(np.isnan(v) for v in m.values())


@pytest.mark.parametrize(
    "pos, neg",
    [
        # Negative count: used to yield best_f1 = 1.333...
        (np.where(np.arange(256) == 100, -5.0, _hist([200]) * 10), _hist([10]) * 10),
        (np.full(256, np.nan), _hist([10])),
        (_hist([200]), np.full(256, np.inf)),
        (np.array([]), np.array([])),
        (_hist([200]), np.ones(10)),
        (np.ones((2, 256)), np.ones((2, 256))),
        (np.array([True] * 256), _hist([10])),
        (np.array(["1"] * 256), _hist([10])),
    ],
)
def test_corrupt_histograms_are_refused(pos, neg):
    with pytest.raises(ValueError):
        metrics_from_hist(pos, neg)


def _canvas(score_value=200, shape=(8, 8)):
    score = np.full(shape, score_value)
    lab = np.zeros(shape, dtype=np.uint8)
    lab[:4] = 255
    dom = np.ones(shape, dtype=bool)
    return score, lab, dom


def test_valid_canvas_histograms():
    pos, neg = block_hists(*_canvas())
    assert pos.shape == (1, 256)
    assert pos[0, 200] == 32
    assert neg[0, 200] == 32


@pytest.mark.parametrize(
    "score, lab, dom",
    [
        # 256 used to spill into the next block as a score of 0.
        _canvas(256, (10, 600)),
        _canvas(-1),
        _canvas(10.9),  # fractional scores silently truncated
        _canvas(np.nan),
        (np.full((8, 8), 200), np.zeros((9, 8), np.uint8), np.ones((8, 8), bool)),
        (np.full((8, 8), 200), np.zeros((8, 8), np.uint8), np.ones((8, 9), bool)),
        (np.full((8, 8), 200), np.full((8, 8), np.nan), np.ones((8, 8), bool)),
        # Boolean labels compare False against the >127 ink threshold.
        (np.full((8, 8), 200), np.ones((8, 8), bool), np.ones((8, 8), bool)),
        (np.full((8, 8), 200), np.zeros((8, 8), np.uint8), np.full((8, 8), 2)),
        (np.array([]), np.array([]), np.array([])),
    ],
)
def test_corrupt_canvases_are_refused(score, lab, dom):
    with pytest.raises(ValueError):
        block_hists(score, lab, dom)


def test_alignment_peak_refuses_corrupt_canvas():
    score, lab, dom = _canvas(256, (16, 16))
    with pytest.raises(ValueError):
        alignment_peak(score, lab, dom)


def test_alignment_peak_refuses_canvas_too_small_to_shift():
    score, lab, dom = _canvas(200, (6, 20))
    with pytest.raises(ValueError, match="exceed"):
        alignment_peak(score, lab, dom)


def test_alignment_peak_valid_canvas():
    rng = np.random.default_rng(0)
    lab = (rng.random((32, 32)) > 0.5).astype(np.uint8) * 255
    score = np.where(lab > 127, 200, 10).astype(np.uint8)
    result = alignment_peak(score, lab, np.ones((32, 32), bool))
    assert result["peak_auc"] == 1.0
    assert result["passes"]
