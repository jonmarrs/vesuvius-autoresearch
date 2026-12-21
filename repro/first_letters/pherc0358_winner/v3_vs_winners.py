"""Finding 150: Reader V3 on our PHerc. 0358 band render, against the winners' Reader V3 map and against Studio.

Finding 149 found that Studio's map of our band read agrees with the winners' map where their letters are (r 0.5478)
and, after its record, that on the look page's own pixels the place looks like the texture around it. The winners'
reader is Reader V3 (MIT), whose map of the place shows letters. This runs the same comparison with Reader V3's maps
of our renders (`run_reader_v3_band.sh`) in Studio's place:

    order  OUT.json  the reading order: the layer order whose map agrees more with Studio's over the windings'
                     cells outside the zone's box widened by 64 voxels (the winners' maps are not read)
    npy    ORDER.json NPY_DIR  each winding's map in that order, the mean of its two depths, as wNNN.npy for glyph.py
    run    OUT.json  question 1 (r against the winners' map, beside Studio's on the same cells), question 2 (does the
                     place stand out in the look-first windows) and what is described

Every place, cell and window is finding 149's: its place(), transfer, cells and look-first windows. Reader V3's maps,
Studio's maps and the winners' maps stay on this machine.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import posthoc_example as ex  # noqa: E402  (finding 149's look-page drawing)
import studio_vs_winners as sv  # noqa: E402  (finding 149)

f118, f120, f121, f124 = sv.f118, sv.f120, sv.f121, sv.f124
analysis, f148_rows = sv.analysis, sv.f148_rows
V3 = "reader_v3"
DEPTHS = (-1, 0)  # the two V3 windows an 18-layer render holds (run_reader_v3_band.sh)
CONVENTION = (
    "reverse"  # findings 120 and 121: the reading side of an outward-normal render
)
ORDER_MARGIN = 0.02  # below this the convention decides the order
OUTSIDE_VOXELS = 64.0
DELTA = 0.10  # finding 120's margin
RATIO = 2.0
STANDS_OUT = 2.0  # the place's share of the brightest 5% over its share of the surface
STANDS_OUT_WINDOWS = 2  # of the three
TOP = 0.05
STUDIO_R = 0.5478  # finding 149's registered r, reproduced on the same cells


def v3_path(v3: Path, name: str, depth: int, order: str) -> Path:
    tag = "_reverse" if order == "reverse" else ""
    return v3 / f"{name}_18__{V3}__L66s{depth + 25}{tag}.tif"


def raw(path: Path) -> np.ndarray:
    import cv2

    image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if image is None or image.ndim != 2 or image.dtype != np.uint8:
        raise SystemExit(f"cannot read {path} as an 8-bit grey map")
    return image


def full_map(v3: Path, name: str, order: str, canvas: tuple[int, int]) -> np.ndarray:
    """Reader V3's map of one winding in one order on the render grid: the mean of its depths, 0 to 1 (raw / 255)."""
    maps = [raw(v3_path(v3, name, d, order)).astype(np.float32) / 255.0 for d in DEPTHS]
    if any(m.shape != canvas for m in maps):
        raise SystemExit(f"{name}: a V3 map is not {canvas}")
    return np.mean(maps, axis=0)


def lattice_map(
    v3: Path, name: str, order: str, canvas: tuple[int, int], depths=DEPTHS
) -> np.ndarray:
    """The lattice map finding 120 compares: the recipe's scaling (transfer_maps.read_map), block means, mean of depths."""
    return np.mean(
        [sv.f121.tm.read_map(v3_path(v3, name, d, order), V3, canvas) for d in depths],
        axis=0,
    )


def outside_box(
    points: np.ndarray, ok: np.ndarray, lo: np.ndarray, hi: np.ndarray
) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        inside = (points >= lo).all(-1) & (points <= hi).all(-1)
    return ok & ~inside


