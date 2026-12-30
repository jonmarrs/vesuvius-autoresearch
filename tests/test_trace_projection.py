"""Continuity of the closest point on neighboring fixed planes."""

from dataclasses import replace

import numpy as np
import pytest

from repro.fibers.trace_plane import (
    LocalPlane,
    grid_pieces,
    local_plane,
    projection_gap,
    projection_rms,
)


def test_equal_edge_distances_can_hide_a_jump():
    xy = np.array([[[-2, 0, 0], [2, 0, 0]], [[0, -2, 0], [0, 2, 0]]])
    left = local_plane(xy - [0, 0, 3], [-1, 0, -1], radius=5)
    right = local_plane(xy + [0, 0, 3], [1, 0, 1], radius=5)
    assert left is not None and right is not None
    edge = np.array([[-1, 0, 0], [1, 0, 0]])
    (_, a), (_, b) = grid_pieces(edge, side=2)
    np.testing.assert_array_equal(a[1], b[0])
    assert left.distance(a) == right.distance(b) == 3
    assert projection_gap(left, right, a[1]) == 6
    assert projection_gap(right, left, b[0]) == 6
    flipped = replace(left, normal=-left.normal, offset=-left.offset)
    assert projection_gap(left, flipped, a[1]) == 0
    assert projection_gap(flipped, right, b[0]) == 6


def test_intersecting_planes_depend_on_the_crossing_location():
    x = LocalPlane(np.array([2.0, 1.0, 0.0]), np.array([1.0, 0.0, 0.0]), 1.0)
    y = LocalPlane(np.zeros(3), np.array([0.0, 1.0, 0.0]), 4.0)
    assert projection_gap(x, y, [0, 0, 5]) == 5
    assert projection_gap(x, y, [3, 4, 5]) == 0


def test_small_offsets_survive_large_common_translation():
    center = np.full(3, 1e18)
    a = LocalPlane(center, np.array([0.0, 0.0, 1.0]), 1.0)
    b = replace(a, offset=2.0)
    assert projection_gap(a, b, center) == 1


def test_bad_points_and_overflow_fail_instead_of_scoring():
    p = LocalPlane(np.zeros(3), np.array([0.0, 0.0, 1.0]), 0.0)
    for bad in (np.ones((1, 3)), [1, 2, np.nan], np.ma.array([1, 2, 3]), [1j, 2, 3]):
        with pytest.raises(ValueError):
            projection_gap(p, p, bad)
    with pytest.raises(FloatingPointError):
        projection_gap(p, replace(p, center=np.full(3, -1e308)), np.full(3, 1e308))


# --- review of #1350: a one-element point, a diagonal overflow, a large finite gap ---
def test_a_one_element_point_is_refused_rather_than_broadcast():
    p = LocalPlane(np.zeros(3), np.array([0.0, 0.0, 1.0]), 0.0)
    with pytest.raises(ValueError, match="single 3D"):
        projection_gap(p, p, [1.0])


def test_overflow_along_a_diagonal_normal_fails_instead_of_scoring():
    # Every coordinate of the normal is nonzero, so the overflow makes no NaN.
    p = LocalPlane(np.zeros(3), np.full(3, 1 / np.sqrt(3)), 0.0)
    far = replace(p, center=np.full(3, -1e308))
    with pytest.raises(FloatingPointError):
        projection_gap(p, far, np.full(3, 1e308))


def test_a_large_finite_gap_is_scored_without_squaring_it():
    x = LocalPlane(np.zeros(3), np.array([1.0, 0.0, 0.0]), 1e200)
    y = LocalPlane(np.zeros(3), np.array([0.0, 1.0, 0.0]), 1e200)
    assert projection_gap(x, y, np.zeros(3)) == np.hypot(1e200, 1e200)


def test_midpoint_can_hide_motion_along_the_edge():
    x, y = [LocalPlane(np.zeros(3), n, 0.0) for n in np.eye(3)[:2]]
    edge = np.array([[-3, -4, 0], [3, 4, 0]])
    assert projection_gap(x, y, edge.mean(axis=0)) == 0
    assert projection_rms(x, y, edge) == pytest.approx(5 / np.sqrt(3))


