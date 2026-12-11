"""The raw fitted windings' excess split by their area-weighted distance from an estimated scroll axis (described).

Findings 142 and 144 registered a described prediction: the raw fitted windings within 1,000 voxels of the estimated
axis have a lower median excess than those farther out. Finding 142's correction (2026-12-05, #853) fixed the measure:
a winding's distance is the median, weighted by area, of its nodes' distances from the axis in the slice plane (at
each node's z, as band_index.axis_distance), each node weighted by a quarter of the areas of the grid cells it bounds,
so that the fit's node spacing, which crowds nodes toward the axis, does not count. This script is that measure,
written down; it reads meshes and JSON and writes one JSON. It decides nothing.

usage: python -I axis_split.py RUN_DIR OUT.json [--threshold 1000] [--within 500]
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import band_index  # noqa: E402

MEASURE = (
    "area-weighted median distance from the estimated axis: each node weighted by a quarter of the areas of the "
    "grid cells it bounds, so the fit's node spacing does not count (finding 142's correction, 2026-12-05)"
)


def node_weights(xyz: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """A quarter of the area of every grid cell whose four corners exist, given to each of those corners.

    A cell's area is that of its two triangles split along the diagonal from its (row+1, col) corner to its
    (row, col+1) corner, the split finding 142's correction used (it reproduces that record's areas exactly; the other
    diagonal gives areas about 1% different on these non-planar cells)."""
    xyz = np.where(valid[..., None], xyz, 0.0)
    p00, p01, p10, p11 = xyz[:-1, :-1], xyz[:-1, 1:], xyz[1:, :-1], xyz[1:, 1:]
    ok = valid[:-1, :-1] & valid[:-1, 1:] & valid[1:, :-1] & valid[1:, 1:]
    a = 0.5 * np.linalg.norm(np.cross(p10 - p00, p01 - p00), axis=-1)
    a += 0.5 * np.linalg.norm(np.cross(p11 - p10, p11 - p01), axis=-1)
    q = np.where(ok, a, 0.0) / 4.0
    w = np.zeros(valid.shape, dtype=np.float64)
    w[:-1, :-1] += q
    w[:-1, 1:] += q
    w[1:, :-1] += q
    w[1:, 1:] += q
    return w


def weighted_median(values: np.ndarray, weights: np.ndarray) -> float | None:
    """The smallest value at which the cumulative weight reaches half the total."""
    keep = weights > 0
    if not keep.any():
        return None
    v, w = values[keep], weights[keep]
    order = np.argsort(v, kind="stable")
    cum = np.cumsum(w[order])
    return float(v[order][np.searchsorted(cum, 0.5 * cum[-1])])


def distances(xyz: np.ndarray, umbilicus: np.ndarray) -> np.ndarray:
    """Each node's distance from the axis in the slice plane at the node's z (band_index.axis_distance's rule)."""
    p = xyz.astype(np.float64)
    cx = np.interp(p[..., 2], umbilicus[0], umbilicus[1])
    cy = np.interp(p[..., 2], umbilicus[0], umbilicus[2])
    return np.hypot(p[..., 0] - cx, p[..., 1] - cy)


def winding_distance(xyz: np.ndarray, valid: np.ndarray, umbilicus: np.ndarray) -> dict:
    w = node_weights(xyz, valid)
    d = distances(xyz, umbilicus)
    awm = weighted_median(d[valid], w[valid])
    return {
        "area_weighted_median_r": None if awm is None else round(awm, 1),
        "node_median_r": band_index.axis_distance(xyz, valid, umbilicus),
        "area_vx2": int(round(float(w.sum()))),
    }


def group(rows: dict[str, dict], names: list[str]) -> dict:
    ex = [rows[n]["excess"] for n in names]
    return {
        "windings": len(names),
        "excess_median": round(float(statistics.median(ex)), 4) if ex else None,
        "positive_share": round(sum(e > 0 for e in ex) / len(ex), 4) if ex else None,
        "first": names[0] if names else None,
        "last": names[-1] if names else None,
    }


def split(rows: dict[str, dict], threshold: float, within: float) -> dict:
    """Near (distance below the threshold, or no area) against far, by median excess."""
    near = [n for n, r in sorted(rows.items()) if r["near"]]
    far = [n for n, r in sorted(rows.items()) if not r["near"]]
    close = [n for n, r in sorted(rows.items()) if r["area_weighted_median_r"] is not None
             and r["area_weighted_median_r"] < within]  # fmt: skip
    gn, gf = group(rows, near), group(rows, far)
    below = None
    if gn["excess_median"] is not None and gf["excess_median"] is not None:
        below = statistics.median(rows[n]["excess"] for n in near) < statistics.median(
            rows[n]["excess"] for n in far
        )
    return {"threshold_voxels": threshold, "near": gn, "far": gf, "near_excess_median_below_far": below,
            f"within_{int(within)}": group(rows, close)}  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--threshold", type=float, default=1000.0)
    ap.add_argument("--within", type=float, default=500.0)
    a = ap.parse_args()
    quality = json.loads((a.run / "work/quality_full.json").read_text())
    mesh_dir = Path(quality["meshes"])
    umbilicus = band_index.axis(a.run / "dataset/umbilicus.json")
    read = set((a.run / "work/studio_windings_full.txt").read_text().split())
    windings = quality.get("windings")
    if not isinstance(windings, dict):
        sys.exit(
            f"{a.run / 'work/quality_full.json'} has no windings table; nothing to split"
        )
    rows = {}
    skipped_unscored = 0
    for name, q in sorted(windings.items()):
        if (
            q is None
        ):  # the quality step left this winding unscored: it has no excess to split
            skipped_unscored += 1
            continue
        xyz, valid = band_index.analysis.load_tifxyz(mesh_dir / name)
        r = winding_distance(xyz, valid, umbilicus)
        d = r["area_weighted_median_r"]
        rows[name] = {
            **r,
            "excess": q["excess"],
            "read": name in read,
            "near": d is None or d < a.threshold,
        }
    if not rows:
        sys.exit(
            f"{a.run / 'work/quality_full.json'} scored no windings; nothing to split"
        )
    record = {
        "source": "each raw fitted winding the quality step scored (work/quality_full.json, its excess); the scroll "
        "axis in dataset/umbilicus.json; the slice-plane distance as band_index.axis_distance",
        "measure": MEASURE,
        **split(rows, a.threshold, a.within),
        "windings": rows,
    }
    a.out.write_text(json.dumps(record, indent=1) + "\n")
    print(
        json.dumps(
            {
                **{
                    k: v
                    for k, v in record.items()
                    if k not in ("windings", "source", "measure")
                },
                "skipped_unscored": skipped_unscored,
            }
        )
    )


if __name__ == "__main__":
    main()
