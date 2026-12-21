"""scripts/afv_to_labels.py on small .afv files written to villa's format (volume-cartographer/docs/fiber-collections.md)."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import afv_to_labels as a  # noqa: E402


def write_afv(
    path: Path, fibers: dict[int, np.ndarray], block: int = 256, complete: bool = True
) -> None:
    con = sqlite3.connect(path)
    con.executescript(
        """
        PRAGMA application_id=0x56434643; PRAGMA user_version=1;
        CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE fibers(id INTEGER PRIMARY KEY, name TEXT NOT NULL, family TEXT NOT NULL,
          point_count INTEGER NOT NULL, length REAL NOT NULL, min_x REAL NOT NULL, max_x REAL NOT NULL,
          min_y REAL NOT NULL, max_y REAL NOT NULL, min_z REAL NOT NULL, max_z REAL NOT NULL, annotation TEXT NOT NULL);
        CREATE TABLE blocks(id INTEGER PRIMARY KEY, fiber_id INTEGER NOT NULL, first_segment INTEGER NOT NULL,
          points BLOB NOT NULL, UNIQUE(fiber_id, first_segment));
        CREATE VIRTUAL TABLE block_bounds USING rtree(id, min_x, max_x, min_y, max_y, min_z, max_z);
        """
    )
    con.execute("INSERT INTO metadata VALUES ('complete', ?)", (json.dumps(complete),))
    bid = 0
    for fid, p in fibers.items():
        lo, hi = p.min(0), p.max(0)
        con.execute("INSERT INTO fibers VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (fid, f"f{fid}", "", len(p), 0.0, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], "{}"))  # fmt: skip
        for s in range(0, len(p) - 1, block):
            chunk = p[s : s + block + 1]
            bid += 1
            con.execute(
                "INSERT INTO blocks VALUES (?,?,?,?)",
                (bid, fid, s, chunk.astype("<f8").tobytes()),
            )
            c0, c1 = chunk.min(0), chunk.max(0)
            con.execute(
                "INSERT INTO block_bounds VALUES (?,?,?,?,?,?,?)",
                (bid, c0[0], c1[0], c0[1], c1[1], c0[2], c1[2]),
            )
    con.commit()
    con.close()


def test_blocks_concatenate_without_duplicating_shared_points(tmp_path):
    p = np.stack([np.arange(600.0), np.full(600, 5.0), np.full(600, 7.0)], axis=1)
    write_afv(
        tmp_path / "f.afv", {3: p}, block=256
    )  # three blocks sharing boundary points
    got = a.read_afv(tmp_path / "f.afv")
    assert list(got) == [3] and np.array_equal(got[3], p)


def test_bbox_selects_only_intersecting_fibers(tmp_path):
    near = np.array([[1.0, 1, 1], [5, 1, 1]])
    far = np.array([[100.0, 100, 100], [105, 100, 100]])
    write_afv(tmp_path / "f.afv", {1: near, 2: far})
    got = a.read_afv(tmp_path / "f.afv", (np.array([0, 0, 0]), np.array([10, 10, 10])))
    assert list(got) == [1]


def test_incomplete_file_is_refused(tmp_path):
    write_afv(
        tmp_path / "f.afv", {1: np.array([[0.0, 0, 0], [1, 0, 0]])}, complete=False
    )
    with pytest.raises(ValueError, match="incomplete"):
        a.read_afv(tmp_path / "f.afv")


def test_xyz_to_cube_zyx_with_origin_shift_and_affine():
    xyz = np.array([[10.0, 20.0, 30.0]])
    assert np.array_equal(a.to_cube_zyx(xyz, (5, 5, 5)), [[25.0, 15.0, 5.0]])
    aff = np.eye(4)
    aff[:3, 3] = [1, 2, 3]
    assert np.array_equal(
        a.to_cube_zyx(xyz, (0, 0, 0), aff, shift_zyx=(1, 1, 1)), [[32.0, 21.0, 10.0]]
    )


def test_straight_line_labels_every_voxel_it_crosses_and_nothing_else():
    lab = a.rasterize({7: np.array([[4.0, 4.0, 0.0], [4.0, 4.0, 9.0]])}, (10, 10, 10))
    assert set(np.unique(lab)) == {0, 1}
    assert np.array_equal(np.argwhere(lab == 1), [[4, 4, x] for x in range(10)])


def test_nearest_sample_wins_and_ties_go_to_the_lower_id():
    shape = (8, 8, 8)
    # Two lines through voxel row (3, 3, *): one exactly on it, one 0.4 away; the exact one wins regardless of id.
    lab = a.rasterize(
        {
            1: np.array([[3.4, 3.0, 0.0], [3.4, 3.0, 7.0]]),
            2: np.array([[3.0, 3.0, 0.0], [3.0, 3.0, 7.0]]),
        },
        shape,
    )
    assert np.all(lab[3, 3, :] == 2)
    # Identical lines: the lower fiber id (rank 1) takes every voxel.
    same = np.array([[1.0, 1.0, 0.0], [1.0, 1.0, 7.0]])
    lab = a.rasterize({5: same, 9: same.copy()}, shape)
    assert np.all(lab[1, 1, :] == 1) and not np.any(lab == 2)


def test_points_outside_the_cube_are_dropped():
    lab = a.rasterize({1: np.array([[2.0, 2.0, -5.0], [2.0, 2.0, 3.0]])}, (4, 4, 4))
    assert np.array_equal(np.argwhere(lab == 1), [[2, 2, x] for x in range(4)])


@pytest.mark.parametrize("subset", [False, True])
@pytest.mark.parametrize(
    "damage, reason",
    [
        ("missing middle", "first_segment"),
        ("missing tail", "point_count"),
        ("wrong endpoint", "shared point"),
        ("single point", "block size"),
        ("nonfinite", "nonfinite"),
    ],
)
def test_damaged_blocks_cannot_create_a_false_path(tmp_path, subset, damage, reason):
    path = tmp_path / "damaged.afv"
    p = np.column_stack([np.arange(7.0), np.ones((7, 2))])
    write_afv(path, {3: p}, block=2)
    with sqlite3.connect(path) as db:
        if damage.startswith("missing"):
            db.execute(
                "DELETE FROM blocks WHERE id = ?",
                (2 if damage == "missing middle" else 3,),
            )
        else:
            middle = p[2:5].copy()
            if damage == "wrong endpoint":
                middle[0, 0] += 1
            elif damage == "single point":
                middle = middle[:1]
            else:
                middle[1, 0] = np.nan
            db.execute(
                "UPDATE blocks SET points = ? WHERE id = 2",
                (middle.astype("<f8").tobytes(),),
            )
    db.close()
    # Only the first block intersects. The whole selected path must be sound.
    bbox = (np.zeros(3), np.ones(3)) if subset else None
    with pytest.raises(ValueError, match=f"fiber 3.*{reason}"):
        a.read_afv(path, bbox)


@pytest.mark.parametrize("subset", [False, True])
@pytest.mark.parametrize(
    "section,field,value",
    [
        ("frame", "vc_open_data_source_coordinate_level", 1),
        ("frame", "vc_open_data_source_coordinate_scale_factor", 2),
        ("root", "vc_open_data_source_coordinate_level", 0.5),
        ("root", "vc_open_data_source_coordinate_scale_factor", True),
        ("root", "scale", 0.5),
        ("root", "coordinate_order", "ZYX"),
        ("root", "coordinate_units", "mm"),
    ],
)
def test_native_frame_checks_precede_spatial_selection(
    tmp_path, subset, section, field, value
):
    path = tmp_path / "generator.afv"
    points = np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]])
    write_afv(path, {1: points})
    bbox = (np.full(3, 20.0), np.full(3, 30.0)) if subset else None
    meta = {
        "frame": {"vc_open_data_coordinate_space": "test"},
        "root": {"coordinate_order": "XYZ", "coordinate_units": "voxel"},
    }
    with sqlite3.connect(path) as db:
        db.executemany(
            "INSERT INTO metadata VALUES (?,?)",
            [(k, json.dumps(v)) for k, v in meta.items()],
        )
    assert len(a.read_afv(path, bbox, require_native_frame=True)) == int(not subset)
    meta[section][field] = value
    with db:
        db.execute(
            "UPDATE metadata SET value=? WHERE key=?",
            (json.dumps(meta[section]), section),
        )
    db.close()
    with pytest.raises(ValueError, match=field):
        a.read_afv(path, bbox, require_native_frame=True)


def test_native_frame_cli_refuses_empty_root_before_writing(tmp_path, monkeypatch):
    path = tmp_path / "pilot.afv"
    out = tmp_path / "labels.npy"
    write_afv(path, {1: np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]])})
    with sqlite3.connect(path) as db:
        db.executemany(
            "INSERT INTO metadata VALUES (?,?)",
            [("frame", '{"vc_open_data_coordinate_space":"test"}'), ("root", "{}")],
        )
    db.close()
    args = [
        "afv_to_labels.py",
        str(path),
        "--origin-zyx",
        "0",
        "0",
        "0",
        "--size",
        "4",
        "--out",
        str(out),
    ]
    monkeypatch.setattr(sys, "argv", [*args, "--require-native-frame"])
    with pytest.raises(ValueError, match="coordinate_order"):
        a.main()
    assert not out.exists()
    monkeypatch.setattr(sys, "argv", args)
    assert a.main() == 0
    assert np.load(out).any()


@pytest.mark.parametrize("field", ["frame", "root"])
def test_native_frame_requires_both_objects(tmp_path, field):
    path = tmp_path / "missing.afv"
    write_afv(path, {})
    with sqlite3.connect(path) as db:
        if field == "root":
            db.execute("INSERT INTO metadata VALUES ('frame', '{}')")
    db.close()
    with pytest.raises(ValueError, match=field):
        a.read_afv(path, require_native_frame=True)


@pytest.mark.parametrize("damage", ["missing", "shifted"])
def test_verify_index_finds_hidden_blocks_before_selection(tmp_path, damage):
    path = tmp_path / "spatial.afv"
    p = np.array([[0.1, 0.2, 0.3], [1, 1, 1], [2, 2, 2]])
    write_afv(path, {1: p}, block=1)
    box = (np.zeros(3), np.full(3, 0.5))
    # RTree rounds outwards to float32. Exact equality would reject these bounds.
    np.testing.assert_array_equal(a.read_afv(path, box, verify_block_index=True)[1], p)
    with sqlite3.connect(path) as con:
        if damage == "missing":
            con.execute("DELETE FROM block_bounds WHERE id=1")
        else:
            con.execute("UPDATE block_bounds SET min_y=5, max_y=6 WHERE id=1")
    con.close()
    assert a.read_afv(path, box) == {}
    np.testing.assert_array_equal(a.read_afv(path)[1], p)
    with pytest.raises(ValueError, match="block 1.*bounds"):
        a.read_afv(path, box, verify_block_index=True)


def test_verify_index_stops_before_writing_empty_labels(tmp_path, monkeypatch):
    path, out = tmp_path / "spatial.afv", tmp_path / "labels.npy"
    write_afv(path, {1: np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]])})
    with sqlite3.connect(path) as con:
        con.execute("DELETE FROM block_bounds")
    con.close()
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "afv_to_labels",
            str(path),
            "--size",
            "2",
            "--origin-zyx",
            "0",
            "0",
            "0",
            "--out",
            str(out),
            "--verify-block-index",
        ],
    )
    with pytest.raises(ValueError, match="block 1.*bounds"):
        a.main()
    assert not out.exists()


@pytest.mark.parametrize("damage", ["only block", "last block", "gap", "shared point"])
def test_verify_index_catches_hidden_geometry_damage(tmp_path, damage):
    path = tmp_path / "incomplete.afv"
    points = np.arange(21.0).reshape(7, 3)
    write_afv(path, {3: points}, block=256 if damage == "only block" else 2)
    with sqlite3.connect(path) as db:
        if damage == "shared point":
            block = points[2:5].copy()
            block[0] = block[1]
            db.execute(
                "UPDATE blocks SET points=? WHERE id=2",
                (block.astype("<f8").tobytes(),),
            )
        else:
            bid = {"only block": 1, "last block": 3, "gap": 2}[damage]
            db.execute("DELETE FROM block_bounds WHERE id=?", (bid,))
            db.execute("DELETE FROM blocks WHERE id=?", (bid,))
    db.close()
    # No surviving block intersects this window.
    box = (
        (np.full(3, 18), np.full(3, 20))
        if damage in ("last block", "only block")
        else (np.full(3, 30), np.full(3, 32))
    )
    assert a.read_afv(path, box) == {}
    with pytest.raises(ValueError, match="fiber 3"):
        a.read_afv(path, box, verify_block_index=True)


def test_verify_index_rejects_orphan_blocks(tmp_path):
    path = tmp_path / "orphan.afv"
    points = np.arange(21.0).reshape(7, 3)
    write_afv(path, {1: points, 2: points + 30}, block=2)
    box = (np.zeros(3), np.ones(3) * 4)
    selected = a.read_afv(path, box, verify_block_index=True)
    assert list(selected) == [1]
    np.testing.assert_array_equal(selected[1], points)
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM fibers WHERE id=2")
    db.close()
    with pytest.raises(ValueError, match="missing fiber declaration"):
        a.read_afv(path, box, verify_block_index=True)


@pytest.mark.parametrize("subset", [False, True])
@pytest.mark.parametrize(
    "frame,root",
    [
        ({}, {"vc_open_data_coordinate_space": "scan"}),
        (
            {"vc_open_data_coordinate_space": "other"},
            {"vc_open_data_coordinate_space": "other"},
        ),
        (
            {"vc_open_data_coordinate_space": "scan"},
            {"vc_open_data_coordinate_space": "other"},
        ),
        (
            {"vc_open_data_coordinate_space": "scan"},
            {"vc_open_data_coordinate_space": None},
        ),
    ],
)
def test_expected_coordinate_space_precedes_selection(tmp_path, subset, frame, root):
    path = tmp_path / "surface.afv"
    write_afv(path, {1: np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]])})
    bbox = (np.full(3, 20.0), np.full(3, 30.0)) if subset else None
    root.update(coordinate_order="XYZ", coordinate_units="voxel")
    with sqlite3.connect(path) as db:
        db.executemany(
            "INSERT INTO metadata VALUES (?,?)",
            [("frame", json.dumps(frame)), ("root", json.dumps(root))],
        )
    db.close()
    assert len(a.read_afv(path, bbox, require_native_frame=True)) == int(not subset)
    with pytest.raises(ValueError, match="vc_open_data_coordinate_space"):
        a.read_afv(path, bbox, expected_coordinate_space="scan")


def test_coordinate_space_cli_requires_native_coordinates(tmp_path, monkeypatch):
    path, out = tmp_path / "surface.afv", tmp_path / "labels.npy"
    write_afv(path, {1: np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]])})
    key = "vc_open_data_coordinate_space"
    root = {"coordinate_order": "XYZ", "coordinate_units": "voxel"}
    with sqlite3.connect(path) as db:
        db.executemany(
            "INSERT INTO metadata VALUES (?,?)",
            [("frame", json.dumps({key: "scan"})), ("root", json.dumps(root))],
        )
    args = ["afv_to_labels.py", str(path), "--out", str(out), "--size", "3"]
    args.extend(["--origin-zyx", "0", "0", "0", "--expected-coordinate-space"])
    for wrong in ("other", " "):
        monkeypatch.setattr(sys, "argv", [*args, wrong])
        with pytest.raises(ValueError, match="coordinate_space"):
            a.main()
        assert not out.exists()
    monkeypatch.setattr(sys, "argv", [*args, "scan"])
    assert a.main() == 0
    assert np.load(out).any()
    out.unlink()
    with db:
        db.execute(
            "UPDATE metadata SET value=? WHERE key='root'",
            (json.dumps({**root, key: "scan", "scale": 2}),),
        )
    db.close()
    with pytest.raises(ValueError, match="root.scale"):
        a.main()
    assert not out.exists()


def test_complete_crop_checks_local_zyx_after_transform():
    xyz = np.array([[1.0, 2.0, 3.0], [5.5, 4.0, 4.0]])
    affine = np.eye(4)
    affine[:3, 3] = [20, 30, 40]
    local = a.to_cube_zyx(
        xyz, (40, 30, 20), affine, (3, 2, 1), require_inside_zyx=(2, 3, 5)
    )
    np.testing.assert_array_equal(local, [[0, 0, 0], [1, 2, 4.5]])


@pytest.mark.parametrize(
    "bad", [[0, 0, 128], [0, 128, 0], [256, 0, 0], [-0.01, 0, 0], [0, np.nan, 0]]
)
def test_complete_crop_refuses_a_single_bad_vertex(bad):
    xyz = np.array([[1, 2, 3], bad, [2, 3, 4]], dtype=float)
    with pytest.raises(ValueError, match="outside"):
        a.to_cube_zyx(xyz, (0, 0, 0), require_inside_zyx=(128, 128, 256))


def test_complete_crop_catches_scan_coordinates_before_fitting():
    xyz = np.array([[30.0, 20.0, 4000.0], [90.0, 20.0, 4010.0]])
    # Ordinary regional scoring permits paths that extend beyond the box.
    np.testing.assert_array_equal(a.to_cube_zyx(xyz, (0, 0, 0)), xyz[:, ::-1])
    with pytest.raises(ValueError, match="outside"):
        a.to_cube_zyx(xyz, (0, 0, 0), require_inside_zyx=(128, 128, 256))
    assert a.to_cube_zyx(
        xyz, (4000, 0, 0), require_inside_zyx=(128, 128, 256)
    ).shape == (2, 3)


@pytest.mark.parametrize("shape", [(128, 128), (128, 0, 256), (128, 128, 256.5)])
def test_complete_crop_requires_positive_integer_dimensions(shape):
    with pytest.raises(ValueError, match="shape"):
        a.to_cube_zyx(np.zeros((2, 3)), (0, 0, 0), require_inside_zyx=shape)


def test_verify_index_checks_export_totals_outside_query(tmp_path):
    path = tmp_path / "lost.afv"
    points = np.arange(21.0).reshape(7, 3)
    write_afv(path, {1: points, 2: points + 30}, block=2)
    with sqlite3.connect(path) as db:
        db.executemany(
            "INSERT INTO metadata VALUES (?,?)",
            [("fiber_count", "2"), ("point_count", "14")],
        )
    db.close()
    box = (np.zeros(3), np.full(3, 4))
    # Count each shared block endpoint once, including paths outside the box.
    assert list(a.read_afv(path, box, verify_block_index=True)) == [1]
    with sqlite3.connect(path) as db:
        db.execute(
            "DELETE FROM block_bounds WHERE id IN (SELECT id FROM blocks WHERE fiber_id=2)"
        )
        db.execute("DELETE FROM blocks WHERE fiber_id=2")
        db.execute("DELETE FROM fibers WHERE id=2")
    db.close()
    assert list(a.read_afv(path, box)) == [1]
    with pytest.raises(ValueError, match="fiber_count declares 2, verified 1"):
        a.read_afv(path, box, verify_block_index=True)


@pytest.mark.parametrize(
    "key,value",
    [
        ("point_count", "3"),
        ("point_count", "2.0"),
        ("point_count", "null"),
        ("fiber_count", "true"),
        ("fiber_count", '"1"'),
        ("fiber_count", "oops"),
    ],
)
def test_verify_index_rejects_bad_export_count(tmp_path, key, value):
    path = tmp_path / "count.afv"
    write_afv(path, {1: np.zeros((2, 3))})
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO metadata VALUES (?, ?)", (key, value))
    db.close()
    with pytest.raises(ValueError, match=key):
        a.read_afv(path, verify_block_index=True)


def test_verify_index_accepts_empty_export_with_zero_counts(tmp_path):
    path = tmp_path / "empty.afv"
    write_afv(path, {})
    with sqlite3.connect(path) as db:
        db.executemany(
            "INSERT INTO metadata VALUES (?, '0')", [("fiber_count",), ("point_count",)]
        )
    db.close()
    assert a.read_afv(path, verify_block_index=True) == {}
