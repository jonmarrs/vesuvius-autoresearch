"""Finding 143: carry a 2D reader's map on a rendered winding back to the CT voxels it was read from.

A band's winding is rendered by vc_render_tifxyz at --scale 1 from its final tifxyz grid (stored scale 0.05: one
node per 20 render pixels). Render pixel (r, c) lies on the grid at (r + shift) * scale, (c + shift) * scale, and
layer i of an n-layer render lies at (i - (n - 1) / 2) voxels along the grid normal, cross(step along columns, step
along rows), negated for a winding the band read rendered flipped (render_frame.py, band_geometry.py). Which `shift`
the renderer uses, and that the normal's sign is right, are measured, not assumed: `check` samples the CT at each
candidate's positions and correlates it with the render.

    check   RENDER_ZARR FINAL_TIFXYZ CT_ZARR OUT.json --flip 0|1 --patch R0 C0 SIZE
            the render's 18 layers against the CT sampled (trilinear) at each candidate convention
    points  RENDER_ZARR FINAL_TIFXYZ OUT.npy --flip 0|1 [--patch R0 C0 SIZE] [--stride S]
            the 3D points (z, y, x) of every layer of a patch, for the chunk plan of `check`
    boxes   BAND_WORK ARM OUT.json --side 512 --z-centre Z --count K --seed S --min-points N
            the label boxes: a grid of cubes over the band's trusted surface, K chosen at random
    labels  BAND_WORK ARM MAPS_DIR BOXES.json OUT.parquet --shift SH --stride S
            one parquet row per label point: points_zyx [[z, y, x]] at the winding surface, ink = the map there
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

TRUSTED = 255  # band_geometry.py: within 2 voxels of the predicted sheet, layers running outward
GRID_SCALE = 0.05


def load_tifxyz(path: Path) -> tuple[np.ndarray, np.ndarray, float]:
    """(H, W, 3) xyz float64, valid (all coordinates finite and >= 0, as vc_reader), and the stored scale."""
    import tifffile

    xyz = np.stack(
        [
            np.asarray(tifffile.imread(path / f"{c}.tif"), dtype=np.float64)
            for c in "xyz"
        ],
        axis=-1,
    )
    valid: np.ndarray = np.isfinite(xyz).all(-1) & (xyz >= 0).all(-1)
    meta = json.loads((path / "meta.json").read_text())
    scale = float(meta.get("scale", [GRID_SCALE, GRID_SCALE])[0])
    return xyz, valid, scale


def grid_normals(xyz: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Unit normal per node, cross(step along columns, step along rows), central differences; NaN at edges/holes."""
    p = np.where(valid[..., None], xyz, np.nan)
    du = np.full_like(p, np.nan)
    dv = np.full_like(p, np.nan)
    du[:, 1:-1] = p[:, 2:] - p[:, :-2]
    dv[1:-1, :] = p[2:, :] - p[:-2, :]
    n = np.cross(du, dv)
    with np.errstate(invalid="ignore", divide="ignore"):
        return n / np.linalg.norm(n, axis=-1, keepdims=True)


def bilinear(grid: np.ndarray, gy: np.ndarray, gx: np.ndarray) -> np.ndarray:
    """Sample an (H, W, C) grid at fractional positions; NaN outside or next to a NaN node."""
    H, W = grid.shape[:2]
    y0 = np.floor(gy).astype(np.int64)
    x0 = np.floor(gx).astype(np.int64)
    inside = (y0 >= 0) & (x0 >= 0) & (y0 + 1 < H) & (x0 + 1 < W)
    y0 = np.clip(y0, 0, max(H - 2, 0))
    x0 = np.clip(x0, 0, max(W - 2, 0))
    wy = (gy - y0)[..., None]
    wx = (gx - x0)[..., None]
    out = (
        grid[y0, x0] * (1 - wy) * (1 - wx)
        + grid[y0 + 1, x0] * wy * (1 - wx)
        + grid[y0, x0 + 1] * (1 - wy) * wx
        + grid[y0 + 1, x0 + 1] * wy * wx
    )
    out[~inside] = np.nan
    return out


