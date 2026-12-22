"""Finding 151, after its record (post hoc, not registered): on our surface, does Reader V3's agreement with the
winners' map depend on how much of a cell's surroundings lies on their sheet, and on how our grid is stretched there?

The registered tables sort cells by our surface's own distance and angle from X5c at the cell. Reader V3 reads a whole
patch, so here each cell is also sorted by its surroundings: the share of the nodes in a window centred on it (zone
nodes only) that the cell's own winding carries within ON_SHEET voxels of X5c along the normal. Every number is given
beside X5c's map on the same cells, read at the same offsets, because r also depends on how much ink a bin holds.

    posthoc_v3_surroundings.py OUT.json (the arguments of v3_on_winner_surface.py run, less --flipped and --images)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v3_on_winner_surface as ws  # noqa: E402

ON_SHEET = 2.0  # voxels: finding 110's same-sheet line
WINDOWS = (17, 33, 65)  # nodes a side: 68, 132 and 260 voxels
SHARES = ((0.0, 0.25), (0.25, 0.5), (0.5, 0.75), (0.75, 1.01))
STRETCH = ((0.0, 0.8), (0.8, 0.9), (0.9, 1.1), (1.1, 1.25), (1.25, 99.0))


def surroundings(
    which: np.ndarray, on_sheet: np.ndarray, zone: np.ndarray, size: int
) -> np.ndarray:
    """Per node with a winding: of the zone nodes in the window centred on it, the share its own winding carries on
    the sheet. NaN elsewhere."""
    from scipy.ndimage import uniform_filter

    def mean(mask: np.ndarray) -> np.ndarray:
        return uniform_filter(mask.astype(np.float64), size, mode="constant")

    total = mean(zone)
    out = np.full(which.shape, np.nan)
    for k in np.unique(which[which >= 0]):
        mine = which == k
        out[mine] = mean(mine & on_sheet & zone)[mine] / total[mine]
    return out


def pixel_size(p: dict) -> np.ndarray:
    """Voxels a pixel of our render spans at each carried cell, the geometric mean of its two directions."""
    out = np.full(p["which"].shape, np.nan)
    lat = ws.analysis.LATTICE
    for k, s in enumerate(p["sides"]):
        take = p["carried"] & (p["which"] == k)
        if not take.any():
            continue
        q = np.where(s["ok"][..., None], s["points"], np.nan)
        down, across = np.full_like(q, np.nan), np.full_like(q, np.nan)
        down[1:-1] = (q[2:] - q[:-2]) / (2 * lat)
        across[:, 1:-1] = (q[:, 2:] - q[:, :-2]) / (2 * lat)
        area = np.linalg.norm(np.cross(down, across), axis=-1)
        out[take] = np.sqrt(area).reshape(-1)[p["cell"][take]]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path)
    for flag in ("--winner", "--zone", "--read", "--renders", "--maps", "--theirs", "--before", "--v3", "--x5c-maps",
                 "--x5c-render", "--signs"):  # fmt: skip
        ap.add_argument(flag, type=Path, required=True)
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists", file=sys.stderr)
        return 2
    c = ws.pieces(args)
    p, z, off = c["p"], c["z"], c["off"]
    flip = json.loads(args.before.read_text())["render_flip"]["flip"]
    where = ws.along_render(off, flip)
    h, w = z["valid"].shape

    def x5c(order: str) -> np.ndarray:
        image = np.mean([ws.recipe(ws.v3m.raw(ws.x5c_path(args.x5c_maps, d, order))[:h, :w])
                         for d in ws.v3m.DEPTHS], axis=0)  # fmt: skip
        return ws.read_at(image, z["valid"], off["rows"], off["cols"], ws.OURS)

    def ours(order: str) -> np.ndarray:
        maps = [{"s": ws.v3m.lattice_map(args.v3, n, order, s["canvas"])
                 if ((p["which"] == k) & p["carried"]).any() else np.full(s["ok"].shape, np.nan)}
                for k, (n, s) in enumerate(zip(p["near"], p["sides"], strict=True))]  # fmt: skip
        return ws.f121.carry(maps, p["which"], p["cell"])["s"]

    surface, main_map = ours(ws.READING), x5c(ws.READING)
    cells = (c["on_chart"] & ws.covered(args.x5c_render, p["valid"].shape) & np.isfinite(surface)
             & np.isfinite(ours("forward")) & np.isfinite(main_map) & np.isfinite(x5c("forward")))  # fmt: skip
    theirs = ws.analysis.highpass(c["theirs"], cells)
    hp = {k: ws.analysis.highpass(ws.f120.standardise(v, cells), cells)
          for k, v in (("our_surface", surface), ("x5c", main_map))}  # fmt: skip

    def row(mask: np.ndarray) -> dict:
        m = mask & cells
        n = int(m.sum())
        enough = n >= ws.sv.MIN_CELLS
        return {"cells": n} | {k: ws.f118._rounded(ws.analysis.pearson(theirs[m], v[m])) if enough else None
                               for k, v in hp.items()}  # fmt: skip

    which = np.where(p["carried"], p["which"], -1)
    on_sheet = p["carried"] & (np.abs(where) <= ON_SHEET)
    flat = np.abs(off["cosine"]) >= np.cos(np.radians(10.0))
    near = on_sheet & flat  # the cell itself close and parallel
    out: dict = {"finding": 151, "step": "post hoc, not registered", "on_sheet_voxels": ON_SHEET, "all": row(cells),
                 "cell_itself_on_sheet_and_within_10_deg": row(near), "by_surroundings": {},
                 "by_surroundings_cell_itself_on_sheet_and_within_10_deg": {}}  # fmt: skip
    for size in WINDOWS:
        share = surroundings(which, on_sheet, p["zone"], size)
        key = f"{size * ws.PX}_voxels"
        for name, only in (("by_surroundings", cells),
                           ("by_surroundings_cell_itself_on_sheet_and_within_10_deg", near)):  # fmt: skip
            out[name][key] = {f"{lo}_to_{min(hi, 1.0)}": row(only & (share >= lo) & (share < hi)) for lo, hi in SHARES}  # fmt: skip
    pixel = pixel_size(p)
    out["voxels_a_pixel_q5_25_50_75_95"] = ws.quantiles(pixel[cells & np.isfinite(pixel)])  # fmt: skip
    out["by_voxels_a_pixel"] = {f"{lo}_to_{hi}": row((pixel >= lo) & (pixel < hi)) for lo, hi in STRETCH}  # fmt: skip
    out["by_voxels_a_pixel_cell_itself_on_sheet_and_within_10_deg"] = {
        f"{lo}_to_{hi}": row(near & (pixel >= lo) & (pixel < hi)) for lo, hi in STRETCH}  # fmt: skip
    args.out.write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