def order_cmd(args: argparse.Namespace) -> dict:
    """The reading order, from our own maps only: Studio's and V3's over the cells outside the zone's widened box."""
    p = sv.place(args.winner, args.zone, args.read, args.renders, args.maps)
    pts = p["ref"][p["zone"]]
    lo, hi = pts.min(0) - OUTSIDE_VOXELS, pts.max(0) + OUTSIDE_VOXELS
    pooled: dict[str, list] = {"studio": [], "reverse": [], "forward": []}
    used = {}
    for n, s in zip(p["near"], p["sides"], strict=True):
        if not v3_path(args.v3, n, DEPTHS[0], "reverse").exists():
            continue
        # finding 149's side() keeps only cells near the zone; the whole winding's cells are rebuilt here
        _, whole = analysis.lattice_points(s["xyz"], s["valid"])
        whole &= sv.coverage(args.renders / f"{n}_{sv.SLICES}.zarr", whole.shape)
        keep = outside_box(s["points"], whole, lo, hi)
        studio = f124.read_studio(args.maps / f"{n}.npy", s["canvas"])
        keep &= np.isfinite(studio)
        used[n] = int(keep.sum())
        pooled["studio"].append(
            analysis.highpass(f120.standardise(studio, keep), keep)[keep]
        )
        for order in ("reverse", "forward"):
            m = lattice_map(args.v3, n, order, s["canvas"])
            pooled[order].append(
                analysis.highpass(f120.standardise(m, keep), keep)[keep]
            )
    if not used or sum(used.values()) < sv.MIN_CELLS:
        return {"finding": 150, "step": "order", "cells_by_winding": used, "order": None,
                "why": "too few cells outside the zone's box"}  # fmt: skip
    st = np.concatenate(pooled["studio"])
    r = {
        o: f118._rounded(analysis.pearson(st, np.concatenate(pooled[o])))
        for o in ("reverse", "forward")
    }
    chosen, why = choose_order(r)
    return {"finding": 150, "step": "order", "cells_by_winding": used, "r_with_studio": r, "margin": ORDER_MARGIN,
            "order": chosen, "why": why, "convention": CONVENTION}  # fmt: skip


def choose_order(r: dict) -> tuple[str, str]:
    """The order whose map agrees more with Studio's; the convention when they are within ORDER_MARGIN."""
    if abs(r["reverse"] - r["forward"]) < ORDER_MARGIN:
        return CONVENTION, "within the margin: the convention"
    return max(r, key=lambda o: r[o]), "the order that agrees more with Studio"


def npy_cmd(args: argparse.Namespace) -> dict:
    order = json.loads(args.order.read_text())["order"]
    args.out.mkdir(parents=True, exist_ok=True)
    written = []
    for path in sorted(args.v3.glob(f"w*_18__{V3}__L66s{DEPTHS[0] + 25}_reverse.tif")):
        name = path.name.split("_18__")[0]
        shape = raw(path).shape
        np.save(args.out / f"{name}.npy", full_map(args.v3, name, order, shape))
        written.append(name)
    (args.out / "windings.txt").write_text("\n".join(written) + "\n")
    return {"order": order, "written": written}


def q1_verdict(v3: dict, studio_r: float | None) -> str:
    r, controls = v3["r"], [v3["control_slid"]["largest_absolute"], v3["control_reversed_depth"],
                            v3["control_other_order"]]  # fmt: skip
    if r is None or studio_r is None or any(c is None for c in controls):
        return "DOES_NOT_RUN"
    clear = all(r >= RATIO * abs(c) for c in controls)
    if clear and r >= studio_r + DELTA:
        return "V3_CLOSER"
    if r <= studio_r - DELTA:
        return "V3_FARTHER"
    return "V3_LIKE_STUDIO" if clear else "V3_NOT_CLEAR"


