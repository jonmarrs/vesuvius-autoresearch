"""Finding 156 (exploratory): the edge-following surfaces of PHerc. 0358's windings w051 to w056 against the winners' sheet.

    geometry OUT.json  how much of the winners' letter zone each surface lies on, and in how large a connected patch:
                       our raw and final winding w053, the new surfaces, and the controls made from w053
    reads    OUT.json  finding 152's score of the new pages, together and one at a time, against our nine windings, with
                       the interval of the gain, the controls, and the cells only one side reaches

The new surfaces are face_follow.py's (or the trial's own files, which hold the same surfaces under older names). Their
pages, renders and Reader V3 maps come from finding 152's chain (trace_pages.py, run_render_page.sh,
run_reader_v3_band.sh, trace_vs_winners.py).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for folder in ("pherc343/mesh_step", "pherc0358_winner"):
    sys.path.insert(0, str(HERE.parent / folder))

import mesh_step_analysis as analysis  # noqa: E402
import trace_vs_winners as f152  # noqa: E402

wc, f118, f120, sv = f152.wc, f152.f118, f152.f120, f152.sv
EVERY = 4  # the winners' nodes are 4 voxels apart; one in four each way is measured
PARALLEL = float(np.cos(np.radians(wc.PARALLEL_DEG)))


def zone_nodes(winner: Path, zone_file: Path) -> dict:
    """The winners' sheet at every EVERY-th node of their letter zone, inside our band."""
    xyz, valid = analysis.load_tifxyz(winner)
    zone = wc.zone_mask(valid, json.loads(zone_file.read_text())["zone"]["vertices_yx"])
    normal, has = analysis.grid_normals(xyz, valid)
    use = zone & has & (xyz[..., 2] >= wc.Z_BEGIN) & (xyz[..., 2] < wc.Z_END)
    kept = np.zeros_like(use)
    kept[::EVERY, ::EVERY] = use[::EVERY, ::EVERY]
    return {"xyz": xyz[kept], "normal": normal[kept], "grid": use[::EVERY, ::EVERY]}


