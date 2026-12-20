"""Synthetic ordered surfaces for the multi-grid #2711 contact check."""

import hashlib
import json

import numpy as np
import pytest

from scripts.fiber_surface_grid import read_surface_grid

HEADER = b"width: 3\nheight: 2\ndim: 3\nordered: true\ntype: double\nversion: 1\n<>\n"


@pytest.fixture
def grid(tmp_path):
    meta = tmp_path / "meta.json"
    meta.write_text(
        json.dumps({"type": "seg", "uuid": "surface-A", "volume": "scan-A"})
    )
    path = tmp_path / "pointset.vcps"
    p = np.arange(18, dtype="<f8").reshape(2, 3, 3)
    p[0, 1] = -1
    path.write_bytes(HEADER + p.tobytes())
    return path, meta, p


def read(path, meta, **overrides):
    params = {
        "surface_id": "surface-A",
        "volume_id": "scan-A",
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    return read_surface_grid(path, meta, **(params | overrides))


def test_grid_preserves_order_and_missing_vertex(grid):
    path, meta, xyz = grid
    points = read(path, meta)
    assert points.dtype == np.float32
    np.testing.assert_array_equal(points, xyz)


@pytest.mark.parametrize(
    "kwargs,reason",
    [
        ({"surface_id": "surface-B"}, "uuid"),
        ({"volume_id": "scan-B"}, "volume"),
        ({"sha256": "0" * 64}, "digest"),
    ],
)
def test_refuse_another_grid_or_scan(grid, kwargs, reason):
    path, meta, _ = grid
    with pytest.raises(ValueError, match=reason):
        read(path, meta, **kwargs)


@pytest.mark.parametrize(
    "old,new",
    [
        (b"true", b"false"),
        (b"dim: 3", b"dim: 2"),
        (b"double", b"float"),
        (b"width: 3", b"width: 1"),
    ],
)
def test_check_order_and_shape_even_with_matching_hash(grid, old, new):
    path, meta, _ = grid
    path.write_bytes(path.read_bytes().replace(old, new))
    with pytest.raises(ValueError, match="ordered|dimensions"):
        read(path, meta)


@pytest.mark.parametrize("size", [-1, 1])
def test_payload_must_match_declared_size(grid, size):
    path, meta, _ = grid
    data = path.read_bytes()
    path.write_bytes(data[:-1] if size < 0 else data + b"0")
    with pytest.raises(ValueError, match="length"):
        read(path, meta)


@pytest.mark.parametrize("bad", [np.nan, np.inf, 1e300])
def test_check_index_precision(grid, bad):
    path, meta, p = grid
    p[1, 2, 0] = bad
    path.write_bytes(HEADER + p.tobytes())
    with pytest.raises(ValueError, match="nonfinite"):
        read(path, meta)


def test_reject_valid_same_size_substitution(grid):
    path, meta, xyz = grid
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    path.write_bytes(HEADER + xyz[::-1].tobytes())
    with pytest.raises(ValueError, match="digest"):
        read(path, meta, sha256=digest)


def test_refuse_non_surface_metadata(grid):
    path, meta, _ = grid
    meta.write_text(
        json.dumps({"type": "vol", "uuid": "surface-A", "volume": "scan-A"})
    )
    with pytest.raises(ValueError, match="segmentation"):
        read(path, meta)
