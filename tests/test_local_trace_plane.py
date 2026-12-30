"""Check the local orientation diagnostic on synthetic retained segments."""

import numpy as np
import pytest

from repro.fibers.trace_plane import (
    clip_chords,
    fit_plane,
    local_plane,
    trace_plane_distance,
)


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


# --- review of #1317: pair shapes, the center, a passing miss and overflow ---


@pytest.mark.parametrize("segments", [np.ones((1, 3, 3)), np.ones((1, 2, 2))])
def test_each_segment_must_be_a_pair_of_3d_points(segments):
    with pytest.raises(ValueError, match="pairs of 3D points"):
        clip_chords(segments, np.zeros(3), radius=1)


@pytest.mark.parametrize(
    ("center", "message"),
    [([0, np.nan, 0], "finite coordinates"), ([True, False, True], "real coordinates")],
)
def test_the_center_is_checked_like_the_segments(center, message):
    with pytest.raises(ValueError, match=message):
        clip_chords(np.ones((1, 2, 3)), center, radius=1)


def test_a_segment_passing_outside_the_ball_contributes_nothing():
    # The line passes 6 voxels from the center, outside a radius of 5.
    chords = clip_chords([[[-1, 6, 0], [1, 6, 0]]], [0, 0, 0], radius=5)
    np.testing.assert_array_equal(chords, [[0, 0, 0]])


@pytest.mark.parametrize(
    ("segments", "center"),
    [
        ([[[0, 0, 0], [1e200, 0, 0]]], [0, 0, 0]),
        ([[[0, 0, 0], [1, 0, 0]]], [0, 1e200, 0]),
    ],
)
def test_an_overflow_is_raised_rather_than_passed_through(segments, center):
    with pytest.raises(FloatingPointError):
        clip_chords(segments, center, radius=1)


def test_distance_detects_a_parallel_plane_and_integrates_the_reference_edge():
    segments = np.array([[[-1, 0, 3], [1, 0, 3]], [[0, -1, 3], [0, 1, 3]]])
    level = [[-1, 0, 0], [1, 0, 0]]
    assert trace_plane_distance(segments, level, radius=5) == pytest.approx(3)
    # Same center, signed distances from 0 to 6. RMS exceeds midpoint error.
    edge = np.array([[0, 0, -3], [0, 0, 3]])
    assert trace_plane_distance(segments, edge, radius=5) == pytest.approx(np.sqrt(12))
    assert trace_plane_distance(segments, edge, radius=2) is None


def test_distance_weights_only_the_clipped_length():
    # At z=3, four units are inside. At z=0, two units are inside.
    segments = np.array([[[-10, 0, 3], [0, 0, 3]], [[0, -1, 0], [0, 1, 0]]])
    edge = np.array([[0, -1, 0], [0, 1, 0]])
    shift = [11, 17, 21]
    for parts in (
        segments,
        [*segments, [[0, 0, 4], [0, 0, 4]]],
        [segments[1], [[-10, 0, 3], [-1, 0, 3]], [[-1, 0, 3], [0, 0, 3]]],
    ):
        assert trace_plane_distance(
            np.array(parts)[:, ::-1] + shift, edge[::-1] + shift, radius=5
        ) == pytest.approx(2)


def test_distance_needs_a_unique_plane_and_nonzero_edge():
    seg = [[[0, 0, 0], [1, 0, 0]], [[0, 0, 0], [0, 1, 0]]]
    assert trace_plane_distance(seg[:1], seg[1], radius=2) is None
    assert trace_plane_distance(seg, np.zeros((2, 3)), radius=2) is None
    with pytest.raises(ValueError):
        trace_plane_distance(seg, np.zeros((3, 2)), radius=2)
    with pytest.raises(ValueError):
        trace_plane_distance(seg, np.ma.masked_all((2, 3)), radius=2)


def test_distance_uses_clipped_midpoints_on_sloping_chords():
    # The two sloping pieces each have length 5 and midpoint height 1.5.
    # Their opposite horizontal components keep the estimated plane level.
    segments = [
        [[0, 0, 0], [8, 0, 6]],
        [[-8, 0, 6], [0, 0, 0]],
        [[0, -2, 0], [0, 3, 0]],
    ]
    edge = [[-1, 0, 0], [1, 0, 0]]
    assert trace_plane_distance(segments, edge, radius=5) == pytest.approx(1)


