"""PHerc. 1447's two windings with human ink labels, drawn from the first reconstruction and from the new one.

Surfaces, labels and 24 published layers: YoussefMoNader/ink-8um-pherc1447-surfaces (CC BY-NC 4.0), windings w058 and
w060. The surfaces are in the first volume's voxels, one mesh node every 4 pixels. Its layers are villa's drawing with
the depth axis turned round, so ours drawn at the same depths must equal them; `draw` checks that.

    labelled.py nodes DATA                     the meshes and layers as .npy (needs imagecodecs: the project environment)
    labelled.py draw DATA old WINDING          31 layers from the first volume, checked against the published ones
    labelled.py measure DATA WINDING OUT.json [--mapping M.json]   where the new volume's layers lie, tile by tile
    labelled.py fit DATA OUT.json A.json B.json     a mapping from measured tiles, each winding held out in turn
    labelled.py draw DATA new WINDING --mapping M.json       31 layers from the new volume, through the mapping
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from align import TILE, believed, measure, spread
from ct_store import OPEN_DATA, Volume
from scipy import interpolate
from surface import LAYERS, Mapping, Surface

WINDINGS = ("w058", "w060")
STEP = 4
PUBLISHED = 24
VOLUMES = {
    "old": "20250521151220-8.640um-1.2m-116keV-masked-fast-q1-c64-v0.3.2.vcd3d.zarr",
    "new": "20261223155235-8.640um-1.2m-116keV-vctomo-pag1000-masked-fast-q1-c64-v0.3.2.vcd3d.zarr",
}
# HARMOS's published matrix for this pair (AndreasHad04/vctomo-align a257f104, MIT), old = M @ new in x, y, z. It only
# starts the measurement: it leaves 0.6 voxels in the median, and the match needs to begin within six.
START = [[1.0000381532087632, -1.3303952622806172e-05, -7.005967255868937e-07, -0.07518863930363295],
         [1.3304320644519835e-05, 1.000010583955263, 1.7656165832384368e-06, -0.1438918404519427],
         [7.029560409171147e-07, -1.7715823484545113e-06, 0.9966483312123514, 78.19674856319216]]  # fmt: skip
BLOCK = 512


def volume(data: Path, which: str) -> Volume:
    return Volume(f"{OPEN_DATA}/PHerc1447/volumes/{VOLUMES[which]}", 0, data / "p1447" / "cache" / which, workers=32, keep=False)  # fmt: skip


def surface_of(data: Path, winding: str) -> Surface:
    return Surface(np.load(data / "p1447" / "nodes" / f"{winding}.npy"), STEP)


def matrix_mapping(old_from_new: list | np.ndarray) -> Mapping:
    m = np.asarray(old_from_new, float)
    back = np.linalg.inv(m[:, :3])
    return lambda p: ((p[..., ::-1] - m[:, 3]) @ back.T)[..., ::-1]


def smooth_mapping(places: np.ndarray, moves: np.ndarray, smoothing: float, near: int) -> Mapping:  # fmt: skip
    """The matrix, plus a smooth field through what it left at the measured places."""
    line = matrix_mapping(START)
    field = interpolate.RBFInterpolator(places, moves, neighbors=min(near, len(places)), smoothing=smoothing, kernel="linear")  # fmt: skip

    def mapping(p: np.ndarray) -> np.ndarray:
        flat = p.reshape(-1, 3)
        # the field bends over hundreds of voxels: every eighth voxel's cell is fine enough, and far quicker
        cell, back = np.unique(np.round(flat / 8).astype(np.int64), axis=0, return_inverse=True)  # fmt: skip
        return line(p) + field(cell * 8.0)[back.reshape(-1)].reshape(p.shape)

    return mapping


def mapping_from(path: Path | None) -> Mapping:
    if path is None:
        return matrix_mapping(START)
    m = json.loads(path.read_text())
    return smooth_mapping(np.array(m["places"]), np.array(m["moves"]), m["smoothing"], m["near"])  # fmt: skip


def nodes_cmd(args: argparse.Namespace) -> None:
    import tifffile

    for kind in ("nodes", "published"):
        (args.data / "p1447" / kind).mkdir(exist_ok=True)
    for w in WINDINGS:
        folder = args.data / "p1447" / "data" / w
        zyx = np.stack([tifffile.imread(folder / "tifxyz" / f"{k}.tif") for k in "zyx"], -1)  # fmt: skip
        np.save(args.data / "p1447" / "nodes" / f"{w}.npy", zyx.astype(np.float64))
        layers = [tifffile.imread(folder / "layers" / f"{i:02d}.tif") for i in range(PUBLISHED)]  # fmt: skip
        np.save(args.data / "p1447" / "published" / f"{w}.npy", np.stack(layers))


def check_published(surface: Surface, vol: Volume, published: np.ndarray, blocks: int = 6) -> dict:  # fmt: skip
    """Our drawing at the published depths (half a voxel off ours) against the published layers, on a few blocks."""
    rng = np.random.default_rng(1447)
    equal, most, seen = [], 0, 0
    order = rng.permutation([(r, c) for r in range(0, surface.canvas[0] - 255, 256) for c in range(0, surface.canvas[1] - 255, 256)])  # fmt: skip
    for row, col in order:
        here = np.asarray(published[::-1, row : row + 256, col : col + 256])
        if (here > 0).mean() < 0.5:
            continue
        ours = surface.layers(vol, int(row), int(col), 256, 256, layers=PUBLISHED)
        both = surface.points(int(row), int(col), 256, 256)[2]
        off = np.abs(ours[:, both].astype(int) - here[:, both].astype(int))
        equal.append(float((off == 0).mean()))
        most, seen = max(most, int(off.max())), seen + 1
        if seen == blocks:
            break
    return {"blocks": seen, "equal": round(float(np.mean(equal)), 4), "largest_difference": most}  # fmt: skip


def draw_cmd(args: argparse.Namespace) -> dict:
    out = args.data / "p1447" / "layers" / args.which / f"{args.winding}.npy"
    if out.exists():
        raise SystemExit(f"{out} exists")
    if (args.which == "new") != (args.mapping is not None):
        raise SystemExit("the new volume needs --mapping, the old one takes none")
    out.parent.mkdir(parents=True, exist_ok=True)
    surface, vol = surface_of(args.data, args.winding), volume(args.data, args.which)
    record: dict = {"winding": args.winding, "volume": VOLUMES[args.which], "canvas": surface.canvas}  # fmt: skip
    if args.which == "old":
        published = np.load(args.data / "p1447" / "published" / f"{args.winding}.npy", mmap_mode="r")  # fmt: skip
        record["against_published"] = check_published(surface, vol, published)
        print(record, flush=True)
    mapping = mapping_from(args.mapping) if args.which == "new" else None
    part = out.with_suffix(".part.npy")
    layers = np.lib.format.open_memmap(part, "w+", np.uint8, (LAYERS, *surface.canvas))
    for row in range(0, surface.canvas[0], BLOCK):
        for col in range(0, surface.canvas[1], BLOCK):
            h, w = min(BLOCK, surface.canvas[0] - row), min(BLOCK, surface.canvas[1] - col)  # fmt: skip
            layers[:, row : row + h, col : col + w] = surface.layers(vol, row, col, h, w, mapping)  # fmt: skip
        print("row", row, flush=True)
    layers.flush()
    part.rename(out)
    return record


def measure_cmd(args: argparse.Namespace) -> dict:
    surface, vol = surface_of(args.data, args.winding), volume(args.data, "new")
    old = np.load(args.data / "p1447" / "layers" / "old" / f"{args.winding}.npy", mmap_mode="r")  # fmt: skip
    mapping, rows = mapping_from(args.mapping), []
    line = matrix_mapping(START)
    for i in range(surface.canvas[0] // TILE):
        for j in range(surface.canvas[1] // TILE):
            here = np.s_[:, i * TILE : (i + 1) * TILE, j * TILE : (j + 1) * TILE]
            if not surface.points(i * TILE, j * TILE, TILE, TILE)[2].all():
                continue
            got = measure(surface, (i, j), np.asarray(old[here]), vol, mapping)
            if got is None:
                continue
            at = np.array(got["at"])[None]
            # what the matrix alone leaves at this place: the mapping used, plus what was still seen
            got["left_by_matrix"] = (mapping(at)[0] + np.array(got["zyx"]) - line(at)[0]).tolist()  # fmt: skip
            rows.append({"tile": [i, j], **got})
        print("row", i, len(rows), flush=True)
    good = believed(rows)
    return {"winding": args.winding, "mapping": args.mapping.name if args.mapping else "matrix", "measured": len(rows),
            "believed": spread(good), "rows": rows}  # fmt: skip


def left_over(mapping: Mapping, rows: list[dict]) -> dict:
    """What a mapping misses at measured places, in voxels: in all, and across the sheet."""
    at = np.array([r["at"] for r in rows])
    want = matrix_mapping(START)(at) + np.array([r["left_by_matrix"] for r in rows])
    miss = np.linalg.norm(mapping(at) - want, axis=1)
    return {"places": len(rows), "median": round(float(np.median(miss)), 3), "p95": round(float(np.percentile(miss, 95)), 3)}  # fmt: skip


def fit_cmd(args: argparse.Namespace) -> dict:
    found = {}
    for path in args.measured:
        m = json.loads(path.read_text())
        found[m["winding"]] = believed(m["rows"])
    settings = {"smoothing": args.smoothing, "near": args.near}

    def through(rows: list[dict]) -> Mapping:
        return smooth_mapping(np.array([r["at"] for r in rows]), np.array([r["left_by_matrix"] for r in rows]), **settings)  # fmt: skip

    held: dict = {"matrix_alone": {w: left_over(matrix_mapping(START), r) for w, r in found.items()}}  # fmt: skip
    for w in found:
        others = [r for v, rows in found.items() if v != w for r in rows]
        if others:
            held[f"{w}_from_the_other_winding"] = left_over(through(others), found[w])
        even = [r for r in found[w] if sum(r["tile"]) % 2 == 0]
        odd = [r for r in found[w] if sum(r["tile"]) % 2 == 1]
        held[f"{w}_odd_tiles_from_even"] = left_over(through(even), odd)
    every = [r for rows in found.values() for r in rows]
    return {"mapping": "new = inverse(START) of old + a smooth field (RBF, linear kernel) through `moves` at `places`, zyx voxels",
            **settings, "left_over": held, "places": [r["at"] for r in every], "moves": [r["left_by_matrix"] for r in every]}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    n, d, m, f = (sub.add_parser(c) for c in ("nodes", "draw", "measure", "fit"))
    for p in (n, d, m, f):
        p.add_argument("data", type=Path)
    d.add_argument("which", choices=sorted(VOLUMES))
    m.add_argument("winding", choices=WINDINGS)
    d.add_argument("winding", choices=WINDINGS)
    for p in (m, f):
        p.add_argument("out", type=Path)
    for p in (d, m):
        p.add_argument("--mapping", type=Path)
    f.add_argument("measured", type=Path, nargs="+")
    f.add_argument("--smoothing", type=float, default=100.0)
    f.add_argument("--near", type=int, default=60)
    args = ap.parse_args(argv)
    if args.command == "nodes":
        nodes_cmd(args)
        return 0
    result = {"draw": draw_cmd, "measure": measure_cmd, "fit": fit_cmd}[args.command](
        args
    )
    if args.command != "draw":
        args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("rows", "places", "moves")}))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
