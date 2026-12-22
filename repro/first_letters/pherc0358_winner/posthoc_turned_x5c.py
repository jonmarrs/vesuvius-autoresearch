"""Finding 151, after its record (post hoc, not registered): is part of what our surface costs only the way our images
are turned? Our band renders show the sheet mirrored and rotated against X5c's chart, and Reader V3 need not read a
turned page as well. So X5c itself is laid out as our render lays the place out, mirrored and rotated by the same
angle, rendered by our renderer and read by the same call. The surface is then theirs and the layout ours.

    turn OUT.json MESH_OUT  the layout of our render against X5c's chart at the carried cells (geometry only), and
                            X5c resampled on a grid laid out that way (bilinear between its nodes, the zone's box and a
                            margin), as a tifxyz
    read OUT.json           r of the turned X5c's map against the winners' map, beside finding 151's two maps on the
                            same cells, all read at the transfer's offsets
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

MARGIN = 120  # nodes around the zone's box: 480 voxels, more than Reader V3's 384-pixel patch


def layout(p: dict) -> dict:
    """Per winding and overall: whether our render is mirrored against X5c's chart, and the angle by which its rows
    are turned, from the direction our columns run along X5c (chart rows down, columns across)."""
    ref, valid = p["ref"], p["valid"]
    g = np.where(valid[..., None], ref, np.nan)
    down, across = np.full_like(g, np.nan), np.full_like(g, np.nan)
    down[1:-1] = g[2:] - g[:-2]
    across[:, 1:-1] = g[:, 2:] - g[:, :-2]

    def unit(v: np.ndarray) -> np.ndarray:
        with np.errstate(invalid="ignore", divide="ignore"):
            return v / np.linalg.norm(v, axis=-1, keepdims=True)

    down, across = unit(down), unit(across)
    out, every, mirrored = {}, [], []
    for k, (n, s) in enumerate(zip(p["near"], p["sides"], strict=True)):
        take = p["carried"] & (p["which"] == k)
        if int(take.sum()) < ws.sv.MIN_CELLS:
            continue
        q = np.where(s["ok"][..., None], s["points"], np.nan)
        our_down, our_across = np.full_like(q, np.nan), np.full_like(q, np.nan)
        our_down[1:-1] = q[2:] - q[:-2]
        our_across[:, 1:-1] = q[:, 2:] - q[:, :-2]
        od = unit(our_down).reshape(-1, 3)[p["cell"][take]]
        oa = unit(our_across).reshape(-1, 3)[p["cell"][take]]
        a = np.stack([(od * down[take]).sum(-1), (oa * down[take]).sum(-1),
                      (od * across[take]).sum(-1), (oa * across[take]).sum(-1)])  # fmt: skip
        a = a[:, np.isfinite(a).all(0)]
        det = a[0] * a[3] - a[1] * a[2]
        angle = np.degrees(
            np.arctan2(a[1], a[3])
        )  # of our columns' direction, from chart columns towards chart rows
        every.append(angle)
        mirrored.append(det < 0)
        out[n] = {"cells": int(angle.size), "mirrored_share": round(float((det < 0).mean()), 4),
                  "columns_turned_deg": _circular(angle)}  # fmt: skip
    angles, mirror = np.concatenate(every), np.concatenate(mirrored)
    return {"by_winding": out, "mirrored": bool(np.median(mirror) == 1), "columns_turned_deg": _circular(angles),
            "spread_deg_q5_95": [round(float(x), 1) for x in np.percentile(
                (angles - _circular(angles) + 180) % 360 - 180, [5, 95])]}  # fmt: skip


def _circular(deg: np.ndarray) -> float:
    r = np.radians(deg)
    return round(float(np.degrees(np.arctan2(np.sin(r).mean(), np.cos(r).mean()))), 1)


def matrix(turned_deg: float, mirrored: bool) -> np.ndarray:
    """M: chart (rows, cols) = centre + M @ page (rows, cols), the page laid out as ours. Its columns run
    `turned_deg` from the chart's columns towards the chart's rows; its rows are across them, on the mirrored side
    or not."""
    t = np.radians(turned_deg)
    cols = np.array([np.sin(t), np.cos(t)])
    rows = np.array([np.cos(t), -np.sin(t)]) * (-1 if mirrored else 1)
    return np.stack([rows, cols], axis=1)


def page(zone: np.ndarray, m: np.ndarray) -> dict:
    """The turned page in nodes: its shape, and the chart node its first node sits at."""
    ii, jj = np.nonzero(zone)
    at = np.linalg.solve(m, np.stack([ii, jj]).astype(float))
    lo, hi = np.floor(at.min(1)) - MARGIN, np.ceil(at.max(1)) + MARGIN
    return {"shape": [int(x) for x in hi - lo + 1], "first": [float(x) for x in m @ lo]}


def resample(ref: np.ndarray, valid: np.ndarray, m: np.ndarray, pg: dict) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    u, v = np.mgrid[0 : pg["shape"][0], 0 : pg["shape"][1]].astype(float)
    i = pg["first"][0] + m[0, 0] * u + m[0, 1] * v
    j = pg["first"][1] + m[1, 0] * u + m[1, 1] * v
    i0, j0 = np.floor(i).astype(int), np.floor(j).astype(int)
    ok = (i0 >= 0) & (j0 >= 0) & (i0 < ref.shape[0] - 1) & (j0 < ref.shape[1] - 1)
    a, b = np.where(ok, i0, 0), np.where(ok, j0, 0)
    ok &= valid[a, b] & valid[a + 1, b] & valid[a, b + 1] & valid[a + 1, b + 1]
    f, g = (i - i0)[..., None], (j - j0)[..., None]
    xyz = (ref[a, b] * (1 - f) * (1 - g) + ref[a + 1, b] * f * (1 - g) + ref[a, b + 1] * (1 - f) * g
           + ref[a + 1, b + 1] * f * g)  # fmt: skip
    return np.where(ok[..., None], xyz, -1.0), ok


def turn_cmd(args: argparse.Namespace) -> dict:
    import tifffile

    p = ws.pieces(args)["p"]
    lay = layout(p)
    turned_deg = lay["columns_turned_deg"] if args.degrees is None else args.degrees
    m = matrix(turned_deg, lay["mirrored"])
    pg = page(p["zone"], m)
    xyz, ok = resample(p["ref"], p["valid"], m, pg)
    args.mesh.mkdir(parents=True)
    for k, c in enumerate("xyz"):
        tifffile.imwrite(args.mesh / f"{c}.tif", xyz[..., k].astype(np.float32))
    source = json.loads((args.winner / "meta.json").read_text())
    meta = {"format": "tifxyz", "type": "seg", "uuid": "X5c_turned", "name": "X5c_turned", "scale": source["scale"],
            "bbox": [[float(x) for x in f(xyz[ok], 0)] for f in (np.min, np.max)]}  # fmt: skip
    (args.mesh / "meta.json").write_text(json.dumps(meta) + "\n")
    return {"finding": 151, "step": "post hoc, not registered", "layout": lay, "page_turned_deg": turned_deg, "matrix": m.tolist(), "page": pg,
            "valid_nodes": int(ok.sum())}  # fmt: skip


def read_page(image: np.ndarray, image_valid: np.ndarray, m: np.ndarray, pg: dict, off: dict) -> np.ndarray:  # fmt: skip
    """The turned page's cell means at each chart node moved by the transfer's offsets."""
    from scipy.ndimage import map_coordinates

    px = ws.PX
    i, j = np.mgrid[0 : off["rows"].shape[0], 0 : off["rows"].shape[1]].astype(float)
    chart = np.stack([i + off["rows"] / px - pg["first"][0], j + off["cols"] / px - pg["first"][1]])  # fmt: skip
    known = np.isfinite(chart).all(0)
    nodes = np.linalg.solve(m, np.where(known, chart, -1e4).reshape(2, -1)).reshape(2, *known.shape)  # fmt: skip
    means, ok = ws.node_means(image, image_valid)
    at = nodes * px + ws.OURS + 0.5
    value = map_coordinates(np.where(ok, means, 0.0), at, order=1, mode="constant")
    whole = map_coordinates(ok.astype(np.float64), at, order=1, mode="constant")
    return np.where(known & (whole > 1 - 1e-6), value, np.nan)


def read_cmd(args: argparse.Namespace) -> dict:
    c = ws.pieces(args)
    p, z, off = c["p"], c["z"], c["off"]
    doc = json.loads(args.turn.read_text())
    m, pg = np.array(doc["matrix"]), doc["page"]
    h, w = z["valid"].shape
    import tifffile

    mesh_ok = tifffile.imread(args.turned_mesh / "x.tif") > 0
    page_ok = ws.upsample(mesh_ok, (mesh_ok.shape[0] * ws.PX, mesh_ok.shape[1] * ws.PX))

    def mean_map(folder: Path, order: str, depths=ws.v3m.DEPTHS) -> np.ndarray:
        return np.mean([ws.recipe(ws.v3m.raw(ws.x5c_path(folder, d, order))) for d in depths], axis=0)  # fmt: skip

    def ours(order: str) -> np.ndarray:
        maps = [{"s": ws.v3m.lattice_map(args.v3, n, order, s["canvas"])
                 if ((p["which"] == k) & p["carried"]).any() else np.full(s["ok"].shape, np.nan)}
                for k, (n, s) in enumerate(zip(p["near"], p["sides"], strict=True))]  # fmt: skip
        return ws.f121.carry(maps, p["which"], p["cell"])["s"]

    full = {
        "our_surface": ours(ws.READING),
        "x5c": ws.read_at(mean_map(args.x5c_maps, ws.READING)[:h, :w], z["valid"], off["rows"], off["cols"], ws.OURS),
        "x5c_laid_out_as_ours": read_page(mean_map(args.turned_maps, ws.READING), page_ok, m, pg, off),
        "x5c_laid_out_as_ours_other_order": read_page(mean_map(args.turned_maps, "forward"), page_ok, m, pg, off),
    }  # fmt: skip
    cells = c["on_chart"] & np.all([np.isfinite(v) for v in full.values()], 0)
    theirs = ws.analysis.highpass(c["theirs"], cells)
    hp = {k: ws.analysis.highpass(ws.f120.standardise(v, cells), cells) for k, v in full.items()}  # fmt: skip

    def r(a: np.ndarray, b: np.ndarray, mask: np.ndarray) -> float | None:
        n = mask & cells
        return ws.f118._rounded(ws.analysis.pearson(a[n], b[n])) if int(n.sum()) >= ws.sv.MIN_CELLS else None  # fmt: skip

    signs = np.zeros(cells.shape, bool)
    for g in ws.sv.f148_rows.rows_of(p["zone"], json.loads(args.signs.read_text())).values():  # fmt: skip
        signs |= ws.sv.grid_mask(p["zone"], g)
    return {"finding": 151, "step": "post hoc, not registered", "layout": doc["layout"], "page_turned_deg": doc.get("page_turned_deg", doc["layout"]["columns_turned_deg"]), "cells": int(cells.sum()),
            "against_the_winners_map": {k: r(theirs, v, cells) for k, v in hp.items()},
            "sign_boxes": {k: r(theirs, v, signs) for k, v in hp.items()},
            "outside_sign_boxes": {k: r(theirs, v, ~signs) for k, v in hp.items()},
            "x5c_laid_out_as_ours_against_x5c": r(hp["x5c"], hp["x5c_laid_out_as_ours"], cells),
            "our_surface_against_x5c_laid_out_as_ours": r(hp["our_surface"], hp["x5c_laid_out_as_ours"], cells),
            "our_surface_against_x5c": r(hp["our_surface"], hp["x5c"], cells),
            "bootstrap_95_x5c_minus_laid_out_as_ours": ws.f120.block_bootstrap(
                theirs, hp["x5c_laid_out_as_ours"], hp["x5c"], cells),
            "bootstrap_95_laid_out_as_ours_minus_our_surface": ws.f120.block_bootstrap(
                theirs, hp["our_surface"], hp["x5c_laid_out_as_ours"], cells)}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t, r = sub.add_parser("turn"), sub.add_parser("read")
    for s in (t, r):
        s.add_argument("out", type=Path)
        for flag in ("--winner", "--zone", "--read", "--renders", "--maps", "--theirs"):
            s.add_argument(flag, type=Path, required=True)
    t.add_argument("mesh", type=Path)
    t.add_argument("--degrees", type=float, help="turn the page by this, not by the measured mean")  # fmt: skip
    for flag in ("--turn", "--turned-mesh", "--turned-maps", "--x5c-maps", "--v3", "--signs"):  # fmt: skip
        r.add_argument(flag, type=Path, required=True)
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists", file=sys.stderr)
        return 2
    args.out.parent.mkdir(parents=True, exist_ok=True)
    result = {"turn": turn_cmd, "read": read_cmd}[args.cmd](args)
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
