import numpy as np

from vesuvius_autoresearch.detector.metrics import segmentation_metrics


def _label():
    lab = np.zeros((64, 64), np.uint8)
    lab[20:44, 20:44] = 1  # ~14% positive
    return lab


def test_perfect_prediction_scores_f1_and_ap_one():
    lab = _label()
    mask = np.ones((64, 64), bool)
    prob = lab.astype(np.float32)
    m = segmentation_metrics(prob, lab, mask)
    assert m["val_f1"] > 0.99
    assert m["average_precision"] > 0.99
    assert m["roc_auc"] > 0.99


def test_chance_prediction_ap_near_prevalence_and_lift_near_one():
    rng = np.random.default_rng(0)
    lab = _label()
    mask = np.ones((64, 64), bool)
    prob = rng.random((64, 64)).astype(np.float32)
    m = segmentation_metrics(prob, lab, mask)
    assert abs(m["average_precision"] - m["positive_rate"]) < 0.05
    assert abs(m["ap_prevalence_lift"] - 1.0) < 0.3
    assert 0.4 < m["roc_auc"] < 0.6


def test_paint_everything_is_not_rewarded():
    lab = _label()
    mask = np.ones((64, 64), bool)
    prob = np.ones((64, 64), np.float32)  # predict ink everywhere
    m = segmentation_metrics(prob, lab, mask)
    assert m["recall"] > 0.99
    assert m["pred_positive_rate"] > 0.99
    assert abs(m["ap_prevalence_lift"] - 1.0) < 0.3  # collapse not rewarded
    assert m["precision"] < 0.3


def test_degenerate_mask_returns_nan_with_note():
    lab = np.zeros((64, 64), np.uint8)  # no positives
    mask = np.ones((64, 64), bool)
    prob = np.random.default_rng(0).random((64, 64)).astype(np.float32)
    m = segmentation_metrics(prob, lab, mask)
    assert np.isnan(m["val_f1"])
    assert "note" in m


def test_metrics_by_threshold_length():
    lab = _label()
    mask = np.ones((64, 64), bool)
    prob = lab.astype(np.float32)
    m = segmentation_metrics(prob, lab, mask, thresholds=np.linspace(0.1, 0.9, 9))
    assert len(m["metrics_by_threshold"]) == 9


def test_empty_or_invalid_thresholds_are_refused():
    """An empty sweep leaked the -1 sentinel as val_f1; a nan threshold was
    recorded as best_threshold."""
    import pytest

    lab = _label()
    mask = np.ones((64, 64), bool)
    prob = lab.astype(np.float32)
    for thresholds in (
        [], [float("nan")], [float("inf")], [-0.1], [1.1], [[0.5]], [True], ["0.5"],
    ):
        with pytest.raises(ValueError, match="thresholds must be"):
            segmentation_metrics(prob, lab, mask, thresholds=thresholds)


def test_mismatched_shapes_are_refused():
    import pytest

    lab = _label()
    mask = np.ones((64, 64), bool)
    prob = lab.astype(np.float32)
    with pytest.raises(ValueError, match="shapes must match"):
        segmentation_metrics(prob, lab[:, :32], mask)
    with pytest.raises(ValueError, match="shapes must match"):
        segmentation_metrics(prob, lab, mask[:32])


def test_invalid_selected_values_are_refused():
    """A nan label silently counted as a negative pixel (halving the
    prevalence in a 2x2), a nan/negative mask silently selected its pixel,
    and out-of-range probabilities could still score a perfect F1/AP."""
    import pytest

    lab = np.array([[0.0, 1.0], [1.0, 0.0]])
    mask = np.ones((2, 2), bool)
    bad = [
        (np.array([[0.0, 2.0], [1.0, 0.0]]), lab, mask),
        (np.array([[0.0, 1.0], [1.0, -5.0]]), lab, mask),
        (np.array([[0.0, np.nan], [1.0, 0.0]]), lab, mask),
        (lab, np.array([[0.0, np.nan], [1.0, 0.0]]), mask),
        (lab, np.array([[0.0, 2.0], [1.0, 0.0]]), mask),
        (lab, lab, np.array([[1.0, np.nan], [1.0, 1.0]])),
        (lab, lab, np.array([[1, -1], [1, 1]])),
        (np.array([["0", "1"], ["1", "0"]]), lab, mask),
    ]
    for prob, label, m in bad:
        with pytest.raises(ValueError):
            segmentation_metrics(prob, label, m)


def test_invalid_masked_out_values_are_ignored():
    lab = np.array([[0.0, 1.0], [1.0, 0.0]])
    prob = np.array([[0.0, 1.0], [1.0, np.nan]])
    mask = np.array([[True, True], [True, False]])
    m = segmentation_metrics(prob, lab, mask)
    assert m["n_pixels"] == 3
    assert m["val_f1"] == 1.0