def test_integrated_motion_matches_quadrature_and_subdivision():
    a = LocalPlane(np.ones(3), np.array([0.6, 0.8, 0]), 3.0)
    b = LocalPlane(np.zeros(3), np.array([0, 0.6, -0.8]), -1.0)
    edge = np.array([[-1, 2, 3], [4, -5, 6]])
    u, v = edge
    nodes = [u + t * (v - u) for t in (0.5 - 0.5 / np.sqrt(3), 0.5 + 0.5 / np.sqrt(3))]
    expected = np.mean([projection_gap(a, b, p) ** 2 for p in nodes])
    mid = 0.75 * u + 0.25 * v
    assert projection_rms(a, b, edge) ** 2 == pytest.approx(expected)
    assert projection_rms(b, a, edge[::-1]) ** 2 == pytest.approx(expected)
    assert 0.25 * projection_rms(a, b, [u, mid]) ** 2 + 0.75 * projection_rms(
        a, b, [mid, v]
    ) ** 2 == pytest.approx(expected)


def test_parallel_motion_uses_relative_offsets_and_ignores_normal_sign():
    p = LocalPlane(np.full(3, 1e18), np.eye(3)[2], 1.0)
    edge = [p.center, p.center + [256, 0, 0]]
    assert projection_rms(p, replace(p, normal=-p.normal, offset=-1), edge) == 0
    assert projection_rms(p, replace(p, offset=2), edge) == 1
    assert projection_rms(p, replace(p, offset=1e200), edge) == 1e200


def test_motion_requires_finite_edges_and_skips_stationary_points():
    p = LocalPlane(np.zeros(3), np.eye(3)[2], 0.0)
    assert projection_rms(p, p, np.zeros((2, 3))) is None
    for bad in (np.zeros((3, 2)), np.full((2, 3), np.inf), np.ma.zeros((2, 3))):
        with pytest.raises(ValueError):
            projection_rms(p, p, bad)
    with pytest.raises(FloatingPointError):
        projection_rms(
            p, replace(p, center=np.full(3, -1e308)), [[0, 0, 0], [0, 0, 1e308]]
        )


def test_equal_rms_can_cover_opposite_halves():
    plane = LocalPlane(np.zeros(3), np.array([1.0, 0, 0]), 4.0)
    other = replace(plane, offset=12.0)
    edge = [[0, 0, 0], [16, 0, 0]]
    assert plane.distance(edge) == other.distance(edge)
    assert plane.near_interval(edge, tolerance=4) == (0, 0.5)
    assert other.near_interval(edge, tolerance=4) == (0.5, 1)
    assert plane.near_interval(edge[::-1], tolerance=4) == (0.5, 1)


def test_plane_interval_interior_and_normal_sign():
    plane = LocalPlane(np.array([3.0, 0, 0]), np.array([1.0, 0, 0]), 1.0)
    edge = [[0, 1, 0], [16, 2, 0]]
    for p in (plane, replace(plane, normal=-plane.normal, offset=-1.0)):
        assert p.near_interval(edge, tolerance=2) == (0.125, 0.375)
        assert p.near_interval(edge, tolerance=0) is None
        assert p.near_interval(edge, tolerance=12) == (0, 1)


def test_plane_interval_requires_positive_length_and_includes_parallel_boundary():
    plane = LocalPlane(np.zeros(3), np.array([1.0, 0, 0]), 0.0)
    assert plane.near_interval([[0, 0, 0], [0, 0, 0]], tolerance=1) is None
    assert plane.near_interval([[1, 0, 0], [2, 0, 0]], tolerance=1) is None
    edge = [[1, 0, 0], [1, 3, 0]]
    assert plane.near_interval(edge, tolerance=1) == (0, 1)
    assert plane.near_interval(edge, tolerance=0.5) is None
    assert plane.near_interval([[0, 0, 0], [0, 1, 0]], tolerance=0) == (0, 1)
    for bad in (-1, True, [1], np.inf, np.nan):
        with pytest.raises(ValueError):
            plane.near_interval(edge, tolerance=bad)


def test_plane_interval_preserves_thin_crossing_on_long_edge():
    plane = LocalPlane(np.zeros(3), np.array([1.0, 0, 0]), 0.0)
    interval = plane.near_interval([[-1e18, 0, 0], [1e18, 0, 0]], tolerance=1)
    assert interval is not None
    start, end = interval
    assert (end - start) * 10**18 == 1


