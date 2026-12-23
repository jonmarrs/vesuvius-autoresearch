"""Finding 152: lay a traced sheet out as a page before it is rendered and read.

The tracer's grid is turned any way round: its first cell lies along x and y. Finding 151 measured that a mirrored and
turned page costs Reader V3 up to 0.05 of r. So each trace is resampled on a grid whose rows run along the scroll's
axis and whose columns run around it, the way the look pages are turned for the eye (band_index.orientation): for
PHerc. 0358, z grows down the page and the angle about the axis grows to the right. The page's normal (columns x rows)
then points away from the axis, as the band renders' layers do after their flip, so pages are rendered unflipped.

Geometry and the published scroll axis only: no CT, ink or winners' file is read.

    trace_pages.py OUT_DIR TRACE_DIR --umbilicus umbilicus.json      one page per trace, and OUT_DIR/pages.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "eligible_band"))
import band_index  # noqa: E402

analysis = band_index.analysis
MIN_NODES = 100  # a trace with fewer nodes (0.35 cm2) is no page


def steps(xyz: np.ndarray, valid: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:  # fmt: skip
    """Over the quads whose four nodes exist: the mean step per row and per column, and the quad's centre."""
    ok = valid[:-1, :-1] & valid[1:, :-1] & valid[:-1, 1:] & valid[1:, 1:]
    a, b, c, d = xyz[:-1, :-1][ok], xyz[:-1, 1:][ok], xyz[1:, :-1][ok], xyz[1:, 1:][ok]
    return (c + d - a - b) / 2, (b + d - a - c) / 2, (a + b + c + d) / 4


def around(points: np.ndarray, umbilicus: np.ndarray) -> np.ndarray:
    """Unit vectors in the slice plane, at each point, in the direction the angle about the axis grows."""
    cx = np.interp(points[:, 2], umbilicus[0], umbilicus[1])
    cy = np.interp(points[:, 2], umbilicus[0], umbilicus[2])
    dx, dy = points[:, 0] - cx, points[:, 1] - cy
    r = np.maximum(np.hypot(dx, dy), 1e-9)
    return np.stack([-dy / r, dx / r, np.zeros_like(r)], -1)


def frame(xyz: np.ndarray, valid: np.ndarray, umbilicus: np.ndarray) -> dict | None:
    """The page's row and column directions in the trace's (row, column) units, or None if it has no quads.

    `along` is the direction in which z grows, from the mean step in z; `across` is at right angles to it, on the
    side where the angle about the axis grows. The shares say how far the trace agrees with one direction: 1 when
    every quad's step points the same way, near 0 when they cancel.
    """
    down, right, centre = steps(xyz, valid)
    if not len(down):
        return None
    g = np.array([down[:, 2].mean(), right[:, 2].mean()])
    size = float(np.hypot(*g))
    if size == 0:
        return None
    along = g / size
    across = np.array([-along[1], along[0]])
    turn = around(centre, umbilicus)
    move = (down * turn).sum(-1) * across[0] + (right * turn).sum(-1) * across[1]
    if move.mean() < 0:
        across, move = -across, -move
    each = np.hypot(down[:, 2], right[:, 2])
    return {"along": along, "across": across,
            "z_agreement": round(size / max(float(each.mean()), 1e-9), 4),
            "angle_agreement": round(float(move.mean()) / max(float(np.abs(move).mean()), 1e-9), 4)}  # fmt: skip


