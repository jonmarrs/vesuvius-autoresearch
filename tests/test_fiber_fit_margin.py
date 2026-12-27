"""Synthetic paired cross-patch losses."""

from fractions import Fraction
from itertools import product

import pytest

from scripts.fiber_fit_margin import (
    common_tilt_margin,
    matching_strip_weights,
    shared_tilt_check,
    tilt_components,
    tilt_transfer,
)

LEFT = {-1.0: (10, 1), 1.0: (10, 2)}
RIGHT = {1.0: (10, 1), -1.0: (10, 2)}
ZERO = Fraction(0)


def test_same_step_can_be_resolved_or_unresolved():
    # The strict limit rules out exact equality at 2 * 5 * 1/5.
    for limit, possible in [(Fraction(1, 5), ()), (Fraction(1, 4), (-1, 1))]:
        result = common_tilt_margin(LEFT, RIGHT, winding_limit=limit, strip_limit=ZERO)
        assert result == (2, possible)
    wide = {1: (10, 1), -1: (10, 4)}
    assert common_tilt_margin(
        {-1: (10, 1), 1: (10, 4)}, wide, winding_limit=Fraction(1, 4), strip_limit=ZERO
    ) == (6, ())


def test_joint_choice_can_be_a_third_slope():
    # The two optima disagree. A shared intermediate compromise beats both
    # alternatives for a smaller perturbation than either optimum needs.
    a = {-1: (3, 1), 0: (3, 2), 1: (3, 4)}
    b = {s: a[-s] for s in a}
    result = common_tilt_margin(
        a, b, winding_limit=Fraction(1, 5), strip_limit=Fraction(1, 4)
    )
    assert result == (2, (0,))
    possible = set()
    for shifts in product((-1, 1), repeat=6):
        wins = []
        for arm in (a, b):
            scores = {}
            for j, s in enumerate(a):
                w, r = arm[s]
                scores[s] = 5 * (w + shifts[j] * 0.18) + 2 * (r + shifts[j + 3] * 0.2)
            wins.append(min(a, key=lambda s: (scores[s], abs(s), s)))
        if wins[0] == wins[1]:
            possible.add(wins[0])
    assert possible == set(result.slopes)


def test_matching_curves_can_have_multiple_shared_winners():
    curve = {-1: (1, 2), 1: (1, 2)}
    assert common_tilt_margin(
        curve, curve, winding_limit=ZERO, strip_limit=Fraction(1, 10)
    ) == (0, (-1, 1))


@pytest.mark.parametrize(
    "other",
    [
        {},
        {0: (10, 1), 1: (10, 2)},
        {-1: (9, 1), 1: (10, 2)},
        {-1: (10, float("nan")), 1: (10, 2)},
    ],
)
def test_require_matched_finite_inputs(other):
    with pytest.raises(ValueError):
        common_tilt_margin(LEFT, other, winding_limit=Fraction(1), strip_limit=ZERO)


@pytest.mark.parametrize("w,s", [(0, 0), (-1, 1), (11, 0), (0, 2)])
def test_require_usable_limits(w, s):
    with pytest.raises(ValueError):
        common_tilt_margin(
            LEFT, RIGHT, winding_limit=Fraction(w), strip_limit=Fraction(s)
        )


def test_strict_boundary_requires_exact_limits():
    with pytest.raises(ValueError, match="Fraction"):
        common_tilt_margin(LEFT, RIGHT, winding_limit=0.2, strip_limit=ZERO)  # type: ignore[arg-type]


def test_identical_steps_can_lose_both_paired_preferences_on_transfer():
    draws = {
        "a": ({0: (0, 0), 1: (0, 1), 2: (1, 2)}, {0: (0, 2), 1: (0, 1), 2: (1, 0)}),
        "b": ({0: (1, 0), 1: (0, 1), 2: (0, 2)}, {0: (1, 2), 1: (0, 1), 2: (0, 0)}),
    }
    result = tilt_transfer(draws)
    assert result == {
        ("a", "a"): (0, 1, 2, 2),
        ("b", "b"): (1, 2, 2, 2),
        ("a", "b"): (0, 1, -3, 7),
        ("b", "a"): (1, 2, 7, -3),
    }
    control = tilt_transfer(draws, relative_only=True)
    assert control["a", "b"] == (0, 0, 0, 0)
    assert control["b", "a"] == (1, 1, 0, 0)


