"""Preserve the flat ink inference grid and check paired folder retries."""

from collections.abc import Iterator, Mapping
from itertools import chain
from numbers import Integral

import numpy as np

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


def dense_patch_count(
    shape: tuple[int, int],
    roi: Bounds | None = None,
    *,
    patch_size: int,
    stride: int,
) -> int:
    """Count flat patches for one pass before occupancy filtering, in constant time.

    Use dense_roi_crop coordinates, or omit roi for the entire input.
    """
    if roi is None:
        height, width = shape
        roi = (0, height, 0, width)
    (y0, y1, x0, x1), _ = dense_roi_crop(
        shape, roi, patch_size=patch_size, stride=stride
    )
    patch, step = int(patch_size), int(stride)

    def count(extent: int) -> int:
        # The first patch covers up to patch pixels. Any remainder
        # after whole strides adds one final boundary-aligned patch.
        return 1 + (max(0, extent - patch) + step - 1) // step

    return count(y1 - y0) * count(x1 - x0)


def occupancy_patch_bounds(
    shape: tuple[int, int],
    scan: np.ndarray,
    roi: Bounds | None = None,
    *,
    known: np.ndarray,
    patch_size: int,
    stride: int,
) -> tuple[int, int]:
    """Bound flat patch selections from a partially verified group scan.

    Supply the full input shape at the requested resolution and the full
    2D boolean occupancy grid at the scan resolution, without a user mask.
    Only values under the aligned boolean known mask are trusted. Return
    counts with unknown cells empty and occupied respectively. The ROI
    filters whole patches before the scan, in parent input coordinates.
    """
    for mask in (scan, known):
        if (
            not isinstance(mask, np.ndarray)
            or np.ma.isMaskedArray(mask)
            or mask.ndim != 2
            or mask.dtype != np.bool_
            or not mask.size
        ):
            raise ValueError("expected nonempty unmasked boolean scan grids")
    if known.shape != scan.shape:
        raise ValueError("scan and known grids must align")

    height, width = shape
    if roi is None:
        roi = (0, height, 0, width)
    (top, bottom, left, right), _ = dense_roi_crop(
        shape, roi, patch_size=patch_size, stride=stride
    )
    patch, step = int(patch_size), int(stride)

    def spans(
        start: int, stop: int, length: int, cells: int
    ) -> Iterator[tuple[int, int]]:
        # Villa rounds the parent-to-scan scale independently on each axis.
        # The last contributing patch can be off the regular grid.
        scale = max(1, round(int(length) / cells))
        last = max(start, stop - patch)
        for origin in chain(range(start, last, step), (last,)):
            end = min(origin + patch, stop)
            yield min(origin // scale, cells), min((end + scale - 1) // scale, cells)

    x0, x1 = np.array(list(spans(left, right, width, scan.shape[1]))).T
    lower = upper = 0
    for y0, y1 in spans(top, bottom, height, scan.shape[0]):
        # Count nonempty horizontal intervals with a single prefix sum
        # per strip. A known hit and an unknown in one patch count once.
        valid = known[y0:y1]
        hit = (valid & scan[y0:y1]).any(axis=0)
        possible = hit | ~valid.all(axis=0)
        counts = np.zeros((2, scan.shape[1] + 1), dtype=np.int64)
        np.cumsum([hit, possible], axis=1, out=counts[:, 1:])
        lo, hi = np.count_nonzero(counts[:, x1] != counts[:, x0], axis=1)
        lower += int(lo)
        upper += int(hi)
    return lower, upper


def same_dense_roi_grid(
    shape: tuple[int, int],
    roi: Bounds,
    *,
    extract: Bounds,
    local_roi: Bounds,
    patch_size: int,
    stride: int,
) -> bool:
    """Check a retry against the original ROI and contributing dense patches.

    Give extract bounds in original pixels and local_roi in extract pixels.
    Both runs must use the same resolution, patch size and stride. The Villa
    sidecar's parent_grid_retained refers to the input of that run alone.
    This comparison precedes occupancy filtering and does not check depth.
    """
    reference, target = dense_roi_crop(shape, roi, patch_size=patch_size, stride=stride)
    if any(isinstance(v, bool) or not isinstance(v, Integral) for v in extract):
        raise ValueError("expected integer extract bounds")
    top, bottom, left, right = map(int, extract)
    height, width = map(int, shape)
    if not (0 <= top < bottom <= height and 0 <= left < right <= width):
        raise ValueError("extract must be nonempty and within the parent shape")

    extent, local = dense_roi_crop(
        (bottom - top, right - left), local_roi, patch_size=patch_size, stride=stride
    )
    y0, y1, x0, x1 = extent
    # Each axis starts at the first contributing patch and advances by
    # stride until the last (possibly flush) patch. Thus matching extents
    # fix every origin, including a shortened patch on a small input.
    return local == target and (top + y0, top + y1, left + x0, left + x1) == reference


def check_roi_pair(
    forward: Mapping[str, object],
    reverse: Mapping[str, object],
    *,
    expected_layers: range,
) -> None:
    """Cross-check two Villa flat ROI sidecars from a single --direction both run.

    Derive the ascending source planes independently from the intended input
    and model. Two old maps can agree with each other. Matching metadata alone
    cannot establish freshness, checkpoint identity or the contents of a TIFF.
    """
    if (
        not isinstance(expected_layers, range)
        or expected_layers.step != 1
        or expected_layers.start < 0
        or expected_layers.stop <= expected_layers.start
    ):
        raise ValueError("expected_layers must be a nonempty ascending unit range")

    for direction, record in (("forward", forward), ("reverse", reverse)):
        if not isinstance(record, Mapping) or record.get("direction") != direction:
            raise ValueError(f"expected {direction} direction")
        layers = record.get("layer_indices")
        if (
            not isinstance(layers, list)
            or len(layers) != len(expected_layers)
            or any(type(i) is not int for i in layers)
            or (layers if direction == "forward" else layers[::-1])
            != list(expected_layers)
        ):
            raise ValueError(f"unexpected {direction} layer_indices")
        if record.get("parent_grid_retained") is not True:
            raise ValueError(f"expected {direction} parent_grid_retained")

    for field in (
        "input",
        "input_resolution",
        "parent_shape_yx",
        "roi_row_start_stop_col_start_stop",
        "patch_size",
        "stride",
        "blend_mode",
    ):
        value = forward.get(field)
        if value is None or value != reverse.get(field):
            raise ValueError(f"missing or mismatched {field}")


def omitted_patch_signal(
    signal: np.ndarray,
    *,
    omitted: set[tuple[int, int]],
    scheduled: set[tuple[int, int]],
    patch_size: int,
) -> tuple[int, int, int]:
    """Count nonempty omitted patches, distinct hits in them and hits left uncovered.

    Pass (row, column) origins on the same parent grid. Include all scheduled
    patches, even those crossing the edge of a sampled region. Signal must be
    verified under every omitted patch, e.g. any nonzero raw value across the
    selected layers. Values elsewhere are ignored. Counts describe input
    coverage only. A covered pixel can still lose blending contributions.
    """
    if (
        not isinstance(signal, np.ndarray)
        or np.ma.isMaskedArray(signal)
        or signal.ndim != 2
        or signal.dtype != np.bool_
        or not signal.size
    ):
        raise ValueError("expected a nonempty unmasked boolean signal grid")
    if (
        not isinstance(patch_size, Integral)
        or isinstance(patch_size, bool)
        or patch_size < 1
    ):
        raise ValueError("expected a positive integer patch size")
    patch = int(patch_size)
    if (
        not isinstance(omitted, set)
        or not isinstance(scheduled, set)
        or not omitted.isdisjoint(scheduled)
    ):
        raise ValueError("expected disjoint sets of patch origins")

    def window(origin: tuple[int, int]) -> tuple[slice, slice]:
        if not isinstance(origin, tuple) or len(origin) != 2:
            raise ValueError("invalid patch origin")
        y, x = origin
        height, width = signal.shape
        if (
            any(not isinstance(v, Integral) or isinstance(v, bool) for v in origin)
            or not 0 <= y <= max(0, height - patch)
            or not 0 <= x <= max(0, width - patch)
        ):
            raise ValueError("invalid patch origin")
        return slice(int(y), int(y) + patch), slice(int(x), int(x) + patch)

    # Union first, then subtract. A hit can belong to several omitted
    # patches and still reach the model through a scheduled neighbor.
    uncovered = np.zeros_like(signal)
    nonempty = 0
    for origin in omitted:
        region = window(origin)
        if signal[region].any():
            nonempty += 1
            uncovered[region] = signal[region]
    hits = int(np.count_nonzero(uncovered))
    for origin in scheduled:
        uncovered[window(origin)] = False
    return nonempty, hits, int(np.count_nonzero(uncovered))


def unique_roi_pixels(origins: list[tuple[int, int]], *maps: np.ndarray) -> np.ndarray:
    """Select each parent pixel once across a small set of overlapping flat ROIs.

    Supply (row, column) origins and one or more aligned (ROI, height, width)
    stacks of uint8 predictions or boolean masks. Each stack must agree with
    itself wherever its regions overlap. Different stacks may disagree.
    The returned boolean mask keeps the first occurrence in input order.
    Check the resolution, parent grid and depth window separately.
    """
    if not maps:
        raise ValueError("expected at least one ROI stack")
    for stack in maps:
        if (
            not isinstance(stack, np.ndarray)
            or np.ma.isMaskedArray(stack)
            or stack.dtype not in (np.uint8, np.bool_)
            or stack.ndim != 3
            or not stack.size
            or stack.shape[0] != len(origins)
            or stack.shape != maps[0].shape
        ):
            raise ValueError("expected aligned unmasked byte or boolean ROI stacks")

    _, height, width = maps[0].shape
    keep = np.ones(maps[0].shape, dtype=bool)

    def intersection(index: int, dy: int, dx: int) -> tuple[int, slice, slice]:
        return (
            index,
            slice(max(dy, 0), height + min(dy, 0)),
            slice(max(dx, 0), width + min(dx, 0)),
        )

    # Compare only intersections. Distant ROIs need no parent-sized canvas.
    offsets: list[tuple[int, int]] = []
    for i, origin in enumerate(origins):
        if (
            not isinstance(origin, tuple)
            or len(origin) != 2
            or any(
                not isinstance(v, Integral) or isinstance(v, bool) or v < 0
                for v in origin
            )
        ):
            raise ValueError("expected nonnegative integer ROI origins")
        y, x = map(int, origin)
        for j, (row, col) in enumerate(offsets):
            dy, dx = row - y, col - x
            if abs(dy) >= height or abs(dx) >= width:
                continue
            current = intersection(i, dy, dx)
            earlier = intersection(j, -dy, -dx)
            if any(
                not np.array_equal(stack[current], stack[earlier]) for stack in maps
            ):
                raise ValueError(f"inconsistent shared pixels in ROIs {j} and {i}")
            keep[current] = False
        offsets.append((y, x))
    return keep
