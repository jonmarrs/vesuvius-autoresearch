"""Check the local orientation diagnostic on synthetic retained segments."""

import numpy as np
import pytest

from repro.fibers.trace_plane import clip_chords, fit_plane


def test_two_outside_endpoints_can_supply_the_only_second_direction():
    segments = np.array([[[-5, 0, 0], [5, 0, 0]], [[0, 0, 0], [0, 1, 0]]])
    # Keeping only segments with an endpoint nearby leaves one direction.
    assert fit_plane([[0, 1, 0]]) == (None, 0)
    chords = clip_chords(segments, [0, 0, 0], radius=2)
    np.testing.assert_array_equal(chords, [[4, 0, 0], [0, 1, 0]])
    normal, gap = fit_plane(chords)
    assert abs(normal[2]) == 1
    assert gap == pytest.approx(0.2)


def test_finite_extents_partial_overlap_tangency_and_zero_length():
    segments = np.array(
        [
            [[0, 0, 0], [3, 4, 0]],
            [[-8, 3, 0], [0, 3, 0]],
            [[-3, 5, 0], [3, 5, 0]],
            [[3, 4, 0], [6, 8, 0]],
            [[7, 0, 0], [9, 0, 0]],
            [[1, 1, 1], [1, 1, 1]],
            [[-6, 0, 0], [6, 0, 0]],
        ]
    )
    expected = np.array(
        [[3, 4, 0], [4, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0], [10, 0, 0]]
    )
    center = np.array([123, 55, -27])
    for sign in (1, -1):
        actual = clip_chords(segments[:, ::sign] + center, center, radius=5)
        np.testing.assert_allclose(actual, sign * expected)
    assert not clip_chords(segments, center, radius=0).any()
    assert clip_chords(segments[:0], center, radius=3).shape == (0, 3)


def test_subdividing_a_crossing_preserves_its_influence():
    a, b, c, d = np.array([[-4, 0, 0], [0, 2, 0], [-4, 2, 1], [3, -2, -1]])
    mid = (2 * c + d) / 3

    def estimate(edges):
        return fit_plane(clip_chords(edges, [0, 0, 0], radius=3))

    n, gap = estimate([[a, b], [c, d]])
    m, other = estimate([[a, b], [c, mid], [mid, d]])
    assert abs(n @ m) == pytest.approx(1)
    assert gap == pytest.approx(other)


@pytest.mark.parametrize("radius", [-1, np.inf, np.nan, True, [1]])
def test_invalid_radius(radius):
    with pytest.raises(ValueError):
        clip_chords(np.ones((2, 2, 3)), np.zeros(3), radius=radius)


@pytest.mark.parametrize(
    "edges,center",
    [
        (np.ones((2, 3)), np.zeros(3)),
        (np.ones((1, 2, 3)), np.zeros((1, 3))),
        (np.full((2, 2, 3), np.nan), np.zeros(3)),
        (np.ma.masked_all((1, 2, 3)), np.zeros(3)),
    ],
)
def test_invalid_geometry(edges, center):
    with pytest.raises(ValueError):
        clip_chords(edges, center, radius=1)