def page(xyz: np.ndarray, valid: np.ndarray, along: np.ndarray, across: np.ndarray) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """The trace resampled on the page's grid (same spacing), bilinear, where all four surrounding nodes exist."""
    nodes = np.argwhere(valid).astype(np.float64)
    u, v = nodes @ along, nodes @ across
    u0, v0 = np.floor(u.min()), np.floor(v.min())
    rows, cols = int(np.ceil(u.max()) - u0) + 1, int(np.ceil(v.max()) - v0) + 1
    uu, vv = np.meshgrid(np.arange(rows) + u0, np.arange(cols) + v0, indexing="ij")
    r = np.round(uu * along[0] + vv * across[0], 9)
    c = np.round(uu * along[1] + vv * across[1], 9)
    h, w = valid.shape
    r0 = np.clip(np.floor(r).astype(int), 0, h - 2)
    c0 = np.clip(np.floor(c).astype(int), 0, w - 2)
    fr, fc = r - r0, c - c0
    ok = (r >= 0) & (c >= 0) & (r <= h - 1) & (c <= w - 1)
    out = np.zeros((rows, cols, 3))
    for dr, dc, weight in ((0, 0, (1 - fr) * (1 - fc)), (1, 0, fr * (1 - fc)), (0, 1, (1 - fr) * fc), (1, 1, fr * fc)):  # fmt: skip
        used = weight > 1e-6  # a node of no weight need not exist
        ok &= valid[r0 + dr, c0 + dc] | ~used
        out += np.where(used, weight, 0.0)[..., None] * xyz[r0 + dr, c0 + dc]
    out[~ok] = -1.0
    return out, ok


def outward(xyz: np.ndarray, valid: np.ndarray, umbilicus: np.ndarray) -> float:
    """The share of the page's node normals that point away from the axis."""
    n, ok = analysis.grid_normals(xyz, valid)
    ok = ok & valid
    p = xyz[ok]
    cx = np.interp(p[:, 2], umbilicus[0], umbilicus[1])
    cy = np.interp(p[:, 2], umbilicus[0], umbilicus[2])
    return round(float((n[ok][:, 0] * (p[:, 0] - cx) + n[ok][:, 1] * (p[:, 1] - cy) > 0).mean()), 4)  # fmt: skip


def write_tifxyz(folder: Path, xyz: np.ndarray, valid: np.ndarray, name: str) -> None:
    import tifffile

    folder.mkdir(parents=True)
    for i, axis in enumerate("xyz"):
        tifffile.imwrite(folder / f"{axis}.tif", xyz[..., i].astype(np.float32))
    p = xyz[valid]
    meta = {"uuid": name, "name": name, "type": "seg", "format": "tifxyz", "scale": [0.05, 0.05],
            "bbox": [p.min(0).tolist(), p.max(0).tolist()]}  # fmt: skip
    (folder / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")


def lay_out(trace: Path, out: Path, umbilicus: np.ndarray) -> dict:
    xyz, valid = analysis.load_tifxyz(trace)
    row: dict = {"trace_nodes": int(valid.sum())}
    f = frame(xyz, valid, umbilicus) if row["trace_nodes"] >= MIN_NODES else None
    if f is None:
        return {**row, "page": None}
    p, ok = page(xyz, valid, f["along"], f["across"])
    write_tifxyz(out, p, ok, out.name)
    return {**row, "page": out.name, "page_nodes": int(ok.sum()), "page_shape": list(ok.shape),
            "turned_deg": round(float(np.degrees(np.arctan2(f["along"][1], f["along"][0]))), 1),
            "mirrored": bool(f["along"][0] * f["across"][1] - f["along"][1] * f["across"][0] < 0),
            "z_agreement": f["z_agreement"], "angle_agreement": f["angle_agreement"],
            "normals_outward": outward(p, ok, umbilicus)}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("traces", type=Path)
    ap.add_argument("--umbilicus", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists():
        print(f"{a.out} exists: pages are made once", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True)
    umbilicus = band_index.axis(a.umbilicus)
    names = sorted(p.name for p in a.traces.iterdir() if (p / "x.tif").exists())
    pages = {n: lay_out(a.traces / n, a.out / f"{n}.tifxyz", umbilicus) for n in names}
    (a.out / "pages.json").write_text(json.dumps(pages, indent=1) + "\n")
    print(
        f"{a.out}: {sum(p['page'] is not None for p in pages.values())} pages of {len(names)} traces"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
