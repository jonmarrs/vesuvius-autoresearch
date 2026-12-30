"""Check two-slot eviction uncertainty against direct timer assignments."""

from decimal import Decimal
from itertools import permutations, product

import pytest

from repro.fibers.seam_cost import _refits, refit_scenarios


def test_one_timer_cannot_be_slow_then_fast():
    # To evict 0 at arrival three, 1 must take at least three ticks.
    # It cannot then lose to 5, which takes only one tick.
    order = (0, 1, 4, 5, 2, 3, 6, 7)
    bounds = [(2, 2), (1, 3), (1, 1), (1, 1), (4, 4), (1, 1), (1, 1), (1, 1)]
    # When 0 qualifies after eviction, it frees no slot for 2.
    assert set(refit_scenarios(order, bounds)) == {(0, 2), (1,)}
    assert (0, 1) in refit_scenarios(order, [(0, 4)] * 8)


def test_all_small_orders_match_exhaustive_integer_times():
    bounds = [(1, 2), (2, 3), (0, 1), (1, 2), (2, 2), (0, 1)]
    times = list(product(*(range(lo, hi + 1) for lo, hi in bounds)))
    for order in permutations(range(6)):
        actual = refit_scenarios(order, bounds)
        assert set(actual) == {_refits(order, 2, initial=t) for t in times}
        for missed, witness in actual.items():
            assert witness in times
            assert _refits(order, 2, initial=tuple(map(Decimal, witness))) == missed


@pytest.mark.parametrize("order", [tuple(range(8)), (0, 1, 4, 5, 2, 3, 6, 7)])
def test_multiple_evictions_match_all_three_tick_assignments(order):
    actual = refit_scenarios(order, [(1, 3)] * 8)
    expected = {
        _refits(order, 2, initial=t) for t in product(map(Decimal, (1, 2, 3)), repeat=8)
    }
    assert set(actual) == expected
    for missed, witness in actual.items():
        assert all(1 <= t <= 3 for t in witness)
        assert _refits(order, 2, initial=tuple(map(Decimal, witness))) == missed


def test_fixed_times_and_no_eviction():
    assert refit_scenarios((1, 2, 0, 3), [(0, 10)] * 4) == {(): (0,) * 4}
    assert refit_scenarios(tuple(range(8)), [(2, 2)] * 8) == {(2, 3): (2,) * 8}


@pytest.mark.parametrize("order", [(), (0,), (1, 1), (0, 2), (0, True)])
def test_reject_invalid_ranks(order):
    with pytest.raises(ValueError, match="permutation"):
        refit_scenarios(order, [(1, 2)] * len(order))


@pytest.mark.parametrize("bad", [(-1, 2), (2, 1), (0, True), (1.0, 2)])
def test_reject_invalid_bounds(bad):
    with pytest.raises(ValueError, match="ticks"):
        refit_scenarios((0, 1), [bad, (0, 1)])
    with pytest.raises(ValueError, match="ticks"):
        refit_scenarios((0, 1), [(1, 1)])
