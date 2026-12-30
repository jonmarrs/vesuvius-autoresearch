"""Component area must be independent of which cells have ink labels."""

import numpy as np
import pytest

from repro.sota_data.ink_agreement import ink_component_maps


def test_unknown_calls_can_connect_known_calls():
    calls = np.array([[True, True, True]])
    known = np.array([[True, False, True]])
    area, boundary = ink_component_maps(calls)
    np.testing.assert_array_equal(area, [[3, 3, 3]])
    np.testing.assert_array_equal(boundary, calls)
    assert (known & (area >= 2)).sum() == 2
    masked_area, _ = ink_component_maps(calls & known)
    assert (masked_area >= 2).sum() == 0


def test_diagonals_and_opposite_edges_do_not_connect():
    calls = np.array(
        [[1, 0, 0, 0, 1], [0, 1, 1, 0, 0], [0, 0, 1, 0, 0], [0, 0, 0, 1, 0]],
        dtype=bool,
    )
    area, boundary = ink_component_maps(calls)
    np.testing.assert_array_equal(
        area, [[1, 0, 0, 0, 1], [0, 3, 3, 0, 0], [0, 0, 3, 0, 0], [0, 0, 0, 1, 0]]
    )
    np.testing.assert_array_equal(boundary, area == 1)


@pytest.mark.parametrize("value", [False, True])
def test_background_and_boundary_propagation(value):
    calls = np.full((17, 19), value)
    area, boundary = ink_component_maps(calls)
    assert area.dtype.kind in "iu" and boundary.dtype == np.bool_
    np.testing.assert_array_equal(area, calls * calls.size)
    np.testing.assert_array_equal(boundary, calls)


def test_reject_ambiguous_regions():
    for bad in (
        [[True]],
        np.ones((1, 2)),
        np.ones((1, 2, 2), bool),
        np.empty((1, 0), bool),
        np.ma.array([[True]]),
    ):
        with pytest.raises(ValueError):
            ink_component_maps(bad)


# --- review of #1351: each side of the region flags its own components ---
def test_each_side_of_the_region_flags_only_its_own_components():
    calls = np.array(
        [
            [0, 0, 1, 0, 0],
            [0, 0, 0, 0, 0],
            [1, 0, 1, 0, 1],
            [0, 0, 0, 0, 0],
            [0, 0, 1, 0, 0],
        ],
        dtype=bool,
    )
    area, boundary = ink_component_maps(calls)
    np.testing.assert_array_equal(area, calls)
    # Only the center call is inside; each other call touches a different side.
    expected = calls.copy()
    expected[2, 2] = False
    np.testing.assert_array_equal(boundary, expected)
