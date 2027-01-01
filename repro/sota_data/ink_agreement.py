"""Compare the location, direction and magnitude of two ink prediction changes."""

from collections.abc import Iterable, Iterator
from itertools import combinations
from typing import NamedTuple

import numpy as np


class ChangeAgreement(NamedTuple):
    """Scored pixels, integer scale and scaled absolute change sums in byte levels."""

    count: int
    scale: int
    first: int
    second: int
    shared: int

    @property
    def fraction(self) -> float | None:
        """Shared change divided by the mean absolute change across checkpoints."""
        total = self.first + self.second
        return 2 * self.shared / total if total else None

    @property
    def shared_mean(self) -> float | None:
        """Mean shared change per scored pixel, including disagreements as zeros."""
        return self.shared / (self.scale * self.count) if self.count else None


def _check_pair(before: np.ndarray, after: np.ndarray) -> None:
    for maps in (before, after):
        if (
            not isinstance(maps, np.ndarray)
            or np.ma.isMaskedArray(maps)
            or maps.dtype != np.uint8
            or maps.ndim != 3
            or maps.shape[0] != 2
            or not maps.size
        ):
            raise ValueError("expected two nonempty unmasked 2D byte maps")
    if before.shape != after.shape:
        raise ValueError("prediction shapes differ")


def _check_mask(mask: np.ndarray, shape: tuple[int, ...]) -> None:
    if (
        not isinstance(mask, np.ndarray)
        or np.ma.isMaskedArray(mask)
        or mask.dtype != np.bool_
        or mask.shape != shape
    ):
        raise ValueError("expected one aligned unmasked boolean mask")


