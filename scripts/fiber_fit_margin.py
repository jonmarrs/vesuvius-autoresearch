"""Sensitivity of a paired cross-patch fit on a fixed slope grid."""

from collections.abc import Mapping
from fractions import Fraction
from math import isfinite
from typing import NamedTuple


class TiltMargin(NamedTuple):
    """Smallest worst loss excess, and shared winners within the given limits."""

    excess: Fraction
    slopes: tuple[float, ...]


Curve = Mapping[float, tuple[float, float]]
_WINDING_WEIGHT = 5
_STRIP_WEIGHT = 2


def _paired_losses(
    before: Curve,
    after: Curve,
    *,
    winding_limit: Fraction = Fraction(0),
    strip_limit: Fraction = Fraction(0),
    relative_only: bool = False,
) -> tuple[dict[float, Fraction], dict[float, Fraction]]:
    if not before or before.keys() != after.keys() or not all(map(isfinite, before)):
        raise ValueError("expected the same nonempty finite slope grid")
    left, right = {}, {}
    for slope in before:
        winding, a = before[slope]
        other, b = after[slope]
        if not all(map(isfinite, (winding, other, a, b))) or winding != other:
            raise ValueError("expected finite losses and identical winding samples")
        if winding < winding_limit or min(a, b) < strip_limit:
            raise ValueError("loss too small for the full perturbation")
        if relative_only:
            left[slope] = right[slope] = Fraction(winding)
            continue
        shared = _WINDING_WEIGHT * Fraction(winding)
        left[slope] = shared + _STRIP_WEIGHT * Fraction(a)
        right[slope] = shared + _STRIP_WEIGHT * Fraction(b)
    return left, right


def common_tilt_margin(
    before: Curve,
    after: Curve,
    *,
    winding_limit: Fraction,
    strip_limit: Fraction,
) -> TiltMargin:
    """Can one slope minimize both losses under strict component limits?

    Map each slope to (relative winding, strip radius) on matched samples.
    A zero limit freezes that component. At least one must be positive.
    Changes may vary by slope but are shared across arms. Require room
    above zero for the full changes. Supply exact limits for boundary tests.
    """
    if not all(isinstance(v, Fraction) for v in (winding_limit, strip_limit)):
        raise ValueError("use Fraction limits to preserve strict boundaries")
    if min(winding_limit, strip_limit) < 0 or max(winding_limit, strip_limit) == 0:
        raise ValueError("expected nonnegative limits with at least one positive")

    left, right = _paired_losses(
        before, after, winding_limit=winding_limit, strip_limit=strip_limit
    )

    # The same change helps both arms. Lower this slope and raise every
    # competitor. A gap exactly twice the radius cannot close under strict limits.
    low_a, low_b = min(left.values()), min(right.values())
    gaps = {s: max(left[s] - low_a, right[s] - low_b) for s in before}
    radius = _WINDING_WEIGHT * winding_limit + _STRIP_WEIGHT * strip_limit
    return TiltMargin(
        min(gaps.values()),
        tuple(sorted(s for s, gap in gaps.items() if gap < 2 * radius)),
    )


class TiltTransfer(NamedTuple):
    """Frozen choices and the loss saved by each choice on its own arm."""

    before_slope: float
    after_slope: float
    before_gain: Fraction
    after_gain: Fraction


LossGrid = dict[float, Fraction]


def _draw_scores(
    draws: Mapping[str, tuple[Curve, Curve]], relative_only: bool
) -> dict[str, tuple[LossGrid, LossGrid]]:
    if len(draws) < 2:
        raise ValueError("expected at least two draws")
    scores = {
        key: _paired_losses(*pair, relative_only=relative_only)
        for key, pair in draws.items()
    }
    grid = next(iter(scores.values()))[0].keys()
    if any(left.keys() != grid for left, _ in scores.values()):
        raise ValueError("expected the same slope grid across draws")
    return scores


def _best(loss: LossGrid) -> float:
    return min(loss, key=lambda s: (loss[s], abs(s), s))


def tilt_transfer(
    draws: Mapping[str, tuple[Curve, Curve]], *, relative_only: bool = False
) -> dict[tuple[str, str], TiltTransfer]:
    """Select on one draw and score the same two tilts on each evaluation draw.

    Keys are (selection ID, evaluation ID). The diagonal gives the original
    in-sample preferences. Off-diagonal gains can be negative. Use distinct
    draws of the same geometry and one common grid throughout.
    """
    scores = _draw_scores(draws, relative_only)
    result = {}
    for source, (original, edited) in scores.items():
        a, b = _best(original), _best(edited)
        for target, (left, right) in scores.items():
            result[source, target] = TiltTransfer(
                a, b, left[b] - left[a], right[a] - right[b]
            )
    return result