def test_plane_interval_clips_to_each_end_of_the_segment():
    plane = LocalPlane(np.array([14.0, 0, 0]), np.array([1.0, 0, 0]), 0.0)
    edge = [[0, 0, 0], [16, 0, 0]]
    assert plane.near_interval(edge, tolerance=4) == (0.625, 1)
    assert plane.near_interval(edge[::-1], tolerance=4) == (0, 0.375)


def test_plane_interval_reports_overflow_before_converting_to_fractions():
    plane = LocalPlane(np.full(3, -1e308), np.array([1.0, 0, 0]), 0.0)
    with pytest.raises(FloatingPointError):
        plane.near_interval([np.zeros(3), [1e308, 0, 0]], tolerance=1)


def test_plane_interval_uses_center_relative_distances_at_large_coordinates():
    normal = np.array([0.6, 0.8, 0.0])
    delta = np.array([768.0, 1024.0, 0.0])
    for center in (np.zeros(3), np.full(3, 2.0**60)):
        plane = LocalPlane(center, normal, 0.0)
        edge = [center - delta, center + delta]
        assert plane.near_interval(edge, tolerance=640) == pytest.approx((0.25, 0.75))


# --- review of #1357: overflow at one end of an edge, and motion far from the origin ---
def test_overflow_at_one_end_of_an_edge_fails_instead_of_scoring():
    n = np.full(3, 1 / np.sqrt(3))
    left = LocalPlane(np.full(3, -1e308), n, 0.0)
    right = LocalPlane(np.zeros(3), n, 0.0)
    with pytest.raises(FloatingPointError):
        projection_rms(left, right, [np.zeros(3), np.full(3, 1e308)])


def test_motion_far_from_the_origin_matches_the_same_motion_near_it():
    n = np.array([0.6, 0.8, 0.0])

    def score(shift):
        left = LocalPlane(shift, n, 0.0)
        right = LocalPlane(shift + [768.0, 1024.0, 0.0], n, 0.0)
        return projection_rms(left, right, [shift, shift + [2048.0, 0.0, 0.0]])

    near = score(np.zeros(3))
    assert near == pytest.approx(1280)
    assert score(np.full(3, 2.0**60)) == near


def test_nearby_crossing_and_tangent_can_have_equal_covered_length():
    plane = LocalPlane(np.zeros(3), np.array([0.0, 0.0, 1.0]), 0.0)
    across = [[0, 0, -4], [0, 0, 4]]
    along = [[-4, 0, 0], [4, 0, 0]]
    for edge in (across, along):
        assert plane.near_interval(edge, tolerance=4) == (0, 1)
        assert plane.near_interval(edge, tolerance=4, max_sine=1) == (0, 1)
    assert plane.near_interval(across, tolerance=4, max_sine=0.25) is None
    assert plane.near_interval(along, tolerance=4, max_sine=0) == (0, 1)


def test_angle_limit_includes_boundary_and_preserves_partial_intervals():
    plane = LocalPlane(np.zeros(3), np.array([1.0, 0.0, 0.0]), 0.0)
    for p in (plane, replace(plane, normal=-plane.normal)):
        edge = [[0, 0, 0], [3, 4, 0]]
        assert p.near_interval(edge, tolerance=1.5, max_sine=0.6) == (0, 0.5)
        assert p.near_interval(edge[::-1], tolerance=1.5, max_sine=0.6) == (0.5, 1)
        assert (
            p.near_interval(edge, tolerance=1.5, max_sine=np.nextafter(0.6, 0)) is None
        )


def test_angle_limit_uses_edge_direction_even_far_from_the_plane_center():
    # The two rounded signed distances coincide. The direction is still normal.
    p = LocalPlane(np.array([1e20, 0.0, 0.0]), np.array([1.0, 0.0, 0.0]), 0.0)
    assert (
        p.near_interval([[0, 0, 0], [1, 0, 0]], tolerance=1e20, max_sine=0.25) is None
    )
    assert p.near_interval(np.zeros((2, 3)), tolerance=1e20, max_sine=1) is None


@pytest.mark.parametrize("bad", [-0.1, 1.1, True, [0.5], np.inf, np.nan])
def test_check_angle_limit_even_on_a_stationary_edge(bad):
    p = LocalPlane(np.zeros(3), np.array([1.0, 0.0, 0.0]), 0.0)
    with pytest.raises(ValueError):
        p.near_interval(np.zeros((2, 3)), tolerance=1, max_sine=bad)