def test_winding_control_can_choose_neither_combined_winner():
    # Both strips penalize the middle tilt enough to overturn winding alone.
    original = {-1.0: (1, 0), 0.0: (0, 3), 1.0: (1, 1)}
    edited = {-1.0: (1, 1), 0.0: (0, 3), 1.0: (1, 0)}
    draws = {"x": (original, edited), "y": (edited, original)}
    assert tilt_transfer(draws)["x", "y"] == (-1, 1, -2, -2)
    assert tilt_transfer(draws, relative_only=True)["x", "y"] == (0, 0, 0, 0)


def test_transfer_breaks_ties_by_magnitude_then_signed_slope():
    curve = {2.0: (1, 1), 1.0: (1, 1), -1.0: (1, 1)}
    changed = {2.0: (1, 1), 1.0: (1, 2), -1.0: (1, 3)}
    result = tilt_transfer({"x": (curve, curve), "y": (curve, changed)})
    assert result["x", "y"] == (-1, -1, 0, 0)
    assert result["y", "x"] == (-1, 2, 0, 0)
    assert result["y", "y"] == (-1, 2, 0, 4)


def test_reversed_preferences_keep_exact_small_differences():
    a = {0.0: (1, 0.5), 1.0: (1, 0.5 + 2**-53)}
    b = {0.0: a[1], 1.0: a[0]}
    result = tilt_transfer({"x": (a, b), "y": (b, a)})
    gap = Fraction(-1, 2**52)
    assert result["x", "y"] == (0, 1, gap, gap)


@pytest.mark.parametrize(
    "draws",
    [
        {},
        {"x": (LEFT, RIGHT)},
        {"x": (LEFT, RIGHT), "y": ({0: (1, 1)}, {0: (1, 1)})},
        {"x": (LEFT, RIGHT), "y": (LEFT, {-1: (9, 1), 1: (10, 1)})},
    ],
)
def test_transfer_requires_multiple_matched_draws(draws):
    with pytest.raises(ValueError):
        tilt_transfer(draws)


def test_shared_tilt_can_beat_both_separate_choices_on_excluded_draw():
    left = {-1: (1, 0), 0: (1, 1), 1: (1, 4)}
    right = {-1: (1, 4), 0: (1, 1), 1: (1, 0)}
    middle = {-1: (1, 9), 0: (1, 0), 1: (1, 8)}
    draws = {"a": (left, right), "b": (left, right), "c": (middle, middle)}
    scores = shared_tilt_check(draws)
    assert scores["c"] == (-1, 1, 0, 4, -18, -16)
    assert scores["a"] == scores["b"] == (0, 0, 0, 0, 0, 0)
    for item in shared_tilt_check(draws, relative_only=True).values():
        assert item == (0, 0, 0, 0, 0, 0)


def test_shared_tilt_adds_losses_before_choosing_and_keeps_signed_ties():
    large = {1: (1, 4), -1: (1, 1)}
    small = {1: (1, 1), -1: (1, 2)}
    draws = {"a": (large, small), "b": (small, large), "c": (large, small)}
    scores = shared_tilt_check(draws)
    assert scores["a"] == (-1, -1, -1, 0, 0, 0)
    assert scores["b"] == (-1, 1, -1, 2, 0, -6)


def test_shared_tilt_retains_exact_gaps_across_draws():
    flat = {0: (1, 1), 1: (1, 1)}
    shifted = {0: (1, 1 + 2**-52), 1: (1, 1)}
    draws = {"a": (shifted, flat), "b": (flat, flat), "c": (flat, shifted)}
    assert shared_tilt_check(draws)["c"] == (1, 0, 1, 0, 0, Fraction(-1, 2**51))


@pytest.mark.parametrize(
    "draws",
    [
        {"x": (LEFT, RIGHT)},
        {"x": (LEFT, RIGHT), "y": ({0: (1, 1)}, {0: (1, 1)})},
        {"x": (LEFT, RIGHT), "y": (LEFT, {-1: (9, 1), 1: (10, 1)})},
    ],
)
def test_shared_tilt_requires_paired_draws(draws):
    with pytest.raises(ValueError):
        shared_tilt_check(draws)


def test_shared_tilt_saving_can_hide_worse_winding_on_excluded_draw():
    # The original prefers 0, the edit prefers 1 and the common choice is 0.
    left = {0: (1, 1), 1: (1, 6)}
    right = {0: (1, 5), 1: (1, 1)}
    test = ({0: (1, 1), 1: (2, 6)}, {0: (1, 5), 1: (2, 1)})
    draws = {"train": (left, right), "test": test}
    choice = shared_tilt_check(draws)["test"]
    assert choice.after_gain == 3
    assert tilt_components(*test, choice) == ((0, 0), (-5, 8))
    # Reselecting with winding alone hides the loss on the frozen choices.
    control = shared_tilt_check(draws, relative_only=True)["test"]
    assert tilt_components(*test, control) == ((0, 0), (0, 0))


