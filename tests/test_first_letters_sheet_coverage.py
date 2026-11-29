"""sheet_coverage.py on a synthetic scroll: rings of predicted sheet, and cylinders standing on chosen rings."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
import tifffile
import zarr

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "sheet_coverage", ROOT / "repro/first_letters/eligible_band/sheet_coverage.py"
)
assert _spec and _spec.loader
sc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sc)

AX = AY = 400.0  # working voxels; the grid (SDT level 1) centre is 200, 200
RINGS = list(
    range(40, 160, 10)
)  # grid radii of the 12 rings; each is 2 grid voxels thick
Z0 = 20.0


def _slice() -> np.ndarray:
    yy, xx = np.mgrid[0:400, 0:400]
    r = np.hypot(xx - AX / 2, yy - AY / 2)
    sl = np.full((400, 400), 140, np.uint8)  # data, outside every sheet
    for ring in RINGS:
        sl[(r >= ring) & (r < ring + 2)] = 120  # inside a sheet
    return sl


def _cylinder(tmp: Path, name: str, grid_radius: float, tilt: float = 0.0) -> str:
    """A tifxyz winding standing on a ring: 3 rows (z 0, 20, 40) by 720 columns round the axis."""
    d = tmp / name
    d.mkdir()
    th = np.deg2rad(np.arange(720) / 2)
    rw = 2 * (grid_radius + 1) + tilt  # working voxels, the ring's middle
    zs = np.array([0.0, 20.0, 40.0])[:, None] * np.ones((1, 720))
    x = AX + rw * np.cos(th)[None, :] * np.ones((3, 1))
    y = AY + rw * np.sin(th)[None, :] * np.ones((3, 1))
    for c, a in (("x", x), ("y", y), ("z", zs)):
        tifffile.imwrite(d / f"{c}.tif", a.astype(np.float32))
    return str(d)


def test_the_cut_is_the_curve_at_z(tmp_path):
    p = sc.cut(_cylinder(tmp_path, "w", 50), Z0)
    r = np.hypot(p[:, 0] - AX, p[:, 1] - AY)
    assert len(p) >= 720 and np.allclose(r, 2 * 51, atol=1e-3)


def test_coverage_counts_the_rings_each_set_stands_on(tmp_path):
    every = [_cylinder(tmp_path, f"a{r}", r) for r in RINGS]
    half = [_cylinder(tmp_path, f"b{r}", r) for r in RINGS[::2]]
    twice = half + [_cylinder(tmp_path, "c40", RINGS[0], tilt=1.0)]
    out = sc.coverage(
        _slice(), AX, AY, Z0, [("every", every), ("half", half), ("twice", twice)]
    )
    assert out["range_from"] == "every" and out["degrees_with_range"] == 360
    s = out["sets"]
    assert s["every"]["runs_counted"] == 360 * len(RINGS)
    assert s["every"]["covered_share"] == 1.0
    assert s["every"]["covered_by_two_or_more_share"] == 0.0
    assert s["half"]["covered_share"] == 0.5
    # one ring carries two windings: 1 of the 12 rings at every degree
    assert s["twice"]["covered_by_two_or_more_share"] == pytest.approx(1 / 12, abs=1e-4)
    assert s["twice"]["covered_share"] == 0.5


def test_runs_outside_the_first_sets_range_are_not_counted(tmp_path):
    inner = [_cylinder(tmp_path, f"i{r}", r) for r in RINGS[2:6]]  # rings 60 to 90 only
    out = sc.coverage(_slice(), AX, AY, Z0, [("inner", inner)])
    assert out["sets"]["inner"]["runs_counted"] == 360 * 4
    assert out["sets"]["inner"]["covered_share"] == 1.0
    assert out["sets"]["inner"]["covered_share_by_third_of_range"] == [1.0, 1.0, 1.0]


def test_the_command_reads_level_1_of_the_sdt_and_writes_numbers_only(tmp_path):
    g = zarr.open_group(str(tmp_path / "sdt.zarr"), mode="w")
    level1 = g.create_dataset(
        "1", shape=(30, 400, 400), dtype=np.uint8, chunks=(8, 128, 128)
    )
    level1[int(Z0 / 2)] = _slice()
    umb = {
        "control_points": [{"x": AX, "y": AY, "z": 0.0}, {"x": AX, "y": AY, "z": 100.0}]
    }
    (tmp_path / "umb.json").write_text(json.dumps(umb))
    lst = tmp_path / "every.txt"
    lst.write_text("\n".join(_cylinder(tmp_path, f"a{r}", r) for r in RINGS) + "\n")
    out = tmp_path / "out.json"
    res = sc.main(
        [
            str(tmp_path / "sdt.zarr"),
            str(tmp_path / "umb.json"),
            str(Z0),
            str(out),
            f"every={lst}",
        ]
    )
    assert json.loads(out.read_text()) == res
    assert (
        res["axis_xy_working"] == [AX, AY]
        and res["sets"]["every"]["covered_share"] == 1.0
    )


# --- each rule on its own ---------------------------------------------------------------------------------------


def _winding(tmp: Path, name: str, x, y, z) -> str:
    d = tmp / name
    d.mkdir()
    for c, a in (("x", x), ("y", y), ("z", z)):
        tifffile.imwrite(d / f"{c}.tif", np.asarray(a, np.float32))
    return str(d)


def test_the_axis_is_read_in_order_of_height():
    umb = {
        "control_points": [
            {"x": 300.0, "y": 30.0, "z": 100.0},
            {"x": 100.0, "y": 10.0, "z": 0.0},
            {"x": 200.0, "y": 20.0, "z": 50.0},
        ]
    }
    assert sc.axis_at(umb, 25.0) == (150.0, 15.0)


def test_the_cut_crosses_z_along_a_row_too(tmp_path):
    # Two rows whose z climbs along the columns: only the edges along each row cross z = 22.
    j = np.arange(5, dtype=float)
    x = np.stack([100 + 10 * j, 100 + 10 * j])
    y = np.stack([np.full(5, 50.0), np.full(5, 60.0)])
    z = np.stack([10 * j, 10 * j])
    p = sc.cut(_winding(tmp_path, "w", x, y, z), 22.0)
    # z 20 to 30 between columns 2 and 3, a fifth of the way: x 122, on each row.
    assert sorted(map(tuple, np.round(p, 6))) == [(122.0, 50.0), (122.0, 60.0)]


def test_the_cut_interpolates_along_a_slanted_edge(tmp_path):
    # One column, its two nodes 20 voxels apart in x as well as z: the cut at z 15 is a quarter of the way.
    x, y, z = [[100.0], [120.0]], [[50.0], [70.0]], [[10.0], [30.0]]
    p = sc.cut(_winding(tmp_path, "w", x, y, z), 15.0)
    assert np.round(p, 6).tolist() == [[105.0, 55.0]]


def test_a_sheet_is_values_1_to_127_and_a_run_ends_where_it_ends():
    sl = np.full((100, 100), 140, np.uint8)
    for start, value in ((10, 1), (20, 127), (30, 128), (40, 0)):
        sl[50, 50 + start : 50 + start + 2] = value
    runs = sc.sheet_runs(sl, 50.0, 50.0)
    assert runs[0].tolist() == [[10, 11], [20, 21]]


def _ring_winding(
    tmp: Path, name: str, grid_radius: float, rows=(0.0, 20.0, 40.0), cols=720
) -> str:
    th = np.deg2rad(np.arange(cols) * 360.0 / cols)
    rw = 2 * (grid_radius + 1)
    zs = np.array(rows)[:, None] * np.ones((1, cols))
    x = AX + rw * np.cos(th)[None, :] * np.ones((len(rows), 1))
    y = AY + rw * np.sin(th)[None, :] * np.ones((len(rows), 1))
    return _winding(tmp, name, x, y, zs)


def test_a_ray_needs_two_cut_points_of_the_first_set_for_a_range(tmp_path):
    # One winding of two rows and one column a degree: each ray sees a single cut point, so no ray has a range.
    one = [_ring_winding(tmp_path, "o", RINGS[0], rows=(10.0, 40.0), cols=360)]
    out = sc.coverage(_slice(), AX, AY, Z0, [("one", one)])
    assert out["degrees_with_range"] == 0
    assert (
        out["sets"]["one"]["runs_counted"] == 0
        and out["sets"]["one"]["covered_share"] == 0.0
    )
    # Two such windings give every ray its two points, and a range.
    two = one + [_ring_winding(tmp_path, "p", RINGS[1], rows=(10.0, 40.0), cols=360)]
    assert (
        sc.coverage(_slice(), AX, AY, Z0, [("two", two)])["degrees_with_range"] == 360
    )


def test_each_third_of_the_range_and_each_share_is_kept_to_four_decimals(tmp_path):
    every = [_cylinder(tmp_path, f"a{r}", r) for r in RINGS]
    inner = [
        _cylinder(tmp_path, f"i{r}", r) for r in RINGS[:4]
    ]  # rings 40 to 70: the inner third
    twice = inner + [_cylinder(tmp_path, "t40", RINGS[0], tilt=1.0)]
    out = sc.coverage(
        _slice(), AX, AY, Z0, [("every", every), ("inner", inner), ("twice", twice)]
    )
    s = out["sets"]
    assert s["inner"] == {
        "windings": 4,
        "runs_counted": 360 * 12,
        "covered_share": 0.3333,
        "covered_by_two_or_more_share": 0.0,
        "covered_share_by_third_of_range": [1.0, 0.0, 0.0],
    }
    assert (
        s["twice"]["windings"] == 5
        and s["twice"]["covered_by_two_or_more_share"] == 0.0833
    )


def test_the_command_reads_the_slice_nearest_z_and_skips_blank_lines(tmp_path):
    z0 = 23.0  # level 1 slice 11.5, rounded to 12
    g = zarr.open_group(str(tmp_path / "sdt.zarr"), mode="w")
    level1 = g.create_dataset(
        "1", shape=(30, 400, 400), dtype=np.uint8, chunks=(8, 128, 128)
    )
    level1[12] = _slice()
    umb = {
        "control_points": [
            {"x": AX, "y": AY, "z": 0.0},
            {"x": AX + 0.4, "y": AY, "z": 100.0},
        ]
    }
    (tmp_path / "umb.json").write_text(json.dumps(umb))
    folder = tmp_path / "lists=a"  # a path with "=" in it
    folder.mkdir()
    lst = folder / "every.txt"
    lst.write_text("\n\n".join(_cylinder(tmp_path, f"a{r}", r) for r in RINGS) + "\n\n")
    res = sc.main([str(tmp_path / "sdt.zarr"), str(tmp_path / "umb.json"), str(z0), str(tmp_path / "o.json"),
                   f"every={lst}"])  # fmt: skip
    assert res["axis_xy_working"] == [400.1, 400.0]
    assert res["sets"]["every"]["windings"] == 12
    assert (
        res["sets"]["every"]["runs_counted"] == 360 * 12
        and res["sets"]["every"]["covered_share"] == 1.0
    )


def test_the_command_needs_its_four_arguments_and_a_set(tmp_path):
    import subprocess
    import sys

    script = ROOT / "repro/first_letters/eligible_band/sheet_coverage.py"
    run = subprocess.run([sys.executable, str(script), "a", "b", "20", "o.json"], capture_output=True, text=True,
                         timeout=120, cwd=tmp_path)  # fmt: skip
    assert run.returncode == 1 and "usage: sheet_coverage.py SDT_ZARR" in run.stderr
