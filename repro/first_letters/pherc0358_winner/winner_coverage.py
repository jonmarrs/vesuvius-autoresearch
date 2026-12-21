"""Did our read of PHerc. 0358's band (finding 126) reach the face on which the Greek Library Team found letters?

Finding 148 (registration: docs/preregistration/2026-12-20_first_letters_0358_winner_coverage.md). Geometry only:
no CT, ink, render or image is read.

The reference is the winners' mesh X5c (`PHerc0358_siteB_X5c.tifxyz`, a node every 4 voxels, node (i, j) = chart pixel
(4i, 4j)) restricted to their 4 cm^2 letter zone (`zone.vertices_yx` of `PHerc0358_siteB_X5_signs_zone.json`, chart
pixels, X5's chart, which X5c keeps). Distances are finding 110's (`surface_distance`): from each reference node to the
nearest node of a winding, projected on that winding's normal there; a node whose nearest partner is more than 30
voxels off sideways is uncovered. Here they are kept per node, with the cosine between the two normals.

A node is SEEN by a winding when it is covered, within SLAB voxels along the winding's normal (Studio read layers 26
to 41 of the 66-layer render around layer 33, so at most 8 voxels from the rendered surface), and the two surfaces
are within PARALLEL_DEG of parallel (a reference node with no normal of its own, at a hole's edge, is held to the
distance alone). It is ON a winding's sheet when within WITHIN (2) voxels, finding 110's line.
Every share is of ALL zone nodes: a node above or below the band, which no winding reaches, counts as not seen.

    run   reproduction checks, then every read winding and every raw fitted winding against the zone, the shifted
          copies, the sign boxes, and the registered verdict

usage: winner_coverage.py run OUT.json --winner X5C_TIFXYZ --zone SIGNS_ZONE.json --signs SIGNDEF.json
                              --read READ_DIR --fit FIT_MESH_DIR
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pherc343" / "mesh_step"))

import mesh_step_analysis as analysis  # noqa: E402

Z_BEGIN, Z_END = 8872, 10372  # finding 126's band
SLAB = (
    8.0  # voxels along the normal: Studio's layers 26..41 around the surface layer 33
)
WITHIN = analysis.WITHIN  # 2.0 voxels: finding 110's same-sheet line
PARALLEL_DEG = 30.0
PX_PER_NODE = 4  # the winners' chart: node (i, j) = pixel (4i, 4j)
SHIFTS = (
    -24.0,
    -16.0,
    16.0,
    24.0,
)  # voxels along the winners' normals, outside the slab
REACHED, PART = 0.50, 0.25  # verdict lines on the best single read winding's seen share
# the winners' own audit of X5c (meta.json), checked before anything is measured
X5C_VALID_NODES = 562147
AREA_TOLERANCE = 0.02
VOXEL_CM = 9.362e-4


def zone_mask(valid: np.ndarray, vertices_yx: list[list[float]]) -> np.ndarray:
    """Nodes whose chart pixel (4i, 4j) lies inside the zone polygon (vertices as (y, x) chart pixels)."""
    from matplotlib.path import Path as Polygon

    rows, cols = valid.shape
    ii, jj = np.mgrid[0:rows, 0:cols]
    pts = np.stack([ii.ravel() * PX_PER_NODE, jj.ravel() * PX_PER_NODE], 1).astype(
        np.float64
    )
    inside = Polygon(np.asarray(vertices_yx, np.float64)).contains_points(pts)
    return valid & inside.reshape(valid.shape)


def box_mask(valid: np.ndarray, boxes: list[list[float]]) -> np.ndarray:
    """Nodes inside any sign box [y0, y1, x0, x1] (chart pixels)."""
    rows, cols = valid.shape
    y = np.arange(rows)[:, None] * PX_PER_NODE
    x = np.arange(cols)[None, :] * PX_PER_NODE
    out = np.zeros(valid.shape, bool)
    for y0, y1, x0, x1 in boxes:
        out |= (y >= y0) & (y <= y1) & (x >= x0) & (x <= x1)
    return valid & out


def per_node(
    a: np.ndarray, a_valid: np.ndarray, b: np.ndarray, b_valid: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Per node of A (in a_valid order): |offset| along B's normal at B's nearest node (inf if uncovered or B has
    no node), and |cos| between the normals of A and B there (0 where uncovered). Finding 110's semantics."""
    from scipy.spatial import cKDTree

    n_b, ok_b = analysis.grid_normals(b, b_valid)
    keep = b_valid & ok_b
    m = int(a_valid.sum())
    if int(keep.sum()) == 0 or m == 0:
        return np.full(m, np.inf), np.zeros(m)
    points = a[a_valid]
    bp, bn = b[keep], n_b[keep]
    _, j = cKDTree(bp).query(points, k=1)
    offset = points - bp[j]
    along = np.einsum("ij,ij->i", offset, bn[j])
    lateral = np.sqrt(np.maximum((offset**2).sum(1) - along**2, 0.0))
    n_a = analysis.grid_normals(a, a_valid)[0][a_valid]
    cosine = np.abs(np.einsum("ij,ij->i", n_a, bn[j]))
    cosine = np.where(
        np.isfinite(cosine), cosine, 1.0
    )  # no normal of its own: distance alone
    covered = lateral <= analysis.LATERAL_MAX
    return np.where(covered, np.abs(along), np.inf), np.where(covered, cosine, 0.0)


