"""Classify an ink surface-volume pyramid that dropped depth slices.

Some published surface volumes store a coarser pyramid level as the first
slices of level 0, pooled in X and Y only, while the OME-Zarr scale says Z
did not change. A 65-slice render then exposes 17 slices at level 2. Reading
that level as a 4x downsampled copy of the whole sheet keeps only the outer
quarter of the depth. A level that declares the matching Z scale, and whose
depth agrees with it, is a different layout: depth was pooled on purpose.

The header check reads a local Zarr v2 group (``.zattrs`` and each level's
``.zarray``). It does not fetch the public ink bucket. ``--compare`` reads
one XY window through the full depth of level 0 and of one coarser level and
reports whether those pixels are slice-indexed copies or a depth pool.
For a full-depth XY downsample, flat coarse slices and all-zero depth
columns must also agree with the level-0 XY means, allowing less than
one intensity step of error for integer rounding.
For sparse windows, the paired mean absolute errors compare both layouts
in intensity units on complete depth bins. Only voxels where the observation
and both predictions are zero are excluded. Interpret these errors only on
a common intensity scale. They do not determine the verdict or exit status.
This index-based comparison requires the same origin on both levels.
Each dataset may specify a scale followed by an optional translation.
A missing translation means zero. The header check alone tests dimensions
and scales without checking pixel alignment.

Header check::

    python -m repro.sota_data.pyramid_depth /path/to/segment.zarr

Pixel check of level 2 over a level-0 window (Y, X, H and W divisible by
that level's XY scale)::

    python -m repro.sota_data.pyramid_depth /path/to/segment.zarr \\
        --compare 2 --origin Y X --size H W

With --compare, add --model-depth 17 to check the default forward
center crop used by flat ink inference. At unchanged Z scale this
compares the selected coarse planes to the same indices at level 0
and to the center of level 0, after XY averaging. Errors include
background and assume common intensity units. By default both stacks must fit
the requested depth. With --allow-depth-padding a short coarse stack
is centered as in Villa's flat reader. Errors compare only the observed
planes to the corresponding slots in the native crop. Level 0 must
still fit. The diagnostic assumes no explicit layer bounds and refuses
a stored shape at either level that the flat reader would interpret
as depth last. Use --direction reverse to check a reverse run. Reported
ranges are always ascending. A reverse run reads each range from the
last plane to the first, with padding in the same output slots.
For label comparisons the report also counts coarse XY cells with
finite nonzero CT throughout both stored stacks, including every
native pixel in each footprint. This conservative mask assumes zero
means missing CT. It does not filter the errors or change the verdict.

The pixel check pools level 0 in depth by the level's declared Z scale. A
level that declares Z unchanged is tested against a pool as deep as its XY
scale, the layout of an isotropic downsample whose Z scale was not updated.

Exit status: 0 when every level is usable and any compared pixels agree with
the header, 1 when a level is truncated or inconsistent or the pixels disagree
or are ambiguous, and 2 when the input is refused. A Blosc chunk whose file
is shorter than the frame size in its header is refused: that codec can
return a full array of the wrong bytes from a cut-short file.

A header check of the volumes whose level 2 keeps 17 of 65 slices needs
those groups on disk, or at least the group ``.zattrs`` and each level's
``.zarray``. This command does not download them.
"""

from __future__ import annotations

import argparse
import json
import lzma
import math
import sys
import zlib
from collections.abc import Mapping, Sequence
from numbers import Integral
from pathlib import Path

import numpy as np

SCALE_TOLERANCE = 1e-3
POOL_VOXEL_TOLERANCE = 1.0
POOL_RELATIVE_TOLERANCE = 0.08
CONTENT_HIGH = 0.7
CONTENT_LOW = 0.4
DEFAULT_MAX_VOXELS = 4_000_000
USABLE = frozenset({"full_depth", "depth_pooled"})


def successive_half_depth(depth: int, steps: int) -> int:
    """Depth after ``steps`` rounds of ceil(n / 2), the XY-only pyramid rule."""
    if isinstance(depth, bool) or not isinstance(depth, Integral) or int(depth) < 1:
        raise ValueError("depth must be a positive integer")
    if isinstance(steps, bool) or not isinstance(steps, Integral) or int(steps) < 0:
        raise ValueError("steps must be a nonnegative integer")
    value = int(depth)
    for _ in range(int(steps)):
        value = (value + 1) // 2
    return value


def _shape3(value: object, what: str) -> tuple[int, int, int]:
    if (
        not isinstance(value, (list, tuple))
        or len(value) != 3
        or any(
            isinstance(item, bool) or not isinstance(item, Integral) or int(item) < 1
            for item in value
        )
    ):
        raise ValueError(f"{what} must be three positive integers")
    return int(value[0]), int(value[1]), int(value[2])


