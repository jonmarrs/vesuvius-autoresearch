"""Finding 140, addendum 5: how close distinct hand-traced fibers run, against the review's 2.83-voxel case.

Addendum 4 (`reports/afv_generator_seam_joins.json`) found that `c8c642293`'s trim let one written fiber absorb 275 of
main's fibers on Scroll 3, and could not say whether those were second copies of one fiber or distinct traces. villa's
review calls two traces 2.83 voxels apart over 107 voxels distinct. This asks the hand traces that score the eighteen
cubes how often two distinct annotated fibers run that close (addendum 5 of
`docs/preregistration/2026-11-27_afv_generator_seam_repair.md`).

    alongside  a sample of fiber A is alongside fiber B at radius r when a sample of B lies within r voxels and the
               two samples' directions differ by at most 30 degrees (either sense)
    close pair two fibers, one alongside the other at r for at least 16 voxels (`CUT_END`, the trims' reach)
    near-total a close pair where the alongside length is at least 80% of the shorter fiber's length inside the cube:
               one fiber traced twice looks like this, and so do two fibers side by side for their whole length.
               The verdict counts them; the share without them is reported beside it

    usage: afv_generator_annotation_spacing.py run --out reports/afv_generator_annotation_spacing.json
           afv_generator_annotation_spacing.py folds        # addendum 4's record, read after its decision

`fold_reading` reads addendum 4's record only; it was computed after that addendum's decision and is not registered.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

RECORD = ROOT / "reports" / "afv_generator_seam_joins.json"
STEP = 0.5  # voxels between samples along a fiber
ANGLE = 30.0  # degrees
RADII = (
    3.0,
    6.0,
)  # the cover distance (the review's case is 2.83), and two fibers both within 3 of one written fiber
CLOSE = 16.0  # voxels alongside: CUT_END
NEAR_TOTAL = 0.8
DECIDING_RADIUS = 3.0
NEVER, OFTEN = 0.01, 0.05  # shares of annotated length, the verdict's lines


def samples(fibers: list[tuple[np.ndarray, np.ndarray]], size: int):
    """Every fiber's edges cut into pieces of at most STEP voxels: (points (N,3), unit directions (N,3), lengths (N,),
    fiber index (N,)), keeping pieces whose midpoint lies inside the cube [0, size)^3."""
    pts, dirs, lens, owner = [], [], [], []
    for k, (coords, edges) in enumerate(fibers):
        if len(edges) == 0:
            continue
        a, b = coords[edges[:, 0]].astype(float), coords[edges[:, 1]].astype(float)
        v = b - a
        length = np.linalg.norm(v, axis=1)
        keep = length > 0
        a, v, length = a[keep], v[keep], length[keep]
        n = np.maximum(1, np.ceil(length / STEP).astype(int))
        rep = np.repeat(np.arange(len(a)), n)
        t = (np.concatenate([np.arange(m) for m in n]) + 0.5) / np.repeat(n, n)
        p = a[rep] + v[rep] * t[:, None]
        inside = np.all((p >= 0) & (p < size), axis=1)
        pts.append(p[inside])
        dirs.append((v / length[:, None])[rep][inside])
        lens.append((length / n)[rep][inside])
        owner.append(np.full(int(inside.sum()), k))
    if not pts:
        z = np.zeros((0, 3))
        return z, z, np.zeros(0), np.zeros(0, int)
    return (
        np.concatenate(pts),
        np.concatenate(dirs),
        np.concatenate(lens),
        np.concatenate(owner),
    )


def alongside(
    fibers: list[tuple[np.ndarray, np.ndarray]], size: int, radius: float
) -> dict:
    """For each ordered pair (A, B) of distinct fibers, the length of A alongside B at `radius`; and each fiber's length
    inside the cube."""
    from scipy.spatial import cKDTree

    p, d, w, f = samples(fibers, size)
    own = np.bincount(f, weights=w, minlength=len(fibers))
    empty = {"length": own, "pairs": {}, "sample": np.zeros(0, np.int64), "other": np.zeros(0, np.int64), "w": w,
             "f": f}  # fmt: skip
    if len(p) == 0:
        return empty
    pairs = cKDTree(p).query_pairs(radius, output_type="ndarray")
    if len(pairs) == 0:
        return empty
    i, j = pairs[:, 0], pairs[:, 1]
    keep = f[i] != f[j]
    i, j = i[keep], j[keep]
    cos = np.abs(np.einsum("ij,ij->i", d[i], d[j]))
    keep = cos >= math.cos(math.radians(ANGLE)) - 1e-12
    i, j = i[keep], j[keep]
    n = len(fibers)
    # each sample counts once per other fiber, however many of that fiber's samples are near it
    key = np.unique(
        np.concatenate([i, j]).astype(np.int64) * n + np.concatenate([f[j], f[i]])
    )
    sample, other = key // n, key % n
    pair = f[sample].astype(np.int64) * n + other
    u, inv = np.unique(pair, return_inverse=True)
    s = np.bincount(inv, weights=w[sample])
    out = {(int(k // n), int(k % n)): float(v) for k, v in zip(u, s, strict=True)}
    return {
        "length": own,
        "pairs": out,
        "sample": sample,
        "other": other,
        "w": w,
        "f": f,
    }


def close_pairs(result: dict) -> list[dict]:
    """Unordered pairs with at least CLOSE voxels of one alongside the other; near-total marked."""
    seen: dict[tuple[int, int], dict] = {}
    for (a, b), length in result["pairs"].items():
        lo, hi = min(a, b), max(a, b)
        e = seen.setdefault((lo, hi), {"fibers": [lo, hi], "alongside": [0.0, 0.0]})
        e["alongside"][0 if a == lo else 1] = round(length, 2)
    out = []
    for (lo, hi), e in sorted(seen.items()):
        if max(e["alongside"]) < CLOSE:
            continue
        shorter = min(result["length"][lo], result["length"][hi])
        e["near_total"] = bool(
            shorter > 0 and max(e["alongside"]) >= NEAR_TOTAL * shorter
        )
        e["lengths"] = [
            round(float(result["length"][lo]), 2),
            round(float(result["length"][hi]), 2),
        ]
        out.append(e)
    return out


def length_alongside(res: dict, n: int, chosen: list[dict]) -> tuple[float, int]:
    """The annotation's length alongside a partner in `chosen` (pairs from `close_pairs`), each sample once; and how
    many fibers have such a partner."""
    ordered = {(a, b) for p in chosen for a, b in (p["fibers"], p["fibers"][::-1])}
    hit = np.isin(res["f"][res["sample"]].astype(np.int64) * n + res["other"],
                  np.array([a * n + b for a, b in ordered] or [-1], np.int64))  # fmt: skip
    near = float(res["w"][np.unique(res["sample"][hit])].sum())
    return near, len({a for a, _ in ordered})


def cube_figures(fibers: list[tuple[np.ndarray, np.ndarray]], size: int) -> dict:
    row: dict = {"fibers": len(fibers)}
    for r in RADII:
        res = alongside(fibers, size, r)
        total = float(res["length"].sum())
        pairs = close_pairs(res)
        near_len, near_fibers = length_alongside(res, len(fibers), pairs)
        apart_len, _ = length_alongside(
            res, len(fibers), [p for p in pairs if not p["near_total"]]
        )
        row[f"r{r:g}"] = {
            "length": round(total, 1),
            "close_pairs": len(pairs),
            "near_total_pairs": sum(p["near_total"] for p in pairs),
            "fibers_with_close_partner": near_fibers,
            "alongside_length": round(near_len, 1),
            "alongside_share": round(near_len / total, 5) if total else None,
            "alongside_length_without_near_total": round(apart_len, 1),
            "pairs": pairs,
        }
    return row


def skeleton_fibers(skel) -> list[tuple[np.ndarray, np.ndarray]]:
    return [
        (np.asarray(f.coords, float), np.asarray(f.edges, int).reshape(-1, 2))
        for f in skel.fibers
    ]


def load_annotation(set_name: str, cube: str):
    import afv_generator_block_seams as bs
    import afv_generator_seam_confirmation as sc

    sc.scrollgt_on_path()
    if set_name == "scroll3":
        from scrollgt.fibers.target import load_fiber_target

        skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{cube}")
    else:
        skel = sc.ground_truth(cube)
    return skel


def verdict(share: float) -> str:
    if share < NEVER:
        return "ANNOTATED_FIBERS_NEVER_THAT_CLOSE"
    if share >= OFTEN:
        return "ANNOTATED_FIBERS_OFTEN_THAT_CLOSE"
    return "ANNOTATED_FIBERS_SOMETIMES_THAT_CLOSE"


def summarise(cubes: dict) -> dict:
    out: dict = {}
    for s in ("scroll3", "confirm"):
        out[s] = {}
        for r in RADII:
            rows = [c[f"r{r:g}"] for c in cubes[s].values()]
            length = sum(x["length"] for x in rows)
            near = sum(x["alongside_length"] for x in rows)
            apart = sum(x["alongside_length_without_near_total"] for x in rows)
            out[s][f"r{r:g}"] = {
                "length": round(length, 1),
                "alongside_length": round(near, 1),
                "alongside_share": round(near / length, 5),
                "alongside_share_without_near_total": round(apart / length, 5),
                "close_pairs": sum(x["close_pairs"] for x in rows),
                "near_total_pairs": sum(x["near_total_pairs"] for x in rows),
                "fibers": sum(c["fibers"] for c in cubes[s].values()),
                "fibers_with_close_partner": sum(
                    x["fibers_with_close_partner"] for x in rows
                ),
                "cubes_over_never_line": sum(
                    x["alongside_share"] >= NEVER for x in rows
                ),
            }
    out["verdict"] = verdict(out["scroll3"][f"r{DECIDING_RADIUS:g}"]["alongside_share"])
    return out


def fold_reading(record: dict) -> dict:
    """Addendum 4's record, read after its decision: the scored length `checked` wrote less than `joins` (net), how
    much of it lay within tau of the annotation, and how much annotation `joins` covered that `checked` did not.
    Values are recorded to four decimals; each sum carries the bound that rounding allows."""
    e = 0.00005

    def one(rows: list[dict], t: str) -> dict:
        removed = on = on_err = alone = alone_err = 0.0
        for r in rows:
            a, b = r["joins"][t], r["checked"][t]
            removed += a["pred_length"] - b["pred_length"]
            on += a["precision"] * a["pred_length"] - b["precision"] * b["pred_length"]
            on_err += e * (a["pred_length"] + b["pred_length"])
            alone += (a["coverage"] - b["coverage"]) * a["gt_length"]
            alone_err += 2 * e * a["gt_length"]
        return {
            "removed": round(removed, 1),
            "on_annotation": round(on, 1),
            "on_annotation_bound": round(on_err, 1),
            "alone": round(alone, 1),
            "alone_bound": round(alone_err, 1),
            "alone_share": round(alone / on, 4) if on > 0 else None,
            "alone_share_range": [round(max(alone - alone_err, 0.0) / (on + on_err), 4),
                                  round((alone + alone_err) / (on - on_err), 4)] if on > on_err else None,
        }  # fmt: skip

    sets = {
        s: [c["rows"] for c in record["cubes"][s].values()]
        for s in ("scroll3", "confirm")
    }
    sets["zone_cube"] = [
        {a: record["zone"]["rows"][a]["cube"] for a in ("checked", "joins")}
    ]
    return {s: {t: one(rows, t) for t in ("tol2", "tol4")} for s, rows in sets.items()}


def run(out: Path) -> dict:
    record = json.loads(RECORD.read_text())
    t0 = time.time()
    cubes: dict = {}
    for s in ("scroll3", "confirm"):
        cubes[s] = {}
        for cube in record["cubes"][s]:
            size = int(cube.rsplit("_", 1)[1])
            cubes[s][cube] = cube_figures(
                skeleton_fibers(load_annotation(s, cube)), size
            )
            r3 = cubes[s][cube]["r3"]
            print(f"{cube}: {cubes[s][cube]['fibers']} fibers, r3 share {r3['alongside_share']}, "
                  f"{r3['close_pairs']} close pairs ({r3['near_total_pairs']} near-total)", flush=True)  # fmt: skip
    result = {
        "finding": 140,
        "addendum": 5,
        "parameters": {"step": STEP, "angle_degrees": ANGLE, "radii": list(RADII), "close": CLOSE,
                       "near_total": NEAR_TOTAL, "deciding_radius": DECIDING_RADIUS, "never": NEVER, "often": OFTEN},
        "summary": summarise(cubes),
        "fold_reading": fold_reading(record),
        "seconds": round(time.time() - t0, 1),
        "cubes": cubes,
    }  # fmt: skip
    out.write_text(json.dumps(result, indent=1) + "\n")
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--out", type=Path, required=True)
    sub.add_parser("folds")
    args = ap.parse_args(argv)
    if args.cmd == "folds":
        print(json.dumps(fold_reading(json.loads(RECORD.read_text())), indent=1))
        return 0
    res = run(args.out)
    print(json.dumps(res["summary"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
