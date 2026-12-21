"""Finding 149, post hoc (after its record): PHerc. 0358's place as the look page shows it, beside the winners' map.

The registered consequence of finding 149 sends the owner an image of the place "as the example of what to look
for". The images finding 149 made are on X5c's grid at 4 voxels a cell; the owner's look is at the look page's own
pixels. This draws, for each window of the band's look-first order that holds the place (finding 138's rule: at least
1000 carried cells) and ranks within the first 5%:

    1. the window as `look_first.py` crops it from the winding's reading image, pixels unchanged;
    2. the same crop with the carried place cells outlined in red;
    3. the winners' map `cons_rv3tta` painted on those cells, in the look page's polarity (ink bright: their 0.20
       black to 0.70 white), other pixels dark blue.

It also measures, per window: the direction of the winners' chart rows (their text lines) in the reading image, from
a least-squares affine fit of the cells' reading pixels on the zone nodes' chart indices; the scale of that fit; the
place's share of the window's surface pixels; and the share of the window's brightest 5% of surface pixels that lie
in the place (if the place stood out, the second share would exceed the first).

A cell is finding 110's 4 x 4-pixel lattice cell; a zone node carried from it is drawn on its 16 pixels in the
winding's map, turned into reading orientation as `band_index.py` turns the image (orientation.json). Writes the
PNGs and example.html in OUT_DIR, on this machine. PHerc. 358 was awarded on 2026-12-17 (villa #3041).

usage: posthoc_example.py OUT_DIR --winner --zone --read --renders --maps --theirs NPZ --summary SUMMARY_DIR
"""

from __future__ import annotations

import argparse
import html
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import studio_vs_winners as sv  # noqa: E402

LOW, HIGH = 0.20, 0.70  # the winners' tone
OFF = (30, 30, 60)  # pixels with no carried cell (RGB: dark blue)
RED = (220, 30, 30)
SHARE = 0.05  # finding 138's high line: the first 5% (at least 10)


def reading_pixels(
    rows: np.ndarray, cols: np.ndarray, shape: tuple[int, int], turn: dict
):
    """Map pixels (row, col) in reading orientation, as band_index.py turns the image."""
    h, w = shape
    if turn["flip_ud"]:
        rows = h - 1 - rows
    if turn["flip_lr"]:
        cols = w - 1 - cols
    return rows, cols