# --- review of #1333: the plane passes through each clipped piece's middle ---
@pytest.mark.parametrize("rising", [True, False])
def test_distance_places_a_crossing_piece_at_its_middle(rising):
    """Two long level pieces fix the normal; a short vertical one lifts the plane."""
    vertical = [[1, 1, 0], [1, 1, 4]] if rising else [[1, 1, 4], [1, 1, 0]]
    segments = [[[-5, 0, 0], [5, 0, 0]], [[0, -5, 0], [0, 5, 0]], vertical]
    edge = [[-1, 0, 0], [1, 0, 0]]
    # The vertical piece weighs 4 of 24 units at height 2.
    assert trace_plane_distance(segments, edge, radius=5) == pytest.approx(1 / 3)


@pytest.mark.parametrize("edge", [np.zeros((1, 3)), np.zeros((3, 3))])
def test_distance_names_an_edge_without_two_endpoints(edge):
    segments = [[[0, 0, 0], [1, 0, 0]], [[0, 0, 0], [0, 1, 0]]]
    with pytest.raises(ValueError, match="expected two 3D endpoints"):
        trace_plane_distance(segments, edge, radius=2)


def test_distance_raises_on_an_edge_too_long_for_floats():
    segments = [[[-1, 0, 3], [1, 0, 3]], [[0, -1, 3], [0, 1, 3]]]
    edge = [[0, 0, -1e308], [0, 0, 1e308]]
    with pytest.raises(FloatingPointError):
        trace_plane_distance(segments, edge, radius=5)


def test_fixed_plane_does_not_follow_a_reference_to_another_layer():
    base = np.array([[[-1, 0, 0], [1, 0, 0]], [[0, -1, 0], [0, 1, 0]]])
    other = base + [0, 0, 6]
    segments = np.vstack((base, other))
    center = np.array([0.0, 0.0, 1.0])
    plane = local_plane(segments, center, radius=2)
    assert plane is not None
    center[:] = 0
    assert not plane.center.flags.writeable
    assert not plane.normal.flags.writeable
    assert plane.distance(base[0]) == pytest.approx(0)
    assert plane.distance(other[0]) == pytest.approx(6)
    assert trace_plane_distance(segments, other[0], radius=2) == pytest.approx(0)


def test_fixed_plane_scores_the_whole_edge_away_from_the_query():
    segments = [[[-1, 0, 2], [1, 0, 2]], [[0, -1, 2], [0, 1, 2]]]
    plane = local_plane(segments, [0, 0, 1], radius=2)
    assert plane is not None
    edge = np.array([[0, 0, 2], [0, 0, 8]])
    assert plane.distance(edge) == pytest.approx(np.sqrt(12))
    assert plane.distance(edge[::-1]) == pytest.approx(np.sqrt(12))
    assert plane.distance(np.zeros((2, 3))) is None
    with pytest.raises(ValueError):
        plane.distance(np.ones((3, 2)))
    with pytest.raises(ValueError):
        plane.distance(np.ma.masked_all((2, 3)))


def test_fixed_plane_preserves_unresolved_sites_and_rejects_invalid_centers():
    seg = [[[0, 0, 0], [1, 0, 0]], [[0, 0, 0], [0, 1, 0]]]
    assert local_plane(seg, [0, 0, 5], radius=2) is None
    assert local_plane(seg[:1], [0, 0, 0], radius=2) is None
    with pytest.raises(ValueError):
        local_plane(seg, np.ma.masked_all(3), radius=2)


# --- review of #1337: the edge is checked before the site is fitted ---
def test_distance_names_a_bad_edge_even_at_an_unresolved_site():
    segments = [[[0, 0, 0], [1, 0, 0]]]
    with pytest.raises(ValueError, match="expected two 3D endpoints"):
        trace_plane_distance(segments, np.zeros((3, 3)), radius=2)


def test_distance_raises_on_an_edge_whose_midpoint_overflows():
    segments = [[[-1, 0, 3], [1, 0, 3]], [[0, -1, 3], [0, 1, 3]]]
    edge = [[0, 0, 1e308], [0, 0, 1.5e308]]
    with pytest.raises(FloatingPointError):
        trace_plane_distance(segments, edge, radius=5)