def shares(d: np.ndarray, cos: np.ndarray) -> dict:
    parallel = cos >= np.cos(np.radians(PARALLEL_DEG))
    n = max(d.size, 1)
    finite = d[np.isfinite(d)]
    return {
        "seen": round(float(((d <= SLAB) & parallel).sum()) / n, 4),
        "within_slab_any_angle": round(float((d <= SLAB).sum()) / n, 4),
        "on_sheet": round(float((d <= WITHIN).sum()) / n, 4),
        "covered": round(float(np.isfinite(d).sum()) / n, 4),
        "median_covered": round(float(np.median(finite)), 2) if finite.size else None,
    }


def against(
    ref: np.ndarray,
    mask: np.ndarray,
    windings: dict[str, tuple[np.ndarray, np.ndarray]],
) -> dict:
    """Every winding against the reference nodes in `mask`; the best single winding by seen share; the union."""
    per = {}
    best_d = np.full(int(mask.sum()), np.inf)
    best_cos = np.zeros(int(mask.sum()))
    seen_any = np.zeros(int(mask.sum()), bool)
    on_any = np.zeros(int(mask.sum()), bool)
    parallel_min = np.cos(np.radians(PARALLEL_DEG))
    for name, (xyz, valid) in windings.items():
        d, cos = per_node(ref, mask, xyz, valid)
        per[name] = shares(d, cos)
        seen_any |= (d <= SLAB) & (cos >= parallel_min)
        on_any |= d <= WITHIN
        closer = d < best_d
        best_d = np.where(closer, d, best_d)
        best_cos = np.where(closer, cos, best_cos)
    ranked = sorted(per, key=lambda k: (-per[k]["seen"], k))
    n = max(int(mask.sum()), 1)
    return {
        "nodes": int(mask.sum()),
        "windings": len(per),
        "best": ranked[0] if ranked else None,
        "best_seen": per[ranked[0]]["seen"] if ranked else 0.0,
        "top5": [{"winding": k, **per[k]} for k in ranked[:5]],
        "union_seen": round(float(seen_any.sum()) / n, 4),
        "union_on_sheet": round(float(on_any.sum()) / n, 4),
        "nearest_overall": shares(best_d, best_cos),
        "per_winding": per,
    }


def shifted(ref: np.ndarray, valid: np.ndarray, by: float) -> np.ndarray:
    """The reference moved `by` voxels along its own normals (nodes without a normal stay put and are dropped)."""
    n, ok = analysis.grid_normals(ref, valid)
    out = ref.copy()
    out[ok] = ref[ok] + by * n[ok]
    out[~ok] = -1.0
    return out


def verdict(best_seen: float) -> str:
    if best_seen >= REACHED:
        return "READ_REACHED_THE_LETTERS"
    if best_seen >= PART:
        return "READ_REACHED_PART"
    return "READ_MISSED_THE_LETTERS"


def raw_windings(fit: Path) -> list[str]:
    """villa's raw windings wNNN (the wNNN_spliced twins skipped, as findings 110 and 119 skip them)."""
    return sorted(
        p.name
        for p in fit.iterdir()
        if p.is_dir()
        and not p.name.endswith("_spliced")
        and analysis.winding_index(p.name) is not None
        and (p / "x.tif").exists()
    )


