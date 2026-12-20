"""Finding 147's winding counter on synthetic concentric sheets, against outer_sheets.py."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import tifffile
import zarr

ROOT = Path(__file__).resolve().parents[1]
BAND = ROOT / "repro/first_letters/eligible_band"


def _load():
    spec = importlib.util.spec_from_file_location(
        "winding_count", BAND / "winding_count.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def band(tmp_path):
    """Rings 2 grid voxels thick at radii 10, 20, ..., 100 around (128, 128); windings at radii 55 and 75."""
    n, cx, cy = 256, 128.0, 128.0
    yy, xx = np.mgrid[:n, :n]
    rr = np.hypot(xx - cx, yy - cy)
    sl = np.zeros((n, n), np.uint8)
    sl[rr < 105] = 140  # data, off the sheet
    for k in range(1, 11):
        sl[np.abs(rr - 10 * k) < 1.0] = 64  # on a predicted sheet (1..127)
    root = zarr.open_group(str(tmp_path / "sdt.zarr"), mode="w")
    level = root.create_dataset("1", shape=(4, n, n), dtype=np.uint8, chunks=(1, n, n))
    level[...] = np.stack([sl] * 4)
    z = 4.0  # working voxels; grid slice 2
    (tmp_path / "umbilicus.json").write_text(
        json.dumps(
            {
                "control_points": [
                    {"z": 0, "x": 2 * cx, "y": 2 * cy},
                    {"z": 100, "x": 2 * cx, "y": 2 * cy},
                ]
            }
        )
    )
    fitted = tmp_path / "fitted"
    for idx, radius in ((55, 55.0), (75, 75.0)):
        w = fitted / f"w{idx:03d}"
        w.mkdir(parents=True)
        t = np.deg2rad(np.arange(0, 360, 0.25))
        x = (2 * (cx + radius * np.cos(t))).reshape(1, -1).astype(np.float32)
        y = (2 * (cy + radius * np.sin(t))).reshape(1, -1).astype(np.float32)
        tifffile.imwrite(w / "x.tif", x)
        tifffile.imwrite(w / "y.tif", y)
        tifffile.imwrite(w / "z.tif", np.full_like(x, z))
    return tmp_path, z


def test_counts_rings_from_the_axis_inside_and_beyond(band):
    tmp, z = band
    r = _load().measure(
        str(tmp / "sdt.zarr"), str(tmp / "umbilicus.json"), z, str(tmp / "fitted")
    )
    assert r["estimate_runs_from_axis_median"] == 10
    w55, w75 = r["windings"]["w055"], r["windings"]["w075"]
    assert (w55["sheet_runs_inside_median"], w55["sheet_runs_beyond_median"]) == (5, 5)
    assert (w75["sheet_runs_inside_median"], w75["sheet_runs_beyond_median"]) == (7, 3)
    # index + runs beyond: 55 + 5 and 75 + 3; these windings are not numbered from the axis like the rings
    assert r["reference_outermost_sheet_index_median"] == np.median([60, 78])
    assert r["estimate_minus_reference"] == 10 - 69


def test_runs_beyond_are_outer_sheets_py_s(band):
    tmp, z = band
    r = _load().measure(
        str(tmp / "sdt.zarr"), str(tmp / "umbilicus.json"), z, str(tmp / "fitted")
    )
    out = subprocess.run(
        [sys.executable, str(BAND / "outer_sheets.py"), str(tmp / "sdt.zarr"), str(tmp / "umbilicus.json"), str(z),
         str(tmp / "fitted/w055"), str(tmp / "fitted/w075")],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    theirs = json.loads(out.stdout)["windings"]
    for name in ("w055", "w075"):
        assert (
            r["windings"][name]["sheet_runs_beyond_median"]
            == theirs[name]["sheet_runs_beyond_median"]
        )
        assert (
            r["windings"][name]["radius_working_median"]
            == theirs[name]["radius_working_median"]
        )


def test_a_winding_with_nothing_beyond_is_left_out_of_the_reference(band):
    tmp, z = band
    w = tmp / "fitted/w120"
    w.mkdir()
    t = np.deg2rad(np.arange(0, 360, 0.25))
    for name, v in (
        ("x", 2 * (128 + 110 * np.cos(t))),
        ("y", 2 * (128 + 110 * np.sin(t))),
        ("z", np.full_like(t, z)),
    ):
        tifffile.imwrite(w / f"{name}.tif", v.reshape(1, -1).astype(np.float32))
    r = _load().measure(
        str(tmp / "sdt.zarr"), str(tmp / "umbilicus.json"), z, str(tmp / "fitted")
    )
    assert r["windings"]["w120"]["sheet_runs_beyond_median"] == 0
    assert r["reference_windings_used"] == 2
