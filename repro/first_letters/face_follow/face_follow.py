"""Move a fitted winding onto the papyrus's inner edge in the CT, as one continuous surface.

A spiral fit's winding runs a few voxels off the sheet it stands for. In the CT the inner (written) face of a sheet is
an edge: going outward from the scroll's axis, air turns to papyrus. This follows that edge near the winding. Finding
152 measured that a tracer free to choose its own edges jumps to the next sheet, so here every node of the winding may
move at most REACH voxels along its normal and neighbours may differ by at most STEP_MAX, and the surface is the exact
minimum of the summed cost under those limits (a minimum cut), not a greedy walk.

    sample  OUT.npz WINDING_TIFXYZ --umbilicus JSON --ct-url URL --ct-shape Z Y X --ct-cache DIR --z BEGIN END
            the CT along the winding's outward normals, on nodes about 8 voxels apart, lightly smoothed in the plane
    cuts    OUT.json PROFILES.npz...
            the brightness that splits air from papyrus in these profiles (Otsu), the scan's own AIR and PAPYRUS
    follow  OUT.npz PROFILES.npz --air N --papyrus N [--inner | --outer] [--start N]
            the surface; needs PyMaxflow and numpy only
    export  OUT_DIR SURFACE.npz
            the surface as a tifxyz for villa's lasagna flattening, 3 x 3 node mean
    offset  OUT.json --pair SURFACE.npz SNAPPED_TIFXYZ ...
            how far outward the sheet of villa's surface prediction (our snapped winding) lies from the surface: a
            reader matched to one sees the other's ink that many layers off

No ink map, surface prediction or answer key is read by any step.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent

REACH = 16  # voxels a node may move along its normal, either way
MARGIN = 10  # voxels sampled past REACH, so that a start moved by up to 8 (a control) stays inside
STEP_MAX = 4  # largest height difference between neighbouring nodes, voxels
SMOOTH = 0.3  # cost of each voxel of height difference between neighbours
PULL = 0.05  # cost of each voxel of distance from the fitted winding
CAP = 4.0  # an edge further than this costs no more
FAR = 8  # edge distances are measured up to this
FINE = 4.0  # node spacing the winding is refined to for its normals; every second node is used
EXPORT_SPACING = 8
NEAR_SHEET = 6.0  # voxels: two surfaces nearer than this along the normal are taken to be on one sheet
AIR, PAPYRUS = 92, 100  # finding 156's, for PHerc. 0358's scan
HEIGHTS = np.arange(-REACH, REACH + 1)
DEPTHS = np.arange(-REACH - MARGIN, REACH + MARGIN + 1)
# in-plane smoothing: a Gaussian of 1.5 voxels on the 21 offsets within sqrt(5) voxels
DISC = [(i, j, float(np.exp(-(i * i + j * j) / 4.5)))
        for i in range(-2, 3) for j in range(-2, 3) if i * i + j * j <= 5]  # fmt: skip


# ---- sample ---------------------------------------------------------------------------------------------------------


def axis_of(umbilicus: Path) -> np.ndarray:
    """The scroll's axis as rows of z, x, y in z order."""
    points = json.loads(Path(umbilicus).read_text())["control_points"]
    a = np.array([[p["z"], p["x"], p["y"]] for p in points], float)
    return a[a[:, 0].argsort()]


