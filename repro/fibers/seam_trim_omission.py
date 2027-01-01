"""Sensitivity of the pooled seam budget to a single rejected trim."""

from decimal import Decimal
from fractions import Fraction
from typing import NamedTuple

from repro.fibers.seam_cost import _cutoff_result, _merge_change
from repro.fibers.seam_switch_budget import switch_share_change


class TrimOutcome(NamedTuple):
    seconds: Decimal
    time_test: str
    whole_gain: int
    whole_test: str
    erl_share: str
    erl_test: str
    switches_added: int
    merges_added: int
    switch_share_change: Fraction

    def verdict(self, *, half_time: bool, limit_share: bool) -> str:
        """Apply the pooled screen, retaining ambiguity from display rounding."""
        tests = [self.whole_test, self.erl_test]
        if half_time:
            tests.append(self.time_test)
        if "fail" in tests or self.switches_added > 0 or self.merges_added > 0:
            return "fail"
        if limit_share and self.switch_share_change > 0:
            return "fail"
        return "?" if "?" in tests else "pass"


def trim_omissions(
    cubes: list[dict], indices: tuple[int, ...], tol: int, arm: str
) -> dict[int | None, TrimOutcome]:
    """Key the planned result by None and each rejection by its zero-based job.

    Keep the original full group for both reference gains. Charge planned
    trim time even when one job reverts to main. Only ERL uses the score arm.
    """
    if arm not in ("line", "gate"):
        raise ValueError("expected line or gate ERL")
    outcomes: dict[int | None, TrimOutcome] = {}
    for omitted in (None, *indices):
        kept = indices if omitted is None else tuple(i for i in indices if i != omitted)
        delta = switch_share_change(cubes, kept)
        if delta is None:
            raise ValueError("empty pooled output")
        result = _cutoff_result(cubes, kept, tol, arm)
        if omitted is None:
            seconds, time_test = result.selected.trim, result.tests[0]
        outcomes[omitted] = TrimOutcome(
            seconds,
            time_test,
            result.selected.whole,
            result.tests[1],
            result.share,
            result.tests[2],
            result.selected.switches,
            sum(_merge_change(cubes[i], tol) for i in kept),
            delta,
        )
    return outcomes