def read_windings(read: Path) -> list[str]:
    """The read windings: wNNN.tifxyz surfaces (the flattened surfaces Studio's renders were made from)."""
    return sorted(
        p.name
        for p in read.iterdir()
        if p.name.endswith(".tifxyz") and (p / "x.tif").exists()
    )


def reproduction(valid: np.ndarray, zone: np.ndarray, z: dict) -> dict:
    nominal_on_mesh = z["nominal_cm2"] * z["on_mesh_fraction"]
    ours = int(zone.sum()) * PX_PER_NODE**2 * VOXEL_CM**2
    out = {
        "x5c_valid_nodes": int(valid.sum()),
        "x5c_valid_nodes_expected": X5C_VALID_NODES,
        "zone_nodes": int(zone.sum()),
        "zone_cm2_from_nodes": round(ours, 4),
        "zone_cm2_nominal_on_mesh": round(nominal_on_mesh, 4),
    }
    out["passed"] = bool(
        out["x5c_valid_nodes"] == X5C_VALID_NODES
        and abs(ours - nominal_on_mesh) <= AREA_TOLERANCE * nominal_on_mesh
    )
    return out


def run(args: argparse.Namespace) -> dict:
    ref, valid = analysis.load_tifxyz(args.winner)
    zdoc = json.loads(Path(args.zone).read_text())
    zone = zone_mask(valid, zdoc["zone"]["vertices_yx"])
    check = reproduction(valid, zone, zdoc["zone"])
    out: dict = {"finding": 148, "reproduction": check}
    if not check["passed"]:
        out["verdict"] = "NO_VERDICT_REPRODUCTION_FAILED"
        return out
    boxes = [s["box"] for s in json.loads(Path(args.signs).read_text())]
    signs = box_mask(valid, boxes) & zone
    zz = ref[zone][:, 2]
    out["zone"] = {
        "nodes": int(zone.sum()),
        "z_min": round(float(zz.min()), 1),
        "z_max": round(float(zz.max()), 1),
        "share_inside_band_z": round(
            float(((zz >= Z_BEGIN) & (zz <= Z_END)).mean()), 4
        ),
        "sign_box_nodes": int(signs.sum()),
    }
    read_dir, fit_dir = Path(args.read), Path(args.fit)
    read = {
        n.removesuffix(".tifxyz"): analysis.load_tifxyz(read_dir / n)
        for n in read_windings(read_dir)
    }
    fit = {n: analysis.load_tifxyz(fit_dir / n) for n in raw_windings(fit_dir)}
    out["read"] = against(ref, zone, read)
    out["read_sign_boxes"] = {
        k: v for k, v in against(ref, signs, read).items() if k != "per_winding"
    }
    out["fit"] = {
        k: v for k, v in against(ref, zone, fit).items() if k != "per_winding"
    }
    out["shifted_read"] = {}
    for by in SHIFTS:
        moved = shifted(ref, valid, by)
        mv = zone & (moved > -0.5).all(-1)
        res = against(moved, mv, read)
        out["shifted_read"][f"{by:+g}"] = {
            "nodes": res["nodes"],
            "best": res["best"],
            "best_seen": res["best_seen"],
            "union_seen": res["union_seen"],
        }
    out["verdict"] = verdict(out["read"]["best_seen"])
    out["lines"] = {
        "slab_voxels": SLAB,
        "parallel_deg": PARALLEL_DEG,
        "on_sheet_voxels": WITHIN,
        "reached": REACHED,
        "part": PART,
        "lateral_max_voxels": analysis.LATERAL_MAX,
        "band_z": [Z_BEGIN, Z_END],
    }
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("out")
    r.add_argument("--winner", required=True)
    r.add_argument("--zone", required=True)
    r.add_argument("--signs", required=True)
    r.add_argument("--read", required=True)
    r.add_argument("--fit", required=True)
    a = ap.parse_args(argv)
    out = run(a)
    Path(a.out).write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out.get(k) for k in ("reproduction", "verdict")}))
    return 0 if out["verdict"] != "NO_VERDICT_REPRODUCTION_FAILED" else 2


if __name__ == "__main__":
    sys.exit(main())