def _scale3(value: object, what: str) -> tuple[float, float, float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f"{what} must be three positive finite numbers")
    scale: list[float] = []
    for item in value:
        if (
            isinstance(item, bool)
            or not isinstance(item, (int, float))
            or not math.isfinite(float(item))
            or float(item) <= 0
        ):
            raise ValueError(f"{what} must be three positive finite numbers")
        scale.append(float(item))
    return scale[0], scale[1], scale[2]


def _near_one(ratio: float) -> bool:
    return abs(ratio - 1.0) <= SCALE_TOLERANCE


def _depth_matches(depth: int, reference_depth: int, ratio: float) -> bool:
    """Whether an extent is the reference extent over ``ratio``, within tolerance."""
    expected = reference_depth / ratio
    return abs(depth - expected) <= max(
        POOL_VOXEL_TOLERANCE, POOL_RELATIVE_TOLERANCE * expected
    )


def _level_index(path: str) -> int | None:
    if path == "0" or (path.isdigit() and not path.startswith("0")):
        return int(path)
    return None


def _dataset_scale(
    dataset: Mapping[str, object], what: str
) -> tuple[float, float, float]:
    transforms = dataset.get("coordinateTransformations")
    if not isinstance(transforms, list) or any(
        not isinstance(item, Mapping) for item in transforms
    ):
        raise ValueError(f"{what} must include coordinateTransformations")
    scales = [item.get("scale") for item in transforms if item.get("type") == "scale"]
    if len(scales) != 1:
        raise ValueError(f"{what} must include exactly one scale transform")
    return _scale3(scales[0], f"{what} scale")


def pooling_factor(xy_ratio: Sequence[float]) -> int:
    """Integer XY downsample implied by a level's scale, or an error."""
    if len(xy_ratio) != 2:
        raise ValueError("xy scale ratio must have two components")
    y_ratio, x_ratio = float(xy_ratio[0]), float(xy_ratio[1])
    if abs(y_ratio - x_ratio) > SCALE_TOLERANCE:
        raise ValueError(
            f"y and x scale ratios disagree ({y_ratio:.6g} and {x_ratio:.6g})"
        )
    factor = int(round(y_ratio))
    if factor < 1 or abs(y_ratio - factor) > SCALE_TOLERANCE:
        raise ValueError(
            f"xy scale ratio {y_ratio:.6g} is not an integer pooling factor"
        )
    return factor


