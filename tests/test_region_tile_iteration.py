"""Regional sharding preserves coverage/order without allocating the full grid."""

import tracemalloc
from itertools import islice
from types import SimpleNamespace

import pytest

from vesuvius_autoresearch.core.inference import (
    iter_tile_starts,
    region_tiles,
    tile_starts,
)


def _args(height, width, stride, parts=1, part=0):
    return SimpleNamespace(
        height=height, width=width, stride=stride, num_parts=parts, part_id=part
    )


def _expected(height, width, size, stride):
    # A complete regular grid plus an explicit final edge, in row-major order.
    ys = sorted({*range(0, height - size + 1, stride), height - size})
    xs = sorted({*range(0, width - size + 1, stride), width - size})
    return [(y, x) for y in ys for x in xs]


@pytest.mark.parametrize("length,expected", [(8, [0]), (12, [0, 4]), (13, [0, 4, 5])])
def test_streamed_axis_starts_include_the_final_edge_once(length, expected):
    assert isinstance(tile_starts(length, 8, 4), list)
    assert list(iter_tile_starts(length, 8, 4)) == tile_starts(length, 8, 4) == expected


def test_streamed_axis_starts_have_a_small_memory_footprint():
    tracemalloc.start()
    try:
        starts = list(islice(iter_tile_starts(2_000_008, 8, 1), 3))
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert starts == [0, 1, 2]
    assert peak < 256 * 1024, f"axis planning allocated {peak:,} traced bytes"


@pytest.mark.parametrize("shape,stride", [((8, 8), 8), ((11, 13), 4), ((19, 25), 3)])
@pytest.mark.parametrize("parts", [1, 2, 5])
def test_shards_preserve_row_major_order_and_partition_every_tile(shape, stride, parts):
    height, width = shape
    full = _expected(height, width, 8, stride)
    observed = {}
    for part in range(parts):
        args = _args(height, width, stride, parts, part)
        expected = full[part::parts]
        if not expected:
            with pytest.raises(ValueError, match="no tiles"):
                region_tiles(args, 8)
            continue
        tiles = region_tiles(args, 8)
        assert list(tiles) == expected
        assert len(tiles) == len(expected) == args.tiles_processed
        assert args.tiles_total == len(full)
        assert tiles[0] == expected[0]
        assert tiles[-1] == expected[-1]
        assert list(tiles[1::2]) == expected[1::2]
        with pytest.raises(IndexError):
            _ = tiles[len(expected)]
        observed.update({part + i * parts: tile for i, tile in enumerate(tiles)})
    assert [observed[i] for i in range(len(full))] == full


def test_shard_planning_has_a_small_memory_footprint():
    args = _args(2000, 2000, 8, 5, 2)
    tracemalloc.start()
    try:
        tiles = region_tiles(args, 32)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert args.tiles_total == 61_009
    assert len(tiles) == len(range(2, 61_009, 5))
    assert peak < 256 * 1024, f"tile planning allocated {peak:,} traced bytes"


# --- review of #572: the region check's deferred z and its nonnegative origin ------------------------------------


def _region(**changes):
    values = {
        "width": 8,
        "height": 8,
        "stride": 4,
        "x": 0,
        "y": 0,
        "z": None,
        "part_id": 0,
        "num_parts": 1,
    }
    return SimpleNamespace(**{**values, **changes})


def test_the_region_check_defers_z_only_while_automatic_depth_has_no_source():
    """A missing z is allowed only when automatic depth is asked for and no source is open yet; once the source's
    shape is known, z is required like every other origin."""
    from vesuvius_autoresearch.core.inference import validate_region

    validate_region(_region(), 8, 2, allow_auto_z=True)
    with pytest.raises(ValueError, match="z must be a nonnegative integer"):
        validate_region(_region(), 8, 2)
    with pytest.raises(ValueError, match="z must be a nonnegative integer"):
        validate_region(_region(), 8, 2, (6, 24, 24), allow_auto_z=True)
    validate_region(_region(z=0), 8, 2, (6, 24, 24), allow_auto_z=True)


@pytest.mark.parametrize("name", ["x", "y", "part_id"])
def test_the_region_check_refuses_a_negative_origin_or_part(name):
    from vesuvius_autoresearch.core.inference import validate_region

    validate_region(_region(z=0), 8, 2)
    with pytest.raises(ValueError, match=f"{name} must be a nonnegative integer"):
        validate_region(_region(z=0, **{name: -1}), 8, 2)