def test_component_losses_reproduce_each_arm_even_when_totals_cancel():
    gap = Fraction(1, 2**51)
    shifted = {0.0: (1, 1 + 2**-52), 1.0: (1, 1)}
    flat = {0.0: (1, 1), 1.0: (1, 1)}
    pair = (shifted, flat)
    choice = shared_tilt_check({"a": pair, "b": pair})["a"]
    # Both separate choices tie the common choice in loss on their own arm.
    assert tilt_components(*pair, choice) == ((0, 0), (0, 0))
    # The common tilt is 1. Reversing the curves on the excluded draw
    # gives the edited arm a tiny loss that a float total would erase.
    swapped = (flat, shifted)
    score = shared_tilt_check({"a": pair, "b": swapped})["b"]
    assert tilt_components(*swapped, score) == ((0, 0), (0, -gap))
    with pytest.raises(ValueError, match="saving"):
        tilt_components(*pair, choice._replace(before_gain=gap, after_gain=-gap))
    with pytest.raises(ValueError, match="slope"):
        tilt_components(*pair, choice._replace(before_slope=3))
    with pytest.raises(ValueError, match="winding"):
        tilt_components(shifted, {0.0: (2, 1), 1.0: (1, 1)}, choice)


def test_one_weight_must_match_every_draw_with_the_same_tie_rule():
    # To select slope 1 instead of 0 requires weight > 5/2.
    source = {0.0: (0, 5), 1.0: (2, 1)}
    target = {0.0: (0, 7), 1.0: (2, 1)}
    a = (source, target)
    assert matching_strip_weights({"a": a}) == (Fraction(5, 2), None, False, False)
    # On a different grid slope 0 wins at the boundary as well.
    b = ({0.0: (0, 2), -1.0: (1, 1)}, {0.0: (0, 2), -1.0: (1, 1)})
    assert matching_strip_weights({"a": a, "b": b}) == (Fraction(5, 2), 5, False, True)
    assert matching_strip_weights({"a": a, "c": (source, source)}) is None
    assert matching_strip_weights({"reverse": (target, source)}) == (
        0,
        Fraction(5, 3),
        True,
        True,
    )


def test_strip_weight_can_be_a_single_point_or_exclude_zero():
    # All three losses tie at 5, and the zero slope wins only at that point.
    source = {-1.0: (3, 1), 0.0: (2, 2), 1.0: (1, 3)}
    target = {**source, 0.0: (2, 0)}
    assert matching_strip_weights({"one": (source, target)}) == (5, 5, True, True)
    # Equal absolute slopes favor the negative one at weight zero.
    assert matching_strip_weights({"one": (RIGHT, RIGHT)}) == (0, None, False, False)
    assert matching_strip_weights({"one": (LEFT, LEFT)}) == (0, None, True, False)


def test_weight_cannot_rescue_dominated_or_tie_losing_target():
    tied = {-1.0: (10, 1), 1.0: (10, 1)}
    assert matching_strip_weights({"one": (tied, RIGHT)}) is None
    dominated = {0.0: (0, 1), 1.0: (1, 1)}
    target = {0.0: (0, 5), 1.0: (1, 1)}
    assert matching_strip_weights({"one": (dominated, target)}) is None
    # Even after an infeasible draw, a mismatched input must fail validation.
    with pytest.raises(ValueError):
        matching_strip_weights({"one": (tied, RIGHT), "two": (LEFT, {})})
    with pytest.raises(ValueError):
        matching_strip_weights({})


def test_strip_weight_range_matches_direct_selection_on_small_grids():
    slopes = (-1.0, 0.0, 1.0)
    for strip in product(range(3), repeat=3):
        source = {s: (abs(s), r) for s, r in zip(slopes, strip, strict=True)}
        for desired in slopes:
            target = {s: (abs(s), 0 if s == desired else 4) for s in slopes}
            region = matching_strip_weights({"a": (source, target)})
            for weight in map(Fraction, (0, 1, 2, 2.5, 3, 5, 6)):
                actual = min(
                    slopes,
                    key=lambda s: (5 * source[s][0] + weight * source[s][1], abs(s), s),
                )
                feasible = False
                if region is not None:
                    a, b, lo, hi = region
                    feasible = (weight > a or (weight == a and lo)) and (
                        b is None or weight < b or (weight == b and hi)
                    )
                assert feasible == (actual == desired)