def surface_frame(xyz, valid, scale, rows, cols, shift, sign):
    """Surface point and signed unit normal (both xyz) at render pixels (rows, cols); NaN where undefined."""
    p = np.where(valid[..., None], xyz, np.nan)
    gy = (np.asarray(rows, dtype=np.float64) + shift) * scale
    gx = (np.asarray(cols, dtype=np.float64) + shift) * scale
    point = bilinear(p, gy, gx)
    normal = bilinear(grid_normals(xyz, valid), gy, gx)
    with np.errstate(invalid="ignore", divide="ignore"):
        normal = normal / np.linalg.norm(normal, axis=-1, keepdims=True)
    return point, sign * normal


def layer_offset(i: int, n_layers: int) -> float:
    return i - (n_layers - 1) / 2.0


class RawZarr:
    """A local uncompressed zarr v2 level (chunks.py copies), read by bounding box; a missing chunk raises."""

    def __init__(self, root: Path):
        self.level = Path(root) / "0"
        meta = json.loads((self.level / ".zarray").read_text())
        self.shape = tuple(int(s) for s in meta["shape"])
        self.chunk = tuple(int(c) for c in meta["chunks"])
        self.dtype = np.dtype(meta["dtype"])

    def read(self, lo, hi) -> np.ndarray:
        lo = [max(0, int(v)) for v in lo]
        hi = [min(s, int(v)) for s, v in zip(self.shape, hi, strict=False)]
        out = np.zeros([b - a for a, b in zip(lo, hi, strict=False)], dtype=self.dtype)
        c = self.chunk
        for cz in range(lo[0] // c[0], (hi[0] - 1) // c[0] + 1):
            for cy in range(lo[1] // c[1], (hi[1] - 1) // c[1] + 1):
                for cx in range(lo[2] // c[2], (hi[2] - 1) // c[2] + 1):
                    path = self.level / str(cz) / str(cy) / str(cx)
                    if not path.is_file():
                        raise FileNotFoundError(f"chunk {path} was not fetched")
                    block = np.fromfile(path, dtype=self.dtype).reshape(c)
                    g0 = [cz * c[0], cy * c[1], cx * c[2]]
                    a = [max(low, g) for low, g in zip(lo, g0, strict=False)]
                    b = [min(h, g + n) for h, g, n in zip(hi, g0, c, strict=False)]
                    out[
                        a[0] - lo[0] : b[0] - lo[0],
                        a[1] - lo[1] : b[1] - lo[1],
                        a[2] - lo[2] : b[2] - lo[2],
                    ] = block[
                        a[0] - g0[0] : b[0] - g0[0],
                        a[1] - g0[1] : b[1] - g0[1],
                        a[2] - g0[2] : b[2] - g0[2],
                    ]
        return out

    def sample(self, zyx: np.ndarray) -> np.ndarray:
        """Trilinear CT values at (N, 3) z, y, x points (NaN for non-finite points)."""
        from scipy.ndimage import map_coordinates

        zyx = np.asarray(zyx, dtype=np.float64)
        ok = np.isfinite(zyx).all(-1)
        out = np.full(len(zyx), np.nan)
        if not ok.any():
            return out
        lo = np.floor(zyx[ok].min(0)).astype(int) - 2
        hi = np.ceil(zyx[ok].max(0)).astype(int) + 3
        vol = self.read(lo, hi).astype(np.float32)
        out[ok] = map_coordinates(vol, (zyx[ok] - lo).T, order=1, mode="nearest")
        return out


def patch_grid(r0: int, c0: int, size: int, stride: int = 1):
    rr, cc = np.meshgrid(
        np.arange(r0, r0 + size, stride),
        np.arange(c0, c0 + size, stride),
        indexing="ij",
    )
    return rr, cc


CANDIDATES = [(shift, sign) for shift in (0.0, 0.5) for sign in (1.0, -1.0)]


def layer_points(xyz, valid, scale, rows, cols, n_layers, shift, sign):
    point, normal = surface_frame(xyz, valid, scale, rows, cols, shift, sign)
    return np.stack(
        [point + layer_offset(i, n_layers) * normal for i in range(n_layers)]
    )  # (L, ..., 3) xyz


def check(
    render_zarr: Path, final: Path, ct: Path, flip: bool, patch: tuple[int, int, int]
) -> dict:
    import zarr

    render = zarr.open_array(str(render_zarr / "0"), mode="r")
    n_layers = render.shape[0]
    r0, c0, size = patch
    rows, cols = patch_grid(r0, c0, size)
    xyz, valid, scale = load_tifxyz(final)
    vol = RawZarr(ct)
    stack = np.asarray(render[:, r0 : r0 + size, c0 : c0 + size], dtype=np.float64)
    out = {
        "render": str(render_zarr),
        "patch": list(patch),
        "layers": n_layers,
        "flip": flip,
        "candidates": [],
    }
    base = -1.0 if flip else 1.0
    for shift, sign in CANDIDATES:
        pts = layer_points(xyz, valid, scale, rows, cols, n_layers, shift, base * sign)
        ct_vals = vol.sample(pts[..., ::-1].reshape(-1, 3)).reshape(stack.shape)
        ok = np.isfinite(ct_vals) & (stack > 0)
        r = (
            float(np.corrcoef(ct_vals[ok], stack[ok])[0, 1])
            if ok.sum() > 100
            else float("nan")
        )
        mad = (
            float(np.median(np.abs(ct_vals[ok] - stack[ok])))
            if ok.any()
            else float("nan")
        )
        out["candidates"].append(
            {
                "shift": shift,
                "normal": "as rendered" if sign > 0 else "negated",
                "r": round(r, 4),
                "median_abs_diff": round(mad, 2),
                "voxels": int(ok.sum()),
            }
        )
    best = max(out["candidates"], key=lambda c: -1 if np.isnan(c["r"]) else c["r"])
    out["best"] = best
    return out


def winding_names(work: Path, arm: str) -> list[str]:
    return (work / f"windings_{arm}.txt").read_text().split()


def flips(work: Path, arm: str) -> dict[str, bool]:
    orient = json.loads((work / f"studio_{arm}" / "orient.json").read_text())[
        "windings"
    ]
    return {n: v["render"] == "flip" for n, v in orient.items()}


def trust_mask(work: Path, arm: str, name: str) -> np.ndarray | None:
    from PIL import Image

    path = work / f"studio_{arm}" / "trust_masks" / f"{name}.png"
    return np.asarray(Image.open(path)) if path.is_file() else None


def trusted_nodes(work: Path, arm: str) -> np.ndarray:
    """(N, 3) z, y, x of every trusted node of every winding of the arm."""
    out = []
    for n in winding_names(work, arm):
        xyz, valid, _ = load_tifxyz(work / f"final_{arm}" / f"{n}.tifxyz")
        mask = trust_mask(work, arm, n)
        if mask is None or mask.shape != valid.shape:
            continue
        keep = valid & (mask == TRUSTED)
        out.append(xyz[keep][:, ::-1])
    return np.concatenate(out) if out else np.zeros((0, 3))


def choose_boxes(
    nodes_zyx: np.ndarray,
    side: int,
    z_centre: int,
    count: int,
    seed: int,
    min_points: int,
) -> list:
    """Cubes of `side` voxels centred at z_centre on an xy grid of pitch `side`; those holding at least min_points
    trusted nodes (each node stands for 20 x 20 render pixels) are candidates; `count` drawn without replacement."""
    half = side // 2
    z0 = z_centre - half
    inz = (nodes_zyx[:, 0] >= z0) & (nodes_zyx[:, 0] < z0 + side)
    yx = nodes_zyx[inz][:, 1:]
    if len(yx) == 0:
        raise ValueError("no trusted nodes in the box z range")
    cell = np.floor(yx / side).astype(np.int64)
    keys, counts = np.unique(cell, axis=0, return_counts=True)
    cand = [
        (int(k[0]), int(k[1]), int(n))
        for k, n in zip(keys, counts, strict=False)
        if n >= min_points
    ]
    if len(cand) < count:
        raise ValueError(f"{len(cand)} candidate boxes, {count} wanted")
    rng = np.random.default_rng(seed)
    pick = rng.choice(len(cand), size=count, replace=False)
    return [
        {
            "lo_zyx": [z0, cand[i][0] * side, cand[i][1] * side],
            "side": side,
            "trusted_nodes": cand[i][2],
            "candidates": len(cand),
        }
        for i in pick
    ]


def in_boxes(zyx: np.ndarray, boxes: list) -> np.ndarray:
    """Index of the box holding each point (z, y, x), or -1."""
    which = np.full(len(zyx), -1, dtype=np.int64)
    for k, b in enumerate(boxes):
        lo = np.asarray(b["lo_zyx"], dtype=np.float64)
        inside = ((zyx >= lo) & (zyx < lo + b["side"])).all(axis=1)
        which[inside & (which < 0)] = k
    return which


def lift_winding(xyz, valid, scale, mask, prob, flip, shift, stride, boxes):
    """Label points of one winding: every `stride`-th render pixel on a trusted node, at the surface (layer offset 0),
    inside a box. Returns (zyx, ink, box index)."""
    H, W = prob.shape
    rows, cols = np.meshgrid(
        np.arange(0, H, stride), np.arange(0, W, stride), indexing="ij"
    )
    # The trust class of the nearest node.
    ny = np.clip(np.rint((rows + shift) * scale).astype(np.int64), 0, mask.shape[0] - 1)
    nx = np.clip(np.rint((cols + shift) * scale).astype(np.int64), 0, mask.shape[1] - 1)
    keep = mask[ny, nx] == TRUSTED
    rows, cols = rows[keep], cols[keep]
    point, _ = surface_frame(
        xyz, valid, scale, rows, cols, shift, -1.0 if flip else 1.0
    )
    zyx = point[:, ::-1]
    ink = prob[rows, cols].astype(np.float64)
    ok = np.isfinite(zyx).all(-1) & np.isfinite(ink)
    zyx, ink = zyx[ok], ink[ok]
    which = in_boxes(zyx, boxes)
    sel = which >= 0
    return zyx[sel], np.clip(ink[sel], 0.0, 1.0), which[sel]


def read_map(path: Path) -> np.ndarray:
    """A reader's map as probabilities in [0, 1] (8-bit maps are divided by 255)."""
    import tifffile

    m = np.asarray(tifffile.imread(path))
    if m.dtype == np.uint8:
        return m.astype(np.float32) / 255.0
    if m.dtype == np.uint16:
        return m.astype(np.float32) / 65535.0
    return m.astype(np.float32)


def write_parquet(
    out: Path, zyx: np.ndarray, ink: np.ndarray, box: np.ndarray, scroll: str
) -> None:
    import pyarrow as pa
    import pyarrow.parquet as pq

    pts = pa.array(
        zyx.astype(np.float32).reshape(-1, 1, 3).tolist(),
        type=pa.list_(pa.list_(pa.float32(), 3)),
    )
    table = pa.table(
        {
            "scroll": [scroll] * len(ink),
            "points_zyx": pts,
            "ink": ink.astype(np.float32),
            "box": box.astype(np.int32),
        }
    )
    pq.write_table(table, out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("render", type=Path)
    c.add_argument("final", type=Path)
    c.add_argument("ct", type=Path)
    c.add_argument("out", type=Path)
    c.add_argument("--flip", type=int, choices=(0, 1), required=True)
    c.add_argument("--patch", type=int, nargs=3, required=True)
    pt = sub.add_parser("points")
    pt.add_argument("render", type=Path)
    pt.add_argument("final", type=Path)
    pt.add_argument("out", type=Path)
    pt.add_argument("--flip", type=int, choices=(0, 1), required=True)
    pt.add_argument("--patch", type=int, nargs=3, required=True)
    bx = sub.add_parser("boxes")
    bx.add_argument("work", type=Path)
    bx.add_argument("arm")
    bx.add_argument("out", type=Path)
    bx.add_argument("--side", type=int, required=True)
    bx.add_argument("--z-centre", type=int, required=True)
    bx.add_argument("--count", type=int, required=True)
    bx.add_argument("--seed", type=int, required=True)
    bx.add_argument("--min-points", type=int, required=True)
    lb = sub.add_parser("labels")
    lb.add_argument("work", type=Path)
    lb.add_argument("arm")
    lb.add_argument("maps", type=Path)
    lb.add_argument("boxes", type=Path)
    lb.add_argument("out", type=Path)
    lb.add_argument("--shift", type=float, required=True)
    lb.add_argument("--stride", type=int, required=True)
    lb.add_argument("--scroll", default="PHerc0125")
    lb.add_argument("--suffix", default="__reader_v3_reverse.tif")
    a = p.parse_args(argv)

    if a.cmd == "check":
        res = check(a.render, a.final, a.ct, bool(a.flip), tuple(a.patch))
        a.out.write_text(json.dumps(res, indent=1))
        print(json.dumps(res["best"]))
        return 0
    if a.cmd == "points":
        import zarr

        n_layers = zarr.open_array(str(a.render / "0"), mode="r").shape[0]
        xyz, valid, scale = load_tifxyz(a.final)
        rows, cols = patch_grid(*a.patch)
        base = -1.0 if a.flip else 1.0
        pts = np.concatenate(
            [
                layer_points(
                    xyz, valid, scale, rows, cols, n_layers, sh, base * sg
                ).reshape(-1, 3)
                for sh, sg in CANDIDATES
            ]
        )
        pts = pts[np.isfinite(pts).all(-1)][:, ::-1]
        np.save(a.out, pts.astype(np.float32))
        print(len(pts), "points")
        return 0
    if a.cmd == "boxes":
        nodes = trusted_nodes(a.work, a.arm)
        boxes = choose_boxes(nodes, a.side, a.z_centre, a.count, a.seed, a.min_points)
        a.out.write_text(json.dumps(boxes, indent=1))
        print(json.dumps(boxes))
        return 0
    boxes = json.loads(a.boxes.read_text())
    fl = flips(a.work, a.arm)
    all_zyx, all_ink, all_box, per = [], [], [], {}
    for n in winding_names(a.work, a.arm):
        mp = a.maps / f"{n}{a.suffix}"
        if not mp.is_file():
            continue
        xyz, valid, scale = load_tifxyz(a.work / f"final_{a.arm}" / f"{n}.tifxyz")
        mask = trust_mask(a.work, a.arm, n)
        if mask is None or mask.shape != valid.shape:
            continue
        zyx, ink, box = lift_winding(
            xyz, valid, scale, mask, read_map(mp), fl[n], a.shift, a.stride, boxes
        )
        if len(ink):
            all_zyx.append(zyx)
            all_ink.append(ink)
            all_box.append(box)
            per[n] = int(len(ink))
    zyx = np.concatenate(all_zyx)
    ink = np.concatenate(all_ink)
    box = np.concatenate(all_box)
    write_parquet(a.out, zyx, ink, box, a.scroll)
    summary = {
        "points": int(len(ink)),
        "per_winding": per,
        "per_box": np.bincount(box, minlength=len(boxes)).tolist(),
        "ink_ge_0.5": round(float((ink >= 0.5).mean()), 4),
        "ink_mean": round(float(ink.mean()), 4),
    }
    a.out.with_suffix(".json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: v for k, v in summary.items() if k != "per_winding"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