def _shared_change(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Median of zero and the two signed changes, without float conversion."""
    return np.maximum(np.minimum(a, b), 0) + np.minimum(np.maximum(a, b), 0)


def change_agreement(
    before: np.ndarray,
    after: np.ndarray,
    *,
    known: np.ndarray | None = None,
    center: bool = False,
) -> ChangeAgreement:
    """Credit the smaller change where both checkpoints move in the same direction.

    Supply aligned uint8 arrays in (checkpoint, y, x) order. With center=True,
    subtract each change map's full spatial mean before applying the common
    YX mask. For a spatial control shift the second checkpoint's before and
    after maps together, leaving the mask fixed.
    """
    _check_pair(before, after)
    if not isinstance(center, bool):
        raise ValueError("center must be boolean")
    if known is not None:
        _check_mask(known, before.shape[1:])

    # Scale by the pixel count to center without rounding fractional means.
    pixels = before[0].size
    scale = pixels if center else 1
    if 510 * pixels * scale > np.iinfo(np.int64).max:
        raise ValueError("image too large for exact change sums")
    delta = after.astype(np.int64) - before
    if center:
        delta = delta * scale - delta.sum(axis=(1, 2), keepdims=True)
    a, b = delta if known is None else delta[:, known]
    first, second = np.abs(a), np.abs(b)
    shared = np.abs(_shared_change(a, b))
    return ChangeAgreement(
        a.size, scale, int(first.sum()), int(second.sum()), int(shared.sum())
    )


class InkContrast(NamedTuple):
    """Signed shared changes and cell counts for each known class."""

    ink_sum: int
    ink_count: int
    bare_sum: int
    bare_count: int

    @property
    def difference(self) -> float | None:
        """Mean shared change on ink minus that on bare papyrus in byte levels."""
        if not self.ink_count or not self.bare_count:
            return None
        return (self.ink_sum * self.bare_count - self.bare_sum * self.ink_count) / (
            self.ink_count * self.bare_count
        )


def shared_ink_contrast(
    before: np.ndarray, after: np.ndarray, *, ink: np.ndarray, known: np.ndarray
) -> InkContrast:
    """Measure whether the common part of two changes increases ink contrast.

    Use the same (checkpoint, y, x) byte maps as change_agreement. Higher
    values indicate ink. Both boolean masks are YX. Ignore labels outside
    known support and count disagreements as zero within their class.
    """
    _check_pair(before, after)
    _check_mask(ink, before.shape[1:])
    _check_mask(known, before.shape[1:])
    a, b = after.astype(np.int16) - before
    shared = _shared_change(a, b)
    on_ink = shared[known & ink]
    on_bare = shared[known & ~ink]
    return InkContrast(
        int(on_ink.sum(dtype=np.int64)),
        on_ink.size,
        int(on_bare.sum(dtype=np.int64)),
        on_bare.size,
    )


class InkRankChanges(NamedTuple):
    """Counts of known ink–bare pairs and movements in their AUC credit."""

    pairs: int
    gains: int
    losses: int
    half_gains: int
    half_losses: int

    @property
    def net(self) -> float | None:
        """AUC after minus AUC before."""
        if not self.pairs:
            return None
        return (2 * (self.gains - self.losses) + self.half_gains - self.half_losses) / (
            2 * self.pairs
        )

    @property
    def gross(self) -> float | None:
        """Mean absolute movement in credit before any cancellation."""
        if not self.pairs:
            return None
        return (2 * (self.gains + self.losses) + self.half_gains + self.half_losses) / (
            2 * self.pairs
        )


def _check_byte_map(image: np.ndarray) -> None:
    if (
        not isinstance(image, np.ndarray)
        or np.ma.isMaskedArray(image)
        or image.dtype != np.uint8
        or image.ndim != 2
        or not image.size
    ):
        raise ValueError("expected a nonempty unmasked 2D byte map")


def _check_labeled_maps(
    before: np.ndarray, after: np.ndarray, ink: np.ndarray, known: np.ndarray
) -> None:
    _check_byte_map(before)
    _check_byte_map(after)
    if before.shape != after.shape:
        raise ValueError("prediction shapes differ")
    _check_mask(ink, before.shape)
    _check_mask(known, before.shape)


def ink_rank_changes(
    before: np.ndarray, after: np.ndarray, *, ink: np.ndarray, known: np.ndarray
) -> InkRankChanges:
    """Count ranking changes for a single checkpoint on aligned 2D byte maps.

    Higher values predict ink. A strict reversal moves one unit of credit.
    Moving into or out of a tie moves half a unit. Unchanged pairs stay
    in the denominator. No pair matrix is materialized.
    """
    _check_labeled_maps(before, after, ink, known)

    def histogram(mask: np.ndarray) -> np.ndarray:
        index = before[mask].astype(np.int64) * 256 + after[mask]
        return np.bincount(index, minlength=256**2).reshape(256, 256)

    positive = histogram(known & ink)
    negative = histogram(known & ~ink)
    pairs = int(positive.sum()) * int(negative.sum())
    if pairs > np.iinfo(np.int64).max:
        raise ValueError("too many pairs for exact rank counts")

    def improvements(pos: np.ndarray, neg: np.ndarray) -> tuple[int, int]:
        # For ink scores (i, j), count bare scores strictly above i
        # before and strictly below j after. The two adjacent edges
        # of this rectangle have one tie. Exclude the double tie.
        totals = np.zeros((257, 257), dtype=np.int64)
        totals[:-1, 1:] = neg[::-1].cumsum(axis=0, dtype=np.int64)[::-1].cumsum(axis=1)
        strict = totals[1:, :-1]
        from_tie = totals[:-1, :-1] - strict
        to_tie = totals[1:, 1:] - strict
        return int((pos * strict).sum()), int((pos * (from_tie + to_tie)).sum())

    gains, half_gains = improvements(positive, negative)
    losses, half_losses = improvements(positive.T, negative.T)
    return InkRankChanges(pairs, gains, losses, half_gains, half_losses)


def _offset_centers(
    known: np.ndarray, support: np.ndarray, radius: int
) -> tuple[tuple[slice, slice], np.ndarray]:
    """Fix label centers before scoring either ranks or calls at any offset."""
    _check_mask(support, known.shape)
    if type(radius) is not int or radius < 0 or 2 * radius >= min(known.shape):
        raise ValueError("expected an integer radius leaving a complete window")

    width = 2 * radius + 1
    windows = np.lib.stride_tricks.sliding_window_view(support, (width, width))
    h, w = windows.shape[:2]
    center = (slice(radius, radius + h), slice(radius, radius + w))
    return center, known[center] & windows.all(axis=(-2, -1))


def ink_call_offsets(
    calls: np.ndarray,
    *,
    ink: np.ndarray,
    known: np.ndarray,
    support: np.ndarray,
    radius: int,
) -> dict[tuple[int, int], np.ndarray]:
    """Count binary decisions at the same supported centers as ink_rank_offsets.

    For each (dy, dx), index the 2 x 2 x 2 counts by true class (0 bare,
    1 ink), call at the center and call at (y + dy, x + dx). Use the
    full boolean prediction. A neighbor needs support but no label.
    Missing classes have zero counts at all offsets.
    """
    if not isinstance(calls, np.ndarray) or calls.ndim != 2 or not calls.size:
        raise ValueError("expected a nonempty 2D region")
    for mask in (calls, ink, known):
        _check_mask(mask, calls.shape)
    center, keep = _offset_centers(known, support, radius)
    h, w = keep.shape
    base = 4 * ink[center][keep] + 2 * calls[center][keep]
    result = {}
    for y in range(2 * radius + 1):
        for x in range(2 * radius + 1):
            codes = base + calls[y : y + h, x : x + w][keep]
            result[y - radius, x - radius] = np.bincount(codes, minlength=8).reshape(
                2, 2, 2
            )
    return result


def ink_rank_offsets(
    before: np.ndarray,
    after: np.ndarray,
    *,
    ink: np.ndarray,
    known: np.ndarray,
    support: np.ndarray,
    radius: int,
) -> dict[tuple[int, int], InkRankChanges]:
    """Compare AUC changes at every integer offset in a square around zero.

    At (dy, dx) both maps are sampled at (y + dy, x + dx) for label (y, x).
    Keep only known centers with supported predictions at *every* offset.
    Neighbors need valid input support but need not have a class label.
    """
    _check_labeled_maps(before, after, ink, known)
    center, keep = _offset_centers(known, support, radius)
    h, w = keep.shape
    width = 2 * radius + 1
    return {
        (y - radius, x - radius): ink_rank_changes(
            before[y : y + h, x : x + w],
            after[y : y + h, x : x + w],
            ink=ink[center],
            known=keep,
        )
        for y in range(width)
        for x in range(width)
    }


class InkLossBounds(NamedTuple):
    """After minus before, averaged over checkpoints, then positions."""

    lower: float
    upper: float
    known_change: float | None


def ink_loss_bounds(
    before: np.ndarray, after: np.ndarray, *, ink: np.ndarray, known: np.ndarray
) -> InkLossBounds:
    """Bound the mean Brier score change over binary fills of missing labels.

    Use two aligned (checkpoint, y, x) uint8 stacks on the same fixed
    population. Each byte represents a probability scaled by 255. For
    classification error, first encode hard decisions as 0 or 255.
    Supply boolean YX masks. Unknown positions stay in the denominator
    and have one shared label across both runs and both checkpoints.
    known_change uses only known positions and is undefined without them.
    """
    _check_pair(before, after)
    _check_mask(ink, before.shape[1:])
    _check_mask(known, before.shape[1:])

    # For one checkpoint the change at label t is (a-b)(a+b-510t)
    # in squared byte units. Sum before taking extrema so that opposite
    # changes cannot assign conflicting labels at the same position.
    a, b = after.astype(np.int32), before.astype(np.int32)
    delta = a - b
    bare = (delta * (a + b)).sum(axis=0, dtype=np.int32)
    marked = bare - 510 * delta.sum(axis=0, dtype=np.int32)
    observed = int(np.where(ink, marked, bare)[known].sum(dtype=np.int64))
    if_bare, if_ink = bare[~known], marked[~known]
    scale = 2 * 255**2
    total = scale * known.size
    count = int(np.count_nonzero(known))
    return InkLossBounds(
        (observed + int(np.minimum(if_bare, if_ink).sum(dtype=np.int64))) / total,
        (observed + int(np.maximum(if_bare, if_ink).sum(dtype=np.int64))) / total,
        observed / (scale * count) if count else None,
    )


class InkLossComponents(NamedTuple):
    """Additive contributions to the known-cell Brier change."""

    mean_offset: float
    spread: float
    alignment: float


def ink_loss_components(
    before: np.ndarray, after: np.ndarray, *, ink: np.ndarray, known: np.ndarray
) -> InkLossComponents | None:
    """Split one checkpoint's Brier change (after minus before) on known cells.

    Use aligned 2D uint8 predictions scaled by 255 and boolean label and
    support masks. Return changes in squared mean residual, prediction
    variance and minus twice prediction-label covariance. The last two
    sum to the change in residual variance because labels are fixed.
    Use population moments. Return None if no labels are known.
    """
    _check_labeled_maps(before, after, ink, known)
    labels = ink[known]
    n = labels.size
    if not n:
        return None

    # Express labels in byte units. Use Python integers for products
    # of sums, which can overflow int64 on large maps.
    target = 255 * int(np.count_nonzero(labels))
    a = after[known].astype(np.int32)
    b = before[known].astype(np.int32)
    sa, sb = int(a.sum(dtype=np.int64)), int(b.sum(dtype=np.int64))
    delta = a - b
    squares = int((delta * (a + b)).sum(dtype=np.int64))
    cross = 255 * int(delta[labels].sum(dtype=np.int64))
    scale = (255 * n) ** 2
    return InkLossComponents(
        ((sa - target) ** 2 - (sb - target) ** 2) / scale,
        (n * squares - (sa**2 - sb**2)) / scale,
        -2 * (n * cross - (sa - sb) * target) / scale,
    )


class InkDetailLoss(NamedTuple):
    """Pixel Brier changes on fully labeled 4×4 cells."""

    cells: int
    mean_change: float
    detail_change: float
    vs_rotated: float


def ink_detail_loss(
    coarse: np.ndarray, native: np.ndarray, *, ink: np.ndarray, known: np.ndarray
) -> InkDetailLoss | None:
    """Split native minus coarse error at the native mean of each cell.

    Supply aligned 2D uint8 predictions at levels 2 and 0, and native
    boolean labels and support. Exclude entire cells with any unknown
    pixel. Return None if no cells remain. The mean and detail changes
    add to the total change. The separate rotation control compares native
    with the same predictions turned 180 degrees inside each cell.
    Negative changes favor the new prediction.
    """
    _check_byte_map(coarse)
    _check_byte_map(native)
    h, w = coarse.shape
    if native.shape != (4 * h, 4 * w):
        raise ValueError("expected one 4x4 native footprint per coarse pixel")
    _check_mask(ink, native.shape)
    _check_mask(known, native.shape)

    def blocks(a: np.ndarray) -> np.ndarray:
        return a.reshape(h, 4, w, 4).swapaxes(1, 2)

    use = blocks(known).all(axis=(2, 3))
    cells = int(np.count_nonzero(use))
    if not cells:
        return None

    # Units of 1/(16*255) represent the pooled score without rounding.
    # The largest squared residual fits int32. Accumulate in int64.
    target = blocks(ink)[use].astype(np.int32) * (16 * 255)
    values = blocks(native)[use].astype(np.int32)

    def loss(scores: np.ndarray) -> int:
        return int(((scores - target) ** 2).sum(dtype=np.int64))

    before = loss(coarse[use, None, None].astype(np.int32) * 16)
    pooled = loss(values.sum(axis=(1, 2), keepdims=True, dtype=np.int32))
    after = loss(values * 16)
    rotated = loss(values[:, ::-1, ::-1] * 16)
    scale = cells * 16 * (16 * 255) ** 2
    return InkDetailLoss(
        cells,
        (pooled - before) / scale,
        (after - pooled) / scale,
        (after - rotated) / scale,
    )


def _check_region_scores(scores: np.ndarray) -> None:
    if (
        not isinstance(scores, np.ndarray)
        or np.ma.isMaskedArray(scores)
        or scores.dtype != np.uint8
        or scores.ndim != 3
        or scores.shape[0] < 2
        or not scores.size
    ):
        raise ValueError("expected at least two nonempty unmasked 2D byte maps")


def _training_counts(scores: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Pool byte histograms, leaving out each region in turn."""
    hist = np.stack(
        [
            np.bincount(image[keep], minlength=256)
            for image, keep in zip(scores, mask, strict=True)
        ]
    )
    return hist.sum(axis=0, dtype=np.int64) - hist


def held_out_ink_thresholds(
    scores: np.ndarray, *, ink: np.ndarray, known: np.ndarray
) -> tuple[int | None, ...]:
    """Choose a byte cutoff for each region using only the other regions.

    Stack disjoint, aligned regions as (region, y, x). Pool known cells,
    maximizing ink F1 with scores >= cutoff counted as ink. Prefer the
    highest tied cutoff. Return None for a fold missing either training
    class. Separate checkpoints and input versions before selection.
    """
    _check_region_scores(scores)
    _check_mask(ink, scores.shape)
    _check_mask(known, scores.shape)

    cutoffs: list[int | None] = []
    for positives, negatives in zip(
        _training_counts(scores, known & ink),
        _training_counts(scores, known & ~ink),
        strict=True,
    ):
        n = int(positives.sum())
        if not n or not negatives.any():
            cutoffs.append(None)
            continue
        # Sweep down to include whole ties. Compare TP / (actual + predicted)
        # using Python integers so even large cross products stay exact.
        best_tp, best_total, cutoff = 0, 1, 255
        tp = predicted = 0
        for t in range(255, -1, -1):
            tp += int(positives[t])
            predicted += int(positives[t]) + int(negatives[t])
            if tp * best_total > best_tp * (n + predicted):
                best_tp, best_total, cutoff = tp, n + predicted, t
        cutoffs.append(cutoff)
    return tuple(cutoffs)


def _check_percent(value: int) -> None:
    if type(value) is not int or not 0 <= value <= 100:
        raise ValueError("expected an integer percentage from 0 to 100")


def _background_cutoff(counts: np.ndarray, max_fp_percent: int) -> int | None:
    total = int(counts.sum())
    if not total:
        return None
    # Exclude enough of the lowest scores to stay within the budget.
    # Taking the whole last bin keeps tied bytes together.
    required = total - total * max_fp_percent // 100
    return int(np.searchsorted(counts.cumsum(), required)) + 1 if required else 0


def held_out_background_thresholds(
    scores: np.ndarray, *, bare: np.ndarray, max_fp_percent: int
) -> tuple[int | None, ...]:
    """Find the lowest cutoff meeting a false positive limit on other regions.

    Stack disjoint byte maps as (region, y, x). Mark only known bare cells
    in bare. Pool those cells outside each test region and call scores at
    or above the cutoff ink. A cutoff of 256 calls nothing ink. None means
    there were no training negatives. Test rates can exceed the limit.
    """
    _check_percent(max_fp_percent)
    _check_region_scores(scores)
    _check_mask(bare, scores.shape)
    return tuple(
        _background_cutoff(counts, max_fp_percent)
        for counts in _training_counts(scores, bare)
    )


class InkCutoffLimits(NamedTuple):
    """Inclusive bounds. No cutoff works if the minimum exceeds the maximum."""

    min_for_fp: int
    max_for_recall: int


def ink_cutoff_limits(
    scores: np.ndarray,
    *,
    ink: np.ndarray,
    known: np.ndarray,
    max_fp_percent: int,
    min_recall_percent: int,
) -> InkCutoffLimits | None:
    """Check whether any byte cutoff meets both targets on one labeled map.

    This uses the map's own labels for retrospective diagnosis only.
    Call scores at or above the cutoff ink. Cutoff 256 calls nothing ink.
    Return None if either class is missing among known cells.
    """
    _check_percent(max_fp_percent)
    _check_percent(min_recall_percent)
    _check_byte_map(scores)
    _check_mask(ink, scores.shape)
    _check_mask(known, scores.shape)
    negatives = np.bincount(scores[known & ~ink], minlength=256)
    low = _background_cutoff(negatives, max_fp_percent)
    positives = np.bincount(scores[known & ink], minlength=256)
    total = int(positives.sum())
    if low is None or not total:
        return None
    # Count down from 255 until the required number of ink cells is included.
    required = (total * min_recall_percent + 99) // 100
    high = (
        255 - int(np.searchsorted(positives[::-1].cumsum(), required))
        if required
        else 256
    )
    return InkCutoffLimits(low, high)


def _joint_histogram(
    first: np.ndarray, second: np.ndarray, keep: np.ndarray
) -> np.ndarray:
    pairs = first[keep].astype(np.uint16) * 256 + second[keep]
    return np.bincount(pairs, minlength=256**2).reshape(256, 256)


def _joint_counts(histogram: np.ndarray) -> np.ndarray:
    # Reverse cumulative counts include all ties on both axes. The
    # last row and column represent the reject-all cutoff.
    counts = np.zeros((257, 257), dtype=np.int64)
    counts[:256, :256] = histogram
    for axis in (0, 1):
        reverse = np.flip(counts, axis=axis)
        np.cumsum(reverse, axis=axis, out=reverse)
    return counts


def joint_cutoff_mask(
    first: np.ndarray,
    second: np.ndarray,
    *,
    ink: np.ndarray,
    known: np.ndarray,
    max_fp_percent: int,
    min_recall_percent: int,
) -> np.ndarray | None:
    """Return the feasible cutoff pairs on one region's own labels.

    Entry [u, v] tests the call (first >= u) & (second >= v) against
    both targets on known cells. The first row and column test each
    checkpoint alone. Cutoff 256 rejects all. Return None if either
    class is missing. This retrospective check cannot estimate transfer.
    """
    _check_percent(max_fp_percent)
    _check_percent(min_recall_percent)
    _check_labeled_maps(first, second, ink, known)
    targets = _joint_region_targets(
        first, second, ink, known, max_fp_percent, min_recall_percent
    )
    return None if targets is None else targets[1]


def _joint_region_targets(
    first: np.ndarray,
    second: np.ndarray,
    ink: np.ndarray,
    known: np.ndarray,
    max_fp_percent: int,
    min_recall_percent: int,
    *,
    same_cells_retry: tuple[np.ndarray, np.ndarray] | None = None,
) -> tuple[np.ndarray, np.ndarray] | None:
    bare = known & ~ink
    fp = _joint_counts(_joint_histogram(first, second, bare))
    if same_cells_retry is not None:
        # At fixed cutoffs the per-checkpoint minima call exactly the
        # intersection. Charge only additional bare calls from the retry.
        other_first, other_second = same_cells_retry
        first = np.minimum(first, other_first)
        second = np.minimum(second, other_second)
        retry_fp = _joint_counts(_joint_histogram(other_first, other_second, bare))
        shared_fp = _joint_counts(_joint_histogram(first, second, bare))
        fp += retry_fp - shared_fp
    tp = _joint_counts(_joint_histogram(first, second, known & ink))
    if not fp[0, 0] or not tp[0, 0]:
        return None
    allowed = int(fp[0, 0]) * max_fp_percent // 100
    required = (int(tp[0, 0]) * min_recall_percent + 99) // 100
    over = fp > allowed
    return over, ~over & (tp >= required)


def retuned_ink_feasible(
    first: np.ndarray,
    second: np.ndarray,
    *,
    retry: tuple[np.ndarray, np.ndarray],
    ink: np.ndarray,
    known: np.ndarray,
    max_fp_percent: int,
    min_recall_percent: int,
    single_only: bool = False,
) -> bool | None:
    """Can independent cutoff pairs meet the same-cell targets in one region?

    Count only shared ink hits and charge the union of bare errors.
    With single_only each input may use either checkpoint alone. Return
    None for missing class support. This bound uses the region's labels.
    """
    if type(single_only) is not bool:
        raise ValueError("single_only must be a boolean")
    if not isinstance(retry, tuple) or len(retry) != 2:
        raise ValueError("expected two retry prediction maps")

    # Each input must at least meet the targets alone. Enumerate the
    # smaller candidate set and test the other grid with cumulative counts.
    candidates = []
    for a, b in ((first, second), retry):
        valid = joint_cutoff_mask(
            a,
            b,
            ink=ink,
            known=known,
            max_fp_percent=max_fp_percent,
            min_recall_percent=min_recall_percent,
        )
        if valid is None:
            # Validate the other input even when labels lack a class.
            _check_labeled_maps(*retry, ink, known)
            return None
        if single_only:
            valid[1:, 1:] = False
        candidates.append((valid, a, b))
    (pairs, x, y), (other, u, v) = sorted(
        candidates, key=lambda item: np.count_nonzero(item[0])
    )
    bare = known & ~ink
    positive = known & ink
    limit = int(bare.sum()) * max_fp_percent // 100
    required = (int(positive.sum()) * min_recall_percent + 99) // 100
    if not required:
        return True  # Both can reject all.

    # Every nonempty call set can tighten each active cutoff to an
    # observed score. Preserve zero for the unused checkpoint on each axis.
    rows = np.unique(np.append(x[known], 0))
    cols = np.unique(np.append(y[known], 0))
    for i, j in np.argwhere(pairs[np.ix_(rows, cols)]):
        called = (x >= rows[i]) & (y >= cols[j])
        remaining = limit - np.count_nonzero(called & bare)
        extra = _joint_counts(_joint_histogram(u, v, bare & ~called))
        eligible = other & (extra <= remaining)
        if eligible.any():
            shared = _joint_counts(_joint_histogram(u, v, positive & called))
            if (shared[eligible] >= required).any():
                return True
    return False


def joint_cutoff_tradeoff(
    first: np.ndarray,
    second: np.ndarray,
    *,
    ink: np.ndarray,
    known: np.ndarray,
    max_fp_percent: int,
    min_recall_percent: int,
    single_only: bool = False,
    retry: tuple[np.ndarray, np.ndarray] | None = None,
    same_cells: bool = False,
) -> np.ndarray | None:
    """Count shared cutoff pairs by regional cap violations and successes.

    Supply aligned stacks (region, y, x) for disjoint regions. Entry [v, s]
    counts pairs exceeding the bare false positive cap in exactly v regions
    and meeting both targets in exactly s. A region below the recall floor
    but within the cap contributes to neither count. Sum rows through v
    to allow up to v violations. This bound uses the scored labels.

    For a retry, supply two aligned stacks in the same checkpoint order.
    Apply the same cutoffs to both inputs. A region must pass on both
    to count as a success. Count it once if either exceeds the cap.

    With same_cells=True, require a retry and use stricter cell counts.
    Only ink called on both inputs contributes to recall. A bare cell
    called on either input counts once against the false positive cap.

    Include 0 and 256 on both axes. With single_only, require at least one
    cutoff zero. Return None if any region lacks a known class.
    """
    if type(single_only) is not bool:
        raise ValueError("single_only must be a boolean")
    if type(same_cells) is not bool:
        raise ValueError("same_cells must be a boolean")
    if same_cells and retry is None:
        raise ValueError("same_cells requires retry predictions")
    _check_percent(max_fp_percent)
    _check_percent(min_recall_percent)
    _check_region_scores(first)
    _check_region_scores(second)
    if first.shape != second.shape:
        raise ValueError("prediction shapes differ")
    if retry is not None:
        if not isinstance(retry, tuple) or len(retry) != 2:
            raise ValueError("expected two retry prediction stacks")
        for scores in retry:
            _check_region_scores(scores)
            if scores.shape != first.shape:
                raise ValueError("retry prediction shapes differ")
    _check_mask(ink, first.shape)
    _check_mask(known, first.shape)

    violations = np.zeros((257, 257), dtype=np.intp)
    successes = np.zeros_like(violations)
    for i in range(len(first)):
        other_maps = (retry[0][i], retry[1][i]) if retry is not None else None
        targets = _joint_region_targets(
            first[i],
            second[i],
            ink[i],
            known[i],
            max_fp_percent,
            min_recall_percent,
            same_cells_retry=other_maps if same_cells else None,
        )
        if targets is None:
            return None
        over, passed = targets
        if other_maps is not None and not same_cells:
            other = _joint_region_targets(
                *other_maps,
                ink[i],
                known[i],
                max_fp_percent,
                min_recall_percent,
            )
            # Class support depends only on the shared labels and mask.
            assert other is not None
            over |= other[0]
            passed &= other[1]
        violations += over
        successes += passed

    if single_only:
        # The two axes share (0, 0).
        violations = np.concatenate((violations[0], violations[1:, 0]))
        successes = np.concatenate((successes[0], successes[1:, 0]))
    counts = np.zeros((len(first) + 1, len(first) + 1), dtype=np.int64)
    np.add.at(counts, (violations, successes), 1)
    return counts


def held_out_joint_thresholds(
    first: np.ndarray,
    second: np.ndarray,
    *,
    ink: np.ndarray,
    known: np.ndarray,
    max_fp_percent: int,
    single_only: bool = False,
    min_regional_recall_percent: int | None = None,
    per_region_fp: bool = False,
) -> tuple[tuple[int, int] | None, ...]:
    """Fit two inclusive cutoffs for calling ink only when both scores pass.

    Supply two aligned byte stacks (region, y, x) with disjoint regions.
    For each omitted region, maximize ink hits on the remaining known
    cells under their pooled bare-cell false positive limit. Prefer fewer
    false positives, then higher first and second cutoffs in that order.
    Zero admits all scores and 256 admits none. Return None if either
    training class is missing. Held-out rates can exceed the limit.

    With per_region_fp, require the same cutoffs to meet the limit in
    every training region. Return None if any lacks known bare cells.

    With min_regional_recall_percent, among eligible pairs first
    maximize the number of training regions meeting both that recall
    floor and the false positive limit individually. Break ties by the
    pooled rule above. Return None if any training region lacks a class.

    For a matched comparison, single_only restricts the search to
    (x, 0) or (0, y). Select the checkpoint and cutoff together using
    the same training labels, budget, objective and tie breaks.
    """
    return tuple(
        cut
        for _, cut in _joint_folds(
            first,
            second,
            ink=ink,
            known=known,
            max_fp_percent=max_fp_percent,
            held_out=1,
            single_only=single_only,
            min_regional_recall_percent=min_regional_recall_percent,
            per_region_fp=per_region_fp,
        )
    )


def leave_two_out_joint_thresholds(
    first: np.ndarray,
    second: np.ndarray,
    *,
    ink: np.ndarray,
    known: np.ndarray,
    max_fp_percent: int,
) -> dict[tuple[int, int], tuple[int, int] | None]:
    """Refit pooled joint cutoffs after removing one more region.

    For disjoint regions i < j, use result[i, j] to score i after deleting
    j, or vice versa. Neither region supplies calibration labels. Use the
    pooled objective and tie breaks of held_out_joint_thresholds. A missing
    training class gives None even if both classes occur in the omitted pair.
    """
    return {
        (i, j): cut
        for (i, j), cut in _joint_folds(
            first,
            second,
            ink=ink,
            known=known,
            max_fp_percent=max_fp_percent,
            held_out=2,
        )
    }


def _joint_folds(
    first: np.ndarray,
    second: np.ndarray,
    *,
    ink: np.ndarray,
    known: np.ndarray,
    max_fp_percent: int,
    held_out: int,
    single_only: bool = False,
    min_regional_recall_percent: int | None = None,
    per_region_fp: bool = False,
) -> Iterator[tuple[tuple[int, ...], tuple[int, int] | None]]:
    if type(per_region_fp) is not bool:
        raise ValueError("per_region_fp must be a boolean")
    if type(single_only) is not bool:
        raise ValueError("single_only must be a boolean")
    if min_regional_recall_percent is not None:
        _check_percent(min_regional_recall_percent)
    _check_percent(max_fp_percent)
    _check_region_scores(first)
    _check_region_scores(second)
    if first.shape != second.shape:
        raise ValueError("prediction shapes differ")
    _check_mask(ink, first.shape)
    _check_mask(known, first.shape)

    if len(first) <= held_out:
        raise ValueError("leaving out a pair requires at least three regions")

    def histogram(i: int, positives: bool) -> np.ndarray:
        keep = known[i] & (ink[i] == positives)
        return _joint_histogram(first[i], second[i], keep)

    def regional_mask(i: int, recall: int) -> np.ndarray | None:
        return joint_cutoff_mask(
            first[i],
            second[i],
            ink=ink[i],
            known=known[i],
            max_fp_percent=max_fp_percent,
            min_recall_percent=recall,
        )

    def violations(bare: np.ndarray) -> np.ndarray:
        errors = _joint_counts(bare)
        n = int(errors[0, 0])
        # Without bare labels no cutoff can certify this region's rate.
        return errors > (n * max_fp_percent // 100 if n else -1)

    # Subtract one region at a time so the number of 256² grids stays bounded.
    total = np.zeros((2, 256, 256), dtype=np.int64)
    missing = 0
    if min_regional_recall_percent is not None:
        passes = np.zeros((257, 257), dtype=np.int64)
        for i in range(len(first)):
            mask = regional_mask(i, min_regional_recall_percent)
            if mask is None:
                missing += 1
            else:
                passes += mask
    if per_region_fp:
        failures = np.zeros((257, 257), dtype=np.int64)
    for i in range(len(first)):
        bare = histogram(i, False)
        if per_region_fp:
            failures += violations(bare)
        total[0] += bare
        total[1] += histogram(i, True)

    for fold in combinations(range(len(first)), held_out):
        counts = total.copy()
        if per_region_fp:
            remaining = failures.copy()
        for i in fold:
            bare = histogram(i, False)
            if per_region_fp:
                remaining -= violations(bare)
            counts[0] -= bare
            counts[1] -= histogram(i, True)
        fp, tp = map(_joint_counts, counts)
        if not fp[0, 0] or not tp[0, 0]:
            yield fold, None
            continue
        allowed = fp <= int(fp[0, 0]) * max_fp_percent // 100
        if per_region_fp:
            allowed &= remaining == 0
            if not allowed.any():
                yield fold, None
                continue
        if single_only:
            # The first row and column include both reject-all choices.
            allowed[1:, 1:] = False
        if min_regional_recall_percent is not None:
            training = passes.copy()
            missing_training = missing
            for i in fold:
                omitted = regional_mask(i, min_regional_recall_percent)
                if omitted is None:
                    missing_training -= 1
                else:
                    training -= omitted
            if missing_training:
                yield fold, None
                continue
            allowed &= training == training[allowed].max()
        best = allowed & (tp == tp[allowed].max())
        best &= fp == fp[best].min()
        # Last in row-major order maximizes the first cutoff, then the second.
        yield fold, divmod(int(np.flatnonzero(best)[-1]), 257)


def ink_call_patterns(
    before: np.ndarray,
    after: np.ndarray,
    *,
    before_cutoffs: tuple[int, int],
    after_cutoffs: tuple[int, int],
    mask: np.ndarray,
) -> np.ndarray:
    """Count paired binary decisions on selected cells of two checkpoint stacks.

    Each stack has shape (2, y, x). Both byte scores must meet their
    inclusive cutoffs. Zero accepts all and 256 rejects all for that map.
    Index the 2 × 2 × 2 × 2 result by four calls (0 absent, 1 present):
    original, maps changed alone, cutoffs changed alone, both changed.
    Use the same checkpoint order and a separate mask for each class.
    """
    _check_pair(before, after)
    _check_mask(mask, before.shape[1:])
    codes = np.zeros(mask.shape, dtype=np.uint8)
    for pair in (before_cutoffs, after_cutoffs):
        if (
            not isinstance(pair, tuple)
            or len(pair) != 2
            or any(type(c) is not int or not 0 <= c <= 256 for c in pair)
        ):
            raise ValueError("expected two integer cutoffs from 0 to 256")
        u, v = pair
        for maps in (before, after):
            # Store decisions from most to least significant bit in axis order.
            codes <<= 1
            codes |= (maps[0] >= u) & (maps[1] >= v)
    return np.bincount(codes[mask], minlength=16).reshape((2, 2, 2, 2))


def ink_removal_frontier(
    components: Iterable[tuple[int, int]],
) -> list[tuple[int, int]]:
    """Best (hits lost, false positives removed) pairs for whole detections.

    Supply the two known cell counts as nonnegative Python ints per
    disjoint component. Both columns strictly increase. The last pair
    within a hit budget maximizes removals, then minimizes hit loss.
    This label-informed bound is for retrospective evaluation only.
    """
    frontier = [(0, 0)]
    for hits, false in components:
        if any(type(n) is not int or n < 0 for n in (hits, false)):
            raise ValueError("expected nonnegative integer cell counts")
        if not false:
            continue

        # Extend only the previous states, so each detection is used once.
        best = dict(frontier)
        for lost, removed in frontier:
            cost = lost + hits
            best[cost] = max(best.get(cost, 0), removed + false)

        # A cheaper state with equal or greater removals stays at least
        # as good under every possible choice of the remaining detections.
        frontier = []
        for cost, gain in sorted(best.items()):
            if not frontier or gain > frontier[-1][1]:
                frontier.append((cost, gain))
    return frontier


class InkEdgeMatches(NamedTuple):
    """False calls beside a miss and the maximum number of disjoint pairs."""

    adjacent: int
    matched: int


def ink_shift_counts(
    calls: np.ndarray, *, ink: np.ndarray, known: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Count ink hits and bare false positives at every circular displacement.

    Each returned grid at [dy, dx] scores np.roll(calls, (dy, dx), (0, 1))
    against the same known labels. Pass a full 2D boolean prediction before
    masking unknown cells. An absent class gives zero counts for that class.
    """
    if not isinstance(calls, np.ndarray) or calls.ndim != 2 or not calls.size:
        raise ValueError("expected a nonempty 2D region")
    for mask in (calls, ink, known):
        _check_mask(mask, calls.shape)

    # Circular cross-correlation counts all overlaps without a shifted
    # copy per displacement. Conjugate the map that moves.
    moving = np.fft.rfft2(calls).conj()

    def overlaps(labels: np.ndarray) -> np.ndarray:
        counts = np.fft.irfft2(
            moving * np.fft.rfft2(labels), s=calls.shape, axes=(0, 1)
        )
        rounded = np.rint(counts)
        if not np.all(np.abs(counts - rounded) < 0.25):
            raise FloatingPointError("ambiguous circular overlap count")
        return rounded.astype(np.int64)

    return overlaps(known & ink), overlaps(known & ~ink)


def ink_component_maps(calls: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return area and boundary contact at each called cell in one region.

    Use the full boolean prediction before masking unknown labels.
    Components share edges only. Background gets zero area and False.
    Boundary contact flags the entire component, which could extend
    outside the region.
    """
    from scipy.ndimage import label

    if not isinstance(calls, np.ndarray) or calls.ndim != 2 or not calls.size:
        raise ValueError("expected a nonempty 2D region")
    _check_mask(calls, calls.shape)

    labels, count = label(calls)  # Default 2D connectivity is four neighbors.
    sizes = np.bincount(labels.ravel(), minlength=count + 1)
    sizes[0] = 0
    boundary = np.zeros(count + 1, dtype=bool)
    boundary[labels[[0, -1], :]] = True
    boundary[labels[:, [0, -1]]] = True
    boundary[0] = False
    return sizes[labels], boundary[labels]


def ink_edge_matches(
    calls: np.ndarray, *, ink: np.ndarray, known: np.ndarray
) -> InkEdgeMatches:
    """Bound one-cell corrections in one region, keeping exact hits fixed.

    Only known false positives can move, and only onto a missed known ink
    cell sharing an edge. Each endpoint can be used once. This optimistic
    count allows unrelated moves, so it cannot establish a registration error.
    """
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import maximum_bipartite_matching

    if not isinstance(calls, np.ndarray) or calls.ndim != 2 or not calls.size:
        raise ValueError("expected a nonempty 2D region")
    for mask in (calls, ink, known):
        _check_mask(mask, calls.shape)

    y, x = np.nonzero(known & calls & ~ink)
    missed = np.pad(known & ink & ~calls, 1)
    # Padded coordinates avoid wrapping at region edges. Use only the
    # neighboring misses as graph columns, even on a large sparse map.
    rows, columns = [], []
    for dy, dx in ((0, 1), (2, 1), (1, 0), (1, 2)):
        yy, xx = y + dy, x + dx
        ids = np.flatnonzero(missed[yy, xx])
        rows.append(ids)
        columns.append(yy[ids] * missed.shape[1] + xx[ids])

    row = np.concatenate(rows)
    if not row.size:
        return InkEdgeMatches(0, 0)
    destinations, col = np.unique(np.concatenate(columns), return_inverse=True)
    graph = csr_matrix(
        (np.ones(row.size, bool), (row, col)), shape=(y.size, destinations.size)
    )
    partner = maximum_bipartite_matching(graph, perm_type="column")
    return InkEdgeMatches(
        int(np.count_nonzero(np.diff(graph.indptr))),
        int(np.count_nonzero(partner >= 0)),
    )


class InkPairCounts(NamedTuple):
    """Known ink–bare pairs and how often the ink score wins or ties."""

    pairs: int
    wins: int
    ties: int

    @property
    def auc(self) -> float | None:
        return (2 * self.wins + self.ties) / (2 * self.pairs) if self.pairs else None


def _count_ink_pairs(positive: np.ndarray, negative: np.ndarray) -> InkPairCounts:
    # Ink at a given byte beats every strictly lower bare byte.
    # Use Python integers for pair products, which can exceed int64.
    below = wins = ties = 0
    for pos, neg in zip(positive.tolist(), negative.tolist(), strict=True):
        wins += pos * below
        ties += pos * neg
        below += neg
    return InkPairCounts(int(positive.sum()) * below, wins, ties)


def nearby_ink_pairs(
    scores: np.ndarray, *, ink: np.ndarray, known: np.ndarray, radius: int
) -> InkPairCounts:
    """Rank known ink against nearby known bare cells in a single region.

    Use a small Manhattan radius in score-grid cells. Radius one includes
    horizontal and vertical neighbors only. Check both endpoints, without
    requiring labels between them. Each pair has equal weight.
    """
    _check_byte_map(scores)
    _check_mask(ink, scores.shape)
    _check_mask(known, scores.shape)
    if type(radius) is not int or radius < 1:
        raise ValueError("expected a positive integer radius")

    height, width = scores.shape
    positive = known & ink
    negative = known & ~ink
    if not positive.any() or not negative.any():
        return InkPairCounts(0, 0, 0)
    if radius >= height + width - 2:
        # Every pair is in range. Avoid visiting every possible offset.
        return _count_ink_pairs(
            np.bincount(scores[positive], minlength=256),
            np.bincount(scores[negative], minlength=256),
        )
    pairs = wins = ties = 0
    # Visit offsets in both directions, always starting at the ink cell.
    ry = min(radius, height - 1)
    for dy in range(-ry, ry + 1):
        rx = min(radius - abs(dy), width - 1)
        for dx in range(-rx, rx + 1):
            if dy == dx == 0:
                continue
            y, x = max(0, -dy), max(0, -dx)
            h, w = height - abs(dy), width - abs(dx)
            a = np.s_[y : y + h, x : x + w]
            b = np.s_[y + dy : y + dy + h, x + dx : x + dx + w]
            keep = positive[a] & negative[b]
            pos, neg = scores[a][keep], scores[b][keep]
            pairs += pos.size
            wins += np.count_nonzero(pos > neg)
            ties += np.count_nonzero(pos == neg)
    return InkPairCounts(pairs, wins, ties)


class RegionalInkAUC(NamedTuple):
    within: InkPairCounts
    between: InkPairCounts
    pooled: InkPairCounts


def regional_ink_auc(
    scores: np.ndarray, *, ink: np.ndarray, known: np.ndarray
) -> RegionalInkAUC:
    """Split ROC AUC by whether the ink and bare cells share a region.

    Supply disjoint regions as (region, y, x) from one checkpoint and
    input. Every known pair has equal weight. A region with one class
    can contribute between regions even though it has no local pairs.
    A group with no pairs has undefined AUC.
    """
    _check_region_scores(scores)
    _check_mask(ink, scores.shape)
    _check_mask(known, scores.shape)

    all_ink = np.zeros(256, dtype=np.int64)
    all_bare = np.zeros(256, dtype=np.int64)
    pairs = wins = ties = 0
    for image, labels, valid in zip(scores, ink, known, strict=True):
        positive = np.bincount(image[valid & labels], minlength=256)
        negative = np.bincount(image[valid & ~labels], minlength=256)
        all_ink += positive
        all_bare += negative
        local = _count_ink_pairs(positive, negative)
        pairs += local.pairs
        wins += local.wins
        ties += local.ties

    pooled = _count_ink_pairs(all_ink, all_bare)
    within = InkPairCounts(pairs, wins, ties)
    between = InkPairCounts(
        pooled.pairs - pairs, pooled.wins - wins, pooled.ties - ties
    )
    return RegionalInkAUC(within, between, pooled)
