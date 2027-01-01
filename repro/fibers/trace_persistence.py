"""Track coverage changes along a common straight piece of a hand trace."""

from collections import defaultdict
from collections.abc import Sequence
from fractions import Fraction

_Endpoint = Fraction | float
_Interval = tuple[_Endpoint, _Endpoint] | None


def coverage_persistence(
    pairs: Sequence[tuple[_Interval, _Interval]],
) -> dict[tuple[int, int], Fraction]:
    """Return fractions of the piece by (placements gaining, placements losing).

    Supply (before, after) intervals from LocalPlane.near_interval for
    each placement, all on the same oriented piece. Split at every grid
    boundary first. None means no covered length. Multiply each returned
    fraction by the piece length before pooling across pieces.
    """
    if not pairs:
        raise ValueError("expected at least one grid placement")

    events = []
    for i, (before, after) in enumerate(pairs):
        for interval, sign in ((before, -1), (after, 1)):
            if interval is None:
                continue
            lo, hi = interval
            if isinstance(lo, bool) or isinstance(hi, bool) or not 0 <= lo < hi <= 1:
                raise ValueError("expected a positive interval within [0, 1]")
            events.append((Fraction(lo), i, sign))
            events.append((Fraction(hi), i, -sign))

    # Each placement contributes after minus before. A tie at a crossing
    # has zero length, so only the state after all coincident events matters.
    changes = [0] * len(pairs)
    gains = losses = 0
    start = Fraction(0)
    lengths: dict[tuple[int, int], Fraction] = defaultdict(Fraction)
    for end, i, delta in sorted(events):
        if start < end:
            lengths[gains, losses] += end - start
            start = end
        old = changes[i]
        changes[i] += delta
        gains += (changes[i] == 1) - (old == 1)
        losses += (changes[i] == -1) - (old == -1)
    if start < 1:
        lengths[gains, losses] += 1 - start
    return dict(lengths)
