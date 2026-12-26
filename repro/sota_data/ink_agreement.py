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
