"""PROTOCOL.md's measure, written before any fit output existed: for each valid vertex of a fitted tifxyz surface that
falls within the PHerc. 0211 winner's v9 surface footprint, the distance to the winner's surface; the median and the
shares within 5, 10 and 20 voxels.

The winner's surface is its 20-voxel vertex grid, bilinear between vertices, sampled 10 times denser along each grid
axis (about 2 voxels apart); a distance is to the nearest sample, so it overstates the distance to the bilinear
surface by at most about 1.4 voxels. A vertex of ours is within the footprint when its nearest sample lies in a grid
cell whose four corners are valid and that is not on the valid region's edge (all eight neighbouring cells valid).

usage: python -I compare_winner.py OURS.tifxyz OUT.json
"""

import json
import sys

import numpy as np
import tifffile
from scipy.spatial import cKDTree

WINNER = (
    "/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters/pherc0211_control/inputs/winner/v9/"
    "normalized-tifxyz"
)
UP = 10


def load(path: str) -> tuple[np.ndarray, np.ndarray]:
    xyz = np.stack([tifffile.imread(f"{path}/{c}.tif").astype(np.float64) for c in "xyz"], -1)
    valid = np.isfinite(xyz).all(-1) & (xyz[..., 2] > 0) & (xyz[..., 0] > 0) & (xyz[..., 1] > 0)
    return xyz, valid


def main(ours_path: str, out: str) -> None:
    wx, wv = load(WINNER)
    H, W = wv.shape
    cell_ok = wv[:-1, :-1] & wv[1:, :-1] & wv[:-1, 1:] & wv[1:, 1:]
    pad = np.pad(cell_ok, 1, constant_values=False)
    interior = np.ones_like(cell_ok)
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            interior &= pad[1 + dr : 1 + dr + cell_ok.shape[0], 1 + dc : 1 + dc + cell_ok.shape[1]]
    t = (np.arange(UP) + 0.5) / UP
    pts, inside = [], []
    for r in range(H - 1):
        for c in range(W - 1):
            if not cell_ok[r, c]:
                continue
            p00, p10, p01, p11 = wx[r, c], wx[r + 1, c], wx[r, c + 1], wx[r + 1, c + 1]
            a, b = np.meshgrid(t, t, indexing="ij")
            a, b = a[..., None], b[..., None]
            s = (1 - a) * (1 - b) * p00 + a * (1 - b) * p10 + (1 - a) * b * p01 + a * b * p11
            pts.append(s.reshape(-1, 3))
            inside.append(np.full(UP * UP, bool(interior[r, c])))
    pts_a, inside_a = np.concatenate(pts), np.concatenate(inside)
    ox, ov = load(ours_path)
    q = ox[ov]
    d, idx = cKDTree(pts_a).query(q)
    keep = inside_a[idx]
    dk = d[keep]
    rec = {
        "ours": ours_path,
        "ours_grid": list(ov.shape),
        "ours_valid_vertices": int(ov.sum()),
        "winner": WINNER,
        "winner_samples": int(len(pts_a)),
        "compared_vertices": int(keep.sum()),
        "median_distance_vx": float(np.median(dk)) if dk.size else None,
        "share_within": {str(k): float((dk <= k).mean()) if dk.size else None for k in (5, 10, 20)},
        "all_valid_vertices_median_distance_vx": float(np.median(d)) if d.size else None,
        "sampling_overstatement_bound_vx": 1.4,
    }
    with open(out, "w") as fh:
        json.dump(rec, fh, indent=2)
        fh.write("\n")
    print(json.dumps(rec, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:])
