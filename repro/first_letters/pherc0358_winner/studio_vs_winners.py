"""Where PHerc. 0358's letters were found, does Studio's map of our band read put ink where the winners' Reader V3 map
does, and where did the look-first order rank that place? Finding 149 (registration:
docs/preregistration/2026-12-20_first_letters_0358_studio_vs_winners.md).

The place is finding 148's: the winners' letter zone on their mesh X5c (`zone.vertices_yx` of
`PHerc0358_siteB_X5_signs_zone.json`, chart pixels; node (i, j) = chart pixel (4i, 4j)). Every zone node is a cell of
the comparison, 4 voxels from the next, as finding 110's 4 x 4-pixel lattice cells are on our 1-voxel renders.
Finding 110's transfer (as findings 121, 124 and 138 used it) gives each zone node the nearest lattice cell of the read
windings within ACCEPT (4) voxels. Only read windings with a lattice cell within ACCEPT of a zone node are loaded
whole: the transfer can take nothing from any other (finding 138 prefiltered with a box, which here passes most of the
band's windings). A lattice cell counts only where our render has CT in every layer: the renders' 4x level,
which finding 138 read, is no longer on disk, so the same test is made on level 0 (every layer has a pixel above zero
in the 4 x 4 block).

    reach  OUT.json --winner --zone --read --renders --maps [--theirs NPZ]
           Geometry only: no ink map, no glyph score and no look-first entry is read. The zone cells the read windings
           carry, by winding; the windows (glyph.py's) that hold at least MIN_PLACE_CELLS of them; with --theirs, only
           the npz's `valid` surface, against X5c's nodes.
    run    OUT.json --winner --zone --signs --read --renders --maps --orient --theirs NPZ --glyph GLYPH.json
           [--look-first LOOK_FIRST.json] [--image PNG]
           Question 1: finding 118's r between Studio's carried map and the winners' map (THEIRS), both with their broad
           background taken off, over the carried zone cells; the controls are the carried map slid 64 voxels in four
           directions (the largest absolute) and the winners' own reversed-depth map (REVERSED). Question 2: finding
           138's verdict on our glyph order (OUT's sibling `*_place.json` holds the place windows it reads).

Studio's maps are CC BY-NC 4.0 and stay on this machine with the image; the record carries numbers.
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
sys.path.insert(0, str(HERE.parent / "pherc0211_control"))
sys.path.insert(0, str(HERE.parent / "pherc343" / "mesh_step"))

import band_triage as bt  # noqa: E402  (finding 138)
import compare as f118  # noqa: E402
import compare_readers as f120  # noqa: E402
import end_to_end as f121  # noqa: E402
import mesh_step_analysis as analysis  # noqa: E402
import posthoc_rows as f148_rows  # noqa: E402
import studio_e2e as f124  # noqa: E402
import winner_coverage as wc  # noqa: E402  (finding 148)

PX_PER_NODE = wc.PX_PER_NODE  # 4: the winners' chart, node (i, j) = pixel (4i, 4j)
HALF = 2  # a zone node's cell is chart pixels 4i - 2 .. 4i + 1 (and across): centred half a voxel off the node
THEIRS = (
    "cons_rv3tta"  # the map of the winners' images: Reader V3, the mean of four passes
)
REVERSED = "cons_rv3tta_FORWARD"  # the same mean with the planes in reversed depth order: the winners' control
R_AGREES, R_PARTLY, RATIO = 0.30, 0.15, 2.0  # finding 118's lines and ratio
MIN_CELLS = (
    f121.MIN_WINDING_CELLS
)  # 1000: below this many carried cells there is no verdict
MIN_CHART_AGREEMENT = (
    0.99  # zone nodes whose chart pixel (4i, 4j) the npz's `valid` holds
)
SLICES = 18  # the band read's centred renders (render_frame.py)
BAND_CELLS = 128  # lattice rows read at once by coverage(): 512 render rows, four of the renders' 128-row chunks
STUDIO_CENTRE = 8.5  # Studio plane i is render layer 41 - i, layer k sits k - 32.5 voxels along the render normal


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def chart_cells(
    chart: np.ndarray, chart_valid: np.ndarray, grid_shape: tuple[int, int]
) -> tuple[np.ndarray, np.ndarray]:
    """The chart's mean over each node's cell (pixels 4i - HALF .. 4i + HALF - 1, and across), NaN unless all sixteen
    pixels are on the chart and in `chart_valid`; and that test."""
    rows, cols = grid_shape
    need_h, need_w = rows * PX_PER_NODE, cols * PX_PER_NODE
    padded = np.zeros((need_h, need_w), np.float64)
    inside = np.zeros((need_h, need_w), bool)
    h = min(chart.shape[0], need_h - HALF)
    w = min(chart.shape[1], need_w - HALF)
    padded[HALF : HALF + h, HALF : HALF + w] = chart[:h, :w]
    inside[HALF : HALF + h, HALF : HALF + w] = chart_valid[:h, :w]
    means = padded.reshape(rows, PX_PER_NODE, cols, PX_PER_NODE).mean(axis=(1, 3))
    ok = np.asarray(
        inside.reshape(rows, PX_PER_NODE, cols, PX_PER_NODE).all(axis=(1, 3))
    )
    return np.where(ok, means, np.nan), ok


def node_pixel_agreement(chart_valid: np.ndarray, nodes: np.ndarray) -> float:
    """Of the nodes in `nodes`, the share whose chart pixel (4i, 4j) is on the chart and in `chart_valid`."""
    ij = np.argwhere(nodes) * PX_PER_NODE
    if not len(ij):
        return 0.0
    on = (ij[:, 0] < chart_valid.shape[0]) & (ij[:, 1] < chart_valid.shape[1])
    hit = np.zeros(len(ij), bool)
    hit[on] = chart_valid[ij[on, 0], ij[on, 1]]
    return float(hit.mean())


def coverage(render: Path, lattice_hw: tuple[int, int]) -> np.ndarray:
    """Lattice cells whose 4 x 4 block has a pixel above zero in every layer of the render's level 0."""
    import zarr

    level = zarr.open(str(render), mode="r")["0"]
    _, height, width = level.shape
    lat = analysis.LATTICE
    if (height // lat, width // lat) != tuple(lattice_hw):
        raise SystemExit(f"{render} is {height} x {width}, the lattice is {lattice_hw}")
    rows, cols = lattice_hw
    ok = np.zeros(lattice_hw, bool)
    band = (
        BAND_CELLS  # whole chunks of rows, all layers at once: each chunk is read once
    )
    for r0 in range(0, rows, band):
        r1 = min(rows, r0 + band)
        block = np.asarray(level[:, r0 * lat : r1 * lat, : cols * lat]) > 0
        per_layer = block.reshape(block.shape[0], r1 - r0, lat, cols, lat).any(
            axis=(2, 4)
        )
        ok[r0:r1] = per_layer.all(axis=0)
    return ok


def side(
    final: Path, render: Path, lo: np.ndarray, hi: np.ndarray, zone_tree
) -> dict | None:
    """A read winding's lattice points, the cells its render covers, and its render canvas (findings 110 and 138); or
    None when none of its lattice cells lies within ACCEPT of a zone node, so that the transfer could take nothing
    from it. Cells outside the zone's box widened by ACCEPT are dropped first: none of them can be within ACCEPT."""
    xyz, valid = analysis.load_tifxyz(final)
    points, ok = analysis.lattice_points(xyz, valid)
    with np.errstate(invalid="ignore"):
        ok = ok & (points >= lo).all(-1) & (points <= hi).all(-1)
    if not ok.any():
        return None
    dist, _ = zone_tree.query(points[ok], k=1, distance_upper_bound=analysis.ACCEPT)
    if not np.isfinite(dist).any():
        return None
    return {
        "xyz": xyz,
        "valid": valid,
        "points": points,
        "ok": ok & coverage(render, ok.shape),
        "canvas": (
            xyz.shape[0] * analysis.PX_PER_NODE,
            xyz.shape[1] * analysis.PX_PER_NODE,
        ),
    }


def read_set(finals: Path, maps: Path, renders: Path) -> tuple[list[str], dict]:
    """finding 148's read windings (the flattened wNNN.tifxyz), less those without a Studio map or a render."""
    names = [n.removesuffix(".tifxyz") for n in wc.read_windings(finals)]
    missing = {}
    for n in names:
        gone = [
            what
            for what, p in (
                ("studio_map", maps / f"{n}.npy"),
                ("render", renders / f"{n}_{SLICES}.zarr"),
            )
            if not p.exists()
        ]
        if gone:
            missing[n] = gone
    return [n for n in names if n not in missing], missing


def place(
    winner: Path, zone_file: Path, finals: Path, renders: Path, maps: Path
) -> dict:
    """The zone, finding 148's reproduction check, the read windings near the zone, and finding 110's transfer."""
    ref, valid = analysis.load_tifxyz(winner)
    zdoc = json.loads(Path(zone_file).read_text())
    zone = wc.zone_mask(valid, zdoc["zone"]["vertices_yx"])
    out: dict = {
        "ref": ref,
        "valid": valid,
        "zone": zone,
        "check": wc.reproduction(valid, zone, zdoc["zone"]),
    }
    names, missing = read_set(finals, maps, renders)
    pts = ref[zone]
    lo, hi = pts.min(0) - analysis.ACCEPT, pts.max(0) + analysis.ACCEPT
    from scipy.spatial import cKDTree

    zone_tree = cKDTree(pts)
    near, sides = [], []
    for n in names:
        one = side(
            finals / f"{n}.tifxyz", renders / f"{n}_{SLICES}.zarr", lo, hi, zone_tree
        )
        if one is not None:
            near.append(n)
            sides.append(one)
    out.update({"read": names, "missing": missing, "near": near, "sides": sides})
    if not sides:
        out.update(
            {
                "which": np.full(zone.shape, -1),
                "cell": np.zeros(zone.shape, np.int64),
                "dist": np.full(zone.shape, np.inf),
            }
        )
    else:
        which, cell, dist = analysis.transfer(
            ref, zone, [(s["points"], s["ok"]) for s in sides]
        )
        out.update({"which": which, "cell": cell, "dist": dist})
    out["carried"] = (out["which"] >= 0) & zone
    windows = {}
    for k, (n, s) in enumerate(zip(near, sides, strict=True)):
        columns = bt.place_cells(
            out["which"], out["cell"], out["carried"], k, s["ok"].shape[1]
        )
        windows[n] = {
            "place_cells": int(columns.size),
            "by_window": bt.window_counts(columns, s["canvas"][1]),
        }
    out["windows"] = windows
    return out


def place_summary(p: dict) -> dict:
    holding = sorted(bt.holds_place({"windows": p["windows"]}))
    d = p["dist"][p["carried"]]
    return {
        "reproduction": p["check"],
        "read_windings": len(p["read"]),
        "missing": p["missing"],
        "near_the_zone": p["near"],
        "zone_nodes": int(p["zone"].sum()),
        "carried_cells": int(p["carried"].sum()),
        "carried_share_of_zone": round(
            float(p["carried"].sum()) / max(int(p["zone"].sum()), 1), 4
        ),
        "carried_by_winding": {
            n: int(((p["which"] == k) & p["carried"]).sum())
            for k, n in enumerate(p["near"])
            if ((p["which"] == k) & p["carried"]).any()
        },
        "transfer_distance_voxels_p50_p95": [
            round(float(x), 2) for x in np.percentile(d, [50, 95])
        ]
        if d.size
        else None,
        "min_place_cells": bt.MIN_PLACE_CELLS,
        "windows_holding_the_place": [
            {"winding": w, "x0": x0} for w, x0 in holding
        ],  # fmt: skip
    }


def check_chart(chart_valid: np.ndarray, valid: np.ndarray, zone: np.ndarray) -> dict:
    rows, cols = valid.shape
    expected = [(rows - 1) * PX_PER_NODE + 1, (cols - 1) * PX_PER_NODE + 1]
    share = node_pixel_agreement(chart_valid, zone)
    return {
        "chart_shape": list(chart_valid.shape),
        "chart_shape_expected": expected,
        "zone_nodes_on_the_chart_surface": round(share, 4),
        "passed": list(chart_valid.shape) == expected and share >= MIN_CHART_AGREEMENT,
    }


def verdict(numbers: dict | None) -> str:
    if numbers is None:
        return "DOES_NOT_RUN"
    r = numbers["r"]
    slid = numbers["control_slid"]["largest_absolute"]
    rev = numbers["control_reversed_depth"]
    if r is None or slid is None or rev is None:
        return "DOES_NOT_RUN"
    clear = r >= RATIO * abs(slid) and r >= RATIO * abs(rev)
    if clear and r >= R_AGREES:
        return "STUDIO_AGREES"
    if clear and r >= R_PARTLY:
        return "STUDIO_PARTLY"
    return "STUDIO_DISAGREES"


def render_offsets(p: dict, cells: np.ndarray, orient: dict) -> dict:
    """Described: where the winners' face sits along our render normal at the carried cells (the giving winding's
    grid normal, reversed where the orient step flipped the render; the orient step's own assumption that the
    renderer's normal is grid_normals'), and so which of Studio's sixteen planes it falls on."""
    along = np.full(cells.shape, np.nan)
    for k, n in enumerate(p["near"]):
        mine = cells & (p["which"] == k)
        if not mine.any():
            continue
        s = p["sides"][k]
        values = f148_rows.signed(p["ref"], mine, s["xyz"], s["valid"])
        how = orient["windings"].get(n, {}).get("render")
        if how not in ("flip", "keep"):
            continue
        along[mine] = -values if how == "flip" else values
    got = np.isfinite(along) & cells
    if not got.any():
        return {"cells": 0}
    q = np.percentile(along[got], [5, 25, 50, 75, 95])
    plane = STUDIO_CENTRE - along[got]
    return {
        "cells": int(got.sum()),
        "along_render_normal_q5_25_50_75_95": [round(float(x), 2) for x in q],
        "share_inside_studio_planes_0_to_15": round(
            float(((plane >= -0.5) & (plane <= 15.5)).mean()), 4
        ),
    }


def grid_mask(zone: np.ndarray, in_zone_order: np.ndarray) -> np.ndarray:
    out = np.zeros(zone.shape, bool)
    out[zone] = in_zone_order
    return out


def compare(p: dict, maps: Path, npz: Path, signs: list[dict], orient: dict) -> dict:
    """Question 1: the registered numbers, the verdict and what is described."""
    z = np.load(npz, allow_pickle=False)
    chart_valid = z["valid"]
    out: dict = {"chart": check_chart(chart_valid, p["valid"], p["zone"])}
    if not out["chart"]["passed"]:
        out.update(
            {
                "registered": None,
                "verdict": "DOES_NOT_RUN",
                "why": "the map is not on X5c's chart",
            }
        )
        return out
    grid = p["valid"].shape
    theirs, theirs_ok = chart_cells(
        z[THEIRS].astype(np.float64) / 255.0, chart_valid, grid
    )
    rev, rev_ok = chart_cells(z[REVERSED].astype(np.float64) / 255.0, chart_valid, grid)
    studio = [
        {"s": f124.read_studio(maps / f"{n}.npy", s["canvas"])}
        for n, s in zip(p["near"], p["sides"], strict=True)
    ]
    carried = (
        f121.carry(studio, p["which"], p["cell"])["s"]
        if studio
        else np.full(grid, np.nan)
    )
    cells = p["carried"] & theirs_ok & rev_ok & np.isfinite(carried)
    out["cells"] = int(cells.sum())
    out["cell_share_of_zone"] = round(out["cells"] / max(int(p["zone"].sum()), 1), 4)
    if out["cells"] < MIN_CELLS:
        out.update(
            {"registered": None, "verdict": "DOES_NOT_RUN", "why": "too few cells"}
        )
        return out
    theirs_hp = analysis.highpass(theirs, cells)
    rev_hp = analysis.highpass(rev, cells)
    ours_hp = analysis.highpass(f120.standardise(carried, cells), cells)
    ink = (theirs >= f120.INK) & cells
    numbers = f124.score(theirs_hp, ink, carried, cells)
    registered = {
        "r": numbers["r"],
        "control_slid": numbers["control_slid"],
        "control_reversed_depth": f118._rounded(
            analysis.pearson(rev_hp[cells], ours_hp[cells])
        ),
    }
    out["registered"] = registered
    out["verdict"] = verdict(registered)

    def r_over(mask: np.ndarray) -> float | None:
        m = mask & cells
        if int(m.sum()) < MIN_CELLS:
            return None
        return f118._rounded(analysis.pearson(theirs_hp[m], ours_hp[m]))

    rows = f148_rows.rows_of(p["zone"], signs)
    sign_any = np.zeros(p["zone"].shape, bool)
    by_row = {}
    for r, m in sorted(rows.items()):
        g = grid_mask(p["zone"], m)
        sign_any |= g
        by_row[f"row{r}"] = {"cells": int((g & cells).sum()), "r": r_over(g)}
    others = {}
    for name in z.files:
        if name in ("valid", THEIRS):
            continue
        other, other_ok = chart_cells(
            z[name].astype(np.float64) / 255.0, chart_valid, grid
        )
        both = cells & other_ok
        others[name] = (
            f118._rounded(
                analysis.pearson(analysis.highpass(other, both)[both], ours_hp[both])
            )
            if int(both.sum()) >= MIN_CELLS
            else None
        )
    d = p["dist"][cells]
    out["described"] = {
        "overlap": numbers["overlap"],
        "control_overlap_slid": numbers["control_overlap_slid"],
        "winners_ink_cells": int(ink.sum()),
        "r_with_background": f118._rounded(
            analysis.pearson(carried[cells], theirs[cells])
        ),
        "their_map_against_their_reversed_control": f118._rounded(
            analysis.pearson(theirs_hp[cells], rev_hp[cells])
        ),
        "by_winding": {
            n: {
                "cells": int((cells & (p["which"] == k)).sum()),
                "r": r_over(p["which"] == k),
            }
            for k, n in enumerate(p["near"])
            if (cells & (p["which"] == k)).any()
        },
        "by_sign_row": by_row,
        "sign_boxes": {"cells": int((sign_any & cells).sum()), "r": r_over(sign_any)},
        "outside_sign_boxes": {
            "cells": int((~sign_any & cells).sum()),
            "r": r_over(~sign_any),
        },
        "against_their_other_maps": others,
        "transfer_distance_voxels_p50_p95": [
            round(float(x), 2) for x in np.percentile(d, [50, 95])
        ],
        "winners_face_in_our_render": render_offsets(p, cells, orient),
    }
    out["_panels"] = (ours_hp, theirs_hp, cells)
    return out


def triage(
    p: dict, glyph_file: Path, place_file: Path, look_first: Path | None
) -> dict:
    """Question 2: finding 138's verdict, from its own code, on our glyph order."""
    place_file.write_text(json.dumps({"windows": p["windows"]}, indent=1) + "\n")
    out = bt.verdict_cmd(
        argparse.Namespace(glyph=str(glyph_file), place=str(place_file))
    )
    if look_first is not None:
        lf = json.loads(look_first.read_text())
        mine = [
            (x["winding"], x["x0"])
            for x in bt.ranked(json.loads(glyph_file.read_text()))
        ]
        theirs = [(x["winding"], x["x0"]) for x in lf["order"]]
        out["described"]["look_first_order_is_the_glyph_order"] = mine == theirs
    return out


def write_image(path: Path, panels: tuple, zone: np.ndarray) -> None:
    """Studio's carried map above the winners' map, both without their background, cropped to the zone."""
    ours, theirs, cells = panels
    ii, jj = np.nonzero(zone)
    box = (slice(ii.min(), ii.max() + 1), slice(jj.min(), jj.max() + 1))
    f120.write_image(path, [ours[box], theirs[box]], cells[box])


def reach_cmd(args: argparse.Namespace) -> dict:
    p = place(args.winner, args.zone, args.read, args.renders, args.maps)
    out = {"finding": 149, "step": "reach (geometry only)", **place_summary(p)}
    if args.theirs is not None:
        z = np.load(args.theirs, allow_pickle=False)
        out["chart"] = check_chart(z["valid"], p["valid"], p["zone"])
    return out


def run_cmd(args: argparse.Namespace) -> dict:
    p = place(args.winner, args.zone, args.read, args.renders, args.maps)
    out: dict = {"finding": 149, "place": place_summary(p)}
    if not p["check"]["passed"]:
        out["verdict"] = "DOES_NOT_RUN"
        out["why"] = "finding 148's reproduction check failed"
        return out
    signs = json.loads(Path(args.signs).read_text())
    orient = json.loads(Path(args.orient).read_text())
    q1 = compare(p, args.maps, args.theirs, signs, orient)
    panels = q1.pop("_panels", None)
    out["question_1"] = q1
    place_file = args.out.with_name(args.out.stem + "_place.json")
    out["question_2"] = triage(p, args.glyph, place_file, args.look_first)
    out["inputs_sha256"] = {
        "theirs": sha256(args.theirs),
        "glyph": sha256(args.glyph),
        **({"look_first": sha256(args.look_first)} if args.look_first else {}),
    }
    if args.image is not None and panels is not None:
        write_image(args.image, panels, p["zone"])
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("reach", "run"):
        s = sub.add_parser(name)
        s.add_argument("out", type=Path)
        s.add_argument("--winner", type=Path, required=True)
        s.add_argument("--zone", type=Path, required=True)
        s.add_argument("--read", type=Path, required=True)
        s.add_argument("--renders", type=Path, required=True)
        s.add_argument("--maps", type=Path, required=True)
        s.add_argument("--theirs", type=Path, required=name == "run")
        if name == "run":
            s.add_argument("--signs", type=Path, required=True)
            s.add_argument("--orient", type=Path, required=True)
            s.add_argument("--glyph", type=Path, required=True)
            s.add_argument("--look-first", type=Path)
            s.add_argument("--image", type=Path)
    args = ap.parse_args(argv)
    out = reach_cmd(args) if args.cmd == "reach" else run_cmd(args)
    args.out.write_text(json.dumps(out, indent=1) + "\n")
    if args.cmd == "run":
        print(
            json.dumps(
                {
                    "verdict": out.get("verdict"),
                    "question_1": out.get("question_1", {}).get("verdict"),
                    "question_2": out.get("question_2", {}).get("verdict"),
                }
            )
        )
    else:
        print(
            json.dumps(
                {
                    "carried_cells": out["carried_cells"],
                    "near": len(out["near_the_zone"]),
                }
            )
        )
    return (
        2
        if not out.get("place", out).get("reproduction", {}).get("passed", False)
        else 0
    )


if __name__ == "__main__":
    raise SystemExit(main())
