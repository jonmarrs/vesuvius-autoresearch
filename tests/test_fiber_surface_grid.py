"""Synthetic ordered surfaces for the multi-grid #2711 contact check."""

import hashlib
import json

import numpy as np
import pytest

from scripts.fiber_surface_grid import (
    check_quad_support,
    plane_band_area,
    read_surface_grid,
    read_surface_grid_chunks,
)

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


def test_band_crosses_face_without_touching_vertices():
    triangle = np.array([[0, 0, -2], [1, 0, 2], [0, 1, 2]])
    assert not (abs(triangle[:, 2]) <= 1).any()
    # Similar triangles at the two cuts have side fractions 3/4 and 1/4.
    for order in ([0, 1, 2], [2, 1, 0]):
        area = plane_band_area(triangle[order][None], [0, 0, 0], [0, 0, -3], 1)
        assert area == pytest.approx(np.sqrt(33) / 4)


def test_band_weights_unequal_areas_and_includes_coplanar_boundary():
    face = np.array([[0, 0, 1], [2, 0, 1], [0, 1, 1]])
    faces = np.array([face, face * 3, face * 0])
    assert plane_band_area(faces, [0, 0, 2], [0, 0, 1], 1) == 10
    assert plane_band_area(faces, [0, 0, 3], [0, 0, 1], 0) == 9
    assert plane_band_area(faces[:0], [0, 0, 1], [0, 0, 1], 1) == 0


def test_band_cuts_through_middle_vertex():
    face = np.array([[0, 0, 0], [2, 0, 0], [0, 2, 0]])
    assert plane_band_area(
        [face], [0, 0, 0], [1, -1, 0], 1 / np.sqrt(2)
    ) == pytest.approx(1.5)
    assert plane_band_area([face], [0, 0, 0], [1, -1, 0], 0) == 0
    assert plane_band_area([face], [0, 0, 0], [1, 0, 0], 1) == pytest.approx(1.5)


@pytest.mark.parametrize(
    "index,value",
    [
        (0, np.zeros((3, 3))),
        (0, np.full((1, 3, 3), np.nan)),
        (1, [0, 0]),
        (1, [0, 0, np.inf]),
        (2, [0, 0, 0]),
        (2, [0, np.nan, 1]),
        (3, [1]),
        (3, -1),
        (3, np.nan),
        (3, np.inf),
    ],
)
def test_reject_invalid_band(index, value):
    args = [np.eye(3)[None], [0, 0, 0], [1, 1, 1], 1]
    args[index] = value
    with pytest.raises(ValueError):
        plane_band_area(*args)


def test_band_accepts_unsigned_voxel_tolerance():
    face = np.array([[0, 0, 1], [1, 0, 1], [0, 1, 1]])
    assert plane_band_area([face], [0, 0, 0], [0, 0, 1], np.uint8(1)) == 0.5


def test_distinct_quad_origins_can_share_held_out_vertices():
    train = np.array([[True, False]])
    held = np.array([[False, True, True], [False, True, True]])
    assert not (train & held[:-1, :-1]).any()
    with pytest.raises(ValueError, match="excluded vertex"):
        check_quad_support(train, ~held)


@pytest.mark.parametrize("corner", [(1, 2), (1, 3), (2, 2), (2, 3)])
def test_quad_support_checks_each_corner(corner):
    cells = np.zeros((2, 3), bool)
    cells[-1, -1] = True
    allowed = np.ones((3, 4), bool)
    allowed[corner] = False
    with pytest.raises(ValueError, match="excluded vertex"):
        check_quad_support(cells, allowed)


def test_quad_support_counts_unique_vertices():
    mask = np.array([[True, True, False], [False, False, True]])
    allowed = np.ones((3, 4), bool)
    allowed[2, 1] = False
    assert check_quad_support(mask, allowed) == 9
    assert check_quad_support(mask & False, allowed) == 0


@pytest.mark.parametrize("shape", [(0, 3), (2,), (3, 2), (3, 4), (2, 3, 1)])
def test_reject_misaligned_quad_masks(shape):
    with pytest.raises(ValueError):
        check_quad_support(np.ones(shape, bool), np.ones((3, 4), bool))


def test_reject_numeric_masks():
    with pytest.raises(ValueError, match="boolean"):
        check_quad_support(np.ones((2, 3)), np.ones((3, 4), bool))


def streamed(grid, chunks, **overrides):
    path, meta, _ = grid
    kwargs = {
        "surface_id": "surface-A",
        "volume_id": "scan-A",
        "size_bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    return read_surface_grid_chunks(chunks, meta, **(kwargs | overrides))


def test_every_two_chunk_boundary_and_bytewise_stream(grid):
    path, meta, _ = grid
    raw = path.read_bytes()
    expected = read(path, meta)
    for i in range(len(raw) + 1):
        got = streamed(grid, iter([raw[:i], b"", raw[i:]]))
        np.testing.assert_array_equal(got, expected)
        assert got.dtype == np.float32
    np.testing.assert_array_equal(streamed(grid, (bytes([b]) for b in raw)), expected)


def test_stream_must_finish_and_match_manifest(grid):
    raw = grid[0].read_bytes()
    with pytest.raises(ValueError, match="length"):
        streamed(grid, [raw[:-1]])
    with pytest.raises(ValueError, match="length"):
        streamed(grid, [raw, b"!"])
    with pytest.raises(ValueError, match="digest"):
        streamed(grid, [raw[:-1], b"X"])
    with pytest.raises(ValueError, match="length"):
        streamed(grid, [raw.replace(b"width: 3", b"width: 300000000")[:100]])
    with pytest.raises(ValueError, match="volume"):
        streamed(grid, [], volume_id="scan-B")


def test_header_limit_independent_of_chunk_size(grid):
    raw = grid[0].read_bytes().replace(b"width: 3", b"width: " + b"0" * 256 + b"3")
    for chunks in ([raw], [raw[:260], raw[260:]]):
        with pytest.raises(ValueError, match="ordered"):
            streamed(
                grid,
                chunks,
                size_bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(),
            )
