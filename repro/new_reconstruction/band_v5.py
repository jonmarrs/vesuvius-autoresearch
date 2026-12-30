"""Read a band's windings with Reader V5 from villa's new reconstruction of the scroll.

Registration: docs/preregistration/2026-12-28_band_reads_v5.md. The windings are the surfaces the band reads of November
and December kept (`work/final_fulldense/wNNN.tifxyz`, in the old volume's voxels, one node every 20 pixels). Their nodes
are moved onto the new volume (moved.py) and 21 layers, one new voxel apart, are drawn from it.

    band_v5.py place BAND SCROLL OUT.json --harmos DIR      do the new layers show what the old ones do? 40 tiles
    band_v5.py draw BAND SCROLL OUT --harmos DIR            every winding's layers, a few ahead of the reader
    band_v5.py read OUT CODE WEIGHTS                        both layer orders of each, then its layers are removed

OUT gets `reading/maps/wNNN.npy` (layers from the outer face inward, the order the labelled windings of PHerc. 1447 want
of this same drawing), `reversed/maps/wNNN.npy` (the other way round: the control), `sheet/wNNN_2.zarr` (where the CT is
above zero on the surface, in the form studio_band.py and glyph.py read) and `log.jsonl`. The maps hold what an eligible
scroll shows: they stay on this machine.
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
sys.path.insert(0, str(HERE))

URL = "https://vesuvius-challenge-open-data.s3.amazonaws.com"
PACK = "-fast-q1-c64-v0.3.2.vcd3d.zarr"
VOLUMES = {
    "PHerc0211": ("20250821151803-9.362um-1.2m-113keV-masked", "20261223201402-9.362um-1.2m-113keV-vctomo-pag1000-masked"),
    "PHerc0125": ("20250821151825-9.362um-1.2m-113keV-masked", "20261223220532-9.362um-1.2m-113keV-vctomo-pag1000-masked"),
    "PHerc0191": ("20250821151635-9.362um-1.2m-113keV-masked", "20261223220531-9.362um-1.2m-113keV-vctomo-pag1000-masked"),
    "PHerc0257": ("20250821151750-9.362um-1.2m-113keV-masked", "20261223202814-9.362um-1.2m-113keV-vctomo-pag1000-masked"),
    "PHerc0813": ("20250821151723-9.362um-1.2m-113keV-masked", "20261223203449-9.362um-1.2m-113keV-vctomo-pag1000-masked"),
    "PHerc0358": ("20250821151737-9.362um-1.2m-113keV-masked", "20261223203033-9.362um-1.2m-113keV-vctomo-pag1000-masked"),
}  # fmt: skip
# our drawing runs along the mesh's normals; on these scrolls they point outward, so the drawn layers are turned round
TURNED = {"PHerc0211", "PHerc0358"}
LAYERS = 21
BLOCK = 512  # pixels drawn at a time
AHEAD = 2  # drawn windings that may wait for the reader
TILES = 40
TILE = 128
PEAK = (
    0.005  # align.py's line: unrelated tiles reach 0.002, true matches 0.012 and more
)
ORDERS = ("reading", "reversed")


def windings(band: Path) -> list[str]:
    names = [p.name.removesuffix(".tifxyz") for p in (band / "work" / "final_fulldense").glob("w*.tifxyz")]  # fmt: skip
    return sorted(names, key=lambda n: int(n[1:]))


def transform_of(harmos: Path, scroll: str) -> Path:
    old, new = (v.split("-")[0] for v in VOLUMES[scroll])
    return harmos / "transforms" / scroll / f"{new}-to-{old}" / "transform.json"


def surfaces(band: Path, name: str, harmos: Path, scroll: str):
    """The winding on the old volume and on the new one."""
    from moved import ToNew, move_nodes
    from surface import Surface

    old = Surface(band / "work" / "final_fulldense" / f"{name}.tifxyz")
    to_new = ToNew(transform_of(harmos, scroll))
    if not to_new.old_volume.startswith(VOLUMES[scroll][0]):
        raise SystemExit(f"the transform is for {to_new.old_volume}")
    return old, Surface(move_nodes(old.nodes, to_new))


def share_inward(nodes: np.ndarray, normals: np.ndarray, axis: list[dict]) -> float:
    """The share of the nodes whose normal (zyx) points toward the scroll's axis (`umbilicus.json`'s control points)."""
    ok = np.isfinite(normals[..., 0])
    p, n = nodes[ok], normals[ok]
    a = np.array(sorted((c["z"], c["y"], c["x"]) for c in axis), float)
    y, x = (np.interp(p[:, 0], a[:, 0], a[:, k]) for k in (1, 2))
    return float(((y - p[:, 1]) * n[:, 1] + (x - p[:, 2]) * n[:, 2] > 0).mean())


def check_order(band: Path, scroll: str) -> float:
    """Every tenth winding must want the layer order the scroll is drawn in; returns their median share inward."""
    from surface import Surface

    axis = json.loads((band / "dataset" / "umbilicus.json").read_text())["control_points"]  # fmt: skip
    shares = []
    for name in windings(band)[::10]:
        s = Surface(band / "work" / "final_fulldense" / f"{name}.tifxyz")
        shares.append(share_inward(s.nodes, s.normals, axis))
        if (shares[-1] < 0.5) != (scroll in TURNED):
            raise SystemExit(f"{scroll} {name}: {shares[-1]:.2f} of its normals point inward: it would be read the wrong way round")  # fmt: skip
    return round(float(np.median(shares)), 3)


def volume(scroll: str, which: int, cache: Path):
    from ct_store import Volume

    return Volume(f"{URL}/{scroll}/volumes/{VOLUMES[scroll][which]}{PACK}", 0, cache / f"{scroll}_{which}", workers=32, keep=False)  # fmt: skip


def place(args: argparse.Namespace) -> dict:
    """Old and new layers of random tiles, matched by phase correlation: what is left is the error of the move."""
    from align import displacement

    inward = check_order(args.band, args.scroll)
    rng, rows, tried = np.random.default_rng(163), [], 0
    old_ct, new_ct = (volume(args.scroll, k, args.cache) for k in (0, 1))
    for name in rng.permutation(windings(args.band)):
        old, new = surfaces(args.band, str(name), args.harmos, args.scroll)
        whole = [(i, j) for i in range(old.canvas[0] // TILE) for j in range(old.canvas[1] // TILE)
                 if old.points(i * TILE, j * TILE, TILE, TILE)[2].all()]  # fmt: skip
        for k in rng.permutation(len(whole))[:2]:
            i, j = whole[k]
            tried += 1
            a, b = (s.layers(v, i * TILE, j * TILE, TILE, TILE, layers=31) for s, v in ((old, old_ct), (new, new_ct)))  # fmt: skip
            if min((a > 0).mean(), (b > 0).mean()) < 0.95:
                continue
            d, peak = displacement(a, b)
            rows.append({"winding": str(name), "tile": [i, j], "layers_rows_columns": [round(float(v), 3) for v in d], "peak": round(peak, 4)})  # fmt: skip
        if len(rows) >= args.tiles:
            break
    good = [r for r in rows if r["peak"] >= PEAK]
    miss = np.array([r["layers_rows_columns"] for r in good]).reshape(-1, 3)
    out = {"scroll": args.scroll, "tried": tried, "measured": len(rows), "matched": len(good), "normals_inward_median": inward}  # fmt: skip
    if len(good):
        whole_miss = np.linalg.norm(miss, axis=1)
        out |= {"miss_median": round(float(np.median(whole_miss)), 3), "miss_p90": round(float(np.percentile(whole_miss, 90)), 3),
                "across_the_sheet_median": round(float(np.median(np.abs(miss[:, 0]))), 3)}  # fmt: skip
    args.out.write_text(json.dumps(out | {"rows": rows}, indent=1) + "\n")
    return out


def draw_winding(
    surface, vol, out: Path, threads: int = 1, turned: bool = False
) -> float:
    """The layers of a whole winding as one .npy, turned round if asked; returns the share of its canvas that holds CT."""
    part = out.with_suffix(".part.npy")
    layers = np.lib.format.open_memmap(part, "w+", np.uint8, (LAYERS, *surface.canvas))

    def one(at: tuple[int, int]) -> int:
        row, col = at
        h, w = min(BLOCK, surface.canvas[0] - row), min(BLOCK, surface.canvas[1] - col)
        here = surface.layers(vol, row, col, h, w, layers=LAYERS)
        layers[:, row : row + h, col : col + w] = here[::-1] if turned else here
        return int((here[LAYERS // 2] > 0).sum())

    # column by column: neighbours down a column share the most chunks of the CT
    blocks = [
        (r, c)
        for c in range(0, surface.canvas[1], BLOCK)
        for r in range(0, surface.canvas[0], BLOCK)
    ]
    with ThreadPoolExecutor(threads) as pool:
        filled = sum(pool.map(one, blocks))
    layers.flush()
    part.rename(out)
    return filled / float(np.prod(surface.canvas))


def read_already(out: Path, name: str) -> bool:
    return all((out / o / "maps" / f"{name}.npy").exists() for o in ORDERS)


def draw(args: argparse.Namespace) -> dict:
    waiting = args.out / "layers"
    waiting.mkdir(parents=True, exist_ok=True)
    names = args.windings.split(",") if args.windings else windings(args.band)
    (args.out / "windings.txt").write_text("".join(f"{n}\n" for n in names))
    vol = volume(args.scroll, 1, args.cache)
    for name in names:
        if read_already(args.out, name) or (waiting / f"{name}.npy").exists():
            continue
        while len(list(waiting.glob("w???.npy"))) >= AHEAD:
            time.sleep(1)
        began = time.time()
        share = draw_winding(surfaces(args.band, name, args.harmos, args.scroll)[1], vol, waiting / f"{name}.npy", args.threads, args.scroll in TURNED)  # fmt: skip
        print(json.dumps({"drawn": name, "holds_ct": round(share, 4), "seconds": round(time.time() - began, 1)}), flush=True)  # fmt: skip
    return {"drawn_all": len(names)}


def write_sheet(out: Path, there: np.ndarray) -> None:
    """Two equal layers, 1 where the surface holds CT: index 1 is what frame_index(2, 33) and glyph.py's middle take."""
    import shutil

    import zarr

    part = out.with_suffix(".part")
    shutil.rmtree(part, ignore_errors=True)
    level = zarr.open_group(str(part), mode="w").create_dataset("0", shape=(2, *there.shape), chunks=(2, 1024, 1024), dtype="u1")  # fmt: skip
    level[:] = np.repeat(there[None].astype(np.uint8), 2, 0)
    part.rename(out)