def off(nodes: dict, xyz: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """At each of the winners' nodes, how far along their normal the surface lies; inf where none is beside it or it is
    more than 30 degrees from parallel."""
    from scipy.spatial import cKDTree

    normal, has = analysis.grid_normals(xyz, valid)
    keep = valid & has
    nearest = cKDTree(xyz[keep]).query(nodes["xyz"])[1]
    step = xyz[keep][nearest] - nodes["xyz"]
    along = (step * nodes["normal"]).sum(1)
    aside = np.sqrt(np.maximum((step**2).sum(1) - along**2, 0))
    cosine = np.abs((nodes["normal"] * normal[keep][nearest]).sum(1))
    return np.where(
        (aside <= analysis.LATERAL_MAX) & (cosine >= PARALLEL), along, np.inf
    )


def patch(nodes: dict, on: np.ndarray) -> float:
    """The largest connected piece of the zone that is on the sheet, as a share of the whole zone."""
    from scipy.ndimage import label

    a = np.zeros(nodes["grid"].shape, bool)
    a[nodes["grid"]] = on
    pieces, n = label(a)
    return (
        float(np.bincount(pieces.ravel())[1:].max() / nodes["grid"].sum()) if n else 0.0
    )


def shares(nodes: dict, d: np.ndarray) -> dict:
    out = {}
    for t in (2, 4):
        on = np.abs(d) <= t
        out[f"within_{t}"], out[f"patch_{t}"] = (
            round(float(on.mean()), 4),
            round(patch(nodes, on), 4),
        )
    return out


def read_surface(path: Path) -> tuple[np.ndarray, np.ndarray]:
    if path.suffix == ".npz":
        z = np.load(path, allow_pickle=False)
        return z["xyz" if "xyz" in z.files else "pts"].astype(float), z["ok"]
    return analysis.load_tifxyz(path)


def geometry_cmd(args: argparse.Namespace) -> dict:
    nodes = zone_nodes(args.winner, args.zone)
    return {"nodes": len(nodes["xyz"]), "surfaces": {name: shares(nodes, off(nodes, *read_surface(Path(p)))) for name, p in args.surface}}  # fmt: skip


def reads_cmd(args: argparse.Namespace) -> dict:
    from scipy.spatial import cKDTree

    c = f152.reference(args)
    zone, t = c["cells"], c["theirs_hp"]
    place, ours, reached = f152.windings(args, c)
    ours_hp = f152.zone_hp(ours, reached)

    def alone(side: dict, name: str, maps: Path) -> np.ndarray:
        which, cell, _ = analysis.transfer(
            c["ref"], c["zone"], [(side["points"], side["ok"])]
        )
        m = f152.carried_map([side], [name], which, cell, maps, f152.READING)
        return f152.zone_hp(m, zone & (which == 0) & np.isfinite(m))

    our_own = {
        n: alone(s, n, args.v3)
        for n, s in zip(place["near"], place["sides"], strict=True)
    }
    points = c["ref"][c["zone"]]
    lo, hi, tree = (
        points.min(0) - analysis.ACCEPT,
        points.max(0) + analysis.ACCEPT,
        cKDTree(points),
    )
    names = json.loads(args.reach.read_text())["reaching"]
    sides = [sv.side(args.pages / f"{n}.tifxyz", args.page_renders / f"{n}_{sv.SLICES}.zarr", lo, hi, tree) for n in names]  # fmt: skip
    which, cell, _ = analysis.transfer(
        c["ref"], c["zone"], [(s["points"], s["ok"]) for s in sides]
    )

    def together(order: str) -> tuple[np.ndarray, np.ndarray]:
        m = f152.carried_map(sides, names, which, cell, args.page_v3, order)
        got = zone & (which >= 0) & np.isfinite(m)
        return f152.zone_hp(m, got), got

    def z(hp: np.ndarray) -> float | None:
        return f152.zone_r(t, hp, zone)

    def gain(old: np.ndarray, new: np.ndarray) -> dict:
        return {
            "ours_Z": z(old),
            "new_Z": z(new),
            "gain_95": f120.block_bootstrap(t, old, new, zone),
        }

    def on(hp: np.ndarray, cells: np.ndarray) -> dict:
        return {"share": round(float(cells.sum() / zone.sum()), 4), "r": f118._rounded(analysis.pearson(t[cells], hp[cells]))}  # fmt: skip

    hp, got = together(f152.READING)
    other, _ = together(f152.OTHER)
    new = {n: alone(s, n, args.page_v3) for n, s in zip(names, sides, strict=True)}
    best = max(our_own, key=lambda n: z(our_own[n]) or -1.0)
    slid = analysis.slid_control(t, hp, zone, zone)["largest_absolute"]
    return {"cells": int(zone.sum()), "read": names, "ours_together": place["near"],
            "together": {**gain(ours_hp, hp), "reached": {"ours": round(float(reached.sum() / zone.sum()), 4), "new": round(float(got.sum() / zone.sum()), 4)},
                         "controls": {"slid": f118._rounded(slid), "reversed_depth": f152.zone_r(c["rev_hp"], hp, zone), "other_order": z(other)},
                         "only_new": on(hp, got & ~reached), "only_ours": on(ours_hp, reached & ~got),
                         "both": {"ours": on(ours_hp, reached & got), "new": on(hp, reached & got)}},
            "one_surface": {"new_Z": {n: z(v) for n, v in new.items()}, "ours_Z": {n: z(v) for n, v in our_own.items()},
                            "same_winding": {"winding": "w053", **gain(our_own["w053"], new["w053"])},
                            "our_best": {"winding": best, **gain(our_own[best], new["w053"])}}}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    g, r = sub.add_parser("geometry"), sub.add_parser("reads")
    for s in (g, r):
        s.add_argument("out", type=Path)
        for flag in ("--winner", "--zone"):
            s.add_argument(flag, type=Path, required=True)
    g.add_argument(
        "--surface", nargs=2, action="append", required=True, metavar=("NAME", "PATH")
    )
    for flag in ("--theirs", "--read", "--renders", "--maps", "--v3", "--reach", "--pages", "--page-renders", "--page-v3"):  # fmt: skip
        r.add_argument(flag, type=Path, required=True)
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists: it is not written over", file=sys.stderr)
        return 2
    result = {"geometry": geometry_cmd, "reads": reads_cmd}[args.command](args)
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
