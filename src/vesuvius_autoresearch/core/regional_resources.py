"""Resource limits for prediction buffers, decoded CT chunks and checkpoints.

This is not a peak RAM/VRAM estimate: weights, activations, normalization and
export temporaries, storage decoding and host copies need additional memory.
"""

import sys

MAX_ACCUMULATOR_BYTES = 512 * 1024**2
MAX_CHECKPOINT_BYTES = 4 * 1024**3
MAX_DECODED_CHUNK_BYTES = 64 * 1024**2
MAX_TILE_INPUT_BYTES = 512 * 1024**2


def validate_checkpoint_capture_limit(max_bytes, *, option="--max_checkpoint_bytes"):
    if type(max_bytes) is not int or not 1 <= max_bytes < sys.maxsize:
        raise ValueError(
            f"{option} must be a positive byte count below the system read limit"
        )


def plan_decoded_ct_chunk(volume, max_bytes, *, option="--max_decoded_chunk_bytes"):
    """Budget a full storage chunk using the reader that will decode it."""
    if type(max_bytes) is not int or max_bytes < 1:
        raise ValueError(f"{option} must be a positive integer")
    decoded_bytes = volume.decoded_chunk_bytes
    if decoded_bytes > max_bytes:
        raise ValueError(
            f"decoded CT storage chunk for {volume.path} requires "
            f"{decoded_bytes} bytes, exceeding {option}={max_bytes}. "
            "Use a source with smaller chunks or explicitly raise the limit "
            "after checking capacity."
        )
    return {
        "shape_zyx": list(volume.chunks),
        "dtype": volume.dtype.str,
        "bytes": decoded_bytes,
        "max_bytes": max_bytes,
    }


def plan_regional_accumulators(
    width, height, max_accumulator_bytes=MAX_ACCUMULATOR_BYTES
):
    # Budget the maximum of three float32 planes before loading model heads.
    # Runs without fiber output allocate only ink and blend weights.
    return _plan_accumulators(
        width,
        height,
        max_accumulator_bytes,
        count=3,
        dtype="float32",
        element_size=4,
        scope="regional",
        option="--max_accumulator_bytes",
        note=" Sharding tiles does not shrink these arrays.",
    )


def plan_production_accumulators(
    width, height, max_accumulator_bytes, *, dtype, element_size
):
    return _plan_accumulators(
        width,
        height,
        max_accumulator_bytes,
        count=2,
        dtype=dtype,
        element_size=element_size,
        scope="production",
        option="--max-accumulator-bytes",
    )


def _plan_accumulators(
    width,
    height,
    max_accumulator_bytes,
    *,
    count,
    dtype,
    element_size,
    scope,
    option,
    note="",
):
    for name, value in (
        ("width", width),
        ("height", height),
        ("max_accumulator_bytes", max_accumulator_bytes),
        ("element_size", element_size),
    ):
        if type(value) is not int or value < 1:
            raise ValueError(f"{name} must be a positive integer")
    size = width * height * count * element_size
    if size > max_accumulator_bytes:
        raise ValueError(
            f"{scope} accumulator bytes {size} exceed "
            f"max_accumulator_bytes={max_accumulator_bytes}; use a smaller region "
            f"or explicitly raise {option} after checking capacity.{note}"
        )
    return {
        "schema_version": 1,
        "width": width,
        "height": height,
        "accumulator_arrays": count,
        "accumulator_dtype": dtype,
        "accumulator_bytes": size,
        "max_accumulator_bytes": max_accumulator_bytes,
        "whole_process_peak_estimated": False,
    }
