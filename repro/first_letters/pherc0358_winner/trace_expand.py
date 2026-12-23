"""Finding 152: new seeds from the joined surfaces themselves, so that tracing can follow a sheet off our windings.

villa's documented method seeds a volume by "expansion": new patches started on existing ones, at random
(vc_grow_seg_from_seed, mode expansion). This is the same idea with a rule that repeats: every joined surface gets a
fixed grid of tiles, PITCH nodes on a side, and a tile gives one seed, the node nearest its centre with the surface
prediction on (trace_seeds.seed_of), unless a patch was already seeded on that surface within GAP voxels of it. A
surface reaches only about 200 voxels past its outermost seeds, so the gap is smaller than that: rounds of expansion
then push the edge outward and fill thin places. Stalled surfaces (trace_starts.MIN_NODES) give none.

    trace_expand.py OUT.json --round N --surfaces DIR --seeds SEEDS.json [...] --cache DIR
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import trace_seeds as ts  # noqa: E402
import trace_starts  # noqa: E402

analysis = ts.analysis
PITCH, REACH = 5, 2  # nodes
GAP = 110.0  # voxels: about the 6 nodes between the first seeds
ON_SURFACE = 4.0  # a patch seeded this near a surface counts as seeded on it


def near_seeds(seeds: np.ndarray, xyz: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """The seeds that lie on a surface: within ON_SURFACE voxels along its normal and a node's spacing sideways."""
    if not len(seeds):
        return seeds
    from scipy.spatial import cKDTree

    n, ok = analysis.grid_normals(xyz, valid)
    keep = ok & valid
    if not keep.any():
        return seeds[:0]
    p, m = xyz[keep], n[keep]
    _, i = cKDTree(p).query(seeds)
    off = seeds - p[i]
    along = np.abs((off * m[i]).sum(1))
    side = np.sqrt(np.maximum((off**2).sum(1) - along**2, 0.0))
    return seeds[(along <= ON_SURFACE) & (side <= analysis.PX_PER_NODE)]


def expand(xyz: np.ndarray, valid: np.ndarray, seeds: np.ndarray, value) -> list[tuple[int, int]]:  # fmt: skip
    """The nodes that seed the next patches of one surface."""
    have = list(near_seeds(seeds, xyz, valid))
    out = []
    for r in range(PITCH // 2, valid.shape[0], PITCH):
        for c in range(PITCH // 2, valid.shape[1], PITCH):
            node = ts.seed_of((r, c), xyz, valid, value, REACH)
            if node is None:
                continue
            here = xyz[node]
            if any(np.linalg.norm(here - s) < GAP for s in have):
                continue
            have.append(here)
            out.append(node)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--surfaces", type=Path, required=True)
    ap.add_argument("--seeds", type=Path, nargs="+", required=True)
    ap.add_argument("--cache", type=Path, required=True)
    a = ap.parse_args(argv)
    known = [s["xyz"] for f in a.seeds for s in json.loads(f.read_text())["seeds"]]
    value = ts.Prediction(a.cache).at
    out, by = [], {}
    for k, folder in enumerate(sorted(p for p in a.surfaces.iterdir() if (p / "x.tif").exists())):  # fmt: skip
        xyz, valid = analysis.load_tifxyz(folder)
        if int(valid.sum()) < trace_starts.MIN_NODES:
            by[folder.name] = 0
            continue
        nodes = expand(xyz, valid, np.asarray(known, np.float64).reshape(-1, 3), value)
        by[folder.name] = len(nodes)
        for r, c in nodes:
            p = [int(v) for v in np.rint(xyz[r, c])]
            known.append(p)
            out.append({"name": f"e{a.round}_s{k}_r{r:03d}_c{c:03d}", "surface": folder.name, "node": [r, c], "xyz": p})  # fmt: skip
    a.out.write_text(json.dumps({"finding": 152, "round": a.round, "by_surface": by, "seeds": out}, indent=1) + "\n")  # fmt: skip
    print(f"{a.out}: {len(out)} seeds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
