"""Post hoc (outside PROTOCOL_2/3): for each run, the snap's displacement from the run's own opt-stage surface, the
final vertices' pred_dt (signed: + inside, - outside, voxels, clipped at 48) in that run's channel, and the share of
final vertices outside the built region. usage: python -I diag.py D OUT.json"""
import json, sys
import numpy as np, tifffile, zarr
D, OUT = sys.argv[1], sys.argv[2]
def xyz(p): return np.stack([tifffile.imread(f"{p}/{c}.tif").astype(float) for c in "xyz"], -1).reshape(-1, 3)
res = {}
for r in ("run2", "run3"):
    a = zarr.open(f"{D}/{r}/data/PHerc0211_pred_dt.ome.zarr/1", mode="r")
    fin = xyz(f"{D}/{r}/after/tifxyz/winding_0000.tifxyz"); opt = xyz(f"{D}/posthoc2/{r}_stage1_001000/winding_0000.tifxyz")
    inreg = (fin[:, 2] >= 7552) & (fin[:, 2] < 9344) & (fin[:, 1] >= 3328) & (fin[:, 1] < 4608) & (fin[:, 0] >= 1792) & (fin[:, 0] < 4480)
    def signed(p):
        i = np.floor(p[:, ::-1] / 2).astype(int); v = np.array([int(a[z, y, x]) for z, y, x in i]); return v - 127
    sf, so = signed(fin[inreg]), signed(opt)
    d = np.linalg.norm(fin - opt, axis=1)
    res[r] = {"displacement_vx": {"median": round(float(np.median(d)), 1), "p10": round(float(np.percentile(d, 10)), 1),
                                  "p90": round(float(np.percentile(d, 90)), 1)},
              "final_outside_region": int((~inreg).sum()),
              "opt_stage_pred_dt": {"inside_share": round(float((so > 0).mean()), 3), "median_signed": float(np.median(so))},
              "final_pred_dt": {"inside_share": round(float((sf > 0).mean()), 3), "median_signed": float(np.median(sf))},
              "nearest_final_vertex_to_seed_vx": round(float(np.linalg.norm(fin - [3139, 4020, 8499], axis=1).min()), 1)}
json.dump(res, open(OUT, "w"), indent=1); print(json.dumps(res, indent=1))
