"""Check flat ink predictions for jumps along a regular patch grid."""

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
    if (
        not isinstance(image, np.ndarray)
        or np.ma.isMaskedArray(image)
        or image.dtype != np.uint8
        or image.ndim != 2
        or not image.size
    ):
        raise ValueError("expected a nonempty unmasked 2D byte map")
    if not isinstance(centers, bool):
        raise ValueError("centers must be boolean")
    if any(
        isinstance(n, bool) or not isinstance(n, Integral) for n in (patch_size, offset)
    ):
        raise ValueError("expected integer patch size and offset")
    patch, gap = int(patch_size), int(offset)
    height = image.shape[0]
    if patch % 2 or not 0 < gap < patch // 2 or height < 2 * patch or height % patch:
        raise ValueError("expected complete even patches and interior control lines")

    lines = np.arange(patch // 2 if centers else patch, height, patch)
    rows = lines + np.array([0, -gap, gap])[:, None]
    # At line r the two adjacent pixels are in rows r-1 and r.
    jumps = np.abs(image[rows].astype(np.int16) - image[rows - 1])
    if ink is not None or known is not None:
        for mask in (ink, known):
            if (
                not isinstance(mask, np.ndarray)
                or np.ma.isMaskedArray(mask)
                or mask.dtype != np.bool_
                or mask.shape != image.shape
            ):
                raise ValueError("expected aligned unmasked boolean ink and known maps")
        assert ink is not None and known is not None
        valid = known[rows] & known[rows - 1] & (ink[rows] == ink[rows - 1])
        jumps = jumps[:, valid.all(axis=0)]
    return LineJumps(jumps[0].size, int(jumps[0].sum()), int(jumps[1:].sum()))
