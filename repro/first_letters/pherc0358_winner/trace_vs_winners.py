"""Finding 152: do sheets traced locally from the CT read better at PHerc. 0358's letters than our windings do?

The score is one number per surface, Z: Pearson r with the winners' map over EVERY cell of their letter zone, a cell
the surface does not reach counting as blank. Findings 149 to 151 measured r on the reached cells only, which says
nothing about the half of the zone our windings never reach. A cell is reached under finding 149's rule: a cell of the
surface's render within 4 voxels of it (`analysis.transfer`), so a trace on another sheet scores nothing there.
Z keeps finding 150's scaling, high pass and mean of two depths.

    before OUT.json  no trace is read: Z of our nine windings (finding 150's maps) and of X5c (finding 151's), which
                     fix the registered lines
    reach  OUT.json  geometry only, before any render: each trace's reach on the zone, the trace the verdict is on
                     (the one that reaches the most cells), and how far each trace keeps to one sheet there
    run    OUT.json  the registered comparison and what is described

The winners' surface and map enter here only, never in the seeds, the tracer's settings or the pages.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v3_on_winner_surface as ws  # noqa: E402  (finding 151)

v3m, sv = ws.v3m, ws.sv
wc = sv.wc
analysis, f118, f120, f121 = ws.analysis, ws.f118, ws.f120, ws.f121
READING, OTHER = (
    "reverse",
    "forward",
)  # pages' normals point outward, as the band renders' layers run
GAIN, SMALL = 0.10, 0.05  # finding 151's lines
RATIO = 2.0


def zone_hp(values: np.ndarray, cells: np.ndarray) -> np.ndarray:
    """A map's strokes on the cells it reaches, and zero (blank) elsewhere."""
    if int(cells.sum()) < 2 or float(np.std(values[cells])) == 0:
        return np.zeros(cells.shape)
    return analysis.highpass(f120.standardise(np.where(cells, values, 0.0), cells), cells)  # fmt: skip


def zone_r(theirs_hp: np.ndarray, hp: np.ndarray, zone: np.ndarray) -> float | None:
    return f118._rounded(analysis.pearson(theirs_hp[zone], hp[zone]))


def reference(args: argparse.Namespace) -> dict:
    """The winners' map on their zone's nodes: Z's cells, its strokes, and the reversed-depth control."""
    ref, valid = analysis.load_tifxyz(args.winner)
    zdoc = json.loads(Path(args.zone).read_text())
    zone = wc.zone_mask(valid, zdoc["zone"]["vertices_yx"])
    z = np.load(args.theirs, allow_pickle=False)
    theirs, ok = sv.chart_cells(z[sv.THEIRS].astype(np.float64) / 255.0, z["valid"], valid.shape)  # fmt: skip
    rev, rev_ok = sv.chart_cells(z[sv.REVERSED].astype(np.float64) / 255.0, z["valid"], valid.shape)  # fmt: skip
    cells = zone & ok & rev_ok
    return {"ref": ref, "valid": valid, "zone": zone, "cells": cells, "z": z,
            "check": wc.reproduction(valid, zone, zdoc["zone"]), "chart": sv.check_chart(z["valid"], valid, zone),
            "theirs_hp": analysis.highpass(np.where(cells, theirs, 0.0), cells),
            "rev_hp": analysis.highpass(np.where(cells, rev, 0.0), cells)}  # fmt: skip


def carried_map(sides: list[dict], names: list[str], which: np.ndarray, cell: np.ndarray, v3: Path, order: str) -> np.ndarray:  # fmt: skip
    maps = [{"s": v3m.lattice_map(v3, n, order, s["canvas"]) if (which == k).any()
             else np.full(s["ok"].shape, np.nan)} for k, (n, s) in enumerate(zip(names, sides, strict=True))]  # fmt: skip
    return f121.carry(maps, which, cell)["s"]


def windings(args: argparse.Namespace, c: dict) -> tuple[dict, np.ndarray, np.ndarray]:
    """Finding 150's map of our nine windings on the zone, and the cells it reaches."""
    p = sv.place(args.winner, args.zone, args.read, args.renders, args.maps)
    m = carried_map(p["sides"], p["near"], p["which"], p["cell"], args.v3, READING)
    return p, m, p["carried"] & c["cells"] & np.isfinite(m)


