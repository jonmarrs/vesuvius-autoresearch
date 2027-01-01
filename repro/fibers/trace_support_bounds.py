"""Sensitivity of trace coverage transitions to missing local plane pairs."""

from collections.abc import Sequence
from fractions import Fraction

from repro.fibers.trace_persistence import _Interval, coverage_transitions

_Pair = tuple[_Interval, _Interval]
_Table = dict[tuple[int, int], Fraction]


def support_scenarios(
    placements: Sequence[_Pair | None], fallback: _Pair, *, unchanged: bool = False
) -> dict[str, _Table]:
    """Return piece fractions by (before votes, after votes) for five policies.

    Supply paired intervals on one oriented piece, split at every grid
    boundary. None marks a missing local fit pair. (None, None) marks a
    resolved pair covering neither arm. Use the original placement count
    to choose the threshold even when some placements do not vote.

    Repeated and single use the whole-box pair for every missing vote or
    at most one, respectively. Local counts only resolved votes. Lower and
    upper bound the net change at any fixed threshold by assigning all
    missing votes to one arm. These are pointwise bounds. For identical
    inputs, tie the unknowns by counting neither arm in both extremes.
    """
    if type(unchanged) is not bool:
        raise ValueError("expected a boolean unchanged flag")
    if not placements:
        raise ValueError("expected at least one grid placement")
    resolved = [pair for pair in placements if pair is not None]
    missing = len(placements) - len(resolved)
    if unchanged and any(a != b for a, b in [*resolved, fallback]):
        raise ValueError("unchanged inputs require identical intervals")

    local = coverage_transitions(resolved) if resolved else {(0, 0): Fraction(1)}
    single = coverage_transitions([*resolved, fallback]) if missing else local
    repeated = (
        coverage_transitions(resolved + [fallback] * missing) if missing > 1 else single
    )
    shift = 0 if unchanged else missing
    return {
        "repeated": repeated.copy(),
        "single": single.copy(),
        "local": local,
        "lower": {(a + shift, b): w for (a, b), w in local.items()},
        "upper": {(a, b + shift): w for (a, b), w in local.items()},
    }
