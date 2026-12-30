"""Length near retained samples on the same hand-traced edges."""

import numpy as np
import pytest

from repro.fibers.trace_coverage import trace_coverage

EDGE = np.array([[[0, 0, 0], [10, 0, 0]]])
EMPTY = np.empty((0, 3))


def test_equal_counts_and_equal_lengths_can_hide_turnover():
    # Each point is on the trace. [0, 4] and [3, 7] share only one voxel.
    before = np.array([[2, 0, 0]])
    after = np.array([[5, 0, 0]])
    result = trace_coverage(EDGE, before, after, radius=2)
    assert (result.common, result.lost, result.gained) == (1, 3, 3)


def test_merge_within_arms_clip_ends_and_leave_gaps_between_samples():
    before = np.array([[0, 0, 0], [1, 0, 0], [1, 0, 0], [10, 0, 0]])
    after = np.array([[2, 0, 0], [4, 0, 0]])
    # [0, 3] + [8, 10] versus [0, 6].
    assert trace_coverage(EDGE, before, after, radius=2) == (3, 2, 3)
    assert trace_coverage(EDGE[:, ::-1], after, before[::-1], radius=2) == (3, 3, 2)


def test_oblique_edges_count_separately_even_when_they_coincide():
    edges = np.array([[[1, 1, 1], [7, 9, 1]]] * 2)
    point = np.array([[4, 5, 4]])  # 3 off the midpoint, half-chord 4
    assert trace_coverage(edges, EMPTY, point, radius=5) == pytest.approx((0, 0, 16))
    assert trace_coverage(edges, point, point, radius=3) == (0, 0, 0)


def test_zero_measure_cases():
    points = np.array([[0, 0, 0], [-1, 0, 0], [5, 1, 0]])
    for edges in (EDGE[:0], EDGE * 0, EDGE):
        assert trace_coverage(edges, points, EMPTY, radius=0) == (0, 0, 0)
        assert trace_coverage(edges, EMPTY, EMPTY, radius=1) == (0, 0, 0)
        assert trace_coverage(edges, points[1:], EMPTY, radius=1) == (0, 0, 0)


@pytest.mark.parametrize("radius", [-1, np.nan, np.inf])
def test_invalid_radius(radius):
    with pytest.raises(ValueError):
        trace_coverage(EDGE, EMPTY, EMPTY, radius=radius)


@pytest.mark.parametrize(
    "edges,before,after",
    [
        (EDGE[:, 0], EMPTY, EMPTY),
        (EDGE, np.zeros((1, 2)), EMPTY),
        (EDGE, EMPTY, np.zeros(3)),
        (np.full_like(EDGE, np.inf, dtype=float), EMPTY, EMPTY),
        (EDGE, np.array([[0, np.nan, 0]]), EMPTY),
        (EDGE, EMPTY, np.array([["1", "2", "3"]])),
    ],
)
def test_invalid_coordinates(edges, before, after):
    with pytest.raises(ValueError):
        trace_coverage(edges, before, after, radius=1)


# --- review of #1310: balls past an end, and the documented inputs ---


def test_a_sample_past_either_end_still_covers_the_edge():
    # Each ball reaches one voxel onto the edge from beyond an end, farther
    # from the midpoint than half the edge.
    before = np.array([[11, 0, 0]])
    after = np.array([[-1, 0, 0]])
    assert trace_coverage(EDGE, before, after, radius=2) == (0, 1, 1)


@pytest.mark.parametrize(
    "edges,before,after",
    [
        (np.zeros((1, 3, 3)), EMPTY, EMPTY),
        (EDGE, np.zeros((1, 2)), np.zeros((1, 2))),
        (EDGE.astype(bool), EMPTY, EMPTY),
        (EDGE, EMPTY, np.zeros((1, 3), dtype=bool)),
    ],
)
def test_coordinates_need_the_documented_shape_and_a_numeric_dtype(
    edges, before, after
):
    with pytest.raises(ValueError, match="expected real coordinates"):
        trace_coverage(edges, before, after, radius=1)
