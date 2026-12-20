"""Finding 147, after the verdict (not registered): does counting at full resolution change the sheet count?

usage: winding_count_full_resolution.py SURFACE_ZARR SDT_ZARR UMBILICUS_JSON Z_WORKING OUT_JSON

At one slice, the predicted-sheet runs along `winding_count.py`'s 360 rays are counted on the SDT at level 1 (exactly
as `winding_count.py`), and on the surface prediction itself at full resolution (group 0, sheet = values >= 128, one
working voxel a step), once over the whole slice and once only where the level-1 SDT has data (not 0, its no-data
value), which is the ground the level-1 count can see. The overlap of the two sheets is measured over every voxel:
each level-1 voxel against its 2 x 2 full-resolution block. Also records the full-resolution chunks the rays cross,
which of them are not on disk, and how many of those the surface's own level 1 (group 1, which must be complete on
disk) shows sheet in: a chunk not on disk reads as the fill value, so only a chunk with no level-1 sheet over it can be
taken as empty. Numbers only; no CT, ink or image is read.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import zarr

sys.path.insert(0, str(Path(__file__).resolve().parent))
import winding_count as W  # noqa: E402


def _ray_points(
    shape: tuple[int, ...], cx: float, cy: float
) -> Iterator[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """The 360 rays' sample points over a full-resolution slice, one working voxel a step, with an in-bounds mask."""
    radii = np.arange(0, int(min(shape) * 0.75))
    for a in np.deg2rad(np.arange(360)):
        xs = np.round(cx + radii * np.cos(a)).astype(int)
        ys = np.round(cy + radii * np.sin(a)).astype(int)
        ok = (xs >= 0) & (xs < shape[1]) & (ys >= 0) & (ys < shape[0])
        yield ys, xs, ok


def full_resolution_rays(sheet: np.ndarray, cx: float, cy: float) -> list[np.ndarray]:
    """The same 360 rays over a boolean full-resolution sheet."""
    rays = []
    for ys, xs, ok in _ray_points(sheet.shape, cx, cy):
        s = np.zeros(len(ys), bool)
        s[ok] = sheet[ys[ok], xs[ok]]
        rays.append(s)
    return rays


def _median_p10_p90(counts: list[int]) -> tuple[float, list[float]]:
    return float(np.median(counts)), [
        float(np.percentile(counts, 10)),
        float(np.percentile(counts, 90)),
    ]


def compare(sl0: np.ndarray, sl1: np.ndarray, ax: float, ay: float) -> dict:
    assert sl0.shape == (2 * sl1.shape[0], 2 * sl1.shape[1]), (
        "the full-resolution slice must be twice the level-1 slice"
    )
    s0 = sl0 >= 128
    l1 = (sl1 >= 1) & (sl1 < 128)
    data1 = sl1 != 0

    def up(a: np.ndarray) -> np.ndarray:
        return np.repeat(np.repeat(a, 2, axis=0), 2, axis=1)

    block = s0.reshape(sl1.shape[0], 2, sl1.shape[1], 2).mean(axis=(1, 3))
    outside = s0 & ~up(l1)
    n0, n0_p = _median_p10_p90([W.runs(s) for s in full_resolution_rays(s0, ax, ay)])
    n0d, n0d_p = _median_p10_p90(
        [W.runs(s) for s in full_resolution_rays(s0 & up(data1), ax, ay)]
    )
    n1, n1_p = _median_p10_p90([W.runs(s) for s in W.sheet_rays(sl1, ax / 2, ay / 2)])

    def share(x: np.ndarray) -> float | None:
        return round(float(x.mean()), 4) if x.size else None

    return {
        "runs_full_resolution_median": n0,
        "runs_full_resolution_p10_p90": n0_p,
        "runs_full_resolution_where_level1_has_data_median": n0d,
        "runs_full_resolution_where_level1_has_data_p10_p90": n0d_p,
        "runs_level1_median": n1,
        "runs_level1_p10_p90": n1_p,
        "level1_sheet_voxels": int(l1.sum()),
        "level1_sheet_with_full_resolution_sheet_in_its_block": share(block[l1] > 0),
        "level1_sheet_block_share_that_is_sheet": share(block[l1]),
        "full_resolution_sheet_voxels": int(s0.sum()),
        "full_resolution_sheet_under_level1_sheet": share(up(l1)[s0]),
        "full_resolution_sheet_outside_level1_sheet_on_level1_nodata": share(
            ~up(data1)[outside]
        ),
    }


def ray_chunks(surface: str, z: int, ax: float, ay: float) -> dict:
    """The full-resolution chunks the rays cross at slice z; those not on disk; and those of them with level-1 sheet."""
    group = zarr.open(surface, mode="r")
    arr = group["0"]
    cz, cy, cx = arr.chunks
    need: set[tuple[int, int]] = set()
    for ys, xs, ok in _ray_points(arr.shape[1:], ax, ay):
        need |= {
            (int(y) // cy, int(x) // cx) for y, x in zip(ys[ok], xs[ok], strict=True)
        }
    root = Path(surface) / "0" / str(z // cz)
    absent = [c for c in need if not (root / str(c[0]) / str(c[1])).is_file()]
    level1 = np.asarray(group["1"][z // 2]) >= 128
    with_sheet = [
        (y, x)
        for y, x in absent
        if level1[
            y * cy // 2 : (y + 1) * cy // 2, x * cx // 2 : (x + 1) * cx // 2
        ].any()
    ]
    return {
        "ray_chunks_needed": len(need),
        "ray_chunks_not_on_disk": len(absent),
        "ray_chunks_not_on_disk_with_level1_sheet": len(with_sheet),
    }


def main() -> None:
    surface, sdt, umb, z, out = (
        sys.argv[1],
        sys.argv[2],
        sys.argv[3],
        int(sys.argv[4]),
        sys.argv[5],
    )
    assert z % 2 == 0, "the slice must lie on the level-1 grid"
    ax, ay = W.axis_at(json.loads(Path(umb).read_text()), z)
    sl0 = np.asarray(zarr.open(surface, mode="r")["0"][z])
    sl1 = np.asarray(zarr.open(sdt, mode="r")["1"][z // 2])
    result = {
        "z_working": z,
        "axis_xy_working": [round(ax, 1), round(ay, 1)],
        **compare(sl0, sl1, ax, ay),
        **ray_chunks(surface, z, ax, ay),
        "inputs": {"surface": surface, "sdt": sdt, "umbilicus": umb},
    }
    Path(out).write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