def before_cmd(args: argparse.Namespace) -> dict:
    c = reference(args)
    p, ours, reached = windings(args, c)
    grid = c["valid"].shape
    h, w = c["z"]["valid"].shape
    raws = [ws.recipe(v3m.raw(ws.x5c_path(args.x5c_maps, d, READING))[:h, :w]) for d in v3m.DEPTHS]  # fmt: skip
    half = np.full(grid, -0.5)
    x5c = ws.read_at(np.mean(raws, axis=0), c["z"]["valid"], half, half, ws.OURS)
    x_cells = c["cells"] & np.isfinite(x5c)
    single = {}
    for k, n in enumerate(p["near"]):
        s = p["sides"][k]
        which, _, _ = analysis.transfer(c["ref"], c["zone"], [(s["points"], s["ok"])])
        single[n] = int(((which == 0) & c["cells"]).sum())
    z0 = zone_r(c["theirs_hp"], zone_hp(ours, reached), c["cells"])
    z1 = zone_r(c["theirs_hp"], zone_hp(x5c, x_cells), c["cells"])
    total = int(c["cells"].sum())
    return {"finding": 152, "step": "before", "checks": {"finding_148_reproduction": c["check"]["passed"],
            "chart": c["chart"]["passed"], "finding_150_cells": int(reached.sum()) == ws.SURFACE_CELLS},
            "zone_cells": total, "our_windings": {"Z": z0, "reached": round(int(reached.sum()) / total, 4)},
            "x5c": {"Z": z1, "reached": round(int(x_cells.sum()) / total, 4)},
            "halfway": round((z0 + z1) / 2, 4),
            "reached_by_one_winding_alone": {n: round(v / total, 4) for n, v in single.items()}}  # fmt: skip


def keeps_to_one_sheet(c: dict, xyz: np.ndarray, valid: np.ndarray) -> dict:
    """Of the zone's nodes that lie beside this page (finding 110's sideways limit), the share within ACCEPT voxels of
    it and within 30 degrees of parallel. A page that runs onto the next sheet lies beside the zone but not on it."""
    d, cosine = wc.per_node(c["ref"], c["cells"], xyz, valid)
    beside = np.isfinite(d)
    on = (d <= analysis.ACCEPT) & (cosine >= np.cos(np.radians(wc.PARALLEL_DEG)))
    return {"beside": round(float(beside.mean()), 4), "on": round(float(on.mean()), 4),
            "on_over_beside": round(float(on.sum() / beside.sum()), 4) if beside.any() else None}  # fmt: skip


