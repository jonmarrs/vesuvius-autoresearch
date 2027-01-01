"""Compare switching shares on schedules of independent seam jobs."""

from collections.abc import Sequence
from fractions import Fraction


def _counts(row: dict) -> tuple[int, int]:
    switches, written = row.get("switches"), row.get("written")
    if (
        type(switches) is not int
        or type(written) is not int
        or not 0 <= switches <= written
    ):
        raise ValueError("invalid switching or written path counts")
    return switches, written


def switch_share_change(
    cubes: Sequence[dict], indices: Sequence[int]
) -> Fraction | None:
    """Return the mixed schedule's pooled switch share minus all-main.

    Use zero-based indices of cubes trimmed with the reviewed line.
    Skipped cubes contribute their main counts to both totals. Return
    None if either output is empty. Keep the default zone separate.
    """
    if any(type(i) is not int or not 0 <= i < len(cubes) for i in indices):
        raise ValueError("expected valid cube indices")
    selected = set(indices)
    if len(selected) != len(indices):
        raise ValueError("expected distinct cube indices")

    before_switches = before_paths = after_switches = after_paths = 0
    for i, cube in enumerate(cubes):
        rows = cube["rows"]
        switches, written = _counts(rows["main"])
        before_switches += switches
        before_paths += written
        if i in selected:
            switches, written = _counts(rows["line"])
        after_switches += switches
        after_paths += written
    if not before_paths or not after_paths:
        return None
    return Fraction(after_switches, after_paths) - Fraction(
        before_switches, before_paths
    )
