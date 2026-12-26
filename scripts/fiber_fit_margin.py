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
        shared = 5 * Fraction(winding)
        left[slope] = shared + 2 * Fraction(a)
        right[slope] = shared + 2 * Fraction(b)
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
    radius = 5 * winding_limit + 2 * strip_limit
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


def tilt_transfer(
    draws: Mapping[str, tuple[Curve, Curve]], *, relative_only: bool = False
) -> dict[tuple[str, str], TiltTransfer]:
    """Select on one draw and score the same two tilts on each evaluation draw.

    Keys are (selection ID, evaluation ID). The diagonal gives the original
    in-sample preferences. Off-diagonal gains can be negative. Use distinct
    draws of the same geometry and one common grid throughout.
    """
    if len(draws) < 2:
        raise ValueError("expected at least two draws")
    scores = {
        key: _paired_losses(*pair, relative_only=relative_only)
        for key, pair in draws.items()
    }
    grid = next(iter(scores.values()))[0].keys()
    if any(left.keys() != grid for left, _ in scores.values()):
        raise ValueError("expected the same slope grid across draws")

    def best(loss: dict[float, Fraction]) -> float:
        return min(loss, key=lambda s: (loss[s], abs(s), s))

    result = {}
    for source, (original, edited) in scores.items():
        a, b = best(original), best(edited)
        for target, (left, right) in scores.items():
            result[source, target] = TiltTransfer(
                a, b, left[b] - left[a], right[a] - right[b]
            )
    return result
