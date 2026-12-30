"""Rebuild the matched cost tables for finding 140, addendum 10 (stdlib only)."""

import hashlib
import json
from bisect import bisect_left, bisect_right, insort
from collections import Counter
from collections.abc import Callable, Mapping, Sequence, Set
from decimal import Decimal
from fractions import Fraction
from itertools import combinations, permutations
from math import ceil, comb, floor, isfinite
from pathlib import Path
from typing import NamedTuple

SOURCE = Path(__file__).resolve().parents[2] / "reports/afv_generator_join_line.json"
GATE = SOURCE.with_name("afv_generator_join_identity_gate.json")
GATE_SHA256 = "f74b60a1f86d23e73643f984bf2a2d62e3703e0add25e01d9dcb9147be43d7a9"
SHA256 = "e0ed2abd846b872bbc9a606aced924b2786578fce023a7abc7e1153c5c6124a1"


def cost(seconds: Decimal, gain: int) -> str:
    return f"{seconds / gain:.2f}" if gain > 0 else "undefined"


def _cost_columns(cubes: list[dict], gains: list[int]) -> str:
    """Pool paired differences, then omit the same cube from both sums."""
    times = [c["seconds"]["line"] - c["seconds"]["main"] for c in cubes]
    extra, gain = sum(times, Decimal(0)), sum(gains)
    ratios = [
        (extra - seconds) / (gain - delta)
        for seconds, delta in zip(times, gains, strict=True)
        if gain > delta
    ]
    span = f"{min(ratios):.2f}–{max(ratios):.2f}" if ratios else "—"
    return f"{cost(extra, gain)} | {span} | {len(cubes) - len(ratios)}"


def loss_summary(cubes: list[dict]) -> str:
    windows = before = after = 0
    reductions = []
    for cube in cubes:
        main = cube["rows"]["main"]["crossings"]
        line = cube["rows"]["line"]["crossings"]
        windows += sum(main.values())
        before += main["broken"]
        after += line["broken"]
        reductions.append(main["lost"] - line["lost"])
    fewer = sum(d > 0 for d in reductions)
    more = sum(d < 0 for d in reductions)
    return (
        f"{windows} | {before} → {after} | {sum(reductions)} | "
        f"{fewer} / {reductions.count(0)} / {more} | {_cost_columns(cubes, reductions)}"
    )


def summary(cubes: list[dict]) -> str:
    def total(arm, field):
        return sum(c["rows"][arm]["crossings"][field] for c in cubes)

    times = [sum(c["seconds"][arm] for c in cubes) for arm in ("main", "line")]
    whole = [total(arm, "whole") for arm in ("main", "line")]
    lost = [total(arm, "lost") for arm in ("main", "line")]
    switches = [
        sum(c["rows"][arm]["switches"] for c in cubes) for arm in ("main", "line")
    ]
    gains = []
    improved = no_more_switches = 0
    for cube in cubes:
        main, line = cube["rows"]["main"], cube["rows"]["line"]
        delta = line["crossings"]["whole"] - main["crossings"]["whole"]
        gains.append(delta)
        if delta > 0:
            improved += 1
            no_more_switches += line["switches"] <= main["switches"]
    pairs = " | ".join(f"{a} → {b}" for a, b in (times, whole, lost, switches))
    return (
        f"{pairs} | {improved}/{len(cubes)} | {no_more_switches}/{len(cubes)} | "
        f"{_cost_columns(cubes, gains)}"
    )


def _previous_main(cube: dict, previous: dict) -> Decimal:
    """Match a second complete untrimmed run for the discard sensitivity only."""
    if (
        any(cube[k] != previous[k] for k in ("set", "cube", "size", "block"))
        or not previous["reproduced"]
        or previous["problems"]
        or cube["rows"]["main"] != previous["rows"]["main"]
    ):
        raise ValueError(f"changed main in {cube['cube']}")
    for row in (cube, previous):
        seconds = row["seconds"]["main"]
        if not isfinite(seconds) or seconds <= 0:
            raise ValueError(f"invalid main timing in {cube['cube']}")
    return previous["seconds"]["main"]


def _checked_groups():
    raw = SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("expected the registered addendum 10 record")
    data = json.loads(raw, parse_float=Decimal)
    if data["problems"] or data["missing"]:
        raise ValueError("incomplete study")
    gate_raw = GATE.read_bytes()
    if hashlib.sha256(gate_raw).hexdigest() != GATE_SHA256:
        raise ValueError("expected the registered addendum 9 record")
    gate = json.loads(gate_raw, parse_float=Decimal)
    if gate["problems"] or gate["missing"]:
        raise ValueError("incomplete earlier study")
    for group, label, size, count in (
        ("scroll3", "3", 512, 8),
        ("confirm", "1 and 5", 512, 4),
        ("confirm", "1 and 5", 256, 6),
    ):
        jobs = data["cubes"][group]
        if jobs.keys() != gate["cubes"][group].keys() or any(
            c["cube"] != name or c["set"] != group for name, c in jobs.items()
        ):
            raise ValueError(f"unmatched cube IDs for {group}")
        cubes = [c for c in jobs.values() if c["size"] == size]
        if len(cubes) != count:
            raise ValueError(f"unexpected cube count for {group} at {size}")
        for c in cubes:
            if not c["reproduced"] or not c["checks"]["line"]["main_identical"]:
                raise ValueError(f"unmatched baseline in {c['cube']}")
            main, line = c["rows"]["main"], c["rows"]["line"]
            prior = gate["cubes"][group][c["cube"]]
            c["previous_main_seconds"] = _previous_main(c, prior)
            # The gate arm remains a score control only.
            c["rows"]["gate"] = prior["rows"]["gate"]
            totals = set()
            for arm in (main, line, prior["rows"]["gate"]):
                counts = arm["crossings"]
                if counts.keys() != {"whole", "broken", "lost"} or any(
                    type(n) is not int or n < 0 for n in counts.values()
                ):
                    raise ValueError(f"invalid crossing counts in {c['cube']}")
                totals.add(sum(counts.values()))
            if len(totals) != 1:
                raise ValueError(f"crossing count changed in {c['cube']}")
            if min(c["seconds"]["main"], c["seconds"]["line"]) <= 0:
                raise ValueError(f"invalid timing in {c['cube']}")
        yield f"{label}, {size}³", cubes


