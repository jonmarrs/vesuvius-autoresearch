"""Track changes at the same trace locations across grid placements."""

from collections import Counter
from fractions import Fraction
from itertools import product

import pytest

from repro.fibers.trace_persistence import coverage_persistence


def test_equal_per_grid_gains_can_cover_different_locations():
    half = Fraction(1, 2)
    left, right = (0, half), (half, 1)
    same = [(None, left), (None, left)]
    split = [(None, left), (None, right)]
    assert coverage_persistence(same) == {(2, 0): half, (0, 0): half}
    assert coverage_persistence(split) == {(1, 0): 1}


def test_persistence_matches_direct_classification_including_reversals():
    # All nonempty thirds intervals and misses on each arm of two grids.
    choices = [None] + [
        (Fraction(i, 3), Fraction(j, 3)) for i in range(3) for j in range(i + 1, 4)
    ]
    for a, b, c, d in product(choices, repeat=4):
        pairs = [(a, b), (c, d)]
        expected = Counter()
        for x in (Fraction(1, 6), Fraction(3, 6), Fraction(5, 6)):

            def inside(interval):
                return interval is not None and interval[0] < x < interval[1]

            changes = [inside(after) - inside(before) for before, after in pairs]
            expected[changes.count(1), changes.count(-1)] += Fraction(1, 3)
        assert coverage_persistence(pairs) == expected


def test_persistence_preserves_sub_float_changes_and_counts_them_once():
    a = Fraction(1, 2)
    gap = Fraction(1, 2**70)
    b = a + gap
    assert float(a) == float(b)
    pairs = [((0, a), (0, b)), ((a, 1), (b, 1))]
    assert coverage_persistence(pairs) == {(1, 1): gap, (0, 0): 1 - gap}


def test_persistence_requires_placements_and_valid_positive_intervals():
    with pytest.raises(ValueError):
        coverage_persistence([])
    assert coverage_persistence([(None, None)]) == {(0, 0): 1}
    for bad in [
        (-1, 1),
        (0, 2),
        (0.5, 0.5),
        (1, 0),
        (0, float("nan")),
        (0, float("inf")),
        (False, 1),
    ]:
        with pytest.raises(ValueError):
            coverage_persistence([(None, bad)])
        with pytest.raises(ValueError):
            coverage_persistence([(bad, None)])
