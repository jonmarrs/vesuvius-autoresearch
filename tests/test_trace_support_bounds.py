"""Whole-box fallback and local support on a common straight piece."""

from fractions import Fraction
from itertools import product

import pytest

from repro.fibers.trace_persistence import coverage_transitions
from repro.fibers.trace_support_bounds import support_scenarios

FULL = (0, 1)
MISS = (None, None)


def test_repeating_a_single_plane_can_create_a_majority():
    placements = [(FULL, FULL)] * 3 + [MISS] * 3 + [None] * 2
    tables = support_scenarios(placements, (None, FULL))
    assert tables["repeated"] == {(3, 5): 1}
    assert tables["single"] == {(3, 4): 1}
    assert tables["local"] == {(3, 3): 1}
    assert tables["lower"] == {(5, 3): 1}
    assert tables["upper"] == {(3, 5): 1}


def test_missing_pairs_are_distinct_from_resolved_misses():
    half = Fraction(1, 2)
    fallback = ((0, half), (half, 1))
    assert all(t == {(0, 0): 1} for t in support_scenarios([MISS], fallback).values())
    tables = support_scenarios([None, None], fallback)
    assert tables["repeated"] == {(2, 0): half, (0, 2): half}
    assert tables["single"] == {(1, 0): half, (0, 1): half}
    assert tables["local"] == {(0, 0): 1}
    assert tables["lower"] == {(2, 0): 1}
    assert tables["upper"] == {(0, 2): 1}


def test_bounds_enclose_every_completion_at_each_threshold():
    a, b = Fraction(1, 3), Fraction(2, 3)
    resolved = [((0, b), (a, 1)), MISS]
    tables = support_scenarios([*resolved, None, None], (FULL, None))

    def net(table, k):
        return sum(((j >= k) - (i >= k)) * w for (i, j), w in table.items())

    for k in range(1, 5):
        values = [
            net(coverage_transitions([*resolved, (p, q), (r, s)]), k)
            for p, q, r, s in product([None, FULL, (0, a), (b, 1)], repeat=4)
        ]
        assert min(values) == net(tables["lower"], k)
        assert max(values) == net(tables["upper"], k)


def test_unchanged_inputs_do_not_create_spurious_bounds():
    tables = support_scenarios([None, (FULL, FULL)], MISS, unchanged=True)
    assert tables["lower"] == tables["upper"] == {(1, 1): 1}
    with pytest.raises(ValueError, match="identical"):
        support_scenarios([None], (None, FULL), unchanged=True)
    with pytest.raises(ValueError, match="identical"):
        support_scenarios([(None, FULL)], MISS, unchanged=True)
    with pytest.raises(ValueError, match="placement"):
        support_scenarios([], MISS)
    with pytest.raises(ValueError, match="interval"):
        support_scenarios([None], ((0, 0), None))
    with pytest.raises(ValueError, match="boolean"):
        support_scenarios([None], MISS, unchanged="false")  # type: ignore[arg-type]


def test_single_missing_pair_uses_one_fallback_without_sharing_mutable_tables():
    tables = support_scenarios([None, (FULL, None)], (None, FULL))
    assert tables["single"] == tables["repeated"] == {(1, 1): 1}
    assert tables["local"] == {(1, 0): 1}
    tables["single"].clear()
    assert tables["repeated"] == {(1, 1): 1}
