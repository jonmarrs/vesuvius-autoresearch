"""Compare the location, direction and magnitude of two ink prediction changes."""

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
    if not isinstance(center, bool):
        raise ValueError("center must be boolean")
    if known is not None and (
        not isinstance(known, np.ndarray)
        or np.ma.isMaskedArray(known)
        or known.dtype != np.bool_
        or known.shape != before.shape[1:]
    ):
        raise ValueError("expected one aligned unmasked boolean mask")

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
    shared = np.minimum(first, second)
    shared[(a < 0) != (b < 0)] = 0
    return ChangeAgreement(
        a.size, scale, int(first.sum()), int(second.sum()), int(shared.sum())
    )