def read(args: argparse.Namespace) -> dict:
    from read_v5 import SHA, sha256

    for name, path in {"weights": args.weights, **{n: args.code / "reader_v5" / n for n in ("infer.py", "network.py")}}.items():  # fmt: skip
        if sha256(path) != SHA[name]:
            raise SystemExit(f"{path} is not the file that was checked")
    sys.path.insert(0, str(args.code))
    import torch
    from reader_v5 import find_direction, load_reader, read_slab

    model = load_reader(args.weights, "cuda")
    names = (args.out / "windings.txt").read_text().split()
    for d in (*(args.out / o / "maps" for o in ORDERS), args.out / "sheet"):
        d.mkdir(parents=True, exist_ok=True)
    for name in names:
        source, quiet = args.out / "layers" / f"{name}.npy", time.time()
        # its layers go last: a winding whose layers are still there was interrupted before its sheet or its log line
        if read_already(args.out, name) and not source.exists():
            continue
        while not source.exists():
            if time.time() - quiet > args.patience:
                raise SystemExit(f"no layers of {name} after {args.patience} s")
            time.sleep(1)
        began, layers = time.time(), np.load(source)
        _, forward, back = find_direction(model, layers)
        for order in ORDERS:
            ink, _ = read_slab(model, layers, reverse=order == "reversed", batch_size=args.batch)  # fmt: skip
            to = args.out / order / "maps" / f"{name}.npy"
            np.save(to.with_suffix(".part.npy"), ink.astype(np.float16))
            to.with_suffix(".part.npy").rename(to)
        if not (args.out / "sheet" / f"{name}_2.zarr").exists():
            write_sheet(args.out / "sheet" / f"{name}_2.zarr", layers[LAYERS // 2] > 0)
        line = {"winding": name, "canvas": list(layers.shape[1:]), "its_own_finder": {"reading": round(forward, 3), "reversed": round(back, 3)},
                "seconds": round(time.time() - began, 1), "gpu_gb": round(torch.cuda.max_memory_reserved() / 2**30, 2)}  # fmt: skip
        with (args.out / "log.jsonl").open("a") as f:
            f.write(json.dumps(line) + "\n")
        print(json.dumps(line), flush=True)
        source.unlink()
    return {"read_all": len(names)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    p, d, r = (sub.add_parser(c) for c in ("place", "draw", "read"))
    for s in (p, d):
        s.add_argument("band", type=Path)
        s.add_argument("scroll", choices=sorted(VOLUMES))
        s.add_argument("out", type=Path)
        s.add_argument("--harmos", type=Path, required=True)
        s.add_argument("--cache", type=Path, required=True, help="for the volumes' own descriptions")  # fmt: skip
    p.add_argument("--tiles", type=int, default=TILES)
    d.add_argument("--windings", help="names, by commas; default: all")
    d.add_argument("--threads", type=int, default=3)
    for name in ("out", "code", "weights"):
        r.add_argument(name, type=Path)
    r.add_argument("--batch", type=int, default=6)
    r.add_argument("--patience", type=float, default=3600)
    args = ap.parse_args(argv)
    print(json.dumps({"place": place, "draw": draw, "read": read}[args.command](args)), flush=True)  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
