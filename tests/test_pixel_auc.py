import numpy as np
import pytest

from scripts.pixel_auc import pooled_pixel_auc


def test_perfect_separation():
    probs = [np.array([0.9, 0.8]), np.array([0.1, 0.2])]
    labels = [np.array([1, 1]), np.array([0, 0])]
    assert pooled_pixel_auc(probs, labels) == 1.0


def test_random_is_near_half():
    rng = np.random.RandomState(0)
    probs = [rng.rand(500)]
    labels = [(rng.rand(500) > 0.5).astype(int)]
    assert 0.4 < pooled_pixel_auc(probs, labels) < 0.6


def test_single_class_guard_returns_half():
    probs = [np.array([0.9, 0.1])]
    labels = [np.array([1, 1])]
    assert pooled_pixel_auc(probs, labels) == 0.5


@pytest.mark.parametrize(
    "probs, labels",
    [
        # A NaN label used to threshold to a silent negative.
        ([np.array([0.9, 0.1, 0.8])], [np.array([1.0, np.nan, 1.0])]),
        # Non-binary labels were silently thresholded at 0.5.
        ([np.array([0.9, 0.1])], [np.array([2, -1])]),
        ([np.array([0.9, 0.1])], [np.array([0.7, 0.2])]),
        # Probabilities outside [0, 1] are not sigmoid outputs.
        ([np.array([5.0, -3.0])], [np.array([1, 0])]),
        ([np.array([np.inf, 0.1])], [np.array([1, 0])]),
        ([np.array([np.nan, 0.1])], [np.array([1, 0])]),
        # Boolean "probabilities" are labels, not scores.
        ([np.array([True, False])], [np.array([1, 0])]),
        # Patch shapes that disagree pooled anyway when totals matched,
        # pairing pixels with the wrong labels.
        (
            [np.array([0.9, 0.1]), np.array([0.8, 0.2])],
            [np.array([1, 0, 1]), np.array([0])],
        ),
        # Patch counts that disagree pooled anyway when totals matched.
        ([np.array([0.9, 0.1, 0.8, 0.2])], [np.array([1, 0]), np.array([1, 0])]),
        ([], []),
        ([np.array([])], [np.array([])]),
    ],
)
def test_corrupt_inputs_are_refused(probs, labels):
    with pytest.raises(ValueError):
        pooled_pixel_auc(probs, labels)


def test_bool_and_float_labels_still_pool():
    probs = [np.array([0.9, 0.1]), np.array([0.8, 0.2])]
    labels = [np.array([True, False]), np.array([1.0, 0.0])]
    assert pooled_pixel_auc(probs, labels) == 1.0
