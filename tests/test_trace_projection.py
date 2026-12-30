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
