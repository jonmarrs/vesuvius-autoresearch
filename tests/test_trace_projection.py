"""Continuity of the closest point on neighboring fixed planes."""

from dataclasses import replace

import numpy as np
import pytest

from repro.fibers.trace_plane import (
    LocalPlane,
    grid_pieces,
    local_plane,
    projection_gap,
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