def page_points(page: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    xyz, valid = analysis.load_tifxyz(page)
    points, ok = analysis.lattice_points(xyz, valid)
    return xyz, valid, points, ok


def reach_cmd(args: argparse.Namespace) -> dict:
    c = reference(args)
    pages = json.loads((args.pages / "pages.json").read_text())
    total = int(c["cells"].sum())
    traces: dict[str, dict] = {}
    any_reached = np.zeros(c["cells"].shape, bool)
    for name, page in sorted(pages.items()):
        if page["page"] is None:
            traces[name] = {"cells": 0, "reached": 0.0, "page": False}
            continue
        xyz, valid, points, ok = page_points(args.pages / page["page"])
        which, _, _ = analysis.transfer(c["ref"], c["zone"], [(points, ok)])
        mine = (which == 0) & c["cells"]
        any_reached |= mine
        traces[name] = {"cells": int(mine.sum()), "reached": round(int(mine.sum()) / total, 4), "page": True,
                        "sheet": keeps_to_one_sheet(c, xyz, valid) if mine.any() else None}  # fmt: skip
    ranked = sorted(traces, key=lambda n: (-traces[n]["cells"], n))
    best = ranked[0] if ranked and traces[ranked[0]]["cells"] >= sv.MIN_CELLS else None
    return {"finding": 152, "step": "reach", "zone_cells": total, "traces": traces, "chosen": best,
            "reaching": [n for n in ranked if traces[n]["cells"] >= sv.MIN_CELLS],
            "reached_by_any_trace": round(int(any_reached.sum()) / total, 4)}  # fmt: skip


def verdict(z: float | None, ours: float, halfway: float, low: float, controls: list[float | None]) -> str:  # fmt: skip
    """The registered table. `z` is the chosen trace's score, `low` the lower end of its gain's 95% interval."""
    if z is None or any(v is None for v in controls):
        return "DOES_NOT_RUN"
    if any(z < RATIO * abs(v) for v in controls if v is not None):
        return "TRACE_NOT_CLEAR"
    gain = round(z - ours, 4)
    if z >= halfway and low > 0:
        return "TRACE_CLOSES_HALF_THE_GAP"
    if gain >= GAIN and low > 0:
        return "TRACE_HELPS"
    return "TRACE_DOES_NOT_HELP" if gain <= SMALL else "BETWEEN"


def run_cmd(args: argparse.Namespace) -> dict:
    before = json.loads(args.before.read_text())
    reach = json.loads(args.reach.read_text())
    out: dict = {"finding": 152, "before": before, "chosen": reach["chosen"]}
    if not all(before["checks"].values()):
        return {
            **out,
            "verdict": "DOES_NOT_RUN",
            "why": "a check of the before step failed",
        }
    if reach["chosen"] is None:
        return {**out, "verdict": "TRACE_DOES_NOT_REACH"}
    c = reference(args)
    p, ours, reached = windings(args, c)
    ours_hp = zone_hp(ours, reached)
    out["our_windings_reproduce"] = zone_r(c["theirs_hp"], ours_hp, c["cells"]) == before["our_windings"]["Z"]  # fmt: skip
    signs = json.loads(args.signs.read_text())
    sign_any = np.zeros(c["zone"].shape, bool)
    rows = {}
    for r, m in sorted(sv.f148_rows.rows_of(c["zone"], signs).items()):
        rows[r] = sv.grid_mask(c["zone"], m) & c["cells"]
        sign_any |= rows[r]
    pts = c["ref"][c["zone"]]
    lo, hi = pts.min(0) - analysis.ACCEPT, pts.max(0) + analysis.ACCEPT
    from scipy.spatial import cKDTree

    tree = cKDTree(pts)
    names, sides = [], []
    for n in reach["reaching"]:
        s = sv.side(args.pages / f"{n}.tifxyz", args.page_renders / f"{n}_{sv.SLICES}.zarr", lo, hi, tree)  # fmt: skip
        if s is not None:
            names.append(n)
            sides.append(s)

    def score(values: np.ndarray, cells: np.ndarray) -> dict:
        hp = zone_hp(values, cells)
        same = cells & reached
        row = {
            "Z": zone_r(c["theirs_hp"], hp, c["cells"]),
            "reached": round(float(cells.sum() / c["cells"].sum()), 4),
        }
        row["r_where_it_reaches"] = f118._rounded(analysis.pearson(c["theirs_hp"][cells], hp[cells])) if cells.sum() >= sv.MIN_CELLS else None  # fmt: skip
        if int(same.sum()) >= sv.MIN_CELLS:
            t = analysis.highpass(np.where(same, c["theirs_hp"], 0.0), same)
            row["on_cells_both_reach"] = {"cells": int(same.sum()),
                                          "trace": f118._rounded(analysis.pearson(t[same], zone_hp(values, same)[same])),
                                          "our_windings": f118._rounded(analysis.pearson(t[same], zone_hp(ours, same)[same]))}  # fmt: skip
        row["by_sign_row"] = {f"row{r}": {"trace": zone_r(c["theirs_hp"], hp, m),
                                          "our_windings": zone_r(c["theirs_hp"], ours_hp, m)} for r, m in rows.items()}  # fmt: skip
        row["sign_boxes"] = {"trace": zone_r(c["theirs_hp"], hp, sign_any),
                             "our_windings": zone_r(c["theirs_hp"], ours_hp, sign_any)}  # fmt: skip
        return row

    each, chosen_maps = {}, None
    for n, s in zip(names, sides, strict=True):
        which, cell, _ = analysis.transfer(
            c["ref"], c["zone"], [(s["points"], s["ok"])]
        )
        m = carried_map([s], [n], which, cell, args.page_v3, READING)
        other = carried_map([s], [n], which, cell, args.page_v3, OTHER)
        cells = c["cells"] & (which == 0) & np.isfinite(m) & np.isfinite(other)
        each[n] = {**score(m, cells), "sheet": reach["traces"][n]["sheet"]}
        if n == reach["chosen"]:
            chosen_maps = (m, other, cells)
    if chosen_maps is None:
        return {
            **out,
            "verdict": "DOES_NOT_RUN",
            "why": "the chosen trace has no render on the zone",
        }
    m, other, cells = chosen_maps
    hp = zone_hp(m, cells)
    slid = analysis.slid_control(c["theirs_hp"], hp, c["cells"], c["cells"])[
        "largest_absolute"
    ]
    controls = {"slid": f118._rounded(slid), "reversed_depth": zone_r(c["rev_hp"], hp, c["cells"]),
                "other_order": zone_r(c["theirs_hp"], zone_hp(other, cells), c["cells"])}  # fmt: skip
    boot = f120.block_bootstrap(c["theirs_hp"], ours_hp, hp, c["cells"])
    z, z0 = each[reach["chosen"]]["Z"], before["our_windings"]["Z"]
    out["registered"] = {"Z": z, "our_windings_Z": z0, "x5c_Z": before["x5c"]["Z"], "halfway": before["halfway"],
                         "gain": None if z is None else round(z - z0, 4), "gain_bootstrap_95": boot,
                         "controls": controls}  # fmt: skip
    out["verdict"] = verdict(z, z0, before["halfway"], boot["low"], list(controls.values())) if out["our_windings_reproduce"] else "DOES_NOT_RUN"  # fmt: skip
    which, cell, _ = analysis.transfer(
        c["ref"], c["zone"], [(s["points"], s["ok"]) for s in sides]
    )
    union = carried_map(sides, names, which, cell, args.page_v3, READING)
    out["described"] = {"each_trace": each,
                        "all_traces_nearest_first": score(union, c["cells"] & (which >= 0) & np.isfinite(union)),
                        "reached_by_any_trace": reach["reached_by_any_trace"]}  # fmt: skip
    out["inputs_sha256"] = {"page_v3_maps": ws.maps_sha256(list(args.page_v3.glob("*.tif"))),
                            "our_v3_maps": ws.maps_sha256(list(args.v3.glob("*.tif"))), "theirs": sv.sha256(args.theirs),
                            "before": sv.sha256(args.before), "reach": sv.sha256(args.reach)}  # fmt: skip
    if args.images is not None:
        args.images.mkdir(parents=True, exist_ok=True)
        ii, jj = np.nonzero(c["zone"])
        box = (slice(ii.min(), ii.max() + 1), slice(jj.min(), jj.max() + 1))
        f120.write_image(args.images / "zone_our_windings__trace__theirs.png",
                         [ours_hp[box], hp[box], c["theirs_hp"][box]], c["cells"][box])  # fmt: skip
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b, g, r = sub.add_parser("before"), sub.add_parser("reach"), sub.add_parser("run")
    for s in (b, g, r):
        s.add_argument("out", type=Path)
        for flag in ("--winner", "--zone", "--theirs"):
            s.add_argument(flag, type=Path, required=True)
    for s in (b, r):
        for flag in ("--read", "--renders", "--maps", "--v3"):
            s.add_argument(flag, type=Path, required=True)
    b.add_argument("--x5c-maps", type=Path, required=True)
    for s in (g, r):
        s.add_argument("--pages", type=Path, required=True)
    for flag in ("--before", "--reach", "--page-renders", "--page-v3", "--signs"):
        r.add_argument(flag, type=Path, required=True)
    r.add_argument("--images", type=Path)
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists: this is measured once", file=sys.stderr)
        return 2
    args.out.parent.mkdir(parents=True, exist_ok=True)
    result = {"before": before_cmd, "reach": reach_cmd, "run": run_cmd}[args.cmd](args)
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(
        json.dumps(
            {
                k: result[k]
                for k in ("verdict", "chosen", "our_windings", "x5c", "halfway")
                if k in result
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
