"""Two-pass CLI filtering with host-backed input/output and bounded transfers.

The streaming and in-memory paths share the filter math in detection.py.
The streaming path transfers one halo block at a time and scores its core.
"""

import math
import mmap
import os

import numpy as np

from .detection import (
    _block_bounds,
    _gaussian_radius,
    _gaussian_range_blocks,
    _ridge_response,
    _score_filter_block,
    _smooth_volume,
    _vesselness_response,
    _volume,
    get_backend,
)

GAUSS_SIGMA = 2


def _mapped_storage(array):
    """Find mapping storage through ndarray views; memmap.copy() owns RAM."""
    filename = None
    seen = set()
    while array is not None:
        if id(array) in seen:
            raise ValueError("cannot identify cyclic array backing storage")
        seen.add(id(array))
        if isinstance(array, mmap.mmap):
            return True, filename
        if isinstance(array, memoryview):
            array = array.obj
            continue
        if isinstance(array, np.memmap):
            filename = array.filename
        # NumPy stride views may insert a DummyArray between ndarray bases.
        array = getattr(array, "base", None)
    return False, None


def _validate_backing_files(volume, output):
    # Separate mmap objects may share the same file despite shares_memory=False.
    # Require distinct files, conservatively including disjoint file regions and
    # copy-on-write maps. Paths and their backing files must remain stable.
    source_mapped, source_path = _mapped_storage(volume)
    target_mapped, target_path = _mapped_storage(output)
    if not (source_mapped and target_mapped):
        return
    if source_path is None or target_path is None:
        raise ValueError("mapped CT and output need identifiable backing files")
    try:
        same_file = os.path.samefile(source_path, target_path)
    except OSError as exc:
        raise ValueError("mapped CT and output need accessible backing files") from exc
    if same_file:
        raise ValueError("mapped CT and output must use different backing files")


def validate_tiling(block_size, halo):
    if (
        isinstance(block_size, (bool, np.bool_))
        or not isinstance(block_size, (int, np.integer))
        or block_size <= 0
    ):
        raise ValueError("block_size must be a positive integer")
    required = _gaussian_radius(GAUSS_SIGMA) + 2
    if (
        isinstance(halo, (bool, np.bool_))
        or not isinstance(halo, (int, np.integer))
        or halo < required
    ):
        raise ValueError(f"halo must be an integer >= {required}")


def blocks(shape, block_size, halo):
    """Yield source, source-interior, and destination slices without a tile list."""
    for z in range(0, shape[0], block_size):
        for y in range(0, shape[1], block_size):
            for x in range(0, shape[2], block_size):
                starts = (z, y, x)
                bounds = [
                    _block_bounds(a, n, block_size, halo, GAUSS_SIGMA)
                    for a, n in zip(starts, shape, strict=True)
                ]
                lower, upper = zip(*bounds, strict=True)
                widths = [
                    min(block_size, n - a) for a, n in zip(starts, shape, strict=True)
                ]
                source = tuple(slice(a, b) for a, b in zip(lower, upper, strict=True))
                interior = tuple(
                    slice(a - lo, a - lo + width)
                    for a, lo, width in zip(starts, lower, widths, strict=True)
                )
                destination = tuple(
                    slice(a, a + width) for a, width in zip(starts, widths, strict=True)
                )
                yield source, interior, destination


def filter_into(
    volume,
    output,
    *,
    filter_name,
    block_size=128,
    halo=16,
    to_device=np.asarray,
    to_host=np.asarray,
    release=None,
):
    """Write float32 responses into a separate host array or disk memory map.

    Inputs and backing paths must stay stable across both passes. Mapped input
    and output must use identifiable, different files, even for disjoint file
    regions or copy-on-write maps. ``to_device`` sees blocks sized for each
    pass's stencil. ``to_host`` receives the core response. CUDA allocation
    and filter failures propagate to the caller.
    """
    validate_tiling(block_size, halo)
    if (
        not isinstance(volume, np.ndarray)
        or volume.ndim != 3
        or min(volume.shape) < 3
        or volume.dtype.kind not in "uif"
    ):
        raise ValueError("volume must be a real CT array with each axis at least 3")
    if (
        not isinstance(output, np.ndarray)
        or output.shape != volume.shape
        or output.dtype != np.float32
        or not output.flags.writeable
        or np.shares_memory(volume, output)
    ):
        raise ValueError(
            "output must be a separate writable float32 array matching CT shape"
        )
    if filter_name not in {"ridges", "vesselness"}:
        raise ValueError("unknown fiber filter")
    _validate_backing_files(volume, output)
    response = _ridge_response if filter_name == "ridges" else _vesselness_response

    # The built-in CPU transfer is an array view. Leave promotion to the
    # smoother so it can reuse its own buffer. Other callbacks receive float CT.
    builtin_cpu = to_device is np.asarray
    low, high = math.inf, -math.inf
    for source, interior in _gaussian_range_blocks(volume.shape, GAUSS_SIGMA, block_size):
        block = to_device(_volume(volume[source], promote=not builtin_cpu))
        _, ndimage = get_backend(block)
        if builtin_cpu:
            smoothed = _smooth_volume(block, GAUSS_SIGMA, ndimage)
        else:
            smoothed = ndimage.gaussian_filter(block, sigma=GAUSS_SIGMA)
        del block
        core = smoothed[interior]
        block_low, block_high = float(core.min()), float(core.max())
        if not math.isfinite(block_low) or not math.isfinite(block_high):
            raise ValueError("smoothing produced nonfinite extrema")
        low, high = min(low, block_low), max(high, block_high)
        del core, smoothed
        if release is not None:
            release()

    score_halo = _gaussian_radius(GAUSS_SIGMA) + 2
    for source, interior, destination in blocks(volume.shape, block_size, score_halo):
        block = to_device(_volume(volume[source], promote=not builtin_cpu))
        result = _score_filter_block(
            block, response, GAUSS_SIGMA, (low, high), interior=interior
        )
        del block
        expected_shape = output[destination].shape
        if result.shape != expected_shape or result.dtype.kind != "f":
            raise ValueError(
                "filter output must be floating-point and match the core block"
            )
        core = to_host(result)
        del result
        core = np.asarray(core, dtype=np.float32)
        if (
            core.shape != expected_shape
            or not math.isfinite(core.min())
            or not math.isfinite(core.max())
        ):
            raise ValueError("filter output must be finite and match the core block")
        output[destination] = core
        del core
        if release is not None:
            release()
