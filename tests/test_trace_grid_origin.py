"""Translate a plane grid without translating the scored hand trace."""

import numpy as np
import pytest

from repro.fibers.trace_plane import grid_pieces


def test_shifted_face_changes_lengths_in_the_original_frame():
    edge = [[0, 1, 0], [3, 1, 0]]
    shifted = list(grid_pieces(edge, side=2, origin=[1, 1, 0]))
    assert [k for k, _ in shifted] == [(-1, 0, 0), (0, 0, 0)]
    np.testing.assert_array_equal(shifted[0][1], [edge[0], [1, 1, 0]])
    np.testing.assert_array_equal(shifted[1][1], [[1, 1, 0], edge[1]])


def test_subtracting_origin_in_float64_would_hide_a_boundary_crossing():
    start = np.nextafter(-16.0, -np.inf)
    assert start - 16 == -32
    pieces = list(grid_pieces([[start, 0, 0], [-15, 0, 0]], side=32, origin=[16, 0, 0]))
    assert [k for k, _ in pieces] == [(-2, 0, 0), (-1, 0, 0)]
    np.testing.assert_array_equal(pieces[0][1][:, 0], [start, -16])


def test_shifted_corner_counts_once_in_either_direction():
    edge = np.array([[-1, 0, 5], [2, 3, 2]])
    origin = [0.5, 1.5, 3.5]
    forward = list(grid_pieces(edge, side=2, origin=origin))
    reverse = list(grid_pieces(edge[::-1], side=2, origin=origin))
    assert [k for k, _ in forward] == [(-1, -1, 0), (0, 0, -1)]
    np.testing.assert_array_equal(forward[0][1][1], origin)
    for (k, p), (j, q) in zip(forward, reversed(reverse), strict=True):
        assert k == j
        np.testing.assert_array_equal(p, q[::-1])


def test_check_origin_even_for_stationary_edges():
    for bad in (0, [0, 0], [[1, 2, 3]], [1, 2, np.nan], np.ma.array([0, 0, 0])):
        with pytest.raises(ValueError):
            list(grid_pieces(np.zeros((2, 3)), side=1, origin=bad))