def compare(p: dict, args: argparse.Namespace, order: str) -> dict:
    z = np.load(args.theirs, allow_pickle=False)
    grid = p["valid"].shape
    chart = sv.check_chart(z["valid"], p["valid"], p["zone"])
    theirs, theirs_ok = sv.chart_cells(
        z[sv.THEIRS].astype(np.float64) / 255.0, z["valid"], grid
    )
    rev, rev_ok = sv.chart_cells(
        z[sv.REVERSED].astype(np.float64) / 255.0, z["valid"], grid
    )
    other_order = "forward" if order == "reverse" else "reverse"
    carried = {}
    for label, maker in (
        ("studio", lambda n, s: f124.read_studio(args.maps / f"{n}.npy", s["canvas"])),
        ("v3", lambda n, s: lattice_map(args.v3, n, order, s["canvas"])),
        ("v3_other", lambda n, s: lattice_map(args.v3, n, other_order, s["canvas"])),
        ("v3_d-1", lambda n, s: lattice_map(args.v3, n, order, s["canvas"], (-1,))),
        ("v3_d0", lambda n, s: lattice_map(args.v3, n, order, s["canvas"], (0,))),
    ):
        maps = []
        for k, (n, s) in enumerate(zip(p["near"], p["sides"], strict=True)):
            gives = bool(((p["which"] == k) & p["carried"]).any())
            maps.append({"s": maker(n, s) if gives else np.full(s["ok"].shape, np.nan)})
        carried[label] = f121.carry(maps, p["which"], p["cell"])["s"]
    studio_cells = p["carried"] & theirs_ok & rev_ok & np.isfinite(carried["studio"])
    cells = studio_cells & np.isfinite(carried["v3"]) & np.isfinite(carried["v3_other"])
    out: dict = {
        "chart": chart,
        "cells": int(cells.sum()),
        "same_cells_as_studio": bool((cells == studio_cells).all()),
    }
    if not chart["passed"] or out["cells"] < sv.MIN_CELLS:
        out.update(
            {
                "registered": None,
                "verdict": "DOES_NOT_RUN",
                "why": "the chart check or the cell count",
            }
        )
        return out
    theirs_hp = analysis.highpass(theirs, cells)
    rev_hp = analysis.highpass(rev, cells)
    ink = (theirs >= f120.INK) & cells

    def numbers(label: str, other: str | None = None) -> dict:
        n = f124.score(
            theirs_hp, ink, carried[label], cells, carried[other] if other else None
        )
        hp = analysis.highpass(f120.standardise(carried[label], cells), cells)
        n["control_reversed_depth"] = f118._rounded(
            analysis.pearson(rev_hp[cells], hp[cells])
        )
        return n

    v3 = numbers("v3", "v3_other")
    studio = numbers("studio")
    registered = {
        "r": v3["r"],
        "control_slid": v3["control_slid"],
        "control_reversed_depth": v3["control_reversed_depth"],
        "control_other_order": v3["control_wrong_side"],
        "studio_r_same_cells": studio["r"],
        "difference": None
        if v3["r"] is None or studio["r"] is None
        else round(v3["r"] - studio["r"], 4),
    }
    out["registered"] = registered
    out["studio_reproduces"] = studio["r"] == STUDIO_R
    out["verdict"] = (
        q1_verdict(registered, studio["r"])
        if out["studio_reproduces"]
        else "DOES_NOT_RUN"
    )
    hps = {
        k: analysis.highpass(f120.standardise(carried[k], cells), cells)
        for k in ("v3", "studio")
    }

    def r_over(mask: np.ndarray, key: str = "v3") -> float | None:
        m = mask & cells
        return (
            f118._rounded(analysis.pearson(theirs_hp[m], hps[key][m]))
            if int(m.sum()) >= sv.MIN_CELLS
            else None
        )

    signs = json.loads(args.signs.read_text())
    rows = f148_rows.rows_of(
        p["zone"], signs
    )  # finding 149 passes signdef.json's list as is
    sign_any = np.zeros(p["zone"].shape, bool)
    by_row = {}
    for r, m in sorted(rows.items()):
        g = sv.grid_mask(p["zone"], m)
        sign_any |= g
        by_row[f"row{r}"] = {
            "cells": int((g & cells).sum()),
            "v3": r_over(g),
            "studio": r_over(g, "studio"),
        }
    out["described"] = {
        "overlap": v3["overlap"], "studio_overlap": studio["overlap"],
        "control_overlap_slid": v3["control_overlap_slid"],
        "r_with_background": v3["r_with_background"],
        "each_depth": {d: numbers(f"v3_d{d}")["r"] for d in DEPTHS},
        "v3_against_studio_on_the_cells": f118._rounded(analysis.pearson(hps["v3"][cells], hps["studio"][cells])),
        "by_winding": {n: {"cells": int((cells & (p["which"] == k)).sum()), "v3": r_over(p["which"] == k),
                           "studio": r_over(p["which"] == k, "studio")}
                       for k, n in enumerate(p["near"]) if (cells & (p["which"] == k)).any()},
        "by_sign_row": by_row,
        "sign_boxes": {"cells": int((sign_any & cells).sum()), "v3": r_over(sign_any),
                       "studio": r_over(sign_any, "studio")},
        "outside_sign_boxes": {"cells": int((~sign_any & cells).sum()), "v3": r_over(~sign_any),
                               "studio": r_over(~sign_any, "studio")},
    }  # fmt: skip
    return out


