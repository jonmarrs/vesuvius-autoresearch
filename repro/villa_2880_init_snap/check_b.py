"""PROTOCOL_3.md check (b): at the 12 winner vertices of the post-hoc check (rng seed 1), each run's built pred_dt
against a local recomputation (villa's encoding, boolean mask, scipy EDT on a 128-voxel block of the surface
prediction). Accepted when within 3 at 10 or more of the 12.

usage: python -I check_b.py D OUT.json
"""
import json, sys
import numpy as np, scipy.ndimage as nd, tifffile, zarr
D, OUT = sys.argv[1], sys.argv[2]
S = ("/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters/pherc0211_band_z7650/inputs/surface/"
     "20250821151803-surface-20260413222639-surface-m7-L0-th0.2.zarr/0")
W = "/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters/pherc0211_control/inputs/winner/v9/normalized-tifxyz"
pred = zarr.open(S, mode="r")
runs = {r: zarr.open(f"{D}/{r}/data/PHerc0211_pred_dt.ome.zarr/1", mode="r") for r in ("run2", "run3")}
w = np.stack([tifffile.imread(f"{W}/{c}.tif").astype(float) for c in "xyz"], -1)
w = w[np.isfinite(w).all(-1) & (w[..., 2] > 0)]
seed = np.array([3139, 4020, 8499.0])
near = w[np.linalg.norm(w - seed, axis=1) < 300]
pts = near[np.random.default_rng(1).choice(len(near), 12, replace=False)]
R, rows = 64, []
for p in pts:
    x, y, z = np.floor(p).astype(int)
    blk = np.asarray(pred[z - R:z + R, y - R:y + R, x - R:x + R]) > 0
    od, idt = nd.distance_transform_edt(~blk), nd.distance_transform_edt(blk)
    local = int(np.where(blk, 127 + np.clip(np.round(idt), 1, 48), 128 - np.clip(np.round(od), 1, 48))[R, R, R])
    rows.append({"xyz": [int(x), int(y), int(z)], "local": local,
                 **{r: int(a[z // 2, y // 2, x // 2]) for r, a in runs.items()}})
res = {"points": rows, **{f"{r}_within_3": sum(abs(row[r] - row["local"]) <= 3 for row in rows) for r in runs}}
res["accepted"] = res["run3_within_3"] >= 10
json.dump(res, open(OUT, "w"), indent=1)
for row in rows: print(row)
print({k: v for k, v in res.items() if k != "points"})
