"""Where a finer scan's ink map belongs on the coarse canvas.

villa carries each surface to its finer scans by a regrid that puts node j at (j + 0.5) / k - 0.5 of the first mesh, where
a grid of points would have j / k (villa issue #2243, evilaliv3). A map read on the finer rendering and merely resized to
the coarse canvas therefore lies 10 (1 - 1/k) pixels too far down and to the right: 7.2 to 7.6 on the 57 surfaces used
here. Both meshes are published, so the displacement can be solved from them, surface by surface. A flat sheet or a true
cylinder would not show it (sliding along it is a turn), so `fit` also says how far the meshes miss with none, and `check`
looks at the CT itself.

    place_label.py fit   DATA [SEGMENT ...]     fine node = k x coarse node + b, by rows and by columns -> placed/fit.json
    place_label.py make  DATA [SEGMENT ...]     labels as `more_surfaces.py label` and `training_data.py label` make them,
                                                with the map where it belongs -> labels_placed/SEGMENT.npz
    place_label.py check DATA OUT.json [SEGMENT ...]   the finer CT against the coarse CT, in windows: what is still left
    place_label.py root  DATA ROOT              a data folder whose labels are the placed ones and whose other inputs are
                                                DATA's, so that every program of findings 158 to 161 runs on it unchanged
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

NODE = 20  # pixels a node, in both renderings
FIRST_SURFACES = ("PHerc0009B", "PHerc0343P")
COARSE = {"PHerc0009B": ("20250521125136", 8.64), "PHerc0343P": ("20250521134555", 8.64),
          "PHerc0139": ("20250728140407", 9.362), "PHerc0814": ("20250804134230", 9.362)}  # fmt: skip
WINDOW, REACH, DEEP, SHOWN = 512, 16, 4, 0.5


def every(data: Path) -> list[dict]:
    """Every surface with a label: its scroll, its name here and in the bucket, and its finer map."""
    from compare import published
    from more_surfaces import listed

    out = []
    for scroll in FIRST_SURFACES:
        for folder in sorted((data / "published" / scroll / "segments").iterdir()):
            fine = published(folder / "ink-detection").get("fine")
            if fine is not None:
                out.append({"scroll": scroll, "segment": folder.name, "name": folder.name, "map": fine, "map_name": fine.name})  # fmt: skip
    for r in listed(data):
        out.append({"scroll": r["scroll"], "segment": r["segment"], "name": r["name"], "map": data / "fine" / f"{r['segment']}.tif", "map_name": r["fine"].split("/")[-1]})  # fmt: skip
    return out


def scan_of(map_name: str) -> tuple[str, str]:
    """(volume, voxel size) of the scan a published ink map was read on."""
    m = re.search(r"-(\d\.\d+)um-.*-volume-(\d{14})-", map_name)
    if m is None:
        raise SystemExit(f"no scan in the name {map_name}")
    return m[2], m[1]


def nodes(data: Path, row: dict, which: str) -> np.ndarray:
    """A published mesh as (rows, columns, zyx), kept beside the data. Not the later `-t2` meshes: the maps are older."""
    import tifffile
    from ct_store import OPEN_DATA, fetch

    volume, um = scan_of(row["map_name"]) if which == "fine" else (COARSE[row["scroll"]][0], f"{COARSE[row['scroll']][1]:g}")  # fmt: skip
    folder, name = data / "placed" / "meshes" / row["segment"] / which, f"{row['name'][:14]}-on-{volume}-{um}um.tifxyz"  # fmt: skip
    for axis in "zyx":
        if not (folder / f"{axis}.tif").exists():
            folder.mkdir(parents=True, exist_ok=True)
            body = fetch(f"{OPEN_DATA}/{row['scroll']}/segments/{row['name']}/mesh/{name}/{axis}.tif")  # fmt: skip
            if body is None:
                raise SystemExit(f"{row['segment']}: no mesh {name}")
            (folder / f"{axis}.tif").write_bytes(body)
    return np.stack([tifffile.imread(folder / f"{a}.tif").astype(np.float64) for a in "zyx"], -1)  # fmt: skip


def between(mesh: np.ndarray, r: np.ndarray, c: np.ndarray) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """Points of a mesh between its nodes, and whether all four neighbours exist."""
    i, j = (np.clip(np.floor(v).astype(int), 0, n - 2) for v, n in ((r, mesh.shape[0]), (c, mesh.shape[1])))  # fmt: skip
    f, g = (r - i)[:, None], (c - j)[:, None]
    four = [mesh[i, j], mesh[i, j + 1], mesh[i + 1, j], mesh[i + 1, j + 1]]
    inside = (r >= 0) & (c >= 0) & (r <= mesh.shape[0] - 1) & (c <= mesh.shape[1] - 1)
    at = (1 - f) * ((1 - g) * four[0] + g * four[1]) + f * ((1 - g) * four[2] + g * four[3])  # fmt: skip
    return at, inside & np.logical_and.reduce([(p > 0).all(-1) for p in four])


def fit(coarse: np.ndarray, fine: np.ndarray, most: int = 6000) -> dict:
    """k and b, by rows and columns, for which the finer mesh is an affine image of the coarse one."""
    from scipy.optimize import minimize

    r, c = np.nonzero((coarse > 0).all(-1))
    pick = np.random.default_rng(0).permutation(len(r))[:most]
    r, c = r[pick], c[pick]
    want = coarse[r, c]

    def miss(t: np.ndarray) -> np.ndarray | None:
        at, ok = between(fine, t[0] * r + t[1], t[2] * c + t[3])
        if ok.sum() < min(200, len(r) // 2):
            return None
        known = np.column_stack([at[ok], np.ones(int(ok.sum()))])
        affine, *_ = np.linalg.lstsq(known, want[ok], rcond=None)
        return np.linalg.norm(known @ affine - want[ok], axis=1)

    def cost(t: np.ndarray) -> float:
        d = miss(t)
        return 1e9 if d is None else float((np.minimum(d, 5) ** 2).mean())

    def solve(first: np.ndarray, steps: list[float], free: Callable[[np.ndarray], np.ndarray]) -> np.ndarray:  # fmt: skip
        corners = first + np.vstack([np.zeros(len(first)), np.diag(steps)])
        got = minimize(lambda t: cost(free(t)), first, method="Nelder-Mead", options={"xatol": 1e-6, "fatol": 1e-10, "maxiter": 4000, "initial_simplex": corners})  # fmt: skip
        return free(got.x)

    size = np.array([fine.shape[a] / coarse.shape[a] for a in (0, 1)])
    starts = [np.array([size[0], (size[0] - 1) * part, size[1], (size[1] - 1) * part]) for part in (0.0, 0.5)]  # fmt: skip
    best = min((solve(t, [2e-3, 0.5, 2e-3, 0.5], lambda t: t) for t in starts), key=cost)  # fmt: skip
    none = solve(size, [2e-3, 2e-3], lambda t: np.array([t[0], 0.0, t[1], 0.0]))
    left, undisplaced = miss(best), miss(none)
    if left is None or undisplaced is None:
        raise SystemExit("the two meshes do not overlap")
    k, b = [float(best[0]), float(best[2])], [float(best[1]), float(best[3])]
    return {"k": np.round(k, 6).tolist(), "b": np.round(b, 5).tolist(), "displaced_pixels": [round(NODE * v / w, 3) for v, w in zip(b, k, strict=True)],
            "miss_voxels": {"median": round(float(np.median(left)), 4), "p95": round(float(np.percentile(left, 95)), 4), "median_if_not_displaced": round(float(np.median(undisplaced)), 4)},
            "fine_nodes": list(fine.shape[:2]), "coarse_nodes": list(coarse.shape[:2])}  # fmt: skip


def areas(coarse: int, fine: int, k: float, b: float):  # type: ignore[no-untyped-def]
    """The share of each of `fine` pixels in each of `coarse` pixels: pixel p covers k p + 20 b to k (p + 1) + 20 b."""
    from scipy.sparse import csr_matrix

    edges = k * np.arange(coarse + 1) + NODE * b
    rows, cols, shares = [], [], []
    for p in range(coarse):
        low, high = max(edges[p], 0.0), min(edges[p + 1], float(fine))
        if high <= low:
            continue
        q = np.arange(int(low), min(int(np.ceil(high)), fine))
        rows.append(np.full(len(q), p))
        cols.append(q)
        shares.append((np.minimum(q + 1, high) - np.maximum(q, low)) / k)
    if not rows:
        return csr_matrix((coarse, fine), dtype=np.float32)
    return csr_matrix((np.concatenate(shares).astype(np.float32), (np.concatenate(rows), np.concatenate(cols))), shape=(coarse, fine))  # fmt: skip


def carried(fine: np.ndarray, canvas: tuple[int, int], where: dict) -> tuple[np.ndarray, np.ndarray]:  # fmt: skip
    """The finer map on the coarse canvas, and how much of each pixel it covers."""
    down, across = (areas(canvas[a], fine.shape[a], where["k"][a], where["b"][a]) for a in (0, 1))  # fmt: skip
    across, ink, there = across.T.tocsr(), np.zeros(canvas, np.float32), np.zeros(canvas, np.float32)  # fmt: skip
    for p in range(0, canvas[0], 256):
        part = down[p : p + 256]
        if part.nnz == 0:
            continue
        low, high = int(part.indices.min()), int(part.indices.max()) + 1
        block = fine[low:high]
        ink[p : p + 256] = (part[:, low:high] @ block.astype(np.float32)) @ across
        there[p : p + 256] = (part[:, low:high] @ (block > 0).astype(np.float32)) @ across  # fmt: skip
    return ink, there


def on_surface(s) -> tuple[np.ndarray, np.ndarray]:  # type: ignore[no-untyped-def]
    """Each cell's height in the scan, and whether the surface exists all over it.

    As `s.points` says for every pixel, from few of them. A cell lies between the same four nodes throughout, and the
    nearest node, whose normal must exist, changes at most once along each of its sides: its corners meet every case.
    """
    from training_data import CELL

    if s.step % CELL:
        raise SystemExit(
            f"a cell of {CELL} pixels crosses nodes that are {s.step} apart"
        )
    h, w = s.canvas[0] // CELL, s.canvas[1] // CELL
    rows, cols = s.valid.shape
    u, v = ((CELL * np.arange(n) + CELL // 2 + 0.5) / s.step for n in (h, w))
    i, j = np.minimum(u.astype(int), rows - 2), np.minimum(v.astype(int), cols - 2)
    f, g = np.minimum(u - i, 1.0)[:, None], np.minimum(v - j, 1.0)[None]
    n = s.nodes[..., 0]
    a, b, c, d = np.ix_(i, j), np.ix_(i, j + 1), np.ix_(i + 1, j), np.ix_(i + 1, j + 1)
    z = (1 - f) * (1 - g) * n[a] + (1 - f) * g * n[b] + f * (1 - g) * n[c] + f * g * n[d]  # fmt: skip
    on = s.valid[a] & s.valid[b] & s.valid[c] & s.valid[d]
    there = np.isfinite(s.normals[..., 0])
    for p in (0, CELL - 1):
        for q in (0, CELL - 1):
            r = np.minimum(np.rint((CELL * np.arange(h) + p + 0.5) / s.step).astype(int), rows - 1)  # fmt: skip
            t = np.minimum(np.rint((CELL * np.arange(w) + q + 0.5) / s.step).astype(int), cols - 1)  # fmt: skip
            on &= there[np.ix_(r, t)]
    return z.astype(np.float32), on


def make(data: Path, row: dict, where: dict) -> dict:
    import tifffile
    from more_surfaces import moved_surface
    from surface import Surface
    from training_data import CELL, usable_cells

    out = data / "labels_placed" / f"{row['segment']}.npz"
    if out.exists():
        return {"already": row["segment"]}
    if row["scroll"] in FIRST_SURFACES:
        s = Surface(next((data / "published" / row["scroll"] / "segments" / row["name"] / "mesh").glob("*-8.64um.tifxyz")))  # fmt: skip
    else:
        s = moved_surface(data, row["scroll"], row["segment"])
    fine = tifffile.imread(row["map"])
    if list(fine.shape) != [n * NODE for n in where["fine_nodes"]] or list(s.canvas) != [n * NODE for n in where["coarse_nodes"]]:  # fmt: skip
        raise SystemExit(f"{row['segment']}: the map or the canvas is not that of the mesh")  # fmt: skip
    ink, there = carried(fine, s.canvas, where)
    z, on = on_surface(s)
    h, w = z.shape
    use = usable_cells(there[: h * CELL, : w * CELL].reshape(h, CELL, w, CELL).mean((1, 3)), on)  # fmt: skip
    out.parent.mkdir(exist_ok=True)
    part = out.with_name(out.name + ".part.npz")
    np.savez_compressed(part, ink=np.rint(ink).astype(np.uint8), use=use, z=z)
    part.rename(out)
    return {"segment": row["segment"], "usable_cells": int(use.sum())}


def flat(image: np.ndarray) -> np.ndarray:
    import cv2

    image = image.astype(np.float32)
    return image - cv2.GaussianBlur(image, (0, 0), 12)


def slip(still: np.ndarray, moved: np.ndarray) -> tuple[list[float], float]:
    """How far `moved` must go, in rows and columns, to lie on `still`, to a part of a pixel, and their correlation there."""
    import cv2

    got = cv2.matchTemplate(moved, still[REACH:-REACH, REACH:-REACH], cv2.TM_CCOEFF_NORMED)  # fmt: skip
    i, j = (int(v) for v in np.unravel_index(got.argmax(), got.shape))
    out = []
    for at, line in ((i, got[:, j]), (j, got[i])):
        part = 0.0
        if 0 < at < len(line) - 1:
            bend = line[at - 1] - 2 * line[at] + line[at + 1]
            part = float(np.clip(0.5 * (line[at - 1] - line[at + 1]) / bend, -0.5, 0.5)) if bend < 0 else 0.0  # fmt: skip
        out.append(round(REACH - at - part, 2))
    return out, round(float(got[i, j]), 3)


def spread(use: np.ndarray, cell: int, most: int = 6) -> list[tuple[int, int]]:
    """Windows all over the usable part of a surface, by their first pixel."""
    k = WINDOW // cell
    if min(use.shape) < k:
        return []
    total = np.pad(use.astype(np.int64), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    share = (total[k:, k:] - total[:-k, k:] - total[k:, :-k] + total[:-k, :-k]) / k**2
    at = np.argwhere(share[::8, ::8] >= 0.8) * 8
    if len(at) == 0:
        return []
    got = [at[len(at) // 2]]
    while len(got) < most:
        far = np.min([np.abs(at - g).max(1) for g in got], 0)
        if far.max() < k // 2:
            break
        got.append(at[int(far.argmax())])
    return [(int(r) * cell, int(c) * cell) for r, c in got]


def check(data: Path, row: dict, where: dict, pool: ThreadPoolExecutor) -> dict:
    """The finer rendering at a quarter of its pixels, its middle slices only, against the coarse layers."""
    import cv2
    from ct_store import OPEN_DATA, fetch
    from training_data import CELL
    from tune_v5 import stack_of

    volume, um = scan_of(row["map_name"])
    base = f"{OPEN_DATA}/{row['scroll']}/segments/{row['name']}/surface-volumes/{rendering(row['map_name'])}/2"  # fmt: skip
    meta = json.loads(fetch(f"{base}/.zarray") or b"{}")
    deep, side = meta["shape"][0], meta["chunks"][1]
    if meta["compressor"] is not None or meta["chunks"] != [deep, side, side] or abs(meta["shape"][1] * 4 - where["fine_nodes"][0] * NODE) > 4:  # fmt: skip
        raise SystemExit(f"{row['segment']}: unexpected rendering {meta}")
    step = COARSE[row["scroll"]][1] / float(um)
    half = int(np.ceil((DEEP + 1.5) * step))
    first, last = deep // 2 - half, deep // 2 + half + 1
    with np.load(data / "labels_placed" / f"{row['segment']}.npz") as f:
        use = f["use"]
    stack, found = stack_of(data, row["segment"], "old"), []
    for r, c in spread(use, CELL):
        still = flat(stack.cut(r, c, stack.shape[0] // 2 - 10, WINDOW)[9:12].astype(np.float32).mean(0))  # fmt: skip
        at = [(where["k"][a] * (n + np.arange(WINDOW) + 0.5) + NODE * where["b"][a]) / 4 - 0.5 for a, n in ((0, r), (1, c))]  # fmt: skip
        low, high = [max(int(v[0]) // side, 0) for v in at], [int(v[-1] + 1) // side for v in at]  # fmt: skip
        keys = [(i, j) for i in range(low[0], high[0] + 1) for j in range(low[1], high[1] + 1)]  # fmt: skip
        span = f"{first * side * side}-{last * side * side - 1}"
        box = np.zeros((last - first, (high[0] - low[0] + 1) * side, (high[1] - low[1] + 1) * side), np.uint8)  # fmt: skip
        for (i, j), raw in zip(keys, pool.map(fetch, [f"{base}/0/{i}/{j}" for i, j in keys], [span] * len(keys)), strict=True):  # fmt: skip
            if raw:
                box[:, (i - low[0]) * side : (i - low[0] + 1) * side, (j - low[1]) * side : (j - low[1] + 1) * side] = np.frombuffer(raw, np.uint8).reshape(-1, side, side)  # fmt: skip
        rows = np.tile((at[0] - low[0] * side).astype(np.float32)[:, None], (1, WINDOW))
        cols = np.tile((at[1] - low[1] * side).astype(np.float32), (WINDOW, 1))
        tried: list[dict] = []
        for o in range(-DEEP, DEEP + 1):  # the finer surface may lie a little deeper
            mid = half + o * step
            slab = box[round(mid - 1.5 * step) : round(mid + 1.5 * step) + 1].astype(np.float32).mean(0)  # fmt: skip
            go, likeness = slip(still, flat(cv2.remap(slab, cols, rows, cv2.INTER_LINEAR)))  # fmt: skip
            tried.append({"at": [r, c], "left": go, "likeness": likeness, "layers_deeper": o})  # fmt: skip
        found.append(max(tried, key=lambda t: t["likeness"]))
    good = np.array([f["left"] for f in found if f["likeness"] >= SHOWN]).reshape(-1, 2)
    return {"scroll": row["scroll"], "segment": row["segment"], "windows": found, "alike": len(good),
            "left_over_pixels": np.round(np.median(good, 0), 2).tolist() if len(good) else None}  # fmt: skip


KEPT = (
    "align",
    "harmos",
    "layers",
    "maps",
    "models",
    "old_layers",
    "p1447",
    "published",
    "reader_v5",
)


def root(data: Path, out: Path) -> dict:
    """Links to what does not depend on the labels, the placed labels, and finding 158's cells made from them."""
    from compare import READERS, analysis, fine_cells, published

    rows = every(data)
    if missing := [r["segment"] for r in rows if not (data / "labels_placed" / f"{r['segment']}.npz").exists()]:  # fmt: skip
        raise SystemExit(f"not placed yet: {missing}")
    out.mkdir(parents=True)
    for name in KEPT:
        (out / name).symlink_to((data / name).resolve())
    (out / "labels").symlink_to((data / "labels_placed").resolve())
    (out / "cells").mkdir()
    made = 0
    for r in rows:
        if r["scroll"] not in FIRST_SURFACES:
            continue
        with np.load(data / "labels_placed" / f"{r['segment']}.npz") as f:
            ink, use = f["ink"], f["use"]
        kept = out / "cells" / f"{r['segment']}.npz"
        np.savez_compressed(kept, value=analysis.block_mean(ink), there=use, canvas=np.array(ink.shape), name=np.array(r["map_name"]))  # fmt: skip
        files = published(data / "published" / r["scroll"] / "segments" / r["name"] / "ink-detection")  # fmt: skip
        assert set(READERS) & set(files)
        fine_cells(files["fine"], ink.shape, kept)  # finding 158's own reader takes it
        made += 1
    return {"root": out.name, "labels": len(rows), "cells": made}