def cell_pixels(cell: np.ndarray, cells_c: int) -> tuple[np.ndarray, np.ndarray]:
    """The top-left map pixel of each lattice cell (finding 110's 4 x 4-pixel cells)."""
    lat = sv.analysis.LATTICE
    return (cell // cells_c) * lat, (cell % cells_c) * lat


def paint(
    shape: tuple[int, int], r0: np.ndarray, c0: np.ndarray, rgb: np.ndarray
) -> np.ndarray:
    """An image of SHAPE in OFF with each cell's 4 x 4 block (top-left r0, c0 in reading pixels) set to rgb."""
    lat = sv.analysis.LATTICE
    out = np.empty((*shape, 3), np.uint8)
    out[:] = OFF
    for dr in range(lat):
        for dc in range(lat):
            rr, cc = r0 + dr, c0 + dc
            ok = (rr >= 0) & (rr < shape[0]) & (cc >= 0) & (cc < shape[1])
            out[rr[ok], cc[ok]] = rgb[ok]
    return out


def outline(grey: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """grey as RGB with the boundary of mask drawn in RED, 3 pixels wide."""
    import cv2

    out = np.stack([grey] * 3, -1)
    contours, _ = cv2.findContours(
        mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE
    )
    cv2.drawContours(out, contours, -1, RED, 3)
    return out


def main(argv: list[str] | None = None) -> int:
    import cv2

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path)
    for name in (
        "--winner",
        "--zone",
        "--read",
        "--renders",
        "--maps",
        "--theirs",
        "--summary",
    ):
        ap.add_argument(name, type=Path, required=True)
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    p = sv.place(args.winner, args.zone, args.read, args.renders, args.maps)
    z = np.load(args.theirs, allow_pickle=False)
    theirs, theirs_ok = sv.chart_cells(
        z[sv.THEIRS].astype(np.float64) / 255.0, z["valid"], p["valid"].shape
    )
    look = json.loads((args.summary / "look_first.json").read_text())
    turns = json.loads((args.summary / "orientation.json").read_text())
    high = max(10, math.ceil(SHARE * look["windows"]))
    held = {
        (w["winding"], w["x0"])
        for w in sv.place_summary(p)["windows_holding_the_place"]
    }
    chosen = [
        r
        for r in look["order"]
        if (r["winding"], r["x0"]) in held and r["rank"] <= high
    ]
    figures, record = [], []
    for r in chosen:
        name = r["winding"]
        k = p["near"].index(name)
        cells_c = p["sides"][k]["ok"].shape[1]
        grey = cv2.imread(
            str(args.summary / "images_reading" / f"{name}.png"), cv2.IMREAD_GRAYSCALE
        )
        mine = p["carried"] & (p["which"] == k) & theirs_ok
        r0, c0 = cell_pixels(p["cell"][mine], cells_c)
        # the reading image of a flipped map runs the other way: a cell's top-left moves to its far corner
        lat = sv.analysis.LATTICE
        rr, cc = reading_pixels(r0, c0, grey.shape, turns[name])
        rr = rr - (lat - 1) * bool(turns[name]["flip_ud"])
        cc = cc - (lat - 1) * bool(turns[name]["flip_lr"])
        a, b = r["columns_in_reading_image"]
        crop = grey[:, a:b]
        tone = (255 * np.clip((theirs[mine] - LOW) / (HIGH - LOW), 0, 1)).astype(
            np.uint8
        )
        theirs_img = paint(crop.shape, rr, cc - a, np.stack([tone] * 3, -1))
        mask = (
            paint(crop.shape, rr, cc - a, np.zeros((rr.size, 3), np.uint8))[..., 0] == 0
        )
        stem = f"{r['rank']:03d}_{name}_x{r['x0']}"
        cv2.imwrite(str(args.out / f"{stem}_look.png"), crop)
        cv2.imwrite(
            str(args.out / f"{stem}_outlined.png"), outline(crop, mask)[..., ::-1]
        )
        cv2.imwrite(str(args.out / f"{stem}_theirs.png"), theirs_img[..., ::-1])
        ii, jj = np.nonzero(mine)
        geometry = line_direction(
            ii, jj, rr + (lat - 1) / 2, cc + (lat - 1) / 2, (cc >= a) & (cc < b)
        )
        stands = stands_out(crop, mask)
        inside = int(mask.any(0).sum())
        # self-check: the image's 4 x 4 block at each painted cell must follow Studio's value at that cell
        studio = sv.f124.read_studio(args.maps / f"{name}.npy", p["sides"][k]["canvas"])
        lat_r, lat_c = r0 // lat, c0 // lat
        blocks = np.array(
            [grey[y : y + lat, x : x + lat].mean() for y, x in zip(rr, cc, strict=True)]
        )
        agree = spearman(blocks, -studio[lat_r, lat_c])  # dark is ink
        record.append({"rank": r["rank"], "winding": name, "x0": r["x0"], "columns_in_reading_image": [a, b],
                       **geometry, **stands,
                       "place_cells_in_window": int(((cc >= a) & (cc < b)).sum()),
                       "place_columns_in_window": inside, "image_follows_studio_spearman": round(agree, 4)})  # fmt: skip
        figures.append((r, stem))
    (args.out / "example.json").write_text(json.dumps({"windows": look["windows"], "high": high, "shown": record},
                                                      indent=1) + "\n")  # fmt: skip
    (args.out / "example.html").write_text(page(figures, look["windows"], high))
    for x in record:
        print(json.dumps(x))
    return 0


def line_direction(ii, jj, rows, cols, keep) -> dict:
    """The winners' chart rows (text lines) in the reading image: angle above the horizontal, folded to (-90, 90]
    degrees, pixels per voxel along them (X5c nodes are 4 voxels apart), and the fit's RMS residual in pixels."""
    design = np.column_stack([ii[keep], jj[keep], np.ones(int(keep.sum()))]).astype(
        np.float64
    )
    target = np.column_stack([rows[keep], cols[keep]]).astype(np.float64)
    coef, *_ = np.linalg.lstsq(design, target, rcond=None)
    d_row, d_col = coef[1]  # one node along a chart row
    angle = float(np.degrees(np.arctan2(-d_row, d_col)))
    angle = angle - 180 if angle > 90 else angle + 180 if angle <= -90 else angle
    rms = float(np.sqrt(np.mean(np.sum((design @ coef - target) ** 2, 1))))
    return {"text_line_angle_degrees": round(angle, 1),
            "pixels_per_voxel_along_lines": round(float(np.hypot(d_row, d_col)) / sv.PX_PER_NODE, 3),
            "affine_rms_pixels": round(rms, 1)}  # fmt: skip


def stands_out(crop: np.ndarray, mask: np.ndarray) -> dict:
    """The place's share of the window's surface pixels (nonzero), and its share of their brightest 5%."""
    surface = crop > 0
    bright = surface & (crop >= np.quantile(crop[surface], 0.95))
    return {"place_share_of_surface": round(float((mask & surface).sum() / surface.sum()), 4),
            "place_share_of_brightest_5pct": round(float((mask & bright).sum() / bright.sum()), 4)}  # fmt: skip


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    from scipy.stats import spearmanr

    ok = np.isfinite(a) & np.isfinite(b)
    return float(spearmanr(a[ok], b[ok]).statistic)


def page(figures: list[tuple[dict, str]], windows: int, high: int) -> str:
    e = html.escape
    head = (
        "<!doctype html><meta charset='utf-8'><title>What a hit looked like: PHerc. 0358</title>"
        "<style>body{font:14px sans-serif;margin:16px;max-width:1400px}img{width:32%;border:1px solid #999}"
        "figure{margin:0 0 32px}</style>"
        "<h1>What a hit looked like on our look page: PHerc. 0358 (finding 149)</h1>"
        "<p>PHerc. 358's First Letters prize went to another team on 2026-12-17. Their letters lie on a face our band "
        "read reached (finding 148), and Studio's map agrees with their reader there (r 0.55, finding 149). These are "
        f"the windows of our PHerc. 0358 look-first order that hold the place and rank in the first {high} of "
        f"{windows} (5%). Left: the window as the look page shows it (ink bright). Middle: the same, with the place outlined. "
        "Right: the winners' map painted on the same pixels, ink bright as on our page; dark blue where our read "
        "carries none of their zone. The look page listed only the first 10 as images.</p>"
    )
    figs = "".join(
        f"<figure><figcaption>Rank {r['rank']} of {windows}: {e(r['winding'])}, columns "
        f"{r['columns_in_reading_image'][0]} to {r['columns_in_reading_image'][1]} of the reading image"
        f"</figcaption><img src='{e(stem)}_look.png'> <img src='{e(stem)}_outlined.png'> "
        f"<img src='{e(stem)}_theirs.png'></figure>"
        for r, stem in figures
    )
    return head + figs + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
