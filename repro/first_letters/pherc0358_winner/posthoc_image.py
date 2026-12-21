"""Finding 149, post hoc (not registered): the zone's two maps for the eye, in the winners' tone.

The registered image (`studio_vs_winners.py --image`) shows both maps without their background, with every cell the
read windings do not carry in black; the shared black mask is most of what the eye sees there. This one shows the
raw maps on the same cells:

    1. Studio's carried map (our band read), toned so that its values at the cells' quantiles of 0.20 and 0.70 in the
       winners' map are white and black (the winners' tone, matched by quantile: the two readers' scales differ);
    2. the winners' map `cons_rv3tta` on the same cells, in their published tone (0.20 white to 0.70 black);
    3. the winners' map over the whole zone, the same tone.

Cells outside the panel's set are drawn in the winners' off-surface colour. Cropped to the zone's box on X5c's grid (one
pixel a node, 4 voxels), drawn at twice that. Nothing outside the zone's box is read into the image.

usage: posthoc_image.py OUT.png --winner --zone --read --renders --maps --theirs NPZ
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import studio_vs_winners as sv  # noqa: E402

LOW, HIGH = 0.20, 0.70  # the winners' tone: white at 0.20, black at 0.70
OFF = (228, 231, 236)  # the winners' off-surface colour
SCALE = 2


def tone(values: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return (255 * (1 - np.clip((values - lo) / max(hi - lo, 1e-9), 0, 1))).astype(
        np.uint8
    )


def panel(values: np.ndarray, keep: np.ndarray, lo: float, hi: float) -> np.ndarray:
    grey = tone(np.where(keep, values, lo), lo, hi)
    out = np.stack([grey] * 3, -1)
    out[~keep] = OFF
    return out


def panels(
    theirs: np.ndarray,
    theirs_ok: np.ndarray,
    carried: np.ndarray,
    cells: np.ndarray,
    zone: np.ndarray,
):
    """The three panels, full grid size (uncropped)."""
    q = [float(np.mean(theirs[cells] <= t)) for t in (LOW, HIGH)]
    lo, hi = (float(np.quantile(carried[cells], x)) for x in q)
    return [
        panel(carried, cells, lo, hi),
        panel(theirs, cells, LOW, HIGH),
        panel(theirs, zone & theirs_ok, LOW, HIGH),
    ], (lo, hi)


def main(argv: list[str] | None = None) -> int:
    import cv2

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path)
    for name in ("--winner", "--zone", "--read", "--renders", "--maps", "--theirs"):
        ap.add_argument(name, type=Path, required=True)
    args = ap.parse_args(argv)
    p = sv.place(args.winner, args.zone, args.read, args.renders, args.maps)
    z = np.load(args.theirs, allow_pickle=False)
    grid = p["valid"].shape
    theirs, theirs_ok = sv.chart_cells(
        z[sv.THEIRS].astype(np.float64) / 255.0, z["valid"], grid
    )
    studio = [
        {"s": sv.f124.read_studio(args.maps / f"{n}.npy", s["canvas"])}
        for n, s in zip(p["near"], p["sides"], strict=True)
    ]
    carried = sv.f121.carry(studio, p["which"], p["cell"])["s"]
    cells = p["carried"] & theirs_ok & np.isfinite(carried)
    images, (lo, hi) = panels(theirs, theirs_ok, carried, cells, p["zone"])
    ii, jj = np.nonzero(p["zone"])
    box = (slice(ii.min(), ii.max() + 1), slice(jj.min(), jj.max() + 1))
    gap = np.full((8, jj.max() - jj.min() + 1, 3), 255, np.uint8)
    stack: list[np.ndarray] = []
    for im in images:
        stack += [im[box], gap]
    body = np.vstack(stack[:-1]).repeat(SCALE, 0).repeat(SCALE, 1)
    cv2.imwrite(str(args.out), body[..., ::-1])
    print(
        f"{args.out} {body.shape[1]}x{body.shape[0]} studio tone {lo:.4f}..{hi:.4f} cells {int(cells.sum())}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
