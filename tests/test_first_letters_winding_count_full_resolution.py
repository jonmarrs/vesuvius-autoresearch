"""The full-resolution check counts the same rings at both scales, and finds chunks missing from disk."""

import sys
from pathlib import Path

import numpy as np
import zarr

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "repro/first_letters/eligible_band"))
import winding_count_full_resolution as F  # noqa: E402

SIZE = 400
CENTRE = 200.0
RADII = [20, 40, 60, 80, 100, 120, 140]


def _full_resolution_rings(radii: list[int] = RADII) -> np.ndarray:
    yy, xx = np.mgrid[:SIZE, :SIZE]
    r = np.hypot(yy - CENTRE, xx - CENTRE)
    sl = np.zeros((SIZE, SIZE), np.uint8)
    for rad in radii:
        sl[(r >= rad) & (r < rad + 4)] = 255
    return sl


def _level1_sdt(sl0: np.ndarray) -> np.ndarray:
    """A level-1 SDT slice whose sheet (values 1..127) is the full-resolution sheet taken every second voxel."""
    return np.where(sl0[::2, ::2] >= 128, 64, 200).astype(np.uint8)


def test_rings_give_the_same_count_at_both_scales():
    sl0 = _full_resolution_rings()
    got = F.compare(sl0, _level1_sdt(sl0), CENTRE, CENTRE)
    assert got["runs_full_resolution_median"] == got["runs_level1_median"] == len(RADII)
    assert got["level1_sheet_also_sheet_at_full_resolution"] == 1.0


def test_a_ring_only_at_full_resolution_is_counted_there_only():
    sl0 = _full_resolution_rings()
    sdt = _level1_sdt(sl0)
    yy, xx = np.mgrid[:SIZE, :SIZE]
    sl0[np.abs(np.hypot(yy - CENTRE, xx - CENTRE) - 170) < 2] = (
        255  # not in the level-1 sheet
    )
    got = F.compare(sl0, sdt, CENTRE, CENTRE)
    assert got["runs_full_resolution_median"] == len(RADII) + 1
    assert got["runs_level1_median"] == len(RADII)
    assert got["full_resolution_sheet_also_sheet_at_level1"] < 1.0


def test_missing_chunks_are_the_ones_under_the_sheet_not_on_disk(tmp_path):
    # rings out to radius 124 touch all 16 chunks of 100 x 100 but the four corners (nearest corner point: 141)
    sl0 = _full_resolution_rings([20, 60, 100, 120])
    root = zarr.open_group(str(tmp_path / "surface.zarr"), mode="w")
    arr = root.create_dataset(
        "0",
        shape=(4, SIZE, SIZE),
        chunks=(4, 100, 100),
        dtype="u1",
        fill_value=0,
        dimension_separator="/",
    )
    arr[2] = sl0
    sdt = _level1_sdt(sl0)
    need, absent = F.missing_chunks(str(tmp_path / "surface.zarr"), 2, sdt)
    assert (need, absent) == (12, 0)
    (tmp_path / "surface.zarr" / "0" / "0" / "1" / "1").unlink()
    assert F.missing_chunks(str(tmp_path / "surface.zarr"), 2, sdt) == (12, 1)
