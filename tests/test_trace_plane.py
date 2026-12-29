"""A plane estimated from directions has no offset or preferred normal sign."""

import numpy as np
import pytest

from repro.fibers.trace_plane import fit_plane, tangent_error


def test_same_count_can_give_different_orientations():
    # Reversing a chord has no effect, rotating it can change the normal.
    x, y, z = np.eye(3)
    n, gap = fit_plane([x, -y])
    m, _ = fit_plane([x, z])
    assert gap == pytest.approx(0.5)
    assert tangent_error(n, [x, y]) == 0
    assert tangent_error(m, [x, y]) == pytest.approx(np.sqrt(0.5))


def test_length_weights_survive_subdivision_zero_steps_and_reversal():
    x, y, z = np.eye(3)
    chords = [2 * x, 3 * y, z]
    split = [x, -x, -3 * y, z, z * 0]
    for edges in (chords, split):
        n, gap = fit_plane(edges)
        assert gap == pytest.approx(1 / 6)
        assert abs(n @ z) == pytest.approx(1)
        assert tangent_error(-n, split) == pytest.approx(np.sqrt(1 / 6))


def test_fit_matches_weighted_svd_and_direct_score():
    edges = np.random.default_rng(2711).normal(size=(20, 3))
    lengths = np.linalg.norm(edges, axis=1)
    _, _, vt = np.linalg.svd(edges / np.sqrt(lengths[:, None]), full_matrices=False)
    n, _ = fit_plane(edges)
    assert abs(n @ vt[-1]) == pytest.approx(1)
    expected = np.average((edges @ n / lengths) ** 2, weights=lengths)
    assert tangent_error(n, edges) == pytest.approx(np.sqrt(expected))


@pytest.mark.parametrize("edges", [np.eye(3), [[1, 0, 0]], [[1, 0, 0], [0, 1e-9, 0]]])
def test_withhold_ambiguous_normal(edges):
    n, gap = fit_plane(edges)
    assert n is None and 0 <= gap <= 1e-8


def test_empty_and_stationary_have_no_score():
    for edges in (np.empty((0, 3)), np.zeros((2, 3))):
        assert fit_plane(edges) == (None, None)
        assert tangent_error(np.array([0.0, 0.0, 1.0]), edges) is None


@pytest.mark.parametrize(
    "edges",
    [[1, 2, 3], [[1, 2]], [[0, np.nan, 1]], [[np.inf, 1, 0]], np.ma.masked_all((2, 3))],
)
def test_invalid_chords(edges):
    with pytest.raises(ValueError):
        fit_plane(edges)
    with pytest.raises(ValueError):
        tangent_error(np.array([1.0, 0.0, 0.0]), edges)


@pytest.mark.parametrize("normal", [[0, 0, 0], [1, 1, 0], [1, 0], [0, np.nan, 1]])
def test_invalid_normal(normal):
    with pytest.raises(ValueError):
        tangent_error(normal, np.eye(3))


# --- review of #1315: extreme scales, the resolution threshold and the inputs ---


def test_coordinates_near_the_float_limit_keep_their_directions():
    # Without the common scale, each length would overflow to infinity.
    edges = np.array([[1.5e308, 1.5e308, 0], [1.5e308, -1.5e308, 0]])
    n, gap = fit_plane(edges)
    assert gap == pytest.approx(0.5)
    assert abs(n[2]) == pytest.approx(1)
    assert tangent_error(n, edges) == pytest.approx(0, abs=1e-12)


def test_a_gap_just_above_the_threshold_resolves_the_normal():
    n, gap = fit_plane([[1, 0, 0], [0, 1e-7, 0]])
    assert gap == pytest.approx(1e-7, rel=1e-6)
    assert abs(n[2]) == pytest.approx(1)


@pytest.mark.parametrize("normal", [[[0], [0], [1]], [0, 0, 1 + 1e-9]])
def test_a_normal_must_be_a_unit_vector_of_three_components(normal):
    with pytest.raises(ValueError, match="unit normal"):
        tangent_error(normal, np.eye(3))


def test_boolean_coordinates_are_refused():
    edges = np.eye(3, dtype=bool)
    with pytest.raises(ValueError, match="real coordinates"):
        fit_plane(edges)
    with pytest.raises(ValueError, match="real coordinates"):
        tangent_error(np.array([0.0, 0.0, 1.0]), edges)
