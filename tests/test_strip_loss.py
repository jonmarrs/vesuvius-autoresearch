"""Unattached radius loss on a fixed draw of retained points."""

import numpy as np
import pytest

from repro.fibers.strip_loss import strip_loss_terms


def test_terms_preserve_the_full_point_denominator():
    short = (np.array([0, 4]), np.array([1, 3]))
    flat = (np.full(6, 90), np.ones(6))
    terms = strip_loss_terms([short, flat], margin=0.5)
    assert terms == ((2, 0.375, 0.25), (6, 0, 0))
    # Averaging the two strip losses equally would double the answer.
    assert strip_loss_terms([short], margin=0.5)[0].loss / 2 == 0.75


def test_rate_includes_motion_of_the_center_and_respects_the_hinge():
    # Only the last point contributes, and the first moves the center.
    a = (np.array([10, 10, 13]), np.array([3, 0, 0]))
    assert strip_loss_terms([a], margin=1)[0] == (3, 1 / 3, -1 / 3)
    assert strip_loss_terms([a], margin=2)[0] == (3, 0, 0)


def test_per_strip_derivatives_match_finite_differences_away_from_hinges():
    rng = np.random.default_rng(2711)
    strips = [(rng.normal(size=n), rng.normal(size=n)) for n in (2, 7, 4)]

    def values(t):
        result = []
        for radii, velocity in strips:
            r = radii + t * velocity
            result.append(np.maximum(abs(r - np.mean(r)) - 0.4, 0).sum() / 13)
        return np.array(result)

    terms = strip_loss_terms(strips, margin=0.4)
    np.testing.assert_allclose([t.loss for t in terms], values(0))
    expected = (values(1e-6) - values(-1e-6)) / 2e-6
    np.testing.assert_allclose([t.derivative for t in terms], expected, atol=1e-9)
    shifted = [(r[::-1] + 123, v[::-1] - 37) for r, v in strips]
    np.testing.assert_allclose(strip_loss_terms(shifted, margin=0.4), terms, atol=1e-12)


@pytest.mark.parametrize("margin", [-1, np.nan, np.inf])
def test_invalid_margin(margin):
    with pytest.raises(ValueError):
        strip_loss_terms([(np.ones(2), np.ones(2))], margin=margin)


@pytest.mark.parametrize(
    "bad",
    [
        np.ones(1),
        np.ones(3),
        np.ones((1, 2)),
        np.array([0, np.nan]),
        np.array([0, np.inf]),
        np.array(["1", "2"]),
        np.ma.array([0, 1], mask=[0, 1]),
    ],
)
def test_invalid_strip_data(bad):
    good = np.ones(2)
    for case in ([], [(bad, good)], [(good, bad)]):
        with pytest.raises(ValueError):
            strip_loss_terms(case, margin=0.4)


# --- review of #1313: each vector check holds alone, and a zero margin is valid ---


@pytest.mark.parametrize(
    "bad", [np.ones(1), np.ones((1, 2)), np.ones((2, 2)), np.array([True, False])]
)
def test_invalid_strip_data_is_refused_when_both_vectors_match(bad):
    # Pairing with a valid vector would let the shape check refuse it instead.
    with pytest.raises(ValueError, match="at least two real values"):
        strip_loss_terms([(bad, bad.copy())], margin=0.4)


def test_a_zero_margin_counts_every_deviation_from_the_center():
    radii, rates = np.array([0, 1, 5]), np.array([0, 0, 3])
    # The center is 2, so all three deviations are active.
    assert strip_loss_terms([(radii, rates)], margin=0) == ((3, 2, 4 / 3),)
