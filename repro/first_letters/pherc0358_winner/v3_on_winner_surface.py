"""Finding 151: what does our PHerc. 0358 surface cost? Reader V3 on the winners' own surface X5c, rendered by our
renderer, against Reader V3 on our surface (finding 150), both compared with the winners' map on the same cells.

Finding 150's r on our surface is 0.7159. It went through finding 149's transfer: each zone node takes the value of
the nearest 4 x 4-pixel cell of our render, up to 4 voxels away. X5c's own render needs no transfer, so its map is
read at the same offsets along the surface as the transfer made (`carried`); what then differs is the surface alone.

    before OUT.json  geometry and the winners' published maps only, before any render of X5c exists: whether X5c must
                     be rendered with --flip-normals to have its layers in our band renders' order; where our surface
                     sits from X5c; and what the transfer and that depth offset cost the winners' own maps
    run    OUT.json  the registered comparison and what is described

Our render of X5c has 24 layers (layers 21 to 44 of the 66-layer frame), so Reader V3's 17-layer window fits at
depths -4 to 3 (run_reader_v3_x5c.sh); depth d is centred d + 0.5 voxels along the render normal. All maps stay on
this machine; the record carries numbers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v3_vs_winners as v3m  # noqa: E402  (finding 150)

sv = v3m.sv
analysis, f118, f120, f121, f124 = sv.analysis, v3m.f118, v3m.f120, v3m.f121, v3m.f124
PX = sv.PX_PER_NODE
DEPTHS = tuple(range(-4, 4))  # the V3 windows a 24-layer render holds
SLICES = 24
READING = "reverse"  # finding 150's order, on a render whose layers run the same way
SURFACE_R = 0.7159  # finding 150's registered r, reproduced on its cells
SURFACE_CELLS = 135041
COSTS, SMALL = 0.10, 0.05  # finding 120's margin, and half of it
RATIO = 2.0
MIN_COVERED = 0.99  # share of finding 150's cells the comparison must keep
SCAN = (
    4  # render pixels searched each way for the best alignment with the winners' chart
)
MAX_SHIFT = 1
TOP = v3m.TOP
THEIR_DEPTHS = {-4: "rv3_om04_reverse", -2: "rv3_om02_reverse", 0: "rv3_op00_reverse", 2: "rv3_op02_reverse",
                4: "rv3_op04_reverse"}  # fmt: skip


def x5c_path(maps: Path, depth: int, order: str) -> Path:
    tag = "_reverse" if order == "reverse" else ""
    return maps / f"X5c_{SLICES}__{v3m.V3}__L66s{depth + 25}{tag}.tif"


def recipe(raw: np.ndarray) -> np.ndarray:
    """transfer_maps.read_map's scaling of a V3 map."""
    return np.clip((raw.astype(np.float32) - 64.0) / 128.0, 0.0, 1.0)


def block_centres(s: dict, cells: np.ndarray) -> np.ndarray:
    """Scroll positions of the centres of our render's 4 x 4-pixel cells (flat indices) by the renderer's rule: pixel
    p samples grid coordinate (p + 0.5) / 20 (QuadSurface::gen on a centred canvas, sampler 75c79ac5f). Finding 110's
    lattice_points puts pixel p at p / 20, half a pixel less; the transfer still chooses its cells by that."""
    lat, per = analysis.LATTICE, analysis.PX_PER_NODE
    r, c = np.divmod(cells, s["points"].shape[1])
    gr, gc = (r * lat + lat / 2) / per, (c * lat + lat / 2) / per
    r0, c0 = np.floor(gr).astype(int), np.floor(gc).astype(int)
    fr, fc = (gr - r0)[:, None], (gc - c0)[:, None]
    x = s["xyz"]
    return (x[r0, c0] * (1 - fr) * (1 - fc) + x[r0 + 1, c0] * fr * (1 - fc)
            + x[r0, c0 + 1] * (1 - fr) * fc + x[r0 + 1, c0 + 1] * fr * fc)  # fmt: skip