def stands_out(values: np.ndarray, surface: np.ndarray, mask: np.ndarray) -> dict:
    """The place's share of the surface, and of the surface's brightest TOP by value (ink bright, ties included)."""
    bright = surface & (values >= np.quantile(values[surface], 1 - TOP))
    place_surface = float((mask & surface).sum() / surface.sum())
    place_bright = float((mask & bright).sum() / bright.sum())
    return {"place_share_of_surface": round(place_surface, 4), "place_share_of_brightest": round(place_bright, 4),
            "brightest_share_selected": round(float(bright.sum() / surface.sum()), 4),
            "ratio": round(place_bright / place_surface, 3) if place_surface else None}  # fmt: skip


def look(p: dict, args: argparse.Namespace, order: str) -> dict:
    """Question 2: in finding 149's three look-first windows, does the place stand out in V3's map (and Studio's)?"""
    import cv2

    lf = json.loads((args.summary / "look_first.json").read_text())
    turns = json.loads((args.summary / "orientation.json").read_text())
    high = max(10, math.ceil(TOP * lf["windows"]))
    held = {
        (w["winding"], w["x0"])
        for w in sv.place_summary(p)["windows_holding_the_place"]
    }
    chosen = [
        r for r in lf["order"] if (r["winding"], r["x0"]) in held and r["rank"] <= high
    ]
    lat = analysis.LATTICE
    windows, images = [], args.out.parent / "images"
    images.mkdir(exist_ok=True)
    for r in chosen:
        name = r["winding"]
        k = p["near"].index(name)
        s = p["sides"][k]
        grey = cv2.imread(
            str(args.summary / "images_reading" / f"{name}.png"), cv2.IMREAD_GRAYSCALE
        )
        turn = turns[name]
        v3 = full_map(args.v3, name, order, s["canvas"])
        v3 = v3[::-1] if turn["flip_ud"] else v3
        v3 = v3[:, ::-1] if turn["flip_lr"] else v3
        mine = p["carried"] & (p["which"] == k)
        r0, c0 = ex.cell_pixels(p["cell"][mine], s["ok"].shape[1])
        rr, cc = ex.reading_pixels(r0, c0, grey.shape, turn)
        rr = rr - (lat - 1) * bool(turn["flip_ud"])
        cc = cc - (lat - 1) * bool(turn["flip_lr"])
        a, b = r["columns_in_reading_image"]
        crop, v3_crop = grey[:, a:b], v3[:, a:b]
        mask = (
            ex.paint(crop.shape, rr, cc - a, np.zeros((rr.size, 3), np.uint8))[..., 0]
            == 0
        )
        surface = crop > 0
        stem = f"{r['rank']:03d}_{name}_x{r['x0']}"
        v3_img = (255 * np.clip(v3_crop, 0, 1)).astype(np.uint8)
        v3_img[~surface] = 0
        cv2.imwrite(str(images / f"{stem}_v3.png"), v3_img)
        cv2.imwrite(
            str(images / f"{stem}_v3_outlined.png"), ex.outline(v3_img, mask)[..., ::-1]
        )
        windows.append({"rank": r["rank"], "winding": name, "x0": r["x0"],
                        "v3": stands_out(v3_crop, surface, mask), "studio": stands_out(crop, surface, mask)})  # fmt: skip
    count = sum(
        1
        for w in windows
        if w["v3"]["ratio"] is not None and w["v3"]["ratio"] >= STANDS_OUT
    )
    studio_count = sum(
        1
        for w in windows
        if w["studio"]["ratio"] is not None and w["studio"]["ratio"] >= STANDS_OUT
    )
    if len(windows) != 3:
        v = "DOES_NOT_RUN"
    else:
        v = (
            "V3_PLACE_STANDS_OUT"
            if count >= STANDS_OUT_WINDOWS
            else "V3_PLACE_DOES_NOT_STAND_OUT"
        )
    return {"windows": windows, "v3_windows_at_or_above": count, "studio_windows_at_or_above": studio_count,
            "lines": {"ratio": STANDS_OUT, "windows": STANDS_OUT_WINDOWS, "top": TOP}, "verdict": v}  # fmt: skip


