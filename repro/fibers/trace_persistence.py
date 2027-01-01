"""Track coverage changes along a common straight piece of a hand trace."""

from collections import defaultdict
from collections.abc import Iterator, Sequence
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
    lengths: dict[tuple[int, int], Fraction] = defaultdict(Fraction)
    for gains, losses, _, length in _coverage_segments(pairs):
        lengths[gains, losses] += length
    return dict(lengths)


def coverage_transitions(
    pairs: Sequence[tuple[_Interval, _Interval]],
) -> dict[tuple[int, int], Fraction]:
    """Return fractions by (placements covering before, placements covering after).

    Use the same oriented piece and intervals as coverage_persistence.
    To find the length gaining support at threshold k, sum entries
    with before < k <= after and multiply by the piece length.
    """
    lengths: dict[tuple[int, int], Fraction] = defaultdict(Fraction)
    for gains, losses, both, length in _coverage_segments(pairs):
        lengths[both + losses, both + gains] += length
    return dict(lengths)


def _coverage_segments(
    pairs: Sequence[tuple[_Interval, _Interval]],
) -> Iterator[tuple[int, int, int, Fraction]]:
    """Yield counts for after only, before only, both, and the segment fraction."""
    if not pairs:
        raise ValueError("expected at least one grid placement")

    events = []
    for i, (before, after) in enumerate(pairs):
        for interval, bit in ((before, 1), (after, 2)):
            if interval is None:
                continue
            lo, hi = interval
            if isinstance(lo, bool) or isinstance(hi, bool) or not 0 <= lo < hi <= 1:
                raise ValueError("expected a positive interval within [0, 1]")
            events.append((Fraction(lo), i, bit))
            events.append((Fraction(hi), i, bit))

    # Each endpoint toggles one arm. States 0, 1, 2, 3 mean neither,
    # before only, after only and both. Coincident events span no length.
    states = [0] * len(pairs)
    counts = [len(pairs), 0, 0, 0]
    start = Fraction(0)
    for end, i, bit in sorted(events):
        if start < end:
            yield counts[2], counts[1], counts[3], end - start
            start = end
        counts[states[i]] -= 1
        states[i] ^= bit
        counts[states[i]] += 1
    if start < 1:
        yield counts[2], counts[1], counts[3], 1 - start
