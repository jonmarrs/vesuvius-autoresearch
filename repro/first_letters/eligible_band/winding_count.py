"""Finding 147: count a band's windings from its surface prediction before fitting, and compare with a fit.

usage: winding_count.py SDT_ZARR UMBILICUS_JSON Z_WORKING FITTED_DIR OUT_JSON

Geometry only. At the band's middle slice, rays from the axis are cut into predicted-sheet runs exactly as
`outer_sheets.py` cuts them (SDT level 1, sheet = values 1..127, 360 rays one degree apart, a run starts where the
ray enters the sheet). Before any fit, the estimate is the median over rays of the runs on the whole ray. After a
fit, for each raw fitted winding `wNNN` (index NNN, from the axis) at that slice: the runs beyond it (from its radius
+ 4 grid voxels, as `outer_sheets.py`) and, mirrored, the runs inside it (up to its radius - 4). The fit's index of
the outermost sheet is NNN + runs beyond; the registered reference is its median over the windings with at least
one run beyond. Numbers only; no CT, ink or image is read.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import tifffile
import zarr


def axis_at(umb: dict, z: float) -> tuple[float, float]:
    pts = sorted(umb["control_points"], key=lambda p: p["z"])
    zs = np.array([p["z"] for p in pts], float)
    return float(np.interp(z, zs, [p["x"] for p in pts])), float(
        np.interp(z, zs, [p["y"] for p in pts])
    )


def runs(s: np.ndarray) -> int:
    """Number of sheet runs on a boolean ray segment (outer_sheets.py's count)."""
    return int(np.sum(np.diff(s.astype(int)) == 1) + (1 if len(s) and s[0] else 0))


def sheet_rays(sl: np.ndarray, cx: float, cy: float) -> list[np.ndarray]:
    """outer_sheets.py's 360 rays over the slice, in grid voxels from the axis."""
    sheet = (sl >= 1) & (sl < 128)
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


def winding_runs(
    wdir: Path, z: float, ax: float, ay: float, rays: list[np.ndarray]
) -> dict | None:
    x = tifffile.imread(wdir / "x.tif").astype(float)
    y = tifffile.imread(wdir / "y.tif").astype(float)
    zz = tifffile.imread(wdir / "z.tif").astype(float)
    m = np.isfinite(x) & (x > 0) & (np.abs(zz - z) <= 3)
    if not m.any():
        return None
    th = np.mod(np.rad2deg(np.arctan2(y[m] - ay, x[m] - ax)), 360).astype(int)
    r = np.hypot(x[m] - ax, y[m] - ay) / 2  # grid voxels
    inside, beyond = [], []
    for deg in range(360):
        sel = th == deg
        if not sel.any():
            continue
        rw = float(np.median(r[sel]))
        beyond.append(runs(rays[deg][int(rw) + 4 :]))
        inside.append(runs(rays[deg][: max(int(rw) - 4, 0)]))
    return {
        "angles": len(beyond),
        "radius_working_median": round(2 * float(np.median(r)), 1),
        "sheet_runs_beyond_median": float(np.median(beyond)),
        "sheet_runs_inside_median": float(np.median(inside)),
    }


def measure(sdt: str, umb_path: str, z: float, fitted: str) -> dict:
    umb = json.loads(Path(umb_path).read_text())
    ax, ay = axis_at(umb, z)
    sl = np.asarray(zarr.open(sdt, mode="r")["1"][int(round(z / 2))])
    rays = sheet_rays(sl, ax / 2, ay / 2)
    per_ray = [runs(s) for s in rays]
    windings = {}
    for wdir in sorted(Path(fitted).glob("w[0-9][0-9][0-9]")):
        windings[wdir.name] = winding_runs(wdir, z, ax, ay, rays)
    top = [
        int(name[1:]) + w["sheet_runs_beyond_median"]
        for name, w in windings.items()
        if w is not None and w["sheet_runs_beyond_median"] >= 1
    ]
    estimate = float(np.median(per_ray))
    reference = float(np.median(top)) if top else None
    return {
        "z_working": z,
        "axis_xy_working": [round(ax, 1), round(ay, 1)],
        "estimate_runs_from_axis_median": estimate,
        "estimate_runs_p10_p90": [
            float(np.percentile(per_ray, 10)),
            float(np.percentile(per_ray, 90)),
        ],
        "reference_outermost_sheet_index_median": reference,
        "reference_windings_used": len(top),
        "estimate_minus_reference": None if reference is None else estimate - reference,
        "windings": windings,
    }


def main() -> None:
    sdt, umb, z, fitted, out = (
        sys.argv[1],
        sys.argv[2],
        float(sys.argv[3]),
        sys.argv[4],
        sys.argv[5],
    )
    result = measure(sdt, umb, z, fitted)
    result["inputs"] = {"sdt": sdt, "umbilicus": umb, "fitted": fitted}
    Path(out).write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "windings"}, indent=1))


if __name__ == "__main__":
    main()
