"""Measure where a fixed inspection budget goes on a flat ink prediction."""

from numbers import Integral

import numpy as np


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
    if (
        not isinstance(image, np.ndarray)
        or np.ma.isMaskedArray(image)
        or image.dtype != np.uint8
        or image.ndim != 2
        or image.size == 0
    ):
        raise ValueError("expected a nonempty, unmasked 2D uint8 prediction")
    for name, value in (("divisions", divisions), ("budget", budget)):
        if isinstance(value, bool) or not isinstance(value, Integral) or value < 1:
            raise ValueError(f"{name} must be a positive integer")
    n, k = int(divisions), int(budget)
    height, width = image.shape
    if height % n or width % n:
        raise ValueError("divisions must divide both image dimensions exactly")
    if k > n * n:
        raise ValueError("budget exceeds the number of tiles")

    # Equal areas make exact sums sufficient. Sort signed values so negation
    # orders zero below positive sums and stable sorting preserves tie order.
    tiles = image.reshape(n, height // n, n, width // n)
    sums = tiles.sum(axis=(1, 3), dtype=np.int64).ravel()
    order = np.argsort(-sums, kind="stable")
    chosen = np.zeros(n * n, dtype=bool)
    chosen[order[:k]] = True
    tied = k < sums.size and sums[order[k - 1]] == sums[order[k]]
    return chosen.reshape(n, n), bool(tied)
