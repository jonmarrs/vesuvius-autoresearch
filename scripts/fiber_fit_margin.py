"""Sensitivity of a paired cross-patch fit on a fixed slope grid."""

from collections.abc import Mapping
from fractions import Fraction
from math import isfinite
from typing import NamedTuple


class TiltMargin(NamedTuple):
    """Smallest worst loss excess, and shared winners within the given limits."""

    excess: Fraction
    slopes: tuple[float, ...]


def common_tilt_margin(
    before: Mapping[float, tuple[float, float]],
    after: Mapping[float, tuple[float, float]],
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
    if not before or before.keys() != after.keys() or not all(map(isfinite, before)):
        raise ValueError("expected the same nonempty finite slope grid")
    if not all(isinstance(v, Fraction) for v in (winding_limit, strip_limit)):
        raise ValueError("use Fraction limits to preserve strict boundaries")
    if min(winding_limit, strip_limit) < 0 or max(winding_limit, strip_limit) == 0:
        raise ValueError("expected nonnegative limits with at least one positive")

    left, right = {}, {}
    for slope in before:
        winding, a = before[slope]
        other, b = after[slope]
        if not all(map(isfinite, (winding, other, a, b))) or winding != other:
            raise ValueError("expected finite losses and identical winding samples")
        if winding < winding_limit or min(a, b) < strip_limit:
            raise ValueError("loss too small for the full perturbation")
        shared = 5 * Fraction(winding)
        left[slope] = shared + 2 * Fraction(a)
        right[slope] = shared + 2 * Fraction(b)

    # The same change helps both arms. Lower this slope and raise every
    # competitor. A gap exactly twice the radius cannot close under strict limits.
    low_a, low_b = min(left.values()), min(right.values())
    gaps = {s: max(left[s] - low_a, right[s] - low_b) for s in before}
    radius = 5 * winding_limit + 2 * strip_limit
    return TiltMargin(
        min(gaps.values()),
        tuple(sorted(s for s, gap in gaps.items() if gap < 2 * radius)),
    )