def offsets(p: dict) -> dict:
    """Per carried node, where the centre of the cell it took its value from sits: (rows, columns) in chart pixels
    along X5c, and voxels along X5c's grid normal; and the cosine between the two surfaces' normals there. NaN
    elsewhere, and where X5c has no node on both sides along a row and a column."""
    ref, valid = p["ref"], p["valid"]
    q = np.full(ref.shape, np.nan)
    cosine = np.full(valid.shape, np.nan)
    n, _ = analysis.grid_normals(ref, valid)
    for k, s in enumerate(p["sides"]):
        take = p["carried"] & (p["which"] == k)
        if not take.any():
            continue
        q[take] = block_centres(s, p["cell"][take])
        source, _ = analysis.grid_normals(s["points"], s["ok"])
        cosine[take] = np.einsum(
            "ij,ij->i", n[take], source.reshape(-1, 3)[p["cell"][take]]
        )
    g = np.where(valid[..., None], ref, np.nan)
    down, across = np.full_like(g, np.nan), np.full_like(g, np.nan)
    down[1:-1] = (g[2:] - g[:-2]) / (2 * PX)
    across[:, 1:-1] = (g[:, 2:] - g[:, :-2]) / (2 * PX)
    d = q - ref
    aa, bb, ab = (down * down).sum(-1), (across * across).sum(-1), (down * across).sum(-1)  # fmt: skip
    da, db = (d * down).sum(-1), (d * across).sum(-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        det = aa * bb - ab * ab
        rows, cols = (da * bb - db * ab) / det, (db * aa - da * ab) / det
    return {"rows": rows, "cols": cols, "normal": (d * n).sum(-1), "cosine": cosine}


def node_means(
    image: np.ndarray, image_valid: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """F[r, c]: the mean of pixels r - 2 .. r + 1 by c - 2 .. c + 1 (finding 149's cell when r, c = 4i, 4j), and
    whether all sixteen are on the image and valid."""
    half, lat = sv.HALF, PX
    h, w = image.shape
    pad = ((half, lat), (half, lat))
    total = np.pad(np.where(image_valid, image, 0).astype(np.float64), pad)
    count = np.pad(image_valid.astype(np.float64), pad)

    def box(a: np.ndarray) -> np.ndarray:
        s = np.pad(a.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        out = s[lat:, lat:] - s[:-lat, lat:] - s[lat:, :-lat] + s[:-lat, :-lat]
        return out[:h, :w]

    return box(total) / lat**2, box(count) > lat**2 - 0.5


OURS, CHART = (
    -0.5,
    0.0,
)  # the pixel of node 0: of our render of X5c, and of the winners' chart


def read_at(image: np.ndarray, image_valid: np.ndarray, rows: np.ndarray, cols: np.ndarray, origin: float) -> np.ndarray:  # fmt: skip
    """The image's cell means centred `rows`, `cols` pixels from each node, node (i, j) being pixel (4i, 4j) plus
    `origin` (bilinear); NaN off the valid image. node_means' cell at [r, c] is centred half a pixel before r, c."""
    from scipy.ndimage import map_coordinates

    means, ok = node_means(image, image_valid)
    i, j = np.mgrid[0 : rows.shape[0], 0 : rows.shape[1]]
    at = np.stack([i * PX + origin + 0.5 + rows, j * PX + origin + 0.5 + cols])
    known = np.isfinite(at).all(0)
    at = np.where(known, at, -10.0)
    value = map_coordinates(np.where(ok, means, 0.0), at, order=1, mode="constant")
    whole = map_coordinates(ok.astype(np.float64), at, order=1, mode="constant")
    return np.where(known & (whole > 1 - 1e-6), value, np.nan)


def at_depth(stack: dict[float, np.ndarray], where: np.ndarray) -> np.ndarray:
    """Per node, the stack's value at depth offset `where`, linear between the two nearest maps, clipped to the ends."""
    keys = sorted(stack)
    values = np.stack([stack[k] for k in keys])
    where = np.clip(where, keys[0], keys[-1])
    hi = np.clip(np.searchsorted(keys, where), 1, len(keys) - 1)
    lo_k, hi_k = np.asarray(keys)[hi - 1], np.asarray(keys)[hi]
    f = (where - lo_k) / (hi_k - lo_k)
    take = lambda n: np.take_along_axis(values, n[None], 0)[0]  # noqa: E731
    return take(hi - 1) * (1 - f) + take(hi) * f


def flip_of(p: dict, orient: dict, off: dict) -> dict:
    """Whether X5c must be rendered with --flip-normals so that its layers run as our band renders' do: from the sign
    of the cosine between the two grids' normals and the flip each winding was rendered with. Every winding that
    carries at least MIN_CELLS cells must say the same, else None."""
    votes, by = set(), {}
    for k, n in enumerate(p["near"]):
        take = p["carried"] & (p["which"] == k) & np.isfinite(off["cosine"])
        if int(take.sum()) < sv.MIN_CELLS:
            continue
        median = float(np.median(off["cosine"][take]))
        flipped = orient["windings"][n]["render"] == "flip"
        votes.add(flipped == (median > 0))
        by[n] = {"cells": int(take.sum()), "median_cosine": round(median, 4),
                 "share_same_sign_as_median": round(float(((off["cosine"][take] > 0) == (median > 0)).mean()), 4),
                 "rendered": orient["windings"][n]["render"]}  # fmt: skip
    return {"flip": votes.pop() if len(votes) == 1 else None, "by_winding": by}


def along_render(off: dict, flip: bool) -> np.ndarray:
    """Our surface's offset from X5c along the render normal both renders then share."""
    return -off["normal"] if flip else off["normal"]


def quantiles(x: np.ndarray) -> list[float]:
    return [round(float(v), 2) for v in np.percentile(x, [5, 25, 50, 75, 95])]


def pieces(args: argparse.Namespace) -> dict:
    """Finding 149's place and transfer, the winners' maps on X5c's nodes, and the offsets."""
    p = sv.place(args.winner, args.zone, args.read, args.renders, args.maps)
    z = np.load(args.theirs, allow_pickle=False)
    grid = p["valid"].shape
    theirs, ok = sv.chart_cells(z[sv.THEIRS].astype(np.float64) / 255.0, z["valid"], grid)  # fmt: skip
    rev, rev_ok = sv.chart_cells(z[sv.REVERSED].astype(np.float64) / 255.0, z["valid"], grid)  # fmt: skip
    return {"p": p, "z": z, "theirs": theirs, "rev": rev, "on_chart": p["carried"] & ok & rev_ok,
            "off": offsets(p), "chart": sv.check_chart(z["valid"], p["valid"], p["zone"])}  # fmt: skip


def r_of(a_hp: np.ndarray, b: np.ndarray, cells: np.ndarray) -> float | None:
    hp = analysis.highpass(f120.standardise(b, cells), cells)
    return f118._rounded(analysis.pearson(a_hp[cells], hp[cells]))


def before_cmd(args: argparse.Namespace) -> dict:
    c = pieces(args)
    p, z, off = c["p"], c["z"], c["off"]
    flip = flip_of(p, json.loads(args.orient.read_text()), off)
    out = {"finding": 151, "step": "before", "chart": c["chart"], "place": sv.place_summary(p),
           "render_flip": flip}  # fmt: skip
    if flip["flip"] is None:
        return out
    where = along_render(off, flip["flip"])
    known = c["on_chart"] & np.isfinite(off["rows"]) & np.isfinite(where)

    def their(name: str, carried: bool) -> np.ndarray:
        image = z[name].astype(np.float64) / 255.0
        if not carried:
            return sv.chart_cells(image, z["valid"], c["theirs"].shape)[0]
        return read_at(image, z["valid"], off["rows"], off["cols"], CHART)

    single = {d: their(n, False) for d, n in THEIR_DEPTHS.items()}
    moved = {d: their(n, True) for d, n in THEIR_DEPTHS.items()}
    cons = their(sv.THEIRS, True)
    cells = known & np.isfinite(cons) & np.all([np.isfinite(m) for m in (*single.values(), *moved.values())], 0)  # fmt: skip
    hp = analysis.highpass(c["theirs"], cells)
    out["cells"] = int(cells.sum())
    out["on_chart_cells"] = int(c["on_chart"].sum())
    out["our_surface_from_x5c"] = {
        "along_render_normal_q5_25_50_75_95": quantiles(where[cells]),
        "along_the_surface_px_q5_25_50_75_95": quantiles(
            np.hypot(off["rows"], off["cols"])[cells]
        ),
        "angle_between_normals_deg_q5_25_50_75_95": quantiles(
            np.degrees(np.arccos(np.clip(np.abs(off["cosine"]), 0, 1)))[
                cells & np.isfinite(off["cosine"])
            ]
        ),
    }
    out["their_maps_against_their_mean"] = {
        "single_pass_by_depth": {str(d): r_of(hp, m, cells) for d, m in single.items()},
        "their_mean_read_at_the_transfers_offsets": r_of(hp, cons, cells),
        "single_pass_depth_0_at_the_transfers_offsets": r_of(hp, moved[0], cells),
        "single_passes_at_our_depth_and_offsets": r_of(
            hp, at_depth(moved, where), cells
        ),
        "turned_90_single_pass": r_of(hp, their("rv3_op00_reverse_r90", False), cells),
    }
    return out


def verdict(x5c: dict, surface_r: float | None, low: float | None) -> str:
    controls = (
        x5c["control_slid"]["largest_absolute"],
        x5c["control_reversed_depth"],
        x5c["control_other_order"],
    )
    r = x5c["r"]
    if r is None or surface_r is None or low is None or any(c is None for c in controls):  # fmt: skip
        return "DOES_NOT_RUN"
    if any(r < RATIO * abs(c) for c in controls):
        return "X5C_NOT_CLEAR"
    difference = round(r - surface_r, 4)
    if difference >= COSTS and low > 0:
        return "OUR_SURFACE_COSTS"
    if difference <= SMALL:
        return "OUR_SURFACE_IS_NOT_THE_LIMIT"
    return "BETWEEN"


def best_shift(
    ours: np.ndarray, theirs: np.ndarray, inside: np.ndarray, reach: int = SCAN
) -> dict:
    """Pearson r between the two pixel maps over `inside` with ours moved by whole pixels; the best move."""
    h, w = theirs.shape
    ii, jj = np.nonzero(inside)
    keep = (ii >= reach) & (jj >= reach) & (ii < h - reach) & (jj < w - reach)
    ii, jj = ii[keep], jj[keep]
    t = theirs[ii, jj].astype(np.float64)
    r = {(a, b): analysis.pearson(t, ours[ii + a, jj + b].astype(np.float64))
         for a in range(-reach, reach + 1) for b in range(-reach, reach + 1)}  # fmt: skip
    known = {k: v for k, v in r.items() if v is not None}
    if not known:
        return {"rows": None, "cols": None, "passed": False}
    a, b = max(known, key=lambda k: known[k])
    return {"rows": a, "cols": b, "r": round(known[a, b], 4), "r_at_zero": f118._rounded(r[0, 0]),
            "passed": max(abs(a), abs(b)) <= MAX_SHIFT}  # fmt: skip


def covered(render: Path, grid: tuple[int, int]) -> np.ndarray:
    """Nodes whose 4 x 4 block of our X5c render has a pixel above zero in every layer (finding 149's rule)."""
    import zarr

    level = zarr.open(str(render), mode="r")["0"]
    rows, cols = grid
    if tuple(level.shape) != (SLICES, rows * PX, cols * PX):
        raise SystemExit(
            f"{render} is {level.shape}, not {(SLICES, rows * PX, cols * PX)}"
        )
    out = np.ones(grid, bool)
    half = sv.HALF
    data = np.asarray(level[:]) > 0
    for layer in data:
        padded = np.zeros((rows * PX, cols * PX), bool)
        padded[half:, half:] = layer[:-half, :-half]
        out &= padded.reshape(rows, PX, cols, PX).any(axis=(1, 3))
    return out


def upsample(nodes: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    """Pixels of the chart nearest to a node in `nodes`."""
    i = np.minimum((np.arange(shape[0]) + sv.HALF) // PX, nodes.shape[0] - 1)
    j = np.minimum((np.arange(shape[1]) + sv.HALF) // PX, nodes.shape[1] - 1)
    return nodes[i][:, j]


def bright_ratio(values: np.ndarray, cells: np.ndarray, signs: np.ndarray) -> float:
    """The sign boxes' share of the brightest TOP of the cells over their share of the cells."""
    bright = cells & (values >= np.quantile(values[cells], 1 - TOP))
    return round(
        float((signs & bright).sum() / bright.sum())
        / float((signs & cells).sum() / cells.sum()),
        3,
    )


def maps_sha256(paths: list[Path]) -> str:
    """Finding 150's hash of a set of maps: the hash of their hashes, in name order."""
    return hashlib.sha256(
        b"".join(hashlib.sha256(f.read_bytes()).digest() for f in sorted(paths))
    ).hexdigest()


def run_cmd(args: argparse.Namespace) -> dict:
    before = json.loads(args.before.read_text())
    c = pieces(args)
    p, z, off = c["p"], c["z"], c["off"]
    grid = p["valid"].shape
    flip = before["render_flip"]["flip"]
    where = along_render(off, flip)
    canvas = (grid[0] * PX, grid[1] * PX)
    raws = {
        (d, o): v3m.raw(x5c_path(args.x5c_maps, d, o))
        for d in DEPTHS
        for o in ("reverse", "forward")
    }
    if any(m.shape != canvas for m in raws.values()):
        raise SystemExit(f"a V3 map of X5c is not {canvas}")
    h, w = z["valid"].shape
    chart_valid = z["valid"]

    def x5c(depths, order: str = READING, carried: bool = True) -> np.ndarray:
        image = np.mean([recipe(raws[d, order][:h, :w]) for d in depths], axis=0)
        # not carried: where the winners' cells are centred, half a pixel before the node
        half = np.full(grid, -0.5)
        return read_at(image, chart_valid, off["rows"] if carried else half,
                       off["cols"] if carried else half, OURS)  # fmt: skip

    def ours(order: str) -> np.ndarray:
        maps = []
        for k, (n, s) in enumerate(zip(p["near"], p["sides"], strict=True)):
            gives = bool(((p["which"] == k) & p["carried"]).any())
            maps.append({"s": v3m.lattice_map(args.v3, n, order, s["canvas"]) if gives
                         else np.full(s["ok"].shape, np.nan)})  # fmt: skip
        return f121.carry(maps, p["which"], p["cell"])["s"]

    surface, surface_other = ours(READING), ours("forward")
    f150 = c["on_chart"] & np.isfinite(surface) & np.isfinite(surface_other)
    hp150 = analysis.highpass(c["theirs"], f150)
    main_map, other_map = x5c(v3m.DEPTHS), x5c(v3m.DEPTHS, "forward")
    seen = covered(args.x5c_render, grid)
    cells = f150 & seen & np.isfinite(main_map) & np.isfinite(other_map)
    zone_px = upsample(p["zone"], (h, w)) & chart_valid
    mean_px = np.mean([raws[d, READING][:h, :w] for d in v3m.DEPTHS], axis=0)
    checks = {
        "finding_148_reproduction": p["check"]["passed"],
        "chart": c["chart"]["passed"],
        "finding_150_cells": int(f150.sum()) == SURFACE_CELLS,
        "finding_150_r": r_of(hp150, surface, f150) == SURFACE_R,
        "cells_kept": float(cells.sum()) >= MIN_COVERED * float(f150.sum()),
        "render_flipped_as_the_before_step_says": flip is not None
        and args.flipped == ("flip" if flip else "keep"),
    }
    shift = best_shift(mean_px, z[sv.THEIRS], zone_px)
    checks["aligned_with_their_chart"] = shift["passed"]
    out: dict = {"finding": 151, "checks": checks, "cells_of_finding_150": int(f150.sum()), "cells": int(cells.sum()),
                 "alignment": shift}  # fmt: skip
    if int(cells.sum()) < sv.MIN_CELLS:
        return {**out, "verdict": "DOES_NOT_RUN", "why": "too few cells"}
    theirs_hp, rev_hp = analysis.highpass(c["theirs"], cells), analysis.highpass(c["rev"], cells)  # fmt: skip
    ink = (c["theirs"] >= f120.INK) & cells

    def numbers(values: np.ndarray, other: np.ndarray) -> dict:
        n = f124.score(theirs_hp, ink, values, cells, other)
        n["control_reversed_depth"] = r_of(rev_hp, values, cells)
        return n

    def hp(values: np.ndarray) -> np.ndarray:
        return analysis.highpass(f120.standardise(values, cells), cells)

    a, b = numbers(surface, surface_other), numbers(main_map, other_map)
    boot = f120.block_bootstrap(theirs_hp, hp(surface), hp(main_map), cells)
    registered = {"r": b["r"], "control_slid": b["control_slid"], "control_reversed_depth": b["control_reversed_depth"],
                  "control_other_order": b["control_wrong_side"], "our_surface_r_same_cells": a["r"],
                  "difference": None if a["r"] is None or b["r"] is None else round(b["r"] - a["r"], 4),
                  "difference_bootstrap_95": boot}  # fmt: skip
    out["registered"] = registered
    out["verdict"] = verdict(registered, a["r"], boot["low"]) if all(checks.values()) else "DOES_NOT_RUN"  # fmt: skip

    direct = x5c(v3m.DEPTHS, carried=False)
    stack = {d + 0.5: x5c((d,)) for d in DEPTHS}
    matched = np.mean([at_depth(stack, where - 0.5), at_depth(stack, where + 0.5)], 0)
    full = {
        "our_surface": surface,
        "x5c_at_the_transfers_offsets": main_map,
        "x5c_direct": direct,
        "x5c_at_our_depth_and_offsets": matched,
        "x5c_mean_of_eight_depths_direct": x5c(DEPTHS, carried=False),
    }
    maps_hp = {k: hp(v) for k, v in full.items()}

    def table(mask: np.ndarray) -> dict:
        m = mask & cells
        n = int(m.sum())
        row: dict = {"cells": n}
        for k, v in maps_hp.items():
            row[k] = f118._rounded(analysis.pearson(theirs_hp[m], v[m])) if n >= sv.MIN_CELLS else None  # fmt: skip
        return row

    signs = json.loads(args.signs.read_text())
    sign_any = np.zeros(grid, bool)
    by_row = {}
    for r, m in sorted(sv.f148_rows.rows_of(p["zone"], signs).items()):
        g = sv.grid_mask(p["zone"], m)
        sign_any |= g
        by_row[f"row{r}"] = table(g)
    angle = np.degrees(np.arccos(np.clip(np.abs(off["cosine"]), 0, 1)))
    own = analysis.highpass(sv.chart_cells(z[THEIR_DEPTHS[0]] / 255.0, chart_valid, grid)[0], cells)  # fmt: skip
    zone_cells = p["zone"] & seen & np.isfinite(c["theirs"]) & np.isfinite(direct)
    out["described"] = {
        "all_cells": table(cells),
        "each_depth_direct": {str(d): r_of(theirs_hp, x5c((d,), carried=False), cells) for d in DEPTHS},
        "x5c_direct_against_their_single_pass": f118._rounded(
            analysis.pearson(own[cells], maps_hp["x5c_direct"][cells])),
        "their_single_pass_against_their_mean": f118._rounded(analysis.pearson(own[cells], theirs_hp[cells])),
        "x5c_direct_over_the_whole_zone": {
            "cells": int(zone_cells.sum()),
            "r": r_of(analysis.highpass(c["theirs"], zone_cells), direct, zone_cells)},
        "overlap": {"our_surface": a["overlap"], "x5c": b["overlap"], "x5c_slid": b["control_overlap_slid"]},
        "sign_boxes": table(sign_any), "outside_sign_boxes": table(~sign_any), "by_sign_row": by_row,
        "by_winding": {n: table(p["which"] == k) for k, n in enumerate(p["near"]) if (cells & (p["which"] == k)).any()},
        "by_distance_along_the_normal": {
            f"{lo}_to_{hi}": table((np.abs(where) >= lo) & (np.abs(where) < hi))
            for lo, hi in ((0, 1), (1, 2), (2, 3), (3, 5))},
        "by_angle_between_the_surfaces_deg": {
            f"{lo}_to_{hi}": table((angle >= lo) & (angle < hi)) for lo, hi in ((0, 5), (5, 10), (10, 20), (20, 91))},
        "sign_boxes_share_of_the_brightest_5pct_over_their_share": {
            **{k: bright_ratio(v, cells, sign_any) for k, v in full.items()},
            "their_map": bright_ratio(c["theirs"], cells, sign_any)},
    }  # fmt: skip
    out["inputs_sha256"] = {
        "v3_maps_of_x5c": maps_sha256(list(args.x5c_maps.glob("*.tif"))),
        "v3_maps_of_our_surface": maps_sha256(list(args.v3.glob("*.tif"))),
        "theirs": sv.sha256(args.theirs),
        "before": sv.sha256(args.before),
    }
    if args.images is not None:
        write_images(args.images, p["zone"], z, mean_px, surface, direct, c["theirs"], cells)  # fmt: skip
    return out


def write_images(folder: Path, zone: np.ndarray, z, mean_px: np.ndarray, surface, direct, theirs, cells) -> None:  # fmt: skip
    """The zone's box: our V3 map of X5c and the winners' map at full size, and the three maps on the cells."""
    import cv2

    folder.mkdir(parents=True, exist_ok=True)
    ii, jj = np.nonzero(zone)
    box = (slice(ii.min(), ii.max() + 1), slice(jj.min(), jj.max() + 1))
    px = (slice(ii.min() * PX, ii.max() * PX + 1), slice(jj.min() * PX, jj.max() * PX + 1))  # fmt: skip
    cv2.imwrite(str(folder / "x5c_our_v3.png"), np.rint(mean_px[px]).astype(np.uint8))
    cv2.imwrite(str(folder / "x5c_their_mean.png"), z[sv.THEIRS][px])
    f120.write_image(
        folder / "cells_our_surface__x5c__theirs.png",
        [surface[box], direct[box], theirs[box]],
        cells[box],
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b, r = sub.add_parser("before"), sub.add_parser("run")
    for s in (b, r):
        s.add_argument("out", type=Path)
        for flag in ("--winner", "--zone", "--read", "--renders", "--maps", "--theirs"):
            s.add_argument(flag, type=Path, required=True)
    b.add_argument("--orient", type=Path, required=True)
    for flag in ("--before", "--v3", "--x5c-maps", "--x5c-render", "--signs"):
        r.add_argument(flag, type=Path, required=True)
    r.add_argument("--flipped", choices=("flip", "keep"), required=True)
    r.add_argument("--images", type=Path)
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists: this is measured once", file=sys.stderr)
        return 2
    args.out.parent.mkdir(parents=True, exist_ok=True)
    result = {"before": before_cmd, "run": run_cmd}[args.cmd](args)
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({"verdict": result["verdict"]} if args.cmd == "run"
                     else {"flip": result["render_flip"]["flip"], "cells": result.get("cells")}))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