class SharedTiltCheck(NamedTuple):
    """Training choices, mean training saving and both held-out savings."""

    before_slope: float
    after_slope: float
    shared_slope: float
    training_gain: Fraction
    before_gain: Fraction
    after_gain: Fraction


def shared_tilt_check(
    draws: Mapping[str, tuple[Curve, Curve]], *, relative_only: bool = False
) -> dict[str, SharedTiltCheck]:
    """Compare separate tilts with one common tilt, leaving each draw out.

    Use distinct draws of the same geometry as in tilt_transfer. Minimize
    summed losses over all other draws, with equal weights for both arms.
    Each saving is shared minus separate loss. Training savings sum both
    arms per draw. The two test savings use only the excluded draw.
    """
    scores = _draw_scores(draws, relative_only)
    grid = next(iter(scores.values()))[0].keys()
    totals = [
        {s: sum((pair[i][s] for pair in scores.values()), Fraction()) for s in grid}
        for i in (0, 1)
    ]
    result = {}
    for key, (left, right) in scores.items():
        # Exact sums let us remove the entire test draw before choosing.
        before = {s: totals[0][s] - left[s] for s in grid}
        after = {s: totals[1][s] - right[s] for s in grid}
        shared = {s: before[s] + after[s] for s in grid}
        a, b, common = _best(before), _best(after), _best(shared)
        result[key] = SharedTiltCheck(
            a,
            b,
            common,
            (shared[common] - before[a] - after[b]) / (len(scores) - 1),
            left[common] - left[a],
            right[common] - right[b],
        )
    return result


class TiltComponents(NamedTuple):
    """Weighted savings on one arm, common loss minus separate loss."""

    winding: Fraction
    strip: Fraction


def tilt_components(
    before: Curve, after: Curve, choice: SharedTiltCheck
) -> tuple[TiltComponents, TiltComponents]:
    """Split the two test savings at the frozen combined-objective slopes.

    Pass the excluded draw's paired curves. Selecting new slopes with
    relative_only=True answers a different question. Check draw identity
    separately since different draws can have the same savings.
    """
    _paired_losses(before, after)
    common = choice.shared_slope

    def split(curve: Curve, slope: float, gain: Fraction) -> TiltComponents:
        if common not in curve or slope not in curve:
            raise ValueError("chosen slope missing from the test grid")
        winding, strip = curve[common]
        own_winding, own_strip = curve[slope]
        result = TiltComponents(
            _WINDING_WEIGHT * (Fraction(winding) - Fraction(own_winding)),
            _STRIP_WEIGHT * (Fraction(strip) - Fraction(own_strip)),
        )
        if result.winding + result.strip != gain:
            raise ValueError("components disagree with the recorded arm saving")
        return result

    return (
        split(before, choice.before_slope, choice.before_gain),
        split(after, choice.after_slope, choice.after_gain),
    )


class StripWeightRange(NamedTuple):
    """Exact feasible interval. An absent upper bound means unbounded."""

    lower: Fraction
    upper: Fraction | None
    include_lower: bool
    include_upper: bool


def matching_strip_weights(
    draws: Mapping[str, tuple[Curve, Curve]],
) -> StripWeightRange | None:
    """Find one range of original strip weights matching all edited choices.

    Keep winding weight 5 on both arms and edited strip weight 2. The
    original strip weight must be nonnegative. Each pair shares its
    winding samples and slope grid, but different pairs may use different
    grids. Respect the same deterministic ties as _best. Return None
    when no single weight selects every target.
    """
    if not draws:
        raise ValueError("expected at least one paired draw")
    lower = Fraction(0)
    upper: Fraction | None = None
    include_lower, include_upper = True, False
    possible = True
    for original, edited in draws.values():
        _, scores = _paired_losses(original, edited)
        target = _best(scores)
        winding, strip = map(Fraction, original[target])
        for slope, (w, r) in original.items():
            # The target must satisfy coefficient * weight <= gap.
            # Equality only works if the target wins the slope tie.
            coefficient = strip - Fraction(r)
            gap = _WINDING_WEIGHT * (Fraction(w) - winding)
            ties = (abs(target), target) <= (abs(slope), slope)
            if coefficient == 0:
                if gap < 0 or (gap == 0 and not ties):
                    possible = False
                continue
            bound = gap / coefficient
            if coefficient < 0:
                if bound > lower:
                    lower, include_lower = bound, ties
                elif bound == lower:
                    include_lower &= ties
            elif upper is None or bound < upper:
                upper, include_upper = bound, ties
            elif bound == upper:
                include_upper &= ties

    if not possible or (
        upper is not None
        and (
            lower > upper or (lower == upper and not (include_lower and include_upper))
        )
    ):
        return None
    return StripWeightRange(lower, upper, include_lower, include_upper)
