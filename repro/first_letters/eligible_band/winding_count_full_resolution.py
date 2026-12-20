"""Finding 147, after the verdict (not registered): does counting at full resolution change the sheet count?

usage: winding_count_full_resolution.py SURFACE_ZARR SDT_ZARR UMBILICUS_JSON Z_WORKING OUT_JSON

At one slice, the predicted-sheet runs along `winding_count.py`'s 360 rays are counted twice: on the SDT at level 1
(exactly as `winding_count.py`), and on the surface prediction itself at full resolution (group 0, sheet = values
>= 128, one working voxel a step). Also records whether the full-resolution chunks the slice needs are all on disk
and how the two sheets overlap. Numbers only; no CT, ink or image is read.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import zarr

sys.path.insert(0, str(Path(__file__).resolve().parent))
import winding_count as W  # noqa: E402


def full_resolution_rays(sl: np.ndarray, cx: float, cy: float) -> list[np.ndarray]:
    """The same 360 rays over a full-resolution slice, one working voxel a step."""
    sheet = sl >= 128
    radii = np.arange(0, int(min(sl.shape) * 0.75))
    rays = []
    for a in np.deg2rad(np.arange(360)):
        xs = np.round(cx + radii * np.cos(a)).astype(int)
        ys = np.round(cy + radii * np.sin(a)).astype(int)
        ok = (xs >= 0) & (xs < sl.shape[1]) & (ys >= 0) & (ys < sl.shape[0])
        s = np.zeros(len(radii), bool)
        s[ok] = sheet[ys[ok], xs[ok]]
        rays.append(s)
    return rays


def compare(sl0: np.ndarray, sl1: np.ndarray, ax: float, ay: float) -> dict:
    n0 = [W.runs(s) for s in full_resolution_rays(sl0, ax, ay)]
    n1 = [W.runs(s) for s in W.sheet_rays(sl1, ax / 2, ay / 2)]
    l1 = (sl1 >= 1) & (sl1 < 128)
    sub = (sl0 >= 128)[::2, ::2][: l1.shape[0], : l1.shape[1]]
    l1 = l1[: sub.shape[0], : sub.shape[1]]
    return {
        "runs_full_resolution_median": float(np.median(n0)),
        "runs_full_resolution_p10_p90": [
            float(np.percentile(n0, 10)),
            float(np.percentile(n0, 90)),
        ],
        "runs_level1_median": float(np.median(n1)),
        "runs_level1_p10_p90": [
            float(np.percentile(n1, 10)),
            float(np.percentile(n1, 90)),
        ],
        "level1_sheet_voxels": int(l1.sum()),
        "level1_sheet_also_sheet_at_full_resolution": round(float(sub[l1].mean()), 4)
        if l1.any()
        else None,
        "full_resolution_sheet_also_sheet_at_level1": round(float(l1[sub].mean()), 4)
        if sub.any()
        else None,
    }


def missing_chunks(surface: str, z: int, sl1: np.ndarray) -> tuple[int, int]:
    """Full-resolution chunks under the level-1 sheet at this slice, and how many of them are not on disk."""
    arr = zarr.open(surface, mode="r")["0"]
    cz, cy, cx = arr.chunks
    l1 = (sl1 >= 1) & (sl1 < 128)
    ys, xs = np.nonzero(l1)
    need = {(int(y) * 2 // cy, int(x) * 2 // cx) for y, x in zip(ys, xs, strict=True)}
    root = Path(surface) / "0" / str(z // cz)
    absent = [c for c in need if not (root / str(c[0]) / str(c[1])).is_file()]
    return len(need), len(absent)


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
    }
    (
        result["full_resolution_chunks_needed"],
        result["full_resolution_chunks_missing"],
    ) = missing_chunks(surface, z, sl1)
    result["inputs"] = {"surface": surface, "sdt": sdt, "umbilicus": umb}
    Path(out).write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
