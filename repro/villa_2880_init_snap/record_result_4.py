"""PROTOCOL_4.md's measures and decision, from run4's eight steps. Run with the repo's .venv Python (as
compare_winner.py was for runs 2 and 3); compare_winner.py runs unchanged, its sha256 checked first.

usage: python -I record_result_4.py D   (D = the measurement folder; writes D/result_4.json and D/run4/compare_*.json)
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import tifffile

D = Path(sys.argv[1])
R = D / "run4"
COMPARE = D / "compare_winner.py"
COMPARE_SHA_PREFIX = "4c3f0b88af39f8af"
SEEDS = {"s1": (3335, 4056, 8471), "s2": (2953, 3963, 8443), "s3": (3329, 4061, 8551), "s4": (2945, 3969, 8522)}
GRID = {"s1": (43, 141), "s2": (43, 161), "s3": (47, 141), "s4": (47, 161)}
BOX = {"x": (1792, 4480), "y": (3328, 4608), "z": (7552, 9216)}  # pred_dt region in x, y; lasagna's z extent
ORIGINAL = {"villa": 67.56, "fixed": 106.92}  # PROTOCOL_2.md and PROTOCOL_3.md, seed (3139, 4020, 8499)


def load(path: Path):
    xyz = np.stack([tifffile.imread(path / f"{c}.tif").astype(np.float64) for c in "xyz"], -1)
    valid = np.all(xyz > 0, -1) & np.all(np.isfinite(xyz), -1)
    return xyz[valid]


def step(name: str, seed) -> dict:
    meta = json.loads((R / "logs" / f"{name}.json").read_text())
    surf = R / name / "tifxyz" / "winding_0000.tifxyz"
    row = {"exit": meta["exit"], "seconds": meta["seconds"], "gpu_peak_mib_all_processes":
           meta["gpu_peak_mib_all_processes"], "tifxyz_written": surf.is_dir()}
    if not surf.is_dir():
        return row
    p = load(surf)
    near = np.zeros(len(p), bool)
    for i, ax in enumerate("xyz"):
        lo, hi = BOX[ax]
        near |= (p[:, i] < lo + 64) | (p[:, i] > hi - 64)
    out = R / f"compare_{name}.json"
    subprocess.run([sys.executable, "-I", str(COMPARE), str(surf), str(out)], check=True)
    cmp_ = json.loads(out.read_text())
    row.update({
        "valid_vertices": int(len(p)),
        "vertices_within_64_of_box_faces": int(near.sum()),
        "nearest_vertex_to_seed_vx": round(float(np.linalg.norm(p - np.array(seed, float), axis=1).min()), 1),
        "median_distance_vx": cmp_["median_distance_vx"],
        "share_within": cmp_["share_within"],
        "compared_vertices": cmp_["compared_vertices"],
    })
    return row


def main() -> None:
    sha = hashlib.sha256(COMPARE.read_bytes()).hexdigest()
    assert sha.startswith(COMPARE_SHA_PREFIX), sha
    seeds = {}
    counts = 0
    for s, seed in SEEDS.items():
        v, f = step(f"{s}_villa", seed), step(f"{s}_fixed", seed)
        both = v["tifxyz_written"] and f["tifxyz_written"]
        counts_for_fixed = bool(both and f["median_distance_vx"] <= v["median_distance_vx"])
        counts += counts_for_fixed
        seeds[s] = {"seed_xyz": seed, "winner_grid_row_col": GRID[s], "villa": v, "fixed": f,
                    "counts_for_fixed": counts_for_fixed}
    decision = "PR" if counts >= 3 else "ISSUE"
    result = {
        "protocol": "PROTOCOL_4.md",
        "compare_winner_sha256": sha,
        "data_box_full_res": BOX,
        "seeds": seeds,
        "seeds_counting_for_fixed": counts,
        "decision_by_rule": decision,
        "original_seed_for_reference": ORIGINAL,
        "digests": (R / "logs" / "pred_dt_digests.txt").read_text().splitlines(),
    }
    (D / "result_4.json").write_text(json.dumps(result, indent=1) + "\n")
    for s, r in seeds.items():
        print(s, "villa", r["villa"].get("median_distance_vx"), "fixed", r["fixed"].get("median_distance_vx"),
              "counts" if r["counts_for_fixed"] else "-")
    print("seeds counting for fixed:", counts, "->", decision)


if __name__ == "__main__":
    main()