def assess_levels(levels: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    """Classify each level against the dataset whose path is ``0``.

    Each item needs ``path``, ``shape`` (z, y, x) and ``scale`` (z, y, x).
    ``full_depth`` keeps every slice at an unchanged Z scale. ``depth_pooled``
    has a Z scale above 1 and a depth within one voxel, or 8%, of
    ``reference_depth / z_scale``. ``truncated`` has an unchanged Z scale and
    a shorter depth: the silent missing-slice layout. Anything else is
    ``inconsistent``, and so is a level whose height or width is not level
    0's over its declared Y or X scale, within the same tolerance: its scale
    cannot be trusted to say what happened to depth either (for example a
    scale written in x, y, z order).
    """
    if not isinstance(levels, Sequence) or isinstance(levels, (str, bytes)):
        raise ValueError("levels must be a sequence of pyramid levels")
    parsed: list[dict[str, object]] = []
    seen: set[str] = set()
    for item in levels:
        if not isinstance(item, Mapping):
            raise ValueError("each pyramid level must be a mapping")
        path = item.get("path")
        if not isinstance(path, str) or not path:
            raise ValueError("each pyramid level needs a path")
        if path in seen:
            raise ValueError(f"duplicate pyramid level {path!r}")
        seen.add(path)
        shape = _shape3(item.get("shape"), f"{path} shape")
        scale = _scale3(item.get("scale"), f"{path} scale")
        parsed.append({"path": path, "shape": shape, "scale": scale})
    reference = next((level for level in parsed if level["path"] == "0"), None)
    if reference is None:
        raise ValueError("pyramid has no level 0 to compare against")
    reference_shape = reference["shape"]
    reference_scale = reference["scale"]
    assert isinstance(reference_shape, tuple) and isinstance(reference_scale, tuple)
    records: list[dict[str, object]] = []
    for level in parsed:
        shape = level["shape"]
        scale = level["scale"]
        path = level["path"]
        assert isinstance(shape, tuple) and isinstance(scale, tuple)
        assert isinstance(path, str)
        depth, height, width = shape
        ratio = float(scale[0]) / float(reference_scale[0])
        xy_ratio = (
            float(scale[1]) / float(reference_scale[1]),
            float(scale[2]) / float(reference_scale[2]),
        )
        index = _level_index(path)
        halved = (
            None if index is None else successive_half_depth(reference_shape[0], index)
        )
        record: dict[str, object] = {
            "path": path,
            "level": index,
            "shape_zyx": [depth, height, width],
            "z_scale_ratio": ratio,
            "xy_scale_ratio": [xy_ratio[0], xy_ratio[1]],
            "expected_depth_at_z_scale": reference_shape[0] / ratio,
            "depth_matches_successive_xy_halving": (
                None if halved is None else depth == halved
            ),
        }
        xy_mismatch = [
            axis
            for axis, extent, reference_extent, axis_ratio in (
                ("y", height, reference_shape[1], xy_ratio[0]),
                ("x", width, reference_shape[2], xy_ratio[1]),
            )
            if not _depth_matches(extent, reference_extent, axis_ratio)
        ]
        record["xy_matches_declared_scale"] = not xy_mismatch
        if xy_mismatch:
            record["status"] = "inconsistent"
            record["reason"] = (
                f"{' and '.join(xy_mismatch)} extent does not match the declared "
                f"{' and '.join(xy_mismatch)} scale"
            )
        elif _near_one(ratio) and depth == reference_shape[0]:
            record["status"] = "full_depth"
            record["reason"] = "z scale is unchanged and every depth slice is present"
        elif ratio > 1.0 + SCALE_TOLERANCE and _depth_matches(
            depth, reference_shape[0], ratio
        ):
            record["status"] = "depth_pooled"
            record["reason"] = "depth matches the declared z scale"
        elif _near_one(ratio) and depth < reference_shape[0]:
            record["status"] = "truncated"
            if halved is not None and depth == halved:
                record["reason"] = (
                    "z scale is unchanged but depth is shorter than level 0; "
                    "the depth matches successive ceil-half XY-only downsampling"
                )
            else:
                record["reason"] = (
                    "z scale is unchanged but depth is shorter than level 0"
                )
        else:
            record["status"] = "inconsistent"
            record["reason"] = "depth does not match the declared z scale"
        records.append(record)
    records.sort(
        key=lambda item: (
            item["level"] is None,
            item["level"] if isinstance(item["level"], int) else 0,
            str(item["path"]),
        )
    )
    return records


def _xy_pool(plane: np.ndarray, factor: int) -> np.ndarray:
    height, width = plane.shape
    if height % factor or width % factor:
        raise ValueError(
            f"plane {plane.shape} is not divisible by pooling factor {factor}"
        )
    folded = np.asarray(plane, dtype=np.float64).reshape(
        height // factor, factor, width // factor, factor
    )
    return folded.mean(axis=(1, 3))


def _correlation(left: np.ndarray, right: np.ndarray) -> float | None:
    left = np.asarray(left, dtype=np.float64).ravel()
    right = np.asarray(right, dtype=np.float64).ravel()
    if left.shape != right.shape or left.size < 2:
        return None
    if not np.isfinite(left).all() or not np.isfinite(right).all():
        return None
    if float(left.std()) == 0.0 or float(right.std()) == 0.0:
        return None
    value = float(np.corrcoef(left, right)[0, 1])
    if not math.isfinite(value):
        return None
    return value


def _median(values: Sequence[float]) -> float | None:
    if not values:
        return None
    return float(np.median(np.asarray(values, dtype=np.float64)))


def _check_xy_windows(level0: np.ndarray, coarse: np.ndarray, factor: int) -> int:
    if level0.ndim != 3 or coarse.ndim != 3:
        raise ValueError("volumes must have shape (depth, height, width)")
    if isinstance(factor, bool) or not isinstance(factor, Integral) or int(factor) < 1:
        raise ValueError("factor must be a positive integer")
    factor = int(factor)
    if (
        coarse.shape[1] * factor != level0.shape[1]
        or coarse.shape[2] * factor != level0.shape[2]
    ):
        raise ValueError(
            "coarse height and width must be the level-0 window divided by the pooling factor"
        )
    return factor


def nonzero_ct_mask(level0: np.ndarray, coarse: np.ndarray, factor: int) -> np.ndarray:
    """Return a coarse YX mask for aligned ZYX windows with zero as missing CT.

    Require every stored plane at each resolution, even outside a model crop.
    Check alignment separately before using the mask to select label cells.
    """
    if np.ma.isMaskedArray(level0) or np.ma.isMaskedArray(coarse):
        raise ValueError("fill masked CT samples with zero before checking coverage")
    factor = _check_xy_windows(level0, coarse, factor)
    if not level0.size or not coarse.size:
        raise ValueError("CT windows must be nonempty")

    def supported(volume: np.ndarray) -> np.ndarray:
        keep = np.ones(volume.shape[1:], dtype=bool)
        for plane in volume:
            keep &= np.isfinite(plane) & (plane != 0)
        return keep

    _, h, w = coarse.shape
    return supported(coarse) & supported(level0).reshape(h, factor, w, factor).all(
        axis=(1, 3)
    )


def content_agreement(
    level0: np.ndarray,
    coarse: np.ndarray,
    factor: int,
    *,
    depth_factor: int | None = None,
) -> dict[str, object]:
    """Compare one coarse window with the two ways it could have been built.

    ``slice_indexed`` means coarse slice ``i`` matches the XY pool of level-0
    slice ``i`` (the copied-prefix layout, and also a full-depth XY
    downsample). ``depth_pooled`` means it matches the mean of
    ``depth_factor`` consecutive level-0 slices (``factor`` when not given,
    an isotropic pool). A window whose slices do not vary along depth cannot
    separate the two and is ``ambiguous``. At equal depth, a flat slice
    or all-zero column incompatible with the XY mean also prevents a
    slice-indexed verdict.
    """
    level0 = np.asarray(level0)
    coarse = np.asarray(coarse)
    factor = _check_xy_windows(level0, coarse, factor)
    if depth_factor is None:
        depth_factor = factor
    if (
        isinstance(depth_factor, bool)
        or not isinstance(depth_factor, Integral)
        or int(depth_factor) < 1
    ):
        raise ValueError("depth factor must be a positive integer")
    depth_factor = int(depth_factor)
    paired_voxels = 0
    slice_error = pool_error = 0.0
    flat_mismatches = 0
    slice_scores: list[float] = []
    pool_scores: list[float] = []
    fine_depth = int(level0.shape[0])
    coarse_depth = int(coarse.shape[0])
    # A fill-valued tile in an otherwise populated rebuild can leave
    # every slice non-flat and the median correlation high.
    empty = ~np.any(coarse, axis=0) if coarse_depth == fine_depth else None
    mismatched = np.zeros(
        np.count_nonzero(empty) if empty is not None else 0, dtype=bool
    )
    for index in range(min(coarse_depth, fine_depth)):
        expected = _xy_pool(level0[index], factor)
        if empty is not None and mismatched.size:
            if np.issubdtype(coarse.dtype, np.integer):
                mismatched |= ~(np.abs(expected[empty]) < 1)
            else:
                mismatched |= ~np.isclose(expected[empty], 0)
        # A flat slice has no Pearson correlation. Dropping it from the
        # median alone can hide a zero-padded stack with a valid prefix.
        plane = coarse[index]
        if coarse_depth == fine_depth and plane.size and plane.min() == plane.max():
            if np.issubdtype(plane.dtype, np.integer):
                matches = np.all(np.abs(expected - plane) < 1)
            else:
                matches = np.allclose(expected, plane)
            if not matches:
                flat_mismatches += 1
        score = _correlation(plane, expected)
        if score is not None:
            slice_scores.append(score)
        start = index * depth_factor
        stop = start + depth_factor
        if stop <= fine_depth:
            pooled = np.mean(
                [_xy_pool(level0[depth], factor) for depth in range(start, stop)],
                axis=0,
            )
            # Shared zeros contribute nothing to either error sum.
            paired_voxels += int(
                np.count_nonzero((plane != 0) | (expected != 0) | (pooled != 0))
            )
            slice_error += float(np.abs(plane - expected).sum())
            pool_error += float(np.abs(plane - pooled).sum())
            score = _correlation(plane, pooled)
            if score is not None:
                pool_scores.append(score)
    slice_median = _median(slice_scores)
    pool_median = _median(pool_scores)
    empty_mismatches = int(np.count_nonzero(mismatched)) if empty is not None else None
    verdict = "ambiguous"
    if (
        slice_median is not None
        and pool_median is not None
        and not flat_mismatches
        and not empty_mismatches
        and slice_median >= CONTENT_HIGH
        and pool_median <= CONTENT_LOW
    ):
        verdict = "slice_indexed"
    elif (
        slice_median is not None
        and pool_median is not None
        and pool_median >= CONTENT_HIGH
        and slice_median <= CONTENT_LOW
    ):
        verdict = "depth_pooled"
    have_errors = (
        paired_voxels > 0 and math.isfinite(slice_error) and math.isfinite(pool_error)
    )
    return {
        "paired_voxels": paired_voxels,
        "mae_slice_indexed": slice_error / paired_voxels if have_errors else None,
        "mae_depth_pooled": pool_error / paired_voxels if have_errors else None,
        "factor": factor,
        "depth_factor": depth_factor,
        "flat_slice_mismatches": flat_mismatches,
        "empty_column_mismatches": empty_mismatches,
        "slices_scored_slice_indexed": len(slice_scores),
        "slices_scored_depth_pooled": len(pool_scores),
        "median_r_slice_indexed": slice_median,
        "median_r_depth_pooled": pool_median,
        "verdict": verdict,
    }


def _load_json(path: Path) -> object:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"could not read {path}: {exc}") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"could not parse {path}: {exc}") from exc