def rendering(map_name: str) -> str:
    """The name of the layers an ink map was read from."""
    m = re.search(r"-(\d\.\d+um-.*-volume-\d{14})-", map_name)
    if m is None:
        raise SystemExit(f"no rendering in the name {map_name}")
    return f"{m[1]}.zarr"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("what", choices=["fit", "make", "check", "root"])
    ap.add_argument("data", type=Path)
    ap.add_argument("rest", nargs="*", help="check: OUT.json first; root: ROOT; then segments, all of them if none is named")  # fmt: skip
    args = ap.parse_args(argv)
    out = Path(args.rest.pop(0)) if args.what in ("check", "root") else None
    if args.what == "root":
        assert out is not None
        print(json.dumps(root(args.data, out)))
        return 0
    rows = [r for r in every(args.data) if not args.rest or r["segment"] in args.rest]
    kept = args.data / "placed" / "fit.json"
    known = json.loads(kept.read_text()) if kept.exists() else {}
    if args.what == "fit":
        for r in rows:
            if r["segment"] not in known:
                known[r["segment"]] = {"scroll": r["scroll"], **fit(nodes(args.data, r, "coarse"), nodes(args.data, r, "fine"))}  # fmt: skip
                kept.write_text(json.dumps(known, indent=1) + "\n")
                print(json.dumps({"segment": r["segment"], **known[r["segment"]]}), flush=True)  # fmt: skip
        return 0
    if missing := [r["segment"] for r in rows if r["segment"] not in known]:
        raise SystemExit(f"fit these first: {missing}")
    if args.what == "make":
        for r in rows:
            print(json.dumps(make(args.data, r, known[r["segment"]])), flush=True)
        return 0
    assert out is not None
    found = []
    with ThreadPoolExecutor(16) as pool:
        for r in rows:
            found.append(check(args.data, r, known[r["segment"]], pool))
            print(json.dumps({k: v for k, v in found[-1].items() if k != "windows"}), flush=True)  # fmt: skip
    out.write_text(json.dumps(found, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