def glyph_ranks(held: set, v3: dict, studio: dict) -> dict:
    """Described: the place windows' ranks among the V3-read windings' windows, by glyph score, V3 against Studio
    (glyph.py records' "windings"; Studio's restricted to the windings V3 read)."""
    out = {}
    for label, record in (
        ("v3", v3),
        ("studio", {w: studio[w] for w in v3 if w in studio}),
    ):
        flat = sorted(((x["glyph"], w, x["x0"]) for w, xs in record.items() for x in xs if x["glyph"] is not None),
                      reverse=True)  # fmt: skip
        ranks = [i for i, (_, w, x0) in enumerate(flat, 1) if (w, x0) in held]
        out[label] = {"windows": len(flat), "place_windows": len(ranks), "best_place_rank": min(ranks, default=None),
                      "place_ranks": ranks}  # fmt: skip
    return out


def run_cmd(args: argparse.Namespace) -> dict:
    order_doc = json.loads(args.order.read_text())
    order = order_doc["order"]
    p = sv.place(args.winner, args.zone, args.read, args.renders, args.maps)
    out = {"finding": 150, "order": order_doc, "place": sv.place_summary(p)}
    out["place_matches_finding_149"] = out["place"]["carried_cells"] == 135252
    out["question_1"] = compare(p, args, order)
    out["question_2"] = look(p, args, order)
    if args.glyph_v3 is not None:
        held = {
            (w["winding"], w["x0"]) for w in out["place"]["windows_holding_the_place"]
        }
        out["glyph_described"] = glyph_ranks(
            held,
            json.loads(args.glyph_v3.read_text())["windings"],
            json.loads(args.glyph.read_text())["windings"],
        )
    out["inputs_sha256"] = {
        "v3_maps": hashlib.sha256(
            b"".join(
                hashlib.sha256(f.read_bytes()).digest()
                for f in sorted(args.v3.glob("*.tif"))
            )
        ).hexdigest(),
        "theirs": hashlib.sha256(args.theirs.read_bytes()).hexdigest(),
    }
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("order")
    n = sub.add_parser("npy")
    r = sub.add_parser("run")
    for s in (o, r):
        s.add_argument("out", type=Path)
        for flag in ("--winner", "--zone", "--read", "--renders", "--maps", "--v3"):
            s.add_argument(flag, type=Path, required=True)
    n.add_argument("order", type=Path)
    n.add_argument("out", type=Path)
    n.add_argument("--v3", type=Path, required=True)
    r.add_argument("--order", type=Path, required=True)
    for flag in ("--theirs", "--signs", "--summary", "--glyph"):
        r.add_argument(flag, type=Path, required=True)
    r.add_argument("--glyph-v3", type=Path)
    args = ap.parse_args(argv)
    if args.cmd != "npy" and args.out.exists():
        print(f"{args.out} exists: this is measured once", file=sys.stderr)
        return 2
    if args.cmd != "npy":
        args.out.parent.mkdir(parents=True, exist_ok=True)
    result = {"order": order_cmd, "npy": npy_cmd, "run": run_cmd}[args.cmd](args)
    if args.cmd != "npy":
        args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k in ("order", "r_with_studio", "written")}
                     | ({"q1": result["question_1"].get("verdict"), "q2": result["question_2"]["verdict"]}
                        if args.cmd == "run" else {})))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
