"""Finding 148, post hoc (NOT registered): named read windings against the winners' zone, per letter row, with signed
offsets.

For each named winding: the zone nodes it sees (the registered rule of winner_coverage.py, checked node for node
against `per_node`), their share per letter row (the sign boxes of `PHerc0358_siteB_X5_signdef.json`, by their
`row`), the quantiles of their signed offset along the winding's grid normal, and the seen share kept to Studio's
layer window either way round (-7..+8 and -8..+7 voxels).

usage: posthoc_rows.py FL_ROOT OUT.json WINDING [WINDING ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import winner_coverage as wc  # noqa: E402


def rows_of(zone: np.ndarray, signs: list[dict]) -> dict[int, np.ndarray]:
    """Per letter row, the zone nodes (in zone order) inside that row's sign boxes."""
    zi = np.argwhere(zone) * wc.PX_PER_NODE
    out: dict[int, np.ndarray] = {}
    for s in signs:
        y0, y1, x0, x1 = s["box"]
        m = (zi[:, 0] >= y0) & (zi[:, 0] <= y1) & (zi[:, 1] >= x0) & (zi[:, 1] <= x1)
        out[s["row"]] = out.get(s["row"], np.zeros(len(zi), bool)) | m
    return out


def signed(
    a: np.ndarray, a_valid: np.ndarray, b: np.ndarray, b_valid: np.ndarray
) -> np.ndarray:
    """Per node of A: the offset to B's nearest node along B's grid normal, with its sign (as per_node, unsigned)."""
    from scipy.spatial import cKDTree

    n_b, ok_b = wc.analysis.grid_normals(b, b_valid)
    keep = b_valid & ok_b
    bp, bn = b[keep], n_b[keep]
    points = a[a_valid]
    _, j = cKDTree(bp).query(points, k=1)
    return np.einsum("ij,ij->i", points - bp[j], bn[j])


def one(ref, zone, rows, xyz, valid) -> dict:
    d, cos = wc.per_node(ref, zone, xyz, valid)
    seen = (d <= wc.SLAB) & (cos >= np.cos(np.radians(wc.PARALLEL_DEG)))
    along = signed(ref, zone, xyz, valid)
    assert np.allclose(np.abs(along[np.isfinite(d)]), d[np.isfinite(d)])
    q = np.percentile(along[seen], [5, 25, 50, 75, 95]) if seen.any() else []
    return {
        "seen_share": round(float(seen.mean()), 4),
        "by_sign_row": {
            f"row{r}": {
                "sign_nodes": int(m.sum()),
                "seen_share": round(float(seen[m].mean()), 4) if m.any() else None,
            }
            for r, m in sorted(rows.items())
        },
        "signed_along_of_seen_q5_25_50_75_95": [round(float(x), 2) for x in q],
        "seen_share_with_along_in_minus7_plus8": round(
            float((seen & (along >= -7) & (along <= 8)).mean()), 4
        ),
        "seen_share_with_along_in_minus8_plus7": round(
            float((seen & (along >= -8) & (along <= 7)).mean()), 4
        ),
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    root, out, names = Path(argv[0]), Path(argv[1]), argv[2:]
    inputs = root / "pherc0358_winner_f148" / "inputs"
    read = root / "pherc0358_band" / "work" / "final_fulldense"
    ref, valid = wc.analysis.load_tifxyz(inputs / "PHerc0358_siteB_X5c.tifxyz")
    zdoc = json.loads((inputs / "PHerc0358_siteB_X5_signs_zone.json").read_text())
    zone = wc.zone_mask(valid, zdoc["zone"]["vertices_yx"])
    signs = json.loads((inputs / "PHerc0358_siteB_X5_signdef.json").read_text())
    rows = rows_of(zone, signs)
    res = {
        n: one(ref, zone, rows, *wc.analysis.load_tifxyz(read / f"{n}.tifxyz"))
        for n in names
    }
    out.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
