"""Check fixed-site plane scoring at cell boundaries."""

import numpy as np
import pytest

from repro.fibers.trace_plane import grid_pieces, local_plane


def test_subdivision_does_not_change_which_plane_scores_each_length():
    lower = np.array([[[0, 0, 0], [2, 0, 0]], [[0, 0, 0], [0, 2, 0]]])
    planes = [
        local_plane(lower + [2 * i, 0, 2 * i], [2 * i + 1, 1, 1], radius=3)
        for i in range(2)
    ]

    def energy(points, split):
        total = 0.0
        for a, b in zip(points[:-1], points[1:], strict=True):
            edge = np.array([a, b])
            key = tuple(np.floor(edge.mean(axis=0) / 2).astype(int))
            pieces = grid_pieces(edge, side=2) if split else [(key, edge)]
            for (x, _, _), piece in pieces:
                total += (
                    np.linalg.norm(piece[1] - piece[0]) * planes[x].distance(piece) ** 2
                )
        return total

    edge = [[0, 1, 0], [3, 1, 0]]
    divided = [edge[0], [1.5, 1, 0], edge[1]]
    assert energy(edge, False) == 0
    assert energy(divided, False) == 6
    # Only the last unit of length is two voxels from its plane.
    assert energy(edge, True) == energy(divided, True) == 4


def test_corner_crossings_faces_negative_coordinates_and_reversal():
    edge = np.array([[-2, 4, 0], [4, -2, 0]])
    forward = list(grid_pieces(edge, side=2))
    reverse = list(grid_pieces(edge[::-1], side=np.int64(2)))
    assert [k for k, _ in forward] == [(-1, 1, 0), (0, 0, 0), (1, -1, 0)]
    for (key, p), (other, q) in zip(forward, reversed(reverse), strict=True):
        assert key == other
        np.testing.assert_array_equal(p, q[::-1])
    np.testing.assert_array_equal(forward[1][1], [[0, 2, 0], [2, 0, 0]])
    assert not list(grid_pieces(np.zeros((2, 3)), side=1))


def test_distinct_crossings_and_exact_endpoint_on_a_face():
    edge = [[0, 0, 2], [3, 2, 2]]
    pieces = list(grid_pieces(edge, side=1))
    assert [k for k, _ in pieces] == [(0, 0, 2), (1, 0, 2), (1, 1, 2), (2, 1, 2)]
    np.testing.assert_allclose(pieces[1][1], [[1, 2 / 3, 2], [1.5, 1, 2]])
    assert sum(np.linalg.norm(b - a) for _, (a, b) in pieces) == pytest.approx(
        np.sqrt(13)
    )


def test_refuse_invalid_grid_or_edge():
    edge = np.zeros((2, 3))
    for side in (False, 0, -1, 1.5):
        with pytest.raises(ValueError):
            list(grid_pieces(edge, side=side))
    for bad in (edge.T, edge + np.inf, np.ma.array(edge)):
        with pytest.raises(ValueError):
            list(grid_pieces(bad, side=1))


def test_crossings_one_float_apart_are_not_a_corner():
    high = np.nextafter(1.0, 2.0)
    edge = np.array([[0.0, 0.0, 0.0], [1.0, high, 0.0]])
    pieces = list(grid_pieces(edge, side=1))
    assert [k for k, _ in pieces] == [(0, 0, 0), (0, 1, 0)]
    assert pieces[1][1][0, 0] < 1


# --- review of #1347: edges inside cells, a boolean side, pieces too short ---
def test_an_edge_inside_cells_is_cut_only_at_faces_between_its_ends():
    edge = np.array([[0.1, 0.2, 0.3], [2.9, 1.7, 0.4]])
    pieces = list(grid_pieces(edge, side=1))
    assert [k for k, _ in pieces] == [(0, 0, 0), (1, 0, 0), (1, 1, 0), (2, 1, 0)]
    # Each cut is the float64 nearest the exact point on the edge.
    cuts = [
        [1.0, 0.6821428571428572, 0.33214285714285713],
        [1.5933333333333333, 1.0, 0.35333333333333333],
        [2.0, 1.217857142857143, 0.3678571428571429],
    ]
    points = np.array([edge[0], *cuts, edge[1]])
    np.testing.assert_array_equal(
        [p for _, p in pieces], np.stack((points[:-1], points[1:]), axis=1)
    )


def test_a_boolean_side_is_refused():
    with pytest.raises(ValueError):
        list(grid_pieces(np.zeros((2, 3)), side=True))


def test_pieces_too_short_for_float64_are_refused():
    # Float64 values are 2 apart at 2**53, so the face between rounds onto the start.
    edge = [[2.0**53, 0, 0], [2.0**53 + 2, 0, 0]]
    with pytest.raises(FloatingPointError, match="coincide"):
        list(grid_pieces(edge, side=1))
