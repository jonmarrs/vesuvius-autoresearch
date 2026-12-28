"""Measure where a fixed inspection budget goes on a flat ink prediction."""

from itertools import combinations
from numbers import Integral
from typing import NamedTuple

import numpy as np


def _tiles(
    image: np.ndarray, divisions: int, budget: int, *, ndim: int = 2
) -> np.ndarray:
    if (
        not isinstance(image, np.ndarray)
        or np.ma.isMaskedArray(image)
        or image.dtype != np.uint8
        or image.ndim != ndim
        or image.size == 0
    ):
        raise ValueError(f"expected a nonempty, unmasked {ndim}D uint8 prediction")
    for name, value in (("divisions", divisions), ("budget", budget)):
        if isinstance(value, bool) or not isinstance(value, Integral) or value < 1:
            raise ValueError(f"{name} must be a positive integer")
    n, k = int(divisions), int(budget)
    height, width = image.shape[-2:]
    if height % n or width % n:
        raise ValueError("divisions must divide both image dimensions exactly")
    if k > n * n:
        raise ValueError("budget exceeds the number of tiles")

    return np.asarray(image).reshape(*image.shape[:-2], n, height // n, n, width // n)


def review_tiles(
    image: np.ndarray, *, divisions: int, budget: int
) -> tuple[np.ndarray, bool]:
    """Select the highest-mean tiles and flag ties across the budget cutoff.

    Partition a complete byte map into equal rectangles. Return a square
    boolean grid in Y,X order. Ties prefer earlier tiles in row-major order.
    For aligned maps of the same physical extent, use the same divisions and
    budget. Count replacements with np.count_nonzero(after & ~before).
    Choose tiles before consulting any labels or supervision masks.
    """
    tiles = _tiles(image, divisions, budget)
    return _select(tiles.sum(axis=(1, 3), dtype=np.int64), int(budget))


def review_mean_tiles(
    images: np.ndarray, *, divisions: int, budget: int
) -> tuple[np.ndarray, bool]:
    """Spend one review_tiles budget on the exact mean of aligned byte maps.

    Supply (checkpoint, y, x) predictions on the same pixel grid for a
    single region. Each map has equal weight. Alignment is the caller's
    responsibility. Return the selection and cutoff tie flag as in review_tiles.
    """
    tiles = _tiles(images, divisions, budget, ndim=3)
    return _select(tiles.sum(axis=(0, 2, 4), dtype=np.int64), int(budget))


def _select(scores: np.ndarray, k: int) -> tuple[np.ndarray, bool]:
    # Equal areas make exact sums sufficient. Sort signed values so negation
    # orders zero below positive sums and stable sorting preserves tie order.
    sums = scores.ravel()
    order = np.argsort(-sums, kind="stable")
    chosen = np.zeros(sums.size, dtype=bool)
    chosen[order[:k]] = True
    tied = k < sums.size and sums[order[k - 1]] == sums[order[k]]
    return chosen.reshape(scores.shape), bool(tied)


def _byte_radius(radius: int) -> int:
    if (
        isinstance(radius, bool)
        or not isinstance(radius, Integral)
        or not 0 <= radius <= 255
    ):
        raise ValueError("radius must be an integer from 0 to 255")
    return int(radius)


def tile_displacement(
    image: np.ndarray, *, divisions: int, budget: int, radius: int = 1
) -> int:
    """Maximum number of selected tiles replaced by bounded byte changes.

    Each pixel may independently move up or down by at most radius levels,
    clipped to [0, 255]. Keep review_tiles' row-major ordering at ties.
    This is a worst case, not a model of how often a map changes.
    """
    radius = _byte_radius(radius)
    chosen, _ = review_tiles(image, divisions=divisions, budget=budget)
    if not radius or chosen.all():
        return 0

    # The tiles are disjoint. Lowering all winners and raising all others
    # simultaneously maximizes the number of outsiders in the top budget.
    n = int(divisions)
    h, w = image.shape
    tiles = np.asarray(image).reshape(n, h // n, n, w // n)
    delta = np.where(chosen, -radius, radius).astype(np.int16)
    shifted = tiles + delta[:, None, :, None]
    shifted.clip(0, 255, out=shifted)
    extreme = shifted.astype(np.uint8).reshape(h, w)
    after, _ = review_tiles(extreme, divisions=divisions, budget=budget)
    return int(np.count_nonzero(after & ~chosen))


def review_tile_options(
    image: np.ndarray, *, divisions: int, budget: int, radius: int = 1
) -> set[frozenset[int]]:
    """Return every attainable selection as a set of zero-based row-major IDs.

    Use tile_displacement's independent byte limits and review_tiles' tie
    order. Enumeration is for small grids up to 4 by 4 (at most 12,870
    candidate selections). For larger grids use tile_displacement.
    """
    radius = _byte_radius(radius)
    tiles = _tiles(image, divisions, budget)
    if divisions > 4:
        raise ValueError("exact enumeration requires divisions <= 4")

    def ranks(change: int) -> list[tuple[int, int]]:
        shifted = tiles.astype(np.int16)
        shifted += change
        shifted.clip(0, 255, out=shifted)
        sums = shifted.sum(axis=(1, 3), dtype=np.int64).ravel()
        return [(int(score), -i) for i, score in enumerate(sums)]

    low, high = ranks(-radius), ranks(radius)
    options = set()
    for ids in combinations(range(len(high)), int(budget)):
        # A proposed set can win iff it wins in its most favorable map.
        # Disjoint tiles let us attain all these limits simultaneously.
        weakest = min(high[i] for i in ids)
        if all(i in ids or rank < weakest for i, rank in enumerate(low)):
            options.add(frozenset(ids))
    return options


class InkLabels(NamedTuple):
    """Aligned ink and coverage masks for paired_ink_bounds."""

    ink: np.ndarray
    known: np.ndarray


def review_labels(
    ink: np.ndarray,
    *,
    supervised: np.ndarray,
    validation: np.ndarray,
    ct_support: np.ndarray,
) -> tuple[InkLabels, InkLabels]:
    """Return coarse cell and native pixel labels for the same review area.

    Supply aligned native boolean masks and a boolean scan support grid
    with one entry per 4 by 4 block, as from nonzero_ct_mask at factor 4.
    Check origins before calling. Select tiles before looking at labels.
    """
    for mask in (ink, supervised, validation, ct_support):
        if (
            not isinstance(mask, np.ndarray)
            or np.ma.isMaskedArray(mask)
            or mask.dtype != np.bool_
            or mask.ndim != 2
            or not mask.size
        ):
            raise ValueError("expected nonempty unmasked 2D boolean masks")
    h, w = ct_support.shape
    if not ink.shape == supervised.shape == validation.shape == (4 * h, 4 * w):
        raise ValueError("each scan cell must cover 4 by 4 native pixels")

    supported = np.asarray(ct_support).repeat(4, 0).repeat(4, 1)
    known = supported & np.asarray(supervised) & np.asarray(validation)
    native = InkLabels(np.asarray(ink) & known, known)
    blocks = (h, 4, w, 4)
    complete = known.reshape(blocks).all(axis=(1, 3))
    count = native.ink.reshape(blocks).sum(axis=(1, 3))
    # One to seven marked pixels are ambiguous, even under full coverage.
    positive = complete & (count >= 8)
    cells = InkLabels(positive, positive | (complete & (count == 0)))
    return cells, native


class InkBounds(NamedTuple):
    """Change in ink fraction over a fixed inspection area."""

    observed: float
    lower: float
    upper: float


def _boolean(mask: np.ndarray) -> np.ndarray:
    if (
        not isinstance(mask, np.ndarray)
        or np.ma.isMaskedArray(mask)
        or mask.dtype != np.bool_
        or not mask.size
    ):
        raise ValueError("expected nonempty unmasked boolean arrays")
    return np.asarray(mask)


def _label_counts(
    ink: np.ndarray, known: np.ndarray, rows: int, cols: int
) -> tuple[np.ndarray, np.ndarray]:
    ink, known = _boolean(ink), _boolean(known)
    if ink.ndim != 2 or ink.shape != known.shape:
        raise ValueError("expected aligned 2D ink and coverage masks")
    h, w = ink.shape
    if h % rows or w % cols:
        raise ValueError("tiles must divide the label grid exactly")

    def counts(mask: np.ndarray) -> np.ndarray:
        return mask.reshape(rows, h // rows, cols, w // cols).sum(
            axis=(1, 3), dtype=np.int64
        )

    return counts(ink & known), counts(~known)


def paired_ink_bounds(
    before: np.ndarray, after: np.ndarray, *, ink: np.ndarray, known: np.ndarray
) -> InkBounds:
    """Bound after minus before for every way to fill missing binary labels.

    Stack equal-budget tile masks as (repeat, tile_y, tile_x) on one
    physical region. Each tile covers an equal rectangle of the aligned
    2D label grid. All inputs are boolean. Only ink[known] is observed.
    The denominator includes every visit, even to an unlabeled location.
    These are possible extremes, not statistical confidence limits.
    """
    before, after = _boolean(before), _boolean(after)
    if before.ndim != 3 or before.shape != after.shape:
        raise ValueError("expected matching stacks of tile selections")
    repeats, rows, cols = before.shape
    marked, unknown = _label_counts(ink, known, rows, cols)
    budget = np.count_nonzero(before[0])
    for picks in (before, after):
        if not budget or np.any(picks.sum(axis=(1, 2)) != budget):
            raise ValueError("each selection must spend the same positive budget")

    # Each location has one label across all repeats. Cancel shared visits
    # before assigning unknown ink to net losses or gains, respectively.
    visits = after.sum(axis=0, dtype=np.int64) - before.sum(axis=0, dtype=np.int64)
    observed = int((visits * marked).sum())
    missing = visits * unknown
    total = repeats * budget * (ink.size // (rows * cols))
    return InkBounds(
        observed / total,
        (observed + int(np.minimum(missing, 0).sum())) / total,
        (observed + int(np.maximum(missing, 0).sum())) / total,
    )


class ExtraTiles(NamedTuple):
    """Additional tiles needed with observed ink and under extreme label fills."""

    observed: int
    lower: int
    upper: int


def _validated_order(
    before: np.ndarray, order: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    before = _boolean(before)
    if before.ndim != 2 or not before.any():
        raise ValueError("expected a nonempty 2D tile selection")
    if (
        not isinstance(order, np.ndarray)
        or np.ma.isMaskedArray(order)
        or order.dtype.kind not in "iu"
        or order.ndim != 1
        or not np.array_equal(np.sort(order), np.arange(before.size))
    ):
        raise ValueError("expected a permutation of all row-major tile IDs")
    return before, np.asarray(order)


def next_review_tiles(
    reviewed: np.ndarray, order: np.ndarray, *, budget: int
) -> np.ndarray:
    """Select a fixed number of additional tiles without consulting labels.

    Supply a nonempty 2D boolean selection of already reviewed tiles and
    a complete ranking of zero-based row-major tile IDs on the same grid.
    Return a boolean mask of only the newly selected tiles, skipping any
    reviewed IDs without changing the relative order of the remaining IDs.
    """
    reviewed, order = _validated_order(reviewed, order)
    unseen = order[~reviewed.ravel()[order]]
    if (
        isinstance(budget, bool)
        or not isinstance(budget, Integral)
        or not 1 <= budget <= unseen.size
    ):
        raise ValueError(
            "budget must be a positive integer within the unseen tile count"
        )
    selected = np.zeros(reviewed.shape, dtype=bool)
    selected.flat[unseen[: int(budget)]] = True
    return selected


def _ranked_counts(
    before: np.ndarray, order: np.ndarray, ink: np.ndarray, known: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    before, order = _validated_order(before, order)
    marked, unknown = _label_counts(ink, known, *before.shape)
    return before, order, marked, unknown


def extra_review_tiles(
    before: np.ndarray, order: np.ndarray, *, ink: np.ndarray, known: np.ndarray
) -> ExtraTiles:
    """Count additional tiles needed to match one region's baseline ink count.

    Supply a 2D boolean baseline selection and a complete ranking of zero-based
    row-major tile IDs frozen before inspecting labels. Start at the baseline
    budget. Only known ink contributes to the observed count. Bounds cover all
    binary fills of the missing labels for this comparison.
    """
    before, order, marked, unknown = _ranked_counts(before, order, ink, known)
    budget = int(before.sum())

    def extra(counts: np.ndarray) -> int:
        target = counts[before].sum()
        cumulative = np.cumsum(counts.ravel()[order])
        reached = int(np.searchsorted(cumulative, target, side="left")) + 1
        return max(0, reached - budget)

    # At every prefix shared visits cancel. Filling only outside the
    # baseline maximizes every prefix's advantage at once, and vice versa.
    return ExtraTiles(
        extra(marked),
        extra(marked + unknown * ~before),
        extra(marked + unknown * before),
    )


def extra_tiles_for_recovery(
    before: np.ndarray,
    order: np.ndarray,
    *,
    ink: np.ndarray,
    known: np.ndarray,
    percent: int,
) -> ExtraTiles:
    """Extend a ranking until it covers a percentage of baseline ink locations.

    Inputs follow extra_review_tiles. Only ink inside the baseline counts.
    With no known baseline ink the observed cost is zero. The upper bound
    can still be positive if unknown baseline pixels lie outside the prefix.
    Each location has one shared label per binary fill.
    """
    if (
        isinstance(percent, bool)
        or not isinstance(percent, Integral)
        or not 1 <= percent <= 100
    ):
        raise ValueError("percent must be an integer from 1 to 100")
    percent = int(percent)
    before, order, marked, unknown = _ranked_counts(before, order, ink, known)
    budget = int(before.sum())
    seen = missing_seen = 0
    unseen = int(marked[before].sum())
    missing_unseen = int(unknown[before].sum())
    observed = lower = upper = 0
    for rank, tile in enumerate(order, 1):
        if before.flat[tile]:
            count = int(marked.flat[tile])
            missing = int(unknown.flat[tile])
            seen += count
            unseen -= count
            missing_seen += missing
            missing_unseen -= missing
        if rank < budget:
            continue
        # A failed prefix costs one more tile. At each cutoff the most
        # favorable fill marks only visited unknown baseline pixels, the
        # least favorable only unvisited ones. Success is monotone for
        # every fixed fill, so each endpoint is attainable.
        margin = (100 - percent) * seen - percent * unseen
        observed += margin < 0
        lower += margin + (100 - percent) * missing_seen < 0
        upper += margin - percent * missing_unseen < 0
    return ExtraTiles(observed, lower, upper)
