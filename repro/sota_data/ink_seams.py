"""Check discontinuities and ink ranking along a regular patch grid."""

from numbers import Integral
from typing import NamedTuple

import numpy as np


class LineJumps(NamedTuple):
    """Matched position count, target sum and sum across both control lines."""

    count: int
    target: int
    controls: int

    @property
    def excess(self) -> float | None:
        """Mean absolute jump above the two neighboring lines, in byte levels."""
        if not self.count:
            return None
        return (2 * self.target - self.controls) / (2 * self.count)


def _validate_image(image: np.ndarray) -> None:
    if (
        not isinstance(image, np.ndarray)
        or np.ma.isMaskedArray(image)
        or image.dtype != np.uint8
        or image.ndim != 2
        or not image.size
    ):
        raise ValueError("expected a nonempty unmasked 2D byte map")


def _validate_labels(
    ink: np.ndarray | None, known: np.ndarray | None, shape: tuple[int, ...]
) -> None:
    for mask in (ink, known):
        if (
            not isinstance(mask, np.ndarray)
            or np.ma.isMaskedArray(mask)
            or mask.dtype != np.bool_
            or mask.shape != shape
        ):
            raise ValueError("expected aligned unmasked boolean ink and known maps")


def _grid_lines(height: int, patch_size: int, offset: int, centers: bool) -> np.ndarray:
    if not isinstance(centers, bool):
        raise ValueError("centers must be boolean")
    if any(
        isinstance(n, bool) or not isinstance(n, Integral) for n in (patch_size, offset)
    ):
        raise ValueError("expected integer patch size and offset")
    patch, gap = int(patch_size), int(offset)
    if patch % 2 or not 0 < gap < patch // 2 or height < 2 * patch or height % patch:
        raise ValueError("expected complete even patches and interior offsets")

    return np.arange(patch // 2 if centers else patch, height, patch)


def line_jumps(
    image: np.ndarray,
    *,
    patch_size: int,
    offset: int,
    centers: bool = False,
    ink: np.ndarray | None = None,
    known: np.ndarray | None = None,
) -> LineJumps:
    """Compare adjacent rows across patch boundaries or patch center lines.

    Use a complete grid of disjoint patches starting at row zero as the
    reference for both predictions. Transpose all arrays for column jumps.
    At each column, match a target jump to jumps offset rows above and
    below it. With labels, require both pixels of each pair to be known
    and agree within that pair. Sum counts and both totals to pool axes.
    """
    _validate_image(image)
    lines = _grid_lines(image.shape[0], patch_size, offset, centers)
    gap = int(offset)
    rows = lines + np.array([0, -gap, gap])[:, None]
    # At line r the two adjacent pixels are in rows r-1 and r.
    jumps = np.abs(image[rows].astype(np.int16) - image[rows - 1])
    if ink is not None or known is not None:
        _validate_labels(ink, known, image.shape)
        assert ink is not None and known is not None
        valid = known[rows] & known[rows - 1] & (ink[rows] == ink[rows - 1])
        jumps = jumps[:, valid.all(axis=0)]
    return LineJumps(jumps[0].size, int(jumps[0].sum()), int(jumps[1:].sum()))


class TransitionRanks(NamedTuple):
    """Counts of higher, equal and lower predictions on the ink endpoint."""

    wins: int
    ties: int
    losses: int

    @property
    def score(self) -> float | None:
        """Share correctly ordered, with half credit for ties."""
        count = sum(self)
        return (2 * self.wins + self.ties) / (2 * count) if count else None


def transition_ranks(
    image: np.ndarray,
    *,
    ink: np.ndarray,
    known: np.ndarray,
    patch_cells: int,
    depth: int,
    centers: bool = False,
) -> TransitionRanks:
    """Compare opposite labels across horizontal grid lines on a native byte map.

    Each label covers a 4×4 cell starting from the image origin. For a line
    at cell row r, compare rows r-depth and r+depth-1 at each column.
    Require known endpoints only. Transpose all arrays for vertical lines.
    Sum corresponding counts across axes before computing the pooled score.
    """
    _validate_image(image)
    height, width = image.shape
    if height % 4 or width % 4:
        raise ValueError("expected complete 4×4 cells")
    shape = (height // 4, width // 4)
    _validate_labels(ink, known, shape)
    lines = _grid_lines(shape[0], patch_cells, depth, centers)
    upper, lower = lines - int(depth), lines + int(depth) - 1
    valid = known[upper] & known[lower] & (ink[upper] != ink[lower])
    sums = image.reshape(shape[0], 4, shape[1], 4).sum(axis=(1, 3), dtype=np.int64)
    delta = (sums[upper] - sums[lower])[valid]
    margin = np.where(ink[upper][valid], delta, -delta)
    return TransitionRanks(
        int(np.count_nonzero(margin > 0)),
        int(np.count_nonzero(margin == 0)),
        int(np.count_nonzero(margin < 0)),
    )