def refine(
    xyz: np.ndarray, valid: np.ndarray, axis: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The winding on nodes FINE voxels apart (bilinear), its unit normals pointing away from the axis, and the nodes
    that have both. Every second node is what the other steps use."""
    from scipy.ndimage import map_coordinates

    sys.path.insert(0, str(HERE.parent / "pherc343" / "mesh_step"))
    import mesh_step_analysis as analysis

    x = np.where(valid[..., None], xyz, np.nan)
    per = [
        max(
            1,
            round(
                float(np.nanmedian(np.linalg.norm(np.diff(x, axis=a), axis=-1))) / FINE
            ),
        )
        for a in (0, 1)
    ]
    rows, cols = np.meshgrid(
        *(np.arange(0, x.shape[a] - 1 + 1e-9, 1 / per[a]) for a in (0, 1)),
        indexing="ij",
    )
    g = np.stack(
        [map_coordinates(x[..., i], [rows, cols], order=1) for i in range(3)], -1
    )
    ok = np.isfinite(g).all(-1)
    g = np.where(ok[..., None], g, 0.0)
    normal, has = analysis.grid_normals(g, ok)
    ok &= has
    normal = np.where(ok[..., None], normal, 0.0)
    centre = np.stack(
        [np.interp(g[..., 2], axis[:, 0], axis[:, i]) for i in (1, 2)], -1
    )
    inward = ((g[..., :2] - centre) * normal[..., :2]).sum(-1) < 0
    normal[inward] *= -1
    return g, normal, ok


def in_plane(normal: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    e = np.cross(normal, [0.0, 0.0, 1.0])
    e /= np.maximum(np.linalg.norm(e, axis=-1, keepdims=True), 1e-6)
    return e, np.cross(normal, e)


class CT:
    """Level 0 of a published scan, uncompressed 128-voxel chunks, fetched once each and kept in a folder."""

    def __init__(self, url: str, shape: tuple[int, int, int], cache: Path):
        sys.path.insert(0, str(HERE.parent / "pherc0358_winner"))
        import atlas_grow

        self.side = atlas_grow.CHUNK
        self.chunks = atlas_grow.Chunks(cache, shape=shape, url=url, keep=8)
        self.shape = shape

    def keys(self, points: np.ndarray, pad: int = 1) -> list[tuple[int, int, int]]:
        """The chunks that points (x, y, z) and their bilinear neighbours touch."""
        zyx = np.floor(points[..., ::-1].reshape(-1, 3)).astype(np.int64)
        base = (
            1 << 20
        )  # chunk numbers, shifted to stay positive, packed into one integer a point
        found = set()
        for d in ((a, b, c) for a in (0, pad) for b in (0, pad) for c in (0, pad)):
            k = (zyx + d) // self.side + base // 2
            found |= set(
                np.unique((k[:, 0] * base + k[:, 1]) * base + k[:, 2]).tolist()
            )
        last = [(s - 1) // self.side for s in self.shape]
        keys = (
            (
                v // base // base - base // 2,
                v // base % base - base // 2,
                v % base - base // 2,
            )
            for v in found
        )
        return sorted(
            k for k in keys if all(0 <= v <= m for v, m in zip(k, last, strict=True))
        )

    def block(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The box around the points and its corner (z, y, x); chunks no point touches stay zero and are not fetched."""
        keys = self.keys(points)
        lo = np.min(keys, axis=0) * self.side
        hi = (np.max(keys, axis=0) + 1) * self.side
        out = np.zeros(hi - lo, np.uint8)
        with ThreadPoolExecutor(24) as pool:
            for key, data in zip(keys, pool.map(self.chunks.raw, keys), strict=True):
                if data:
                    at = np.array(key) * self.side - lo
                    out[tuple(slice(a, a + self.side) for a in at)] = np.frombuffer(data, np.uint8).reshape((self.side,) * 3)  # fmt: skip
        return out, lo


def profiles(g: np.ndarray, normal: np.ndarray, ct, batch: int = 20000) -> np.ndarray:
    """Smoothed CT at DEPTHS along each node's normal. g, normal: (n, 3)."""
    from scipy.ndimage import map_coordinates

    out = np.empty((len(g), len(DEPTHS)), np.float32)
    total = sum(w for *_, w in DISC)
    reach = DEPTHS[None, :, None]
    for s in range(0, len(g), batch):
        q = slice(s, s + batch)
        e, f = in_plane(normal[q])
        line = g[q][:, None] + reach * normal[q][:, None]
        lateral = np.concatenate(
            [
                line + a * e[:, None] + b * f[:, None]
                for a in (-2, 0, 2)
                for b in (-2, 0, 2)
            ]
        )
        vol, lo = ct.block(lateral)
        acc = np.zeros(line.shape[:2], np.float64)
        for i, j, w in DISC:
            p = (line + i * e[:, None] + j * f[:, None])[..., ::-1] - lo
            acc += w * map_coordinates(vol, p.reshape(-1, 3).T, order=1, output=np.float32, cval=0).reshape(line.shape[:2])  # fmt: skip
        out[q] = acc / total
    return out


def sample_cmd(args: argparse.Namespace) -> dict:
    sys.path.insert(0, str(HERE.parent / "pherc343" / "mesh_step"))
    import mesh_step_analysis as analysis

    xyz, valid = analysis.load_tifxyz(args.winding)
    g, normal, ok = (a[::2, ::2] for a in refine(xyz, valid, axis_of(args.umbilicus)))
    ok = ok & (g[..., 2] >= args.z[0]) & (g[..., 2] < args.z[1])
    order = np.argwhere(ok)
    order = order[
        np.argsort(g[ok][:, 2] // 128, kind="stable")
    ]  # slab by slab, so that a block stays small
    at = (order[:, 0], order[:, 1])
    ct = CT(args.ct_url, tuple(args.ct_shape), args.ct_cache)
    prof = np.full((*ok.shape, len(DEPTHS)), np.nan, np.float32)
    prof[at] = profiles(g[at], normal[at], ct, args.batch)
    np.savez(args.out, xyz=g.astype(np.float32), normal=normal.astype(np.float32), ok=ok, prof=prof.astype(np.float16))  # fmt: skip
    return {
        "nodes": int(ok.sum()),
        "grid": list(ok.shape),
        "chunks_fetched": ct.chunks.fetched,
    }


# ---- cuts -----------------------------------------------------------------------------------------------------------


def otsu(counts: np.ndarray) -> int:
    """The last grey level of the darker class (Otsu 1979): the split with the largest between-class variance."""
    levels = np.arange(len(counts))
    share = np.cumsum(counts) / counts.sum()
    mean = np.cumsum(counts * levels) / counts.sum()
    between = (mean[-1] * share - mean) ** 2 / np.maximum(share * (1 - share), 1e-12)
    return int(between.argmax())


def cuts_cmd(args: argparse.Namespace) -> dict:
    """AIR is the first level above Otsu's darker class over all the profiles; PAPYRUS keeps finding 156's gap above it."""
    pooled = np.zeros(256)
    each = {}
    for path in args.profiles:
        z = np.load(path, allow_pickle=False)
        v = z["prof"][z["ok"]].astype(np.float32).ravel()
        counts = np.bincount(
            np.clip(v[np.isfinite(v)], 0, 255).astype(int), minlength=256
        )
        each[Path(path).stem] = otsu(counts) + 1
        pooled += counts
    air = otsu(pooled) + 1
    c = np.cumsum(pooled) / pooled.sum()
    return {"air": air, "papyrus": air + PAPYRUS - AIR, "each": each,
            "percentiles": {str(q): int(np.searchsorted(c, q / 100)) for q in (5, 25, 50, 75, 95)},
            "share_below_air": round(float(c[air - 1]), 4)}  # fmt: skip


# ---- follow ---------------------------------------------------------------------------------------------------------


def edges(prof: np.ndarray, air: float, papyrus: float) -> np.ndarray:
    """Where the last axis crosses up through `papyrus`, with air two samples before the crossing."""
    out = np.zeros(prof.shape, bool)
    up = (prof[..., 1:] >= papyrus) & (prof[..., :-1] < papyrus)
    out[..., 2:] = up[..., 1:] & (prof[..., :-2] < air)
    return out


def distance_to(marks: np.ndarray) -> np.ndarray:
    """Samples along the last axis to the nearest mark, FAR where none is nearer."""
    dist = np.full(marks.shape, float(FAR), np.float32)
    n = marks.shape[-1]
    for s in range(-FAR, FAR + 1):
        moved = np.zeros_like(marks)
        if s >= 0:
            moved[..., s:] = marks[..., : n - s]
        else:
            moved[..., :s] = marks[..., -s:]
        dist = np.where(moved, np.minimum(dist, abs(s)), dist)
    return dist


def costs(prof: np.ndarray, air: float, papyrus: float, inner: bool = True, start: int = 0) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """The cost of each height at each node, and the distance to the nearest edge there. `inner` is the face an outward
    walk meets first; the other face is the same walk taken inward. `start` moves the winding outward first (a control)."""
    p = prof[..., MARGIN + start : MARGIN + start + len(HEIGHTS)]
    found = (
        edges(p, air, papyrus)
        if inner
        else edges(p[..., ::-1], air, papyrus)[..., ::-1]
    )
    dist = distance_to(found)
    return np.minimum(dist, CAP) + PULL * np.abs(HEIGHTS), dist


def graph(cost: np.ndarray, step_max: int = STEP_MAX, smooth: float = SMOOTH) -> dict:
    """The cut problem whose minimum is the surface: min over heights h of sum cost(h) + smooth * sum |h_i - h_j|, with
    |h_i - h_j| <= step_max between grid neighbours (Ishikawa's graph).

    Node (i, k), k = 0..H, lies on the source side exactly when h_i >= k (k = 0 always, k = H never). Returned arcs are
    (from, to, capacity, reverse capacity); INF arcs forbid a cut.
    """
    rows, cols, heights = cost.shape
    inf = 1e6
    ids = np.arange(rows * cols * (heights + 1)).reshape(rows, cols, heights + 1)
    a, b = ids[..., :-1].ravel(), ids[..., 1:].ravel()
    arcs = [(a, b, (cost + 1e-3).ravel().astype(np.float64), np.full(a.size, inf))]
    for one, two in ((ids[:-1], ids[1:]), (ids[:, :-1], ids[:, 1:])):
        for u, v in ((one, two), (two, one)):
            s, t = u[..., step_max:].ravel(), v[..., : heights + 1 - step_max].ravel()
            arcs.append(
                (s, t, np.full(s.size, inf), np.zeros(s.size))
            )  # h_u >= k needs h_v >= k - step_max
            s, t = u.ravel(), v.ravel()
            arcs.append((s, t, np.full(s.size, smooth), np.zeros(s.size)))
    return {"shape": ids.shape, "source": ids[..., 0].ravel(), "sink": ids[..., heights].ravel(), "inf": inf, "arcs": arcs}  # fmt: skip


def surface(
    cost: np.ndarray, step_max: int = STEP_MAX, smooth: float = SMOOTH
) -> np.ndarray:
    """The index into HEIGHTS at each node (PyMaxflow; Boykov and Kolmogorov 2004)."""
    import maxflow

    p = graph(cost, step_max, smooth)
    g = maxflow.GraphFloat()
    g.add_grid_nodes(p["shape"])
    zero = np.zeros(p["source"].size)
    g.add_grid_tedges(p["source"], zero + p["inf"], zero)
    g.add_grid_tedges(p["sink"], zero, zero + p["inf"])
    for arc in p["arcs"]:
        g.add_edges(*arc)
    g.maxflow()
    ids = np.arange(int(np.prod(p["shape"]))).reshape(p["shape"])
    return (~g.get_grid_segments(ids)).sum(-1) - 1


def follow(
    z: dict, air: float, papyrus: float, inner: bool = True, start: int = 0
) -> dict:
    ok = z["ok"]
    r, c = np.where(ok)
    box = (slice(r.min(), r.max() + 1), slice(c.min(), c.max() + 1))
    ok = ok[box]
    cost, dist = costs(
        np.nan_to_num(z["prof"][box].astype(np.float32)), air, papyrus, inner, start
    )
    cost = np.where(
        ok[..., None], cost, 0.0
    )  # a node with no CT costs nothing and only joins its neighbours
    k = surface(cost)
    height = HEIGHTS[k] + start
    on = np.take_along_axis(dist, k[..., None], -1)[..., 0] <= 1
    xyz = z["xyz"][box].astype(float) + height[..., None] * z["normal"][box].astype(
        float
    )
    steps = [int(np.abs(np.diff(height, axis=a))[ok[1:] & ok[:-1] if a == 0 else ok[:, 1:] & ok[:, :-1]].max(initial=0)) for a in (0, 1)]  # fmt: skip
    return {"xyz": xyz, "ok": ok, "height": height, "normal": z["normal"][box],
            "report": {"nodes": int(ok.sum()), "on_an_edge": round(float(on[ok].mean()), 4),
                       "median_move": float(np.median(np.abs(height[ok]))), "signed_median_move": float(np.median(height[ok])),
                       "at_the_limit": round(float((np.abs(HEIGHTS[k][ok]) == REACH).mean()), 4), "largest_step": max(steps)}}  # fmt: skip


def follow_cmd(args: argparse.Namespace) -> dict:
    z = dict(np.load(args.profiles, allow_pickle=False))
    t0 = time.time()
    s = follow(z, args.air, args.papyrus, inner=not args.outer, start=args.start)
    np.savez(args.out, xyz=s["xyz"], ok=s["ok"], height=s["height"], normal=s["normal"])
    return {"air": args.air, "papyrus": args.papyrus, "face": "outer" if args.outer else "inner", "start": args.start,
            **s["report"], "seconds": round(time.time() - t0)}  # fmt: skip


# ---- export ---------------------------------------------------------------------------------------------------------


def export_grid(xyz: np.ndarray, ok: np.ndarray) -> np.ndarray:
    """The 3 x 3 node mean where all nine nodes exist, -1 elsewhere."""
    from scipy.ndimage import uniform_filter

    share = uniform_filter(ok.astype(float), 3)
    mean = np.stack(
        [uniform_filter(np.where(ok, xyz[..., i], 0.0), 3) for i in range(3)], -1
    )
    out = mean / np.maximum(share, 1e-9)[..., None]
    out[~(share > 0.99)] = -1
    return out


def export_cmd(args: argparse.Namespace) -> dict:
    import tifffile

    z = np.load(args.surface, allow_pickle=False)
    x = export_grid(z["xyz"], z["ok"])
    args.out.mkdir(parents=True)
    for i, axis in enumerate("xyz"):
        tifffile.imwrite(args.out / f"{axis}.tif", x[..., i].astype(np.float32))
    kept = x[x[..., 2] > 0]
    name = args.out.name
    (args.out / "meta.json").write_text(json.dumps({
        "uuid": name, "name": name, "type": "seg", "format": "tifxyz", "scale": [1 / EXPORT_SPACING] * 2,
        "bbox": [kept.min(0).tolist(), kept.max(0).tolist()]}))  # fmt: skip
    return {"nodes": len(kept), "grid": list(x.shape[:2])}


# ---- offset ---------------------------------------------------------------------------------------------------------


def outward_to(xyz: np.ndarray, normal: np.ndarray, other: np.ndarray) -> np.ndarray:
    """For each point, how far along its outward normal the nearest of `other` lies; NaN where that is past NEAR_SHEET
    along it or more than 4 voxels to the side (another sheet, or none)."""
    from scipy.spatial import cKDTree

    step = other[cKDTree(other).query(xyz)[1]] - xyz
    along = (step * normal).sum(-1)
    aside = np.sqrt(np.maximum((step**2).sum(-1) - along**2, 0))
    return np.where((np.abs(along) <= NEAR_SHEET) & (aside <= 4), along, np.nan)


def offset_cmd(args: argparse.Namespace) -> dict:
    sys.path.insert(0, str(HERE.parent / "pherc343" / "mesh_step"))
    import mesh_step_analysis as analysis

    each, pooled = {}, []
    for surface_file, snapped in args.pair:
        z = np.load(surface_file, allow_pickle=False)
        points, ok = analysis.lattice_points(*analysis.load_tifxyz(snapped))
        d = outward_to(
            z["xyz"][z["ok"]], z["normal"][z["ok"]].astype(float), points[ok]
        )
        pooled.append(d)
        each[Path(surface_file).stem] = {"median": round(float(np.nanmedian(d)), 2), "same_sheet": round(float(np.isfinite(d).mean()), 4)}  # fmt: skip
    d = np.concatenate(pooled)
    q = np.nanpercentile(d, [25, 50, 75])
    return {"each": each, "median": round(float(q[1]), 2), "quartiles": [round(float(q[0]), 2), round(float(q[2]), 2)],
            "same_sheet": round(float(np.isfinite(d).mean()), 4), "layers": int(np.round(q[1]))}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("sample")
    s.add_argument("out", type=Path)
    s.add_argument("winding", type=Path)
    s.add_argument("--umbilicus", type=Path, required=True)
    s.add_argument("--ct-url", required=True)
    s.add_argument("--ct-shape", type=int, nargs=3, required=True)
    s.add_argument("--ct-cache", type=Path, required=True)
    s.add_argument("--z", type=float, nargs=2, required=True)
    s.add_argument("--batch", type=int, default=4000)
    c = sub.add_parser("cuts")
    c.add_argument("out", type=Path)
    c.add_argument("profiles", type=Path, nargs="+")
    f = sub.add_parser("follow")
    f.add_argument("out", type=Path)
    f.add_argument("profiles", type=Path)
    f.add_argument("--air", type=float, required=True)
    f.add_argument("--papyrus", type=float, required=True)
    f.add_argument(
        "--outer", action="store_true", help="the other face of the sheet (a control)"
    )
    f.add_argument("--start", type=int, default=0, help="move the winding outward first, at most 8 either way (a control)")  # fmt: skip
    e = sub.add_parser("export")
    e.add_argument("out", type=Path)
    e.add_argument("surface", type=Path)
    o = sub.add_parser("offset")
    o.add_argument("out", type=Path)
    o.add_argument(
        "--pair",
        nargs=2,
        action="append",
        required=True,
        metavar=("SURFACE", "SNAPPED"),
    )
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists: a step is run once", file=sys.stderr)
        return 2
    if args.command == "follow" and abs(args.start) > MARGIN - 2:
        ap.error("--start is at most 8 either way")
    result = {
        "sample": sample_cmd,
        "cuts": cuts_cmd,
        "follow": follow_cmd,
        "export": export_cmd,
        "offset": offset_cmd,
    }[args.command](args)
    if args.command in ("cuts", "offset"):
        args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