def _level_directory(root: Path, relative: str) -> Path:
    if not relative or relative.startswith(("/", "\\")) or "\\" in relative:
        raise ValueError(f"dataset path must stay inside the zarr group: {relative!r}")
    parts = Path(relative).parts
    if not parts or any(part in {"", ".", ".."} for part in parts):
        raise ValueError(f"dataset path must stay inside the zarr group: {relative!r}")
    root_resolved = root.resolve()
    directory = root.joinpath(*parts).resolve()
    if directory != root_resolved and root_resolved not in directory.parents:
        raise ValueError(f"dataset path escapes the zarr group: {relative!r}")
    return directory


def _axes_zyx(frame: Mapping[str, object]) -> None:
    axes = frame.get("axes")
    if not isinstance(axes, list) or any(
        not isinstance(axis, Mapping) for axis in axes
    ):
        raise ValueError("OME-Zarr axes must be named z, y, x in that order")
    names = [axis.get("name") for axis in axes]
    if names != ["z", "y", "x"]:
        raise ValueError(
            f"OME-Zarr axes must be named z, y, x in that order, got {names}"
        )


def _comparison_origin(dataset: Mapping[str, object], path: str) -> tuple[float, ...]:
    """Origin in shared physical coordinates after the per-level scale."""
    transforms = dataset["coordinateTransformations"]
    assert isinstance(transforms, list)  # Validated by _dataset_scale.
    if len(transforms) == 1:
        return (0, 0, 0)
    if len(transforms) != 2 or transforms[1].get("type") != "translation":
        raise ValueError(f"{path} comparison needs scale then optional translation")
    offset = transforms[1].get("translation")
    if (
        not isinstance(offset, list)
        or len(offset) != 3
        or any(
            type(v) is not int and not (isinstance(v, float) and math.isfinite(v))
            for v in offset
        )
    ):
        raise ValueError(f"{path} translation must have three finite numbers")
    return tuple(offset)


