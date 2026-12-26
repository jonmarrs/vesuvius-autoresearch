"""Preserve the flat ink inference grid and check paired folder retries."""

from collections.abc import Mapping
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
