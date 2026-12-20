"""The full-resolution check counts the same rings at both scales, and finds the chunks along its rays that are
not on disk but hold sheet at level 1."""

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
    assert got["runs_full_resolution_where_level1_has_data_median"] == len(RADII)
    assert got["level1_sheet_with_full_resolution_sheet_in_its_block"] == 1.0
    # a ring 4 voxels wide starting on an even radius fills most, not all, of the 2 x 2 blocks under it
    assert 0.5 < got["level1_sheet_block_share_that_is_sheet"] < 1.0


def test_a_ring_only_at_full_resolution_is_counted_there_only():
    sl0 = _full_resolution_rings()
    sdt = _level1_sdt(sl0)
    yy, xx = np.mgrid[:SIZE, :SIZE]
    sl0[np.abs(np.hypot(yy - CENTRE, xx - CENTRE) - 170) < 2] = (
        255  # not in the level-1 sheet
    )
    got = F.compare(sl0, sdt, CENTRE, CENTRE)
    assert got["runs_full_resolution_median"] == len(RADII) + 1
    assert got["runs_full_resolution_where_level1_has_data_median"] == len(RADII) + 1
    assert got["runs_level1_median"] == len(RADII)
    assert got["full_resolution_sheet_under_level1_sheet"] < 1.0
    assert got["full_resolution_sheet_outside_level1_sheet_on_level1_nodata"] == 0.0


def test_a_ring_where_level1_has_no_data_is_left_out_of_the_data_only_count():
    sl0 = _full_resolution_rings()
    sdt = _level1_sdt(sl0)
    yy, xx = np.mgrid[:SIZE, :SIZE]
    sl0[np.abs(np.hypot(yy - CENTRE, xx - CENTRE) - 170) < 2] = 255
    r1 = np.hypot(yy[::2, ::2] - CENTRE, xx[::2, ::2] - CENTRE)
    sdt[r1 > 160] = 0  # the SDT's no-data value
    got = F.compare(sl0, sdt, CENTRE, CENTRE)
    assert got["runs_full_resolution_median"] == len(RADII) + 1
    assert got["runs_full_resolution_where_level1_has_data_median"] == len(RADII)
    # the ring at 170 lies wholly on no-data; the rest of the sheet outside the level-1 sheet is the inner rings'
    # edges (2 x 2 blocks only partly sheet), which keep their data: 0.0 in the test above
    assert (
        0.5 < got["full_resolution_sheet_outside_level1_sheet_on_level1_nodata"] < 1.0
    )


def _surface(tmp_path: Path, sl0: np.ndarray) -> str:
    path = str(tmp_path / "surface.zarr")
    root = zarr.open_group(path, mode="w")
    for name, size, chunk, sl in (
        ("0", SIZE, 100, sl0),
        ("1", SIZE // 2, 50, sl0[::2, ::2]),
    ):
        arr = root.create_dataset(
            name,
            shape=(4, size, size),
            chunks=(4, chunk, chunk),
            dtype="u1",
            fill_value=0,
            dimension_separator="/",
            write_empty_chunks=False,
        )
        arr[2 if name == "0" else 1] = sl
    return path


def test_ray_chunks_flags_only_a_chunk_not_on_disk_that_level1_shows_sheet_in(tmp_path):
    # rings out to radius 124: the four corner chunks of 100 x 100 hold no sheet (nearest corner point: 141), so with
    # empty chunks not written they are not on disk; the rays (out to 300) cross all 16
    sl0 = _full_resolution_rings([20, 60, 100, 120])
    path = _surface(tmp_path, sl0)
    assert F.ray_chunks(path, 2, CENTRE, CENTRE) == {
        "ray_chunks_needed": 16,
        "ray_chunks_not_on_disk": 4,
        "ray_chunks_not_on_disk_with_level1_sheet": 0,
    }
    (tmp_path / "surface.zarr" / "0" / "0" / "1" / "1").unlink()
    assert F.ray_chunks(path, 2, CENTRE, CENTRE) == {
        "ray_chunks_needed": 16,
        "ray_chunks_not_on_disk": 5,
        "ray_chunks_not_on_disk_with_level1_sheet": 1,
    }
