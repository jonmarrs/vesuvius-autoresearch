"""Edge moves must preserve exact hits and use each missed cell once."""

from itertools import product

import numpy as np
import pytest

from repro.sota_data.ink_agreement import ink_edge_matches


def test_one_miss_cannot_explain_two_calls():
    calls = np.array([[True, False, True]])
    assert ink_edge_matches(calls, ink=~calls, known=np.ones_like(calls)) == (2, 1)
    assert ink_edge_matches(calls, ink=~calls, known=calls) == (0, 0)


def test_keep_exact_hits_fixed_and_ignore_unknown_calls():
    ink = np.array([[False, True, True, False]])
    calls = np.array([[True, True, False, True]])
    assert ink_edge_matches(calls, ink=ink, known=np.ones_like(ink)) == (1, 1)
    assert ink_edge_matches(
        calls, ink=ink, known=np.array([[True, True, True, False]])
    ) == (0, 0)


def test_reassign_a_neighbor_to_avoid_stranding_a_call():
    # The first call can use either miss. The second can only use the middle.
    calls = np.array([[False, True, False, True]])
    assert ink_edge_matches(calls, ink=~calls, known=np.ones_like(calls)) == (2, 2)


def test_every_two_by_three_error_layout_against_exhaustive_search():
    for layout in product(range(3), repeat=6):
        cells = np.array(layout).reshape(2, 3)
        misses = np.argwhere(cells == 2)
        choices = [
            [i for i, m in enumerate(misses) if abs(p - m).sum() == 1]
            for p in np.argwhere(cells == 1)
        ]
        best = max(
            len(set(picks) - {None})
            for picks in product(*[[None, *opts] for opts in choices])
        )
        assert ink_edge_matches(cells == 1, ink=cells == 2, known=cells != 0) == (
            sum(bool(opts) for opts in choices),
            best,
        )


def test_refuse_invalid_region_or_masks():
    mask = np.ones((2, 3), bool)
    for bad in (mask.astype(int), np.ma.array(mask), mask.T, mask[None], mask[:0]):
        with pytest.raises(ValueError):
            ink_edge_matches(mask, ink=bad, known=mask)
        with pytest.raises(ValueError):
            ink_edge_matches(mask, ink=mask, known=bad)
        with pytest.raises(ValueError):
            ink_edge_matches(bad, ink=mask, known=mask)
    for bad in (mask[None], mask[:0]):
        with pytest.raises(ValueError):
            ink_edge_matches(bad, ink=bad, known=bad)
    assert ink_edge_matches(mask.T, ink=mask.T, known=mask.T) == (0, 0)


# --- review of #1343: shared misses, and misses far apart on a wide region ---
def test_two_calls_sharing_one_miss_leave_a_third_call_its_own():
    # Three calls each have a miss beside them, and there are three misses,
    # but the first two calls can only use the same one.
    calls = np.array([[True, False, True, False, False, True, False]])
    ink = np.array([[False, True, False, False, True, False, True]])
    known = np.array([[True, True, True, False, True, True, True]])
    assert ink_edge_matches(calls, ink=ink, known=known) == (3, 2)


def test_misses_at_opposite_ends_of_a_wide_region_stay_distinct():
    calls = np.zeros((2, 5), bool)
    ink = np.zeros((2, 5), bool)
    calls[0, 3] = calls[1, 1] = True
    ink[0, 4] = ink[1, 0] = True
    assert ink_edge_matches(calls, ink=ink, known=calls | ink) == (2, 2)