def load_levels(
    root: Path, *, compare_level: str | None = None
) -> list[dict[str, object]]:
    """Read level path, shape and scale from a local Zarr v2 group."""
    if not root.is_dir():
        raise ValueError(f"pyramid path is not a directory: {root}")
    attrs_path = root / ".zattrs"
    if not attrs_path.is_file():
        raise ValueError(f"{root} has no .zattrs multiscale metadata")
    attrs = _load_json(attrs_path)
    if not isinstance(attrs, Mapping):
        raise ValueError(f"{attrs_path} must be a JSON object")
    multiscales = attrs.get("multiscales")
    if (
        not isinstance(multiscales, list)
        or len(multiscales) != 1
        or not isinstance(multiscales[0], Mapping)
    ):
        raise ValueError("expected exactly one OME-Zarr multiscales entry")
    frame = multiscales[0]
    _axes_zyx(frame)
    datasets = frame.get("datasets")
    if not isinstance(datasets, list) or not datasets:
        raise ValueError("multiscales entry has no datasets")
    levels: list[dict[str, object]] = []
    origin = None
    for dataset in datasets:
        if not isinstance(dataset, Mapping):
            raise ValueError("each dataset must be a JSON object")
        path = dataset.get("path")
        if not isinstance(path, str):
            raise ValueError("each dataset needs a path")
        array_meta = _load_json(_level_directory(root, path) / ".zarray")
        if not isinstance(array_meta, Mapping):
            raise ValueError(f"{path}/.zarray must be a JSON object")
        if array_meta.get("zarr_format") not in (None, 2):
            raise ValueError(f"{path} is not a Zarr v2 array")
        levels.append(
            {
                "path": path,
                "shape": _shape3(array_meta.get("shape"), f"{path} shape"),
                "scale": _dataset_scale(dataset, path),
            }
        )
        if compare_level is not None and path in ("0", compare_level):
            offset = _comparison_origin(dataset, path)
            if origin is not None and offset != origin:
                raise ValueError(
                    f"level {compare_level} translation differs from level 0"
                )
            origin = offset
    return levels


def _content_agrees(status: str, verdict: str) -> bool:
    if status == "full_depth":
        return verdict == "slice_indexed"
    if status == "depth_pooled":
        return verdict == "depth_pooled"
    return False