def table(*, losses: bool = False) -> str:
    lines = (
        [
            "| Scrolls, size | Windows | Broken | Net fewer lost | Fewer / tied / more lost | s/net fewer lost | Drop one (s) | Undefined drops |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        if losses
        else [
            "| Scrolls, size | Seconds | Whole | Lost | Switches | More whole | Also no more switches | s/net gain | Drop one (s) | Undefined drops |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for label, cubes in _checked_groups():
        row = loss_summary(cubes) if losses else summary(cubes)
        lines.append(f"| {label} | {row} |")
    return "\n".join(lines)


def _stage_times(cube: dict) -> tuple[Decimal, Decimal]:
    stages = cube["checks"]["line"]["seconds"]
    fit, zone = stages["fit_stitch_and_write"], stages["trim_zone"]
    if (
        min(fit, zone) <= 0
        or stages["total"] != cube["seconds"]["line"]
        or abs(fit + zone - stages["total"]) > Decimal("0.1")
    ):
        raise ValueError("inconsistent stage timing")
    return fit, zone


def stage_summary(cubes: list[dict]) -> str:
    """Compare the trim timer to the increase between two separate runs."""
    main = initial = trim = extra = Decimal(0)
    gain = positive = negative = 0
    # Trim, line total and main each carry up to 0.05 s of rounding.
    allowance = Decimal("0.15")
    for cube in cubes:
        times = cube["seconds"]
        fit, zone = _stage_times(cube)
        delta = times["line"] - times["main"]
        main += times["main"]
        initial += fit
        trim += zone
        extra += delta
        positive += zone - delta > allowance
        negative += zone - delta < -allowance
        rows = cube["rows"]
        gain += rows["line"]["crossings"]["whole"] - rows["main"]["crossings"]["whole"]
    unresolved = len(cubes) - positive - negative
    return (
        f"{main} | {initial} | {trim} | {extra} | "
        f"{trim - extra:+.1f} ± {len(cubes) * allowance:.2f} | "
        f"{positive} / {unresolved} / {negative} | {cost(trim, gain)}"
    )


def stage_table() -> str:
    lines = [
        "| Scrolls, size | Main | Initial | Trim | Extra | Trim − extra | Positive / unresolved / negative | Trim s/net gain |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        lines.append(f"| {label} | {stage_summary(cubes)} |")
    return "\n".join(lines)


def _half_size(cubes: list[dict]) -> int:
    if not cubes or len(cubes) % 2:
        raise ValueError("expected a nonempty even number of cubes")
    return len(cubes) // 2


class _Batch(NamedTuple):
    whole: int
    avoided: int
    switches: int
    gate_whole: int
    trim: Decimal
    extra: Decimal


def _batch(cubes: Sequence[dict]) -> _Batch:
    def gain(arm: str, field: str) -> int:
        return sum(
            c["rows"][arm]["crossings"][field] - c["rows"]["main"]["crossings"][field]
            for c in cubes
        )

    return _Batch(
        gain("line", "whole"),
        -gain("line", "lost"),
        sum(
            c["rows"]["line"]["switches"] - c["rows"]["main"]["switches"] for c in cubes
        ),
        gain("gate", "whole"),
        sum((_stage_times(c)[1] for c in cubes), Decimal(0)),
        sum((c["seconds"]["line"] - c["seconds"]["main"] for c in cubes), Decimal(0)),
    )


def _ranked(cubes: list[dict]) -> list[dict]:
    return sorted(
        cubes, key=lambda c: (-c["rows"]["main"]["duplicated_share"], c["cube"])
    )


class TrimResponse(NamedTuple):
    """Mean changes from no trim, and mean absolute gap from full trim."""

    all_change: Fraction
    selected_change: Fraction
    mean_absolute_gap: Fraction


def _trim_change(pair: tuple[float, float]) -> Fraction:
    before, after = pair
    if not isfinite(before) or not isfinite(after):
        raise ValueError("expected finite paired observations")
    return Fraction(after) - Fraction(before)


def trim_response(
    pairs: Mapping[str, tuple[float, float]], selected: Set[str]
) -> TrimResponse:
    """Compare one fitter scalar on independent jobs with fixed equal weights.

    Supply (untrimmed, trimmed) values for every job, including skipped ones.
    Keep skipped jobs at their untrimmed values in the selective schedule.
    """
    if not pairs or not selected <= pairs.keys():
        raise ValueError("expected a nonempty batch containing every selected job")
    full = partial = gap = Fraction(0)
    for job, pair in pairs.items():
        change = _trim_change(pair)
        full += change
        if job in selected:
            partial += change
        else:
            gap += abs(change)
    n = len(pairs)
    return TrimResponse(full / n, partial / n, gap / n)


class TrimCoverage(NamedTuple):
    """Pooled lengths relative to no trim. Shares with no support are undefined."""

    full_gain: Fraction
    full_loss: Fraction
    kept_gain: Fraction
    kept_loss: Fraction

    @property
    def foregone_gain(self) -> Fraction:
        return self.full_gain - self.kept_gain

    @property
    def avoided_loss(self) -> Fraction:
        return self.full_loss - self.kept_loss

    @property
    def disagreement(self) -> Fraction:
        return self.foregone_gain + self.avoided_loss

    @property
    def gain_share(self) -> Fraction | None:
        return self.kept_gain / self.full_gain if self.full_gain else None

    @property
    def avoided_loss_share(self) -> Fraction | None:
        return self.avoided_loss / self.full_loss if self.full_loss else None

    @property
    def disagreement_share(self) -> Fraction | None:
        changed = self.full_gain + self.full_loss
        return self.disagreement / changed if changed else None


def trim_coverage(
    transitions: Mapping[str, tuple[float, float]], selected: Set[str]
) -> TrimCoverage:
    """Compare coverage at fixed locations across independent jobs.

    Give (newly covered, no longer covered) lengths for full trim vs no
    trim per job. Selected jobs reproduce full trim. Others stay unchanged.
    Pool lengths before dividing, so long traces carry more weight.
    """
    if not transitions or not selected <= transitions.keys():
        raise ValueError("expected a nonempty batch containing every selected job")
    full_gain = full_loss = kept_gain = kept_loss = Fraction(0)
    for job, (gain, loss) in transitions.items():
        if any(isinstance(x, bool) or not isfinite(x) or x < 0 for x in (gain, loss)):
            raise ValueError("expected finite nonnegative lengths")
        gained, lost = Fraction(gain), Fraction(loss)
        full_gain += gained
        full_loss += lost
        if job in selected:
            kept_gain += gained
            kept_loss += lost
    return TrimCoverage(full_gain, full_loss, kept_gain, kept_loss)


def trim_response_bounds(
    forward: Mapping[str, tuple[float, float]],
    reverse: Mapping[str, tuple[float, float]],
    selected: Set[str],
) -> tuple[TrimResponse, TrimResponse]:
    """Componentwise extrema when each job can start from either end.

    Both maps give (untrimmed, trimmed) in the same direction within a
    job. Keep selection fixed. Each bound is attainable, but different
    components can require different direction assignments.
    """
    if (
        not forward
        or forward.keys() != reverse.keys()
        or not selected <= forward.keys()
    ):
        raise ValueError("expected matching nonempty batches covering the selection")
    low = high = kept_low = kept_high = gap_low = gap_high = Fraction(0)
    for job, pair in forward.items():
        a, b = _trim_change(pair), _trim_change(reverse[job])
        low += min(a, b)
        high += max(a, b)
        if job in selected:
            kept_low += min(a, b)
            kept_high += max(a, b)
        else:
            # Only the two measured changes are possible, not the interval between.
            gap_low += min(abs(a), abs(b))
            gap_high += max(abs(a), abs(b))
    n = len(forward)
    return (
        TrimResponse(low / n, kept_low / n, gap_low / n),
        TrimResponse(high / n, kept_high / n, gap_high / n),
    )


def priority_summary(cubes: list[dict]) -> str:
    """Select from main predictions alone, then compare against the remaining jobs."""
    half = _half_size(cubes)
    ranked = _ranked(cubes)
    a, b = _batch(ranked[:half]), _batch(ranked[half:])
    return (
        f"{a.whole} / {b.whole} | {a.avoided} / {b.avoided} | "
        f"{a.switches:+} / {b.switches:+} | {a.gate_whole} / {b.gate_whole} | "
        f"{a.trim:.1f} / {b.trim:.1f} | {a.extra:.1f} / {b.extra:.1f}"
    )


class _Budget(NamedTuple):
    definite: int
    unresolved: int
    no_more_switches: list[tuple[int, ...]]

    def counts(self) -> str:
        return f"{self.definite} / {self.unresolved} / {len(self.no_more_switches)}"


def _budgets(cubes: list[dict]) -> tuple[_Budget, _Budget]:
    """Keep the job indices for the hand-trace check after screening on crossings."""
    half = _half_size(cubes)
    total = _batch(cubes)
    if min(total.whole, total.trim, total.extra) <= 0:
        raise ValueError("expected positive full-group gain and times")
    batches = [
        (indices, _batch([cubes[i] for i in indices]))
        for indices in combinations(range(len(cubes)), half)
    ]

    def screen(timer: Callable[[_Batch], Decimal], radius: Decimal) -> _Budget:
        definite = unresolved = 0
        no_more_switches = []
        for indices, batch in batches:
            if 2 * batch.whole < total.whole:
                continue
            # Compare chosen and remaining sums. Each cube's rounding
            # error occurs once, since the total includes the chosen jobs.
            gap = 2 * timer(batch) - timer(total)
            if gap <= -len(cubes) * radius:
                definite += 1
                if batch.switches <= 0:
                    no_more_switches.append(indices)
            elif gap <= len(cubes) * radius:
                unresolved += 1
        return _Budget(definite, unresolved, no_more_switches)

    return screen(lambda b: b.trim, Decimal("0.05")), screen(
        lambda b: b.extra, Decimal("0.10")
    )


def subset_summary(cubes: list[dict]) -> str:
    """Count half batches meeting the gain and time tests, with rounding."""
    trim, extra = _budgets(cubes)
    return f"{comb(len(cubes), _half_size(cubes))} | {trim.counts()} | {extra.counts()}"


def priority_table() -> str:
    lines = [
        "| Scrolls, size | Whole gain | Losses avoided | Switch change | Gate whole gain | Trim s | Extra s |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    subsets = [
        "| Scrolls, size | Choices | Trim pass / unresolved / also no more switches | Extra pass / unresolved / also no more switches |",
        "|---|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        lines.append(f"| {label} | {priority_summary(cubes)} |")
        subsets.append(f"| {label} | {subset_summary(cubes)} |")
    return "\n".join(lines) + "\n\n" + "\n".join(subsets)


def transition_bounds(cubes: list[dict]) -> str:
    """Bound each transition separately using validated counts within each cube."""
    lows, highs = [0] * 4, [0] * 4
    for cube in cubes:
        main = cube["rows"]["main"]["crossings"]
        line = cube["rows"]["line"]["crossings"]
        n = sum(main.values())
        pairs = (
            (main["lost"], line["whole"]),
            (main["broken"], line["whole"]),
            (main["whole"], n - line["whole"]),
            (n - main["lost"], line["lost"]),
        )
        for i, (a, b) in enumerate(pairs):
            # Only n - a windows can supply b from outside the starting class.
            lows[i] += max(0, a + b - n)
            highs[i] += min(a, b)
    return " | ".join(f"{lo}–{hi}" for lo, hi in zip(lows, highs, strict=True))


def transition_table() -> str:
    lines = [
        "| Scrolls, size | Lost → whole | Broken → whole | No longer whole | Newly lost |",
        "|---|---:|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        lines.append(f"| {label} | {transition_bounds(cubes)} |")
    return "\n".join(lines)


def _matched_scores(rows: dict, tol: int) -> dict[str, dict]:
    target = rows["main"]["tol4"]
    length, count = target["gt_length"], target["n_gt_fibers"]
    if length <= 0 or count <= 0:
        raise ValueError("empty annotated target")
    scores = {}
    for arm in ("main", "line", "gate"):
        score = rows[arm][f"tol{tol}"]
        if (
            score["scoring_version"] != 3
            or score["tolerance"] != tol
            or score["gt_length"] != length
            or score["n_gt_fibers"] != count
        ):
            raise ValueError("unmatched coverage target or protocol")
        scores[arm] = score
    return scores


def _coverage_change(rows: dict, tol: int) -> tuple[Decimal, Decimal]:
    """Bound net covered length using one common hand-traced length."""
    scores = _matched_scores(rows, tol)
    length = scores["main"]["gt_length"]
    limits = {}
    for arm, score in scores.items():
        c = score["coverage"]
        if not 0 <= c <= 1:
            raise ValueError("invalid coverage")
        half = Decimal("0.00005")
        limits[arm] = max(Decimal(0), c - half), min(Decimal(1), c + half)

    # Subtract fractions first. Length uncertainty is shared by both arms.
    before, after = limits["main"], limits["line"]
    deltas = (after[0] - before[1], after[1] - before[0])
    lengths = (length - Decimal("0.05"), length + Decimal("0.05"))
    changes = [d * n for d in deltas for n in lengths]
    return min(changes), max(changes)


def coverage_summary(cubes: list[dict], tol: int) -> str:
    low = high = extra = Decimal(0)
    up = down = same_gate = 0
    key = f"tol{tol}"
    for cube in cubes:
        rows = cube["rows"]
        lo, hi = _coverage_change(rows, tol)
        low += lo
        high += hi
        up += lo > 0
        down += hi < 0
        same_gate += rows["gate"][key]["coverage"] == rows["line"][key]["coverage"]
        extra += cube["seconds"]["line"] - cube["seconds"]["main"]

    cost_range = "undefined"
    if low > 0:
        # Each pair of recorded times can shift the difference by 0.1 s.
        error = Decimal("0.1") * len(cubes)
        ratios = [
            1000 * Fraction(t) / Fraction(gain)
            for t in (extra - error, extra + error)
            for gain in (low, high)
        ]
        cost_range = f"{floor(min(ratios))}–{ceil(max(ratios))}"
    return (
        f"{up} / {len(cubes) - up - down} / {down} | {same_gate}/{len(cubes)} | "
        f"{floor(low):,}–{ceil(high):,} | {extra:.1f} | {cost_range}"
    )


def coverage_table() -> str:
    lines = [
        "| Scrolls, size | Tolerance | Up / unresolved / down | Same as gate | Net covered length | Extra s | s/1,000 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        for tol in (4, 2):
            lines.append(f"| {label} | {tol} | {coverage_summary(cubes, tol)} |")
    return "\n".join(lines)


def split_summary(cubes: list[dict], tol: int) -> str:
    """Price net fewer splits on all cubes, including any with more merges."""
    key = f"tol{tol}"

    def totals(field: str) -> str:
        return " / ".join(
            f"{sum(c['rows'][arm][key][field] for c in cubes):,}"
            for arm in ("main", "gate", "line")
        )

    reductions = []
    no_extra_merges = no_extra_switches = 0
    for cube in cubes:
        main, line = cube["rows"]["main"], cube["rows"]["line"]
        delta = main[key]["splits"] - line[key]["splits"]
        reductions.append(delta)
        if delta > 0 and line[key]["merges"] <= main[key]["merges"]:
            no_extra_merges += 1
            no_extra_switches += line["switches"] <= main["switches"]
    fewer = sum(d > 0 for d in reductions)
    more = sum(d < 0 for d in reductions)
    return (
        f"{totals('splits')} | {totals('merges')} | {totals('merged_instances')} | "
        f"{fewer} / {reductions.count(0)} / {more} | {no_extra_merges} | {no_extra_switches} | "
        f"{_cost_columns(cubes, reductions)}"
    )


def split_table() -> str:
    lines = [
        "| Scrolls, size | Tolerance | Splits | Merges | Shared instances | Fewer / tied / more splits | Also no more merges | Also no more switches | s/net split avoided | Drop one (s) | Undefined drops |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        for tol in (4, 2):
            lines.append(f"| {label} | {tol} | {split_summary(cubes, tol)} |")
    return "\n".join(lines)


def _near_bounds(score: dict) -> tuple[int, int, int]:
    """Invert v3 as_row rounding for an integer occupied-voxel count."""
    n, p = score["pred_length"], score["precision"]
    if (
        type(n) not in (int, float, Decimal)
        or not 0 <= n < float("inf")
        or n != int(n)
        or type(p) not in (int, float, Decimal)
        or not 0 <= p <= 1
        or round(p, 4) != p
    ):
        raise ValueError("invalid prediction count or precision")
    total = int(n)

    def recorded(near: int) -> float:
        return round(near / total, 4) if total else 0.0

    # Repeat the scorer's float rounding, including exact half steps.
    counts = range(total + 1)
    low = bisect_left(counts, float(p), key=recorded)
    high = bisect_right(counts, float(p), key=recorded) - 1
    if low > high:
        raise ValueError("precision inconsistent with prediction count")
    return total, low, high


_Counts = tuple[int, int, int]  # occupied, minimum near, maximum near
_Pair = tuple[_Counts, _Counts]  # two- and four-voxel readings


def _paired_voxels(rows: dict) -> dict[str, _Pair]:
    tight, wide = (_matched_scores(rows, tol) for tol in (2, 4))
    result = {}
    for arm in tight:
        inner = _near_bounds(tight[arm])
        near = _near_bounds(wide[arm])
        if inner[0] != near[0]:
            raise ValueError("prediction count changed with tolerance")
        if inner[1] > near[2]:
            raise ValueError("near counts must be nested across tolerances")
        result[arm] = inner, near
    return result


def _max_retained(before: _Pair, after: _Pair) -> int:
    """Maximum possible overlap given only rounded counts in three fixed bands."""

    def bands(pair: _Pair):
        (total, lo, hi), (_, low, high) = pair
        for inner in range(lo, hi + 1):
            for near in range(max(inner, low), high + 1):
                yield inner, near - inner, total - near

    # Each pinned reading admits at most 19 counts. Enumerate joint choices
    # so an uncertain boundary cannot favor both adjacent bands at once.
    candidates = list(bands(after))
    return max(
        min(a, x) + min(b, y) + min(c, z)
        for a, b, c in bands(before)
        for x, y, z in candidates
    )


def turnover_summary(cubes: list[dict], arm: str) -> str:
    removed = added = totals_only = both = 0
    for cube in cubes:
        readings = _paired_voxels(cube["rows"])
        before, after = readings["main"], readings[arm]
        retained = _max_retained(before, after)
        old, new = before[0][0], after[0][0]
        totals_only += max(0, old - new)
        removed += old - retained
        added += new - retained
        both += retained < min(old, new)
    return (
        f"{added - removed:+,} | {totals_only:,} | {removed:,} | "
        f"{added:,} | {both}/{len(cubes)}"
    )


def turnover_table() -> str:
    lines = [
        "| Scrolls, size | Arm | Net | Min removed from totals | Min removed from bands | Min added from bands | Both required |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        for arm in ("line", "gate"):
            lines.append(f"| {label} | {arm} | {turnover_summary(cubes, arm)} |")
    return "\n".join(lines)


def voxel_summary(cubes: list[dict], tol: int) -> str:
    """Compare occupied voxels near and far from the same hand traces."""
    baseline = delta = low = high = 0
    up = tied = lost = same_gate = 0
    for cube in cubes:
        rows = cube["rows"]
        index = (2, 4).index(tol)
        counts = {arm: pair[index] for arm, pair in _paired_voxels(rows).items()}
        before, after = counts["main"], counts["line"]
        baseline += before[0]
        delta += after[0] - before[0]
        low += after[1] - before[2]
        high += after[2] - before[1]
        change = (
            rows["line"][f"tol{tol}"]["precision"]
            - rows["main"][f"tol{tol}"]["precision"]
        )
        up += change > 0
        tied += change == 0
        lost += change > 0 and after[2] < before[1]
        same_gate += counts["gate"] == after

    return (
        f"{baseline:,} | {delta:+,} | {low:+,} to {high:+,} | {delta - high:+,} to {delta - low:+,} | "
        f"{up} / {tied} / {len(cubes) - up - tied} | {lost} | {same_gate}/{len(cubes)}"
    )


def voxel_table() -> str:
    lines = [
        "| Scrolls, size | Tolerance | Main voxels | Net total | Net near | Net far | Precision up / tied / down | Up but fewer near | Same as gate |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        for tol in (4, 2):
            lines.append(f"| {label} | {tol} | {voxel_summary(cubes, tol)} |")
    return "\n".join(lines)


# Scores are recorded to hundredths, lengths to tenths. The two scores
# can move in opposite directions, but the paired length is shared.
_ERL_DELTA_ERROR = Decimal("0.01")
_LENGTH_ERROR = Decimal("0.05")


def _weighted_gain(
    pairs: list[tuple[Decimal, Decimal]],
) -> tuple[Decimal, Decimal]:
    """Bound the change in the sum of squared runs before normalization."""
    low = high = Decimal(0)
    for length, change in pairs:
        products = [
            (length + dl) * (change + de)
            for dl in (-_LENGTH_ERROR, _LENGTH_ERROR)
            for de in (-_ERL_DELTA_ERROR, _ERL_DELTA_ERROR)
        ]
        low += min(products)
        high += max(products)
    return low, high


def _gain_range(
    numerator: tuple[Decimal, Decimal],
    denominator: tuple[Decimal, Decimal],
    *,
    percent: bool = False,
) -> str:
    if denominator[0] <= 0:
        return "undefined"
    ratios = [Fraction(a) / Fraction(b) for a in numerator for b in denominator]
    if percent:
        return f"{floor(100 * min(ratios))}% to {ceil(100 * max(ratios))}%"
    low = Decimal(floor(100 * min(ratios))) / 100
    high = Decimal(ceil(100 * max(ratios))) / 100
    return f"{low:+.2f} to {high:+.2f}"


def _erl_changes(cube: dict, tol: int, arm: str) -> tuple[Decimal, Decimal, Decimal]:
    scores = _matched_scores(cube["rows"], tol)
    before, after = scores["main"], scores[arm]
    length = before["gt_length"]
    for score in (before, after):
        if not 0 <= score["erl_merge_penalized"] <= score["erl"]:
            raise ValueError("invalid merge penalty")
    raw_change = after["erl"] - before["erl"]
    penalized_change = after["erl_merge_penalized"] - before["erl_merge_penalized"]
    return length, raw_change, penalized_change


def penalty_summary(cubes: list[dict], tol: int, arm: str) -> str:
    """Compare full-target ERL gains with and without zeroing shared instances."""
    raw, penalized = [], []
    flips = uncertain = 0
    for cube in cubes:
        length, raw_change, penalized_change = _erl_changes(cube, tol, arm)
        raw.append((length, raw_change))
        penalized.append((length, penalized_change))
        flips += raw_change > _ERL_DELTA_ERROR and penalized_change < -_ERL_DELTA_ERROR
        uncertain += min(abs(raw_change), abs(penalized_change)) <= _ERL_DELTA_ERROR

    target = sum((length for length, _ in raw), Decimal(0))
    slack = _LENGTH_ERROR * len(cubes)
    lengths = target - slack, target + slack
    raw_gain, penalized_gain = _weighted_gain(raw), _weighted_gain(penalized)
    # The shared denominator cancels in the gain ratio.
    return (
        f"{_gain_range(raw_gain, lengths)} | {_gain_range(penalized_gain, lengths)} | "
        f"{_gain_range(penalized_gain, raw_gain, percent=True)} | {flips} | {uncertain}"
    )


def penalty_table() -> str:
    lines = [
        "| Scrolls, size | Tolerance | Arm | Raw gain | Penalized gain | Penalized / raw gain | Gain to loss | Uncertain sign |",
        "|---|---:|---|---:|---:|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        for tol in (4, 2):
            for arm in ("line", "gate"):
                lines.append(
                    f"| {label} | {tol} | {arm} | {penalty_summary(cubes, tol, arm)} |"
                )
    return "\n".join(lines)


def _gain_share(chosen: tuple[Decimal, Decimal], rest: tuple[Decimal, Decimal]) -> str:
    # The denominator includes the same chosen sum. Check all corners
    # because the remaining jobs can have a negative net gain.
    shares = [100 * Fraction(x) / Fraction(x + y) for x in chosen for y in rest]
    return f"{floor(min(shares))}% to {ceil(max(shares))}%"


def _partition_gain(
    gains: list[tuple[Decimal, Decimal]], indices: Sequence[int]
) -> tuple[tuple[Decimal, Decimal], tuple[Decimal, Decimal]]:
    selected = _weighted_gain([gains[i] for i in indices])
    rest = _weighted_gain([g for i, g in enumerate(gains) if i not in indices])
    if selected[0] + rest[0] <= 0:
        raise ValueError("expected a definitely positive full-group ERL gain")
    return selected, rest


def _penalized_gains(
    ranked: list[dict], tol: int, arm: str
) -> list[tuple[Decimal, Decimal]]:
    changes = [_erl_changes(c, tol, arm) for c in ranked]
    return [(length, change) for length, _, change in changes]


def budget_erl_summary(cubes: list[dict], tol: int, arm: str) -> str:
    """Measure retained penalized ERL on the ranked and budgeted job sets."""
    half = _half_size(cubes)
    ranked = _ranked(cubes)
    gains = _penalized_gains(ranked, tol, arm)
    first, last = _partition_gain(gains, range(half))

    def retention(budget: _Budget) -> str:
        if not budget.no_more_switches:
            return "—"
        passed = unresolved = failed = 0
        for indices in budget.no_more_switches:
            selected, rest = _partition_gain(gains, indices)
            if selected[0] >= rest[1]:
                passed += 1
            elif selected[1] < rest[0]:
                failed += 1
            else:
                unresolved += 1
        return f"{passed} / {unresolved} / {failed}"

    trim, extra = _budgets(ranked)
    return (
        f"{_gain_share(first, last)} | {_gain_share(last, first)} | "
        f"{retention(trim)} | {retention(extra)}"
    )


def scroll3_trim_table() -> str:
    """Show each qualifying Scroll 3 choice in duplicate-share rank order."""
    cubes = next(group for label, group in _checked_groups() if label == "3, 512³")
    ranked = _ranked(cubes)
    gains = _penalized_gains(ranked, 4, "line")
    trim, _ = _budgets(ranked)
    lines = [
        "| Job ranks | Trim s | Whole gain | Switch change | Share of penalized ERL gain | Merge changes in rank order |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for indices in trim.no_more_switches:
        jobs = ", ".join(str(i + 1) for i in indices)
        batch = _batch([ranked[i] for i in indices])
        share = _gain_share(*_partition_gain(gains, indices))
        merges = ", ".join(f"{_merge_change(ranked[i], 4):+}" for i in indices)
        lines.append(
            f"| {jobs} | {batch.trim:.1f} | {batch.whole} | {batch.switches:+} | {share} | {merges} |"
        )
    return "\n".join(lines)


def budget_erl_table() -> str:
    lines = [
        "| Scrolls, size | Tolerance | Score | High share jobs | Remaining jobs | Trim pass / unresolved / fail | Extra pass / unresolved / fail |",
        "|---|---:|---|---:|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        for tol in (4, 2):
            for arm in ("line", "gate"):
                lines.append(
                    f"| {label} | {tol} | {arm} | {budget_erl_summary(cubes, tol, arm)} |"
                )
    return "\n".join(lines)


def _seconds(jobs: Sequence[dict], arm: str) -> Decimal:
    return sum((job["seconds"][arm] for job in jobs), Decimal(0))


def _overhead(
    screen: Decimal, timers: int, remaining: Sequence[dict]
) -> tuple[Decimal, Decimal]:
    # Selected line totals cancel. Only the screen and the omitted line
    # runs contribute timer rounding to the difference from running all.
    delta = screen - _seconds(remaining, "line")
    radius = Decimal("0.05") * (timers + len(remaining))
    return delta - radius, delta + radius


def _interval(bounds: tuple[Decimal, Decimal]) -> str:
    return f"{bounds[0]:+.2f} to {bounds[1]:+.2f}"


def refit_summary(cubes: list[dict], *, reverse: bool = False) -> str:
    """Compare a second fit from cached fields with retaining the fitted blocks."""
    half = _half_size(cubes)
    ranked = _ranked(cubes)
    selected, rest = ranked[:half], ranked[half:]
    if reverse:
        selected, rest = rest, selected
    main = _seconds(cubes, "main")
    rerun = _seconds(selected, "line")
    # With reuse, selected jobs already include the initial fit in line.
    initial = sum((_stage_times(c)[0] for c in rest), Decimal(0))
    refit = _overhead(main, len(cubes), rest)
    reuse = _overhead(initial, len(rest), rest)
    return (
        f"{rerun:.1f} | {main + rerun:.1f} | {_interval(refit)} | "
        f"{initial + rerun:.1f} | {_interval(reuse)}"
    )


def refit_subset_summary(cubes: list[dict], tol: int, arm: str) -> str:
    """Check all independent rerun choices, including doing none or all."""
    whole = _batch(cubes).whole
    if whole <= 0:
        raise ValueError("expected positive full-group whole gain")
    main = _seconds(cubes, "main")
    gains = _penalized_gains(cubes, tol, arm)
    qualified = []
    definite = possible = 0
    for size in range(len(cubes) + 1):
        for indices in combinations(range(len(cubes)), size):
            selected, rest = _partition_gain(gains, indices)
            batch = _batch([cubes[i] for i in indices])
            if 2 * batch.whole < whole or batch.switches > 0 or selected[1] < rest[0]:
                continue
            omitted = [c for i, c in enumerate(cubes) if i not in indices]
            gap = _overhead(main, len(cubes), omitted)
            meets_erl = selected[0] >= rest[1]
            if meets_erl:
                qualified.append(gap)
            if meets_erl and gap[1] < 0:
                definite += 1
            elif gap[0] < 0:
                possible += 1

    # Different choices may minimize the two endpoints.
    best = "—"
    if qualified:
        best = _interval(
            (min(lo for lo, _ in qualified), min(hi for _, hi in qualified))
        )
    return f"{2 ** len(cubes)} | {len(qualified)} | {definite} / {possible} | {best}"


def refit_table() -> str:
    ranked = [
        "| Scrolls, size | Half | Rerun s | Refit total s | Refit Δ s | Reuse total s | Reuse Δ s |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    subsets = [
        "| Scrolls, size | Tolerance | ERL arm | Choices | Quality passes | Savings definite / possible only | Least refit Δ s |",
        "|---|---:|---|---:|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        for half, reverse in (("High", False), ("Low", True)):
            ranked.append(
                f"| {label} | {half} | {refit_summary(cubes, reverse=reverse)} |"
            )
        for tol in (4, 2):
            for arm in ("line", "gate"):
                subsets.append(
                    f"| {label} | {tol} | {arm} | {refit_subset_summary(cubes, tol, arm)} |"
                )
    return "\n".join(ranked) + "\n\n" + "\n".join(subsets)


def _refits(
    order: tuple[int, ...], slots: int, *, initial: Sequence[Decimal] | None = None
) -> tuple[int, ...]:
    """Return selected ranks that need another fit. Smaller ranks win.

    Use ranks only to compare jobs already seen. Scores survive eviction,
    but the corresponding fit cannot be recovered without rerunning it.
    """
    half = len(order) // 2
    pending: list[int] = []
    held: set[int] = set()
    missed = []
    for seen, job in enumerate(order, 1):
        insort(pending, job)
        held.add(job)
        if seen > half:
            # Each arrival now guarantees one more winner and one more
            # loser, even if every unseen job ranks above (or below) both.
            winner = pending.pop(0)
            if winner not in held:
                missed.append(winner)
            held.discard(winner)
            held.discard(pending.pop())
        # Only the active job can have increased the number of fits.
        if len(held) > slots:
            if initial is None:
                held.remove(max(held))
            else:
                # Time is known on arrival. Protect the better rank on a tie.
                held.remove(min(held, key=lambda i: (initial[i], -i)))
    return tuple(sorted(missed))


def refit_scenarios(
    order: tuple[int, ...], bounds: Sequence[tuple[int, int]]
) -> dict[tuple[int, ...], tuple[int, ...]]:
    """Find possible refit sets with two pending slots and one timer per job.

    Jobs are ranks from zero (best) to n - 1. Supply inclusive initial
    time bounds in integer ticks indexed by rank. Each sorted refit tuple
    maps to one feasible tuple of times, also indexed by rank. Enumerates
    eviction histories, intended for the small recorded batches.
    """
    n = len(order)
    if (
        not n
        or n % 2
        or any(type(i) is not int for i in order)
        or sorted(order) != list(range(n))
    ):
        raise ValueError("expected a permutation of an even number of ranks")
    if len(bounds) != n or any(
        type(lo) is not int or type(hi) is not int or not 0 <= lo <= hi
        for lo, hi in bounds
    ):
        raise ValueError("expected one ordered pair of nonnegative ticks per rank")

    # Scores survive eviction, so the ranks settled at each step are
    # independent of which fits are still available.
    pending: list[int] = []
    states: list[tuple[set[int], list[int], tuple[int, ...]]] = [
        (set(), [lo for lo, _ in bounds], ())
    ]
    for seen, job in enumerate(order, 1):
        insort(pending, job)
        if seen > n // 2:
            winner, loser = pending.pop(0), pending.pop()
        following = []
        for held, times, missed in states:
            held.add(job)
            if seen > n // 2:
                if winner not in held:
                    missed += (winner,)
                held.discard(winner)
                held.discard(loser)
            if len(held) <= 2:
                following.append((held, times, missed))
                continue

            for drop in held:
                # The discarded timer never competes again. Its smallest
                # feasible value leaves the most room for each survivor.
                keep = held - {drop}
                raised = times.copy()
                for i in keep:
                    # A worse rank must strictly beat the discarded time.
                    raised[i] = max(times[i], times[drop] + (i > drop))
                    if raised[i] > bounds[i][1]:
                        break
                else:
                    following.append((keep, raised, missed))
        states = following
    return {tuple(sorted(missed)): tuple(times) for _, times, missed in states}


def _retention_summary(ranked: Sequence[dict], counts: Counter[tuple[int, ...]]) -> str:
    half = len(ranked) // 2
    initial = [_stage_times(c)[0] for c in ranked]
    skipped = sum(initial[half:], Decimal(0))
    definite = possible = 0
    gaps = []
    for refits, orders in counts.items():
        # Selected line totals cancel even for refits. For those jobs
        # only the discarded initial stage remains in the difference.
        screen = skipped + sum((initial[i] for i in refits), Decimal(0))
        gap = _overhead(screen, half + len(refits), ranked[half:])
        gaps.append(gap)
        if gap[1] < 0:
            definite += orders
        elif gap[0] < 0:
            possible += orders
    worst = max(lo for lo, _ in gaps), max(hi for _, hi in gaps)
    return f"{definite} / {possible} | {max(map(len, counts))} | {_interval(worst)}"


def retention_table() -> str:
    """Replay the fixed batches with slots counted between arrivals."""
    lines = [
        "| Scrolls, size | Half | Slots | Orders | Savings definite / possible only | Most refits | Worst Δ s |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        ranked = _ranked(cubes)
        for slots in range(_half_size(cubes) + 1):
            # Enumerate relative ranks once for both complementary policies.
            counts = Counter(_refits(p, slots) for p in permutations(range(len(cubes))))
            for side, jobs in (("High", ranked), ("Low", ranked[::-1])):
                row = _retention_summary(jobs, counts)
                lines.append(
                    f"| {label} | {side} | {slots} | {sum(counts.values())} | {row} |"
                )
    return "\n".join(lines)


def _discard_bounds(
    ranked: list[dict], slots: int, *, use_main: bool
) -> tuple[tuple[Decimal, Decimal], tuple[Decimal, Decimal]]:
    """Worst-order cost difference for ideal retention and rank retention."""
    half = _half_size(ranked)
    if not 0 <= slots <= half:
        raise ValueError("expected zero to half the batch in slots")
    costs = [c["seconds"]["main"] if use_main else _stage_times(c)[0] for c in ranked]
    # When winners arrive first, none can qualify by halfway. Even
    # keeping the most expensive winners leaves half - slots to refit.
    winners = costs[:half]
    cheapest = sorted(winners)[: half - slots]
    # The first 'slots' ranks are safe in every order. When winners arrive
    # first, rank retention discards every other winner by halfway.
    skipped = sum(costs[half:], Decimal(0))
    timers = len(ranked) - slots
    return (
        _overhead(skipped + sum(cheapest, Decimal(0)), timers, ranked[half:]),
        _overhead(skipped + sum(winners[slots:], Decimal(0)), timers, ranked[half:]),
    )


def discard_table() -> str:
    lines = [
        "| Scrolls, size | Half | Slots | Initial best | Initial rank | Main best | Main rank |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        ranked = _ranked(cubes)
        for side, jobs in (("High", ranked), ("Low", ranked[::-1])):
            for slots in range(_half_size(jobs) + 1):
                cells = [
                    _interval(bounds)
                    for use_main in (False, True)
                    for bounds in _discard_bounds(jobs, slots, use_main=use_main)
                ]
                lines.append(f"| {label} | {side} | {slots} | {' | '.join(cells)} |")
    return "\n".join(lines)


def _repeat_bounds(ranked: list[dict], slots: int):
    """Reprice only skipped jobs and refits in the winners-first order."""
    half = _half_size(ranked)
    if not 0 <= slots <= half:
        raise ValueError("expected zero to half the batch in slots")
    # Ranks before slots are retained. Winners below them need refits,
    # and all nonwinners still need one untrimmed pass for ranking.
    return _reprice(ranked, tuple(range(slots, half)))


def _reprice(ranked: list[dict], refits: tuple[int, ...]):
    """Price discarded winners and all skipped jobs against trimming all."""
    half = _half_size(ranked)
    charges = [
        (c["seconds"]["main"], c["previous_main_seconds"])
        for i, c in enumerate(ranked)
        if i >= half or i in refits
    ]

    def delta(times):
        return _overhead(sum(times, Decimal(0)), len(charges), ranked[half:])

    current, earlier = zip(*charges, strict=True)
    lower = delta(map(min, charges))[0]
    upper = delta(map(max, charges))[1]
    return delta(current), delta(earlier), (lower, upper)


def repeat_table() -> str:
    lines = [
        "| Scrolls, size | Half | Slots | Main 10 | Main 9 | Either per job |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        ranked = _ranked(cubes)
        for side, jobs in (("High", ranked), ("Low", ranked[::-1])):
            for slots in range(_half_size(jobs) + 1):
                cells = [_interval(b) for b in _repeat_bounds(jobs, slots)]
                lines.append(f"| {label} | {side} | {slots} | {' | '.join(cells)} |")
    return "\n".join(lines)


def _paired_refit_bounds(
    jobs: Sequence[dict], timed: tuple[int, ...], rank: tuple[int, ...]
) -> tuple[Decimal, Decimal]:
    """Timed minus rank. Identical charges must use the same observation."""
    extra = set(timed) - set(rank)
    saved = set(rank) - set(timed)

    low = high = Decimal(0)
    for i in extra | saved:
        a, b = jobs[i]["seconds"]["main"], jobs[i]["previous_main_seconds"]
        if i in saved:
            a, b = -a, -b
        low += min(a, b) - Decimal("0.05")
        high += max(a, b) + Decimal("0.05")
    return low, high


def _eviction_rows(jobs: list[dict]) -> tuple[str, str, str]:
    """Replay both policies on identical orders with two pending slots."""
    initial = [_stage_times(c)[0] for c in jobs]
    pairs = Counter(
        (_refits(p, 2), _refits(p, 2, initial=initial))
        for p in permutations(range(len(jobs)))
    )
    half = _half_size(jobs)

    def summary(counts: Counter[tuple[int, ...]]) -> str:
        refits: Counter[int] = Counter()
        saving = 0
        gaps = []
        for missed, orders in counts.items():
            refits[len(missed)] += orders
            gap = _reprice(jobs, missed)[2]
            gaps.append(gap)
            if gap[1] < 0:
                saving += orders
        histogram = " / ".join(str(refits[i]) for i in range(half + 1))
        worst = max(lo for lo, _ in gaps), max(hi for _, hi in gaps)
        return f"{histogram} | {saving:,} | {_interval(worst)}"

    rank_counts: Counter[tuple[int, ...]] = Counter()
    timed_counts: Counter[tuple[int, ...]] = Counter()
    better = same = unclear = worse = 0
    for (rank, timed), n in pairs.items():
        rank_counts[rank] += n
        timed_counts[timed] += n
        lo, hi = _paired_refit_bounds(jobs, timed, rank)
        if rank == timed:
            same += n
        elif hi < 0:
            better += n
        elif lo > 0:
            worse += n
        else:
            unclear += n
    return (
        summary(rank_counts),
        summary(timed_counts),
        f"{better:,} / {same:,} / {unclear:,} / {worse:,}",
    )


def eviction_table() -> str:
    lines = [
        "| Scrolls, size | Half | Keep by | Orders by refit count from zero | Definite savings | Worst Δ s | Less / same jobs / unresolved / more vs rank |",
        "|---|---|---|---|---:|---:|---|",
    ]
    for label, cubes in _checked_groups():
        ranked = _ranked(cubes)
        for side, jobs in (("High", ranked), ("Low", ranked[::-1])):
            rank, timed, changes = _eviction_rows(jobs)
            lines.append(f"| {label} | {side} | Rank | {rank} | — |")
            lines.append(f"| {label} | {side} | Time | {timed} | {changes} |")
    return "\n".join(lines)


def share_cutoff(training: list[dict]) -> Decimal:
    """Exact median of the recorded main shares on an even calibration group."""
    half = _half_size(training)
    shares = sorted(c["rows"]["main"]["duplicated_share"] for c in training)
    return (shares[half - 1] + shares[half]) / 2


def trim_indices(cubes: list[dict], cutoff: Decimal) -> tuple[int, ...]:
    """Each decision needs only the current job's untrimmed duplicate share."""
    return tuple(
        i
        for i, c in enumerate(cubes)
        if c["rows"]["main"]["duplicated_share"] >= cutoff
    )


class _CutoffResult(NamedTuple):
    selected: _Batch
    total: _Batch
    margin: tuple[Decimal, Decimal]
    share: str
    tests: tuple[str, str, str, str]


def _cutoff_result(
    cubes: list[dict], indices: tuple[int, ...], tol: int, arm: str
) -> _CutoffResult:
    total = _batch(cubes)
    radius = Decimal("0.05") * len(cubes)
    if total.whole <= 0 or total.trim <= radius:
        raise ValueError("expected positive full-group crossing gain and trim time")
    selected = _batch([cubes[i] for i in indices])
    skipped = [c for i, c in enumerate(cubes) if i not in indices]
    initial = sum((_stage_times(c)[0] for c in skipped), Decimal(0))
    low, high = _overhead(initial, len(skipped), skipped)
    a, b = _partition_gain(_penalized_gains(cubes, tol, arm), indices)

    # Evaluate the four tests before rounding shares for the report.
    gap = 2 * selected.trim - total.trim
    tests = (
        "pass" if gap <= -radius else "fail" if gap > radius else "?",
        "pass" if 2 * selected.whole >= total.whole else "fail",
        "pass" if a[0] >= b[1] else "fail" if a[1] < b[0] else "?",
        "pass" if selected.switches <= 0 else "fail",
    )
    return _CutoffResult(selected, total, (-high, -low), _gain_share(a, b), tests)


def _merge_change(cube: dict, tol: int) -> int:
    scores = _matched_scores(cube["rows"], tol)
    before, after = (scores[arm]["merges"] for arm in ("main", "line"))
    if any(type(n) is not int or n < 0 for n in (before, after)):
        raise ValueError("invalid merge count")
    return after - before


def merge_budget_summary(cubes: list[dict], tol: int, arm: str) -> str:
    """Apply aggregate and per-job restrictions to the same quality choices."""
    changes = [_merge_change(c, tol) for c in cubes]
    switches = [_batch([c]).switches for c in cubes]
    base: list[_CutoffResult] = []
    pooled: list[_CutoffResult] = []
    local: list[_CutoffResult] = []
    for size in range(len(cubes) + 1):
        for indices in combinations(range(len(cubes)), size):
            result = _cutoff_result(cubes, indices, tol, arm)
            if "fail" in result.tests[1:]:
                continue
            base.append(result)
            if sum(changes[i] for i in indices) > 0:
                continue
            pooled.append(result)
            if all(changes[i] <= 0 and switches[i] <= 0 for i in indices):
                local.append(result)

    def summary(choices: list[_CutoffResult]) -> str:
        definite = [r.selected.trim for r in choices if "?" not in r.tests[1:]]
        minimum = f"{min(definite):.1f}" if definite else "—"
        within = sum("?" not in r.tests and "fail" not in r.tests for r in choices)
        possible = sum("fail" not in r.tests for r in choices)
        return (
            f"{len(definite)} / {len(choices) - len(definite)}, "
            f"{within} / {possible - within}, {minimum}"
        )

    return " | ".join(summary(group) for group in (base, pooled, local))


def merge_budget_table() -> str:
    lines = [
        "| Scrolls, size | Tolerance | ERL arm | Original | Pooled merges | Per job |",
        "|---|---:|---|---:|---:|---:|",
    ]
    for label, cubes in _checked_groups():
        for tol in (4, 2):
            for arm in ("line", "gate"):
                row = merge_budget_summary(cubes, tol, arm)
                lines.append(f"| {label} | {tol} | {arm} | {row} |")
    return "\n".join(lines)


def cutoff_sweep(cubes: list[dict], tol: int, arm: str) -> tuple[int, int, int]:
    """Count distinct choices, definite passes and further possible passes."""
    # Each observed share adds its entire tie group. Include skipping all.
    shares = {c["rows"]["main"]["duplicated_share"] for c in cubes}
    selections = [()] + [trim_indices(cubes, x) for x in sorted(shares)]
    definite = possible = 0
    for indices in selections:
        tests = _cutoff_result(cubes, indices, tol, arm).tests
        if "fail" not in tests:
            if "?" in tests:
                possible += 1
            else:
                definite += 1
    return len(selections), definite, possible


def cutoff_table() -> str:
    jobs = [
        "| Scrolls, size | Cutoff | Rule | Jobs | Trim s | Whole gain | Switch change | Margin s |",
        "|---|---:|---|---:|---:|---:|---:|---:|",
    ]
    scores = [
        "| Scrolls, size | Tolerance | ERL arm | High share of ERL gain | High tests | Low share of ERL gain | Low tests | Choices / pass / possible only |",
        "|---|---:|---|---:|---|---:|---|---:|",
    ]
    groups = dict(_checked_groups())
    for label, cubes in groups.items():
        source = "1 and 5, 512³" if label == "3, 512³" else "3, 512³"
        cutoff = share_cutoff(groups[source])
        high = trim_indices(cubes, cutoff)
        low = tuple(i for i in range(len(cubes)) if i not in high)
        for rule, indices in (("High", high), ("Low", low)):
            result = _cutoff_result(cubes, indices, 4, "line")
            a, total = result.selected, result.total
            jobs.append(
                f"| {label} | {cutoff:.5f} | {rule} | {len(indices)}/{len(cubes)} | "
                f"{a.trim:.1f} / {total.trim:.1f} | {a.whole} / {total.whole} | "
                f"{a.switches:+} | {_interval(result.margin)} |"
            )
        for tol in (4, 2):
            for arm in ("line", "gate"):
                row = f"| {label} | {tol} | {arm} |"
                for indices in (high, low):
                    result = _cutoff_result(cubes, indices, tol, arm)
                    row += f" {result.share} | {' '.join(result.tests)} |"
                sweep = " / ".join(map(str, cutoff_sweep(cubes, tol, arm)))
                scores.append(f"{row} {sweep} |")
    return "\n".join(jobs) + "\n\n" + "\n".join(scores)


if __name__ == "__main__":
    print(
        table(),
        stage_table(),
        priority_table(),
        scroll3_trim_table(),
        budget_erl_table(),
        refit_table(),
        retention_table(),
        discard_table(),
        repeat_table(),
        cutoff_table(),
        merge_budget_table(),
        table(losses=True),
        transition_table(),
        coverage_table(),
        split_table(),
        voxel_table(),
        turnover_table(),
        penalty_table(),
        sep="\n\n",
    )
