"""Preserve the flat ink inference grid when staging a dense local crop."""

from numbers import Integral

Bounds = tuple[int, int, int, int]


def dense_roi_crop(
    shape: tuple[int, int], roi: Bounds, *, patch_size: int, stride: int
) -> tuple[Bounds, Bounds]:
    """Return the smallest crop containing every contributing patch and its local ROI.

    Use (height, width) and half-open (row start, row stop, column start,
    column stop) in pixels at the selected resolution. Keep all depth planes.
    This models Villa's dense flat scheduler before any occupancy filtering.
    """
    for value in (*shape, *roi, patch_size, stride):
        if isinstance(value, bool) or not isinstance(value, Integral):
            raise ValueError("expected integer pixel coordinates and grid parameters")
    height, width = map(int, shape)
    top, bottom, left, right = map(int, roi)
    patch, step = int(patch_size), int(stride)
    if not 1 <= step <= patch:
        raise ValueError("stride must be between one and patch_size")
    if not (0 <= top < bottom <= height and 0 <= left < right <= width):
        raise ValueError("ROI must be nonempty and within the parent shape")

    def span(length: int, start: int, stop: int) -> tuple[int, int]:
        # The scheduler appends a flush final patch after the regular grid.
        # It can even be the only patch intersecting the requested interval.
        final = max(0, length - patch)
        first = max(0, (start - patch) // step + 1) * step
        last = final if final < stop else (stop - 1) // step * step
        return min(first, final), min(length, last + patch)

    y0, y1 = span(height, top, bottom)
    x0, x1 = span(width, left, right)
    return (y0, y1, x0, x1), (top - y0, bottom - y0, left - x0, right - x0)