def _chunk_names(
    shape: Sequence[int],
    chunks: Sequence[int],
    origin: Sequence[int],
    size: Sequence[int],
    separator: str,
) -> list[str]:
    names: list[str] = []
    spans: list[range] = []
    for start, count, chunk, limit in zip(origin, size, chunks, shape, strict=True):
        if count < 1 or start < 0 or start + count > limit:
            raise ValueError(
                f"window origin {tuple(origin)} size {tuple(size)} is outside shape {tuple(shape)}"
            )
        spans.append(range(start // chunk, (start + count - 1) // chunk + 1))
    for z_index in spans[0]:
        for y_index in spans[1]:
            for x_index in spans[2]:
                names.append(
                    separator.join(str(index) for index in (z_index, y_index, x_index))
                )
    return names


def _complete_blosc_frame(path: Path) -> bool:
    """Whether ``path`` holds one Blosc frame and nothing after it.

    Bytes 12:16 of a Blosc header are the frame size, including the header.
    A download that stops early leaves that size unchanged and the file short.
    The codec can still return a full chunk of the wrong bytes.
    """
    size = path.stat().st_size
    if size < 16:
        return False
    with path.open("rb") as handle:
        header = handle.read(16)
    if len(header) < 16 or header[0] not in (1, 2):
        return False
    nbytes = int.from_bytes(header[4:8], "little")
    cbytes = int.from_bytes(header[12:16], "little")
    return nbytes > 0 and cbytes >= 16 and cbytes == size


def _require_chunks(
    array_dir: Path, origin: Sequence[int], size: Sequence[int]
) -> None:
    meta = _load_json(array_dir / ".zarray")
    if not isinstance(meta, Mapping):
        raise ValueError(f"{array_dir.name}/.zarray must be a JSON object")
    shape = _shape3(meta.get("shape"), f"{array_dir.name} shape")
    chunks = _shape3(meta.get("chunks"), f"{array_dir.name} chunks")
    separator = meta.get("dimension_separator", ".")
    if not isinstance(separator, str) or separator not in {".", "/"}:
        raise ValueError(f"{array_dir.name} has an unsupported dimension separator")
    names = _chunk_names(shape, chunks, origin, size, separator)
    missing = [name for name in names if not (array_dir / name).is_file()]
    if missing:
        raise ValueError(
            f"{array_dir.name} is missing {len(missing)} chunk(s) for this window; "
            f"the first is {missing[0]}"
        )
    compressor = meta.get("compressor")
    if isinstance(compressor, Mapping) and compressor.get("id") == "blosc":
        bad = [name for name in names if not _complete_blosc_frame(array_dir / name)]
        if bad:
            # Usually a cut-short download; an empty file, an unreadable header
            # or bytes past the declared frame are refused the same way.
            raise ValueError(
                f"{array_dir.name} has a chunk in this window that does not decode: "
                f"{bad[0]} does not match the Blosc frame size its header declares"
            )


def _read_window(
    root: Path, level: str, origin: tuple[int, int, int], size: tuple[int, int, int]
) -> np.ndarray:
    directory = _level_directory(root, level)
    _require_chunks(directory, origin, size)
    import zarr

    array = zarr.open(str(directory), mode="r")
    z0, y0, x0 = origin
    depth, height, width = size
    try:
        data = np.asarray(array[z0 : z0 + depth, y0 : y0 + height, x0 : x0 + width])
    except (RuntimeError, EOFError, zlib.error, lzma.LZMAError) as exc:
        # Codec errors from a damaged chunk, such as an interrupted download.
        raise ValueError(
            f"{level} has a chunk in this window that does not decode: {exc}"
        ) from exc
    if data.shape != (depth, height, width):
        raise ValueError(
            f"{level} read returned shape {data.shape}, expected {(depth, height, width)}"
        )
    return data


def _model_window(
    fine: np.ndarray,
    coarse: np.ndarray,
    factor: int,
    depth: int,
    *,
    direction: str | None = None,
) -> dict[str, int | float | str]:
    """Compare the default Villa flat crop to two source windows."""
    # Mirror center_crop_layer_indices even when the two parities differ.
    observed = min(len(coarse), depth)
    start = len(coarse) // 2 - observed // 2
    # FlatPatchReader puts the extra zero at the end on odd shortfalls.
    before = (depth - observed) // 2
    after = depth - observed - before
    # Villa reverses the selected planes before inserting them into the
    # padded tensor. Trailing padding then excludes the low native indices.
    center = len(fine) // 2 - depth // 2 + (after if direction == "reverse" else before)
    # Comparing both ranges in ascending order preserves the absolute errors.
    window = coarse[start : start + observed]

    def error(first: int) -> float:
        total = 0.0
        for i, plane in enumerate(window):
            expected = _xy_pool(fine[first + i], factor)
            total += float(np.abs(expected - plane).sum())
        if not math.isfinite(total):
            raise ValueError("nonfinite model window error")
        return total / window.size

    same = error(start)
    result: dict[str, int | float | str] = {
        "coarse_start": start,
        "reference_start": center,
        "depth": observed,
        "mae_same_index": same,
        "mae_reference_center": same if start == center else error(center),
    }
    if observed < depth:
        result.update(pad_before=before, pad_after=after)
    if direction is not None:
        result["direction"] = direction
    return result


def _compare_window(
    root: Path,
    records: Sequence[Mapping[str, object]],
    level: str,
    origin_y: int,
    origin_x: int,
    height: int,
    width: int,
    max_voxels: int,
    model_depth: int | None = None,
    allow_depth_padding: bool = False,
    direction: str | None = None,
) -> dict[str, object]:
    chosen = next((record for record in records if record["path"] == level), None)
    reference = next(record for record in records if record["path"] == "0")
    if chosen is None:
        raise ValueError(f"pyramid has no level {level!r}")
    if level == "0":
        raise ValueError(
            "compare a coarser level with level 0, not level 0 with itself"
        )
    xy_ratio = chosen["xy_scale_ratio"]
    if not isinstance(xy_ratio, list):
        raise ValueError(f"{level} is missing an xy scale ratio")
    factor = pooling_factor(xy_ratio)
    z_ratio = chosen["z_scale_ratio"]
    if isinstance(z_ratio, bool) or not isinstance(z_ratio, (int, float)):
        raise ValueError(f"{level} is missing a z scale ratio")
    if _near_one(float(z_ratio)):
        depth_factor = factor
    else:
        depth_factor = int(round(float(z_ratio)))
        if depth_factor < 2 or abs(float(z_ratio) - depth_factor) > SCALE_TOLERANCE:
            raise ValueError(
                f"z scale ratio {float(z_ratio):.6g} is not an integer depth pool"
            )
    for name, value in (
        ("origin y", origin_y),
        ("origin x", origin_x),
        ("height", height),
        ("width", width),
    ):
        if isinstance(value, bool) or not isinstance(value, Integral) or int(value) < 0:
            raise ValueError(f"{name} must be a nonnegative integer")
    origin_y, origin_x, height, width = (
        int(origin_y),
        int(origin_x),
        int(height),
        int(width),
    )
    if min(height, width) < factor or any(
        value % factor for value in (origin_y, origin_x, height, width)
    ):
        raise ValueError(
            f"the level-0 window must be aligned to the pooling factor {factor}"
        )
    reference_shape = reference["shape_zyx"]
    coarse_shape = chosen["shape_zyx"]
    if not isinstance(reference_shape, list) or not isinstance(coarse_shape, list):
        raise ValueError("classified levels are missing shapes")
    fine_depth = int(reference_shape[0])
    coarse_depth = int(coarse_shape[0])
    if model_depth is not None:
        if chosen["status"] not in ("truncated", "full_depth"):
            raise ValueError("model window requires aligned XY and unchanged Z scale")
        if (
            isinstance(model_depth, bool)
            or not isinstance(model_depth, Integral)
            or model_depth < 1
            or (model_depth > coarse_depth and not allow_depth_padding)
        ):
            raise ValueError(
                "model depth must be a positive integer fitting both stacks"
            )
        if model_depth > fine_depth:
            raise ValueError("model depth must fit level 0 even with depth padding")
        # Villa infer._volume_axes resolves ties in favor of axis zero.
        # Test the stored shape, not the user-selected XY comparison window.
        if coarse_depth > min(coarse_shape[1:]):
            raise ValueError("flat inference would read this ZYX level as depth last")
        if fine_depth > min(reference_shape[1:]):
            raise ValueError("flat inference would read ZYX level 0 as depth last")
    coarse_origin_y = origin_y // factor
    coarse_origin_x = origin_x // factor
    coarse_height = height // factor
    coarse_width = width // factor
    voxels = fine_depth * height * width + coarse_depth * coarse_height * coarse_width
    if voxels > max_voxels:
        raise ValueError(
            f"window would read {voxels} voxels, above the cap of {max_voxels}; "
            "choose a smaller XY window"
        )
    fine = _read_window(root, "0", (0, origin_y, origin_x), (fine_depth, height, width))
    coarse = _read_window(
        root,
        level,
        (0, coarse_origin_y, coarse_origin_x),
        (coarse_depth, coarse_height, coarse_width),
    )
    agreement = content_agreement(fine, coarse, factor, depth_factor=depth_factor)
    status = str(chosen["status"])
    if model_depth is not None:
        mask = nonzero_ct_mask(fine, coarse, factor)
        agreement["nonzero_ct_columns"] = int(np.count_nonzero(mask))
        agreement["total_columns"] = mask.size
        agreement["model_window"] = _model_window(
            fine, coarse, factor, int(model_depth), direction=direction
        )
    agreement["level"] = level
    agreement["agrees_with_metadata"] = _content_agrees(
        status, str(agreement["verdict"])
    )
    return agreement


def assess(
    root: Path,
    compare: tuple[str, int, int, int, int] | None = None,
    max_voxels: int = DEFAULT_MAX_VOXELS,
    *,
    model_depth: int | None = None,
    allow_depth_padding: bool = False,
    direction: str | None = None,
) -> dict[str, object]:
    """Classify ``root`` and, if asked, compare one level's pixels with level 0."""
    if (
        isinstance(max_voxels, bool)
        or not isinstance(max_voxels, Integral)
        or int(max_voxels) < 1
    ):
        raise ValueError("max voxels must be a positive integer")
    if direction is not None:
        if direction not in ("forward", "reverse"):
            raise ValueError("direction must be forward or reverse")
        if model_depth is None:
            raise ValueError("--direction requires --model-depth")
    if not isinstance(allow_depth_padding, bool):
        raise ValueError("allow_depth_padding must be a boolean")
    if allow_depth_padding and model_depth is None:
        raise ValueError("--allow-depth-padding requires --model-depth")
    if model_depth is not None and compare is None:
        raise ValueError("--model-depth requires --compare")
    records = assess_levels(
        load_levels(root, compare_level=compare[0] if compare is not None else None)
    )
    content = None
    if compare is not None:
        level, origin_y, origin_x, height, width = compare
        content = _compare_window(
            root,
            records,
            level,
            origin_y,
            origin_x,
            height,
            width,
            int(max_voxels),
            model_depth,
            allow_depth_padding,
            direction,
        )
    header_ok = all(record["status"] in USABLE for record in records)
    pixels_ok = content is None or content["agrees_with_metadata"] is True
    return {
        "source": str(root),
        "ok": bool(header_ok and pixels_ok),
        "usable_levels": [
            str(record["path"]) for record in records if record["status"] in USABLE
        ],
        "levels": records,
        "content": content,
    }


def format_report(report: Mapping[str, object]) -> str:
    lines = [f"source: {report['source']}", f"ok: {report['ok']}"]
    levels = report["levels"]
    if isinstance(levels, list):
        for level in levels:
            if not isinstance(level, Mapping):
                continue
            shape = level["shape_zyx"]
            if not isinstance(shape, list):
                continue
            rendered = ",".join(str(value) for value in shape)
            ratio_value = level["z_scale_ratio"]
            if isinstance(ratio_value, bool) or not isinstance(
                ratio_value, (int, float)
            ):
                continue
            ratio = float(ratio_value)
            lines.append(
                f"level {level['path']}: shape [{rendered}] "
                f"z-scale {ratio:.6g} {level['status']}"
            )
            if level["status"] == "truncated":
                lines.append(f"  {level['reason']}")
    content = report.get("content")
    if isinstance(content, Mapping):
        lines.append(
            f"pixels {content['level']}: {content['verdict']} "
            f"slice-index r={content['median_r_slice_indexed']} "
            f"depth-pool r={content['median_r_depth_pooled']}"
        )
        if "paired_voxels" in content:
            lines.append(
                f"  paired voxels={content['paired_voxels']} "
                f"slice-index MAE={content['mae_slice_indexed']} "
                f"depth-pool MAE={content['mae_depth_pooled']}"
            )
        if "nonzero_ct_columns" in content:
            lines.append(
                f"  full-stack nonzero CT columns={content['nonzero_ct_columns']}/{content['total_columns']}"
            )
        window = content.get("model_window")
        if isinstance(window, Mapping):
            start, center = window["coarse_start"], window["reference_start"]
            depth = window["depth"]
            order = f" {window['direction']}" if "direction" in window else ""
            lines.append(
                f"  model{order} coarse [{start},{start + depth}) level 0 [{center},{center + depth}) "
                f"same-index MAE={window['mae_same_index']} "
                f"center MAE={window['mae_reference_center']}"
            )
            if "pad_before" in window:
                lines.append(
                    f"  depth padding before={window['pad_before']} after={window['pad_after']} "
                    "(excluded from errors)"
                )
        if content.get("empty_column_mismatches"):
            lines.append(
                f"  {content['empty_column_mismatches']} empty coarse column(s) "
                "disagree with the corresponding level-0 XY means"
            )
        if content.get("flat_slice_mismatches"):
            lines.append(
                f"  {content['flat_slice_mismatches']} flat coarse slice(s) "
                "disagree with the corresponding level-0 XY means"
            )
    return "\n".join(lines)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Check whether an ink surface-volume pyramid kept every depth slice. "
            "A coarser level whose z scale is unchanged but whose depth is shorter "
            "than level 0 is the silent truncation that keeps 17 of 65 slices."
        ),
        epilog=(
            "The header check needs a local Zarr v2 group. Pixel comparison reads "
            "one XY window through the full depth and refuses a window above "
            f"{DEFAULT_MAX_VOXELS} voxels. This command does not download data."
        ),
    )
    parser.add_argument("pyramid", type=Path, help="local Zarr v2 group")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument(
        "--compare",
        metavar="LEVEL",
        help="compare this coarser level's pixels with level 0",
    )
    parser.add_argument(
        "--origin",
        nargs=2,
        type=int,
        metavar=("Y", "X"),
        help="level-0 row and column where the pixel window starts",
    )
    parser.add_argument(
        "--size",
        nargs=2,
        type=int,
        metavar=("H", "W"),
        help="level-0 height and width of the pixel window",
    )
    parser.add_argument(
        "--model-depth",
        type=int,
        help="compare the default flat inference center crop at unchanged Z scale",
    )
    parser.add_argument(
        "--direction",
        choices=("forward", "reverse"),
        help="check one flat inference direction with --model-depth (default forward)",
    )
    parser.add_argument(
        "--allow-depth-padding",
        action="store_true",
        help="allow a short coarse stack with --model-depth and score only observed planes",
    )
    parser.add_argument(
        "--max-voxels",
        type=int,
        default=DEFAULT_MAX_VOXELS,
        help=f"cap on voxels read by --compare (default {DEFAULT_MAX_VOXELS})",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    requested = (
        args.compare is not None,
        args.origin is not None,
        args.size is not None,
    )
    if any(requested) and not all(requested):
        print(
            "error: --compare, --origin and --size are used together",
            file=sys.stderr,
        )
        return 2
    compare = None
    if args.compare is not None:
        origin_y, origin_x = args.origin
        height, width = args.size
        compare = (
            str(args.compare),
            int(origin_y),
            int(origin_x),
            int(height),
            int(width),
        )
    try:
        report = assess(
            args.pyramid,
            compare=compare,
            max_voxels=args.max_voxels,
            model_depth=args.model_depth,
            allow_depth_padding=args.allow_depth_padding,
            direction=args.direction,
        )
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(format_report(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
