"""The papyrus a reader of the new volumes is tuned on, beside finding 158's 26 surfaces: PHerc. 0139 and PHerc. 0814.

    more_surfaces.py list  DATA                        the surfaces taken, and what each is for
    more_surfaces.py check DATA SCROLL                 our drawing of the old volume against villa's published layers
    more_surfaces.py old   DATA SCROLL SEGMENT         villa's published old layers, packed
    more_surfaces.py new   DATA SCROLL SEGMENT         the same surface drawn from the new volume
    more_surfaces.py label DATA SCROLL SEGMENT         the fine scan's ink map on the same canvas
    more_surfaces.py moved DATA SCROLL SEGMENT         how far the new layers lie from the old ones, tile by tile

The surfaces on the new volumes are the published ones moved by HARMOS (AndreasHad04/vctomo-align a257f104, MIT; its
release file, read as data): same nodes, so the same canvas and the same labels. villa's layers of these two scrolls are
28 (13.5 voxels to each side of the surface), against the 31 of PHerc. 0009B and PHerc. 0343P.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

LAYERS = 28
BLOCK = 512
PAIRS = {
    "PHerc0139": {"old": "20250728140407", "layers": "9.362um-1.2m-113keV-volume-20250728140407.zarr",
                  "new": "20261223220525-9.362um-1.2m-113keV-vctomo-pag1000-masked-fast-q1-c64-v0.3.2.vcd3d.zarr",
                  "old_volume": "20250728140407-9.362um-1.2m-113keV-masked-fast-q1-c64-v0.3.2.vcd3d.zarr"},
    "PHerc0814": {"old": "20250804134230", "layers": "9.362um-1.2m-113keV-volume-20250804134230.zarr",
                  "new": "20261223201937-9.362um-1.2m-113keV-vctomo-pag1000-masked-fast-q1-c64-v0.3.2.vcd3d.zarr",
                  "old_volume": "20250804134230-9.362um-1.2m-113keV-masked-fast-q1-c64-v0.3.2.vcd3d.zarr"},
}  # fmt: skip
# PHerc. 0139 has one surface a winding, w023 to w059. Every other one is taken, so that no two share a voxel. w047 is the
# page Reader V5's author held out of ITS training: the only one of them V5 never saw.
HELD_OUT = {47: "test", 35: "choice"}
LEAST_CM2 = 10.0  # PHerc. 0814's small pieces lie on its large ones


def taken(rows: list[dict]) -> list[dict]:
    """What is used of HARMOS's segments.csv: scroll, segment, folder name in the bucket, area, and its role."""
    out = []
    for r in rows:
        area = float(r["cm2"])
        if r["scroll"] == "PHerc0139":
            m = re.search(r"-w(\d{3})_", r["name"])
            if m is None or int(m[1]) % 2 == 0:
                continue
            role = HELD_OUT.get(int(m[1]), "train")
        elif r["scroll"] == "PHerc0814" and area >= LEAST_CM2:
            role = "train"
        else:
            continue
        out.append({"scroll": r["scroll"], "segment": r["segment"], "name": r["name"], "cm2": area, "role": role, "fine": r["ink_map_2um"]})  # fmt: skip
    return out


def harmos(data: Path) -> Path:
    return data / "harmos"


def listed(data: Path) -> list[dict]:
    with next(harmos(data).glob("vctomo-align-*/segments.csv")).open() as f:
        return taken(list(csv.DictReader(f)))


def one_of(data: Path, scroll: str, segment: str) -> dict:
    return next(r for r in listed(data) if (r["scroll"], r["segment"]) == (scroll, segment))  # fmt: skip


def moved_surface(data: Path, scroll: str, segment: str):  # type: ignore[no-untyped-def]
    from surface import Surface

    return Surface(harmos(data) / "segments" / "segments" / scroll / segment)


def volume(data: Path, scroll: str, which: str):  # type: ignore[no-untyped-def]
    from ct_store import OPEN_DATA, Volume

    return Volume(f"{OPEN_DATA}/{scroll}/volumes/{PAIRS[scroll][which]}", 0, data / "cache" / scroll / which, workers=48, keep=False)  # fmt: skip


def published_base(row: dict) -> str:
    from ct_store import OPEN_DATA

    return f"{OPEN_DATA}/{row['scroll']}/segments/{row['name']}/surface-volumes/{PAIRS[row['scroll']]['layers']}/0"  # fmt: skip


def published_tile(base: str, i: int, j: int) -> np.ndarray | None:
    from ct_store import fetch

    raw = fetch(f"{base}/0/{i}/{j}")
    return None if raw is None else np.frombuffer(raw, np.uint8).reshape(LAYERS, 128, 128)  # fmt: skip


def old_cmd(args: argparse.Namespace) -> dict:
    from ct_store import fetch
    from render import CHUNK, write_block, write_group

    row = one_of(args.data, args.scroll, args.segment)
    base, out = published_base(row), args.data / "old_layers" / f"{args.segment}.zarr"
    meta = json.loads(fetch(f"{base}/.zarray") or b"{}")
    if (meta["chunks"], meta["dtype"], meta["compressor"]) != ([LAYERS, CHUNK, CHUNK], "|u1", None):  # fmt: skip
        raise SystemExit(f"unexpected layout: {meta}")
    canvas = (meta["shape"][1], meta["shape"][2])
    if canvas != moved_surface(args.data, args.scroll, args.segment).canvas:
        raise SystemExit(f"the published layers are {canvas}, not the mesh's canvas")
    part = out.with_name(out.name + ".part")
    write_group(part, canvas, LAYERS)
    keys = [(i, j) for i in range(-(-canvas[0] // CHUNK)) for j in range(-(-canvas[1] // CHUNK))]  # fmt: skip

    def one(key: tuple[int, int]) -> int:
        tile = published_tile(base, *key)
        return 0 if tile is None else write_block(part, key[0] * CHUNK, key[1] * CHUNK, tile)  # fmt: skip

    with ThreadPoolExecutor(16) as pool:
        wrote = sum(pool.map(one, keys))
    part.rename(out)
    return {"old": args.segment, "chunks": wrote}


def new_cmd(args: argparse.Namespace) -> dict:
    from render import write_block, write_group

    surface = moved_surface(args.data, args.scroll, args.segment)
    vol, out = volume(args.data, args.scroll, "new"), args.data / "layers" / f"{args.segment}.zarr"  # fmt: skip
    part, wrote = out.with_name(out.name + ".part"), 0
    write_group(part, surface.canvas, LAYERS)
    for row in range(0, surface.canvas[0], BLOCK):
        for col in range(0, surface.canvas[1], BLOCK):
            h, w = min(BLOCK, surface.canvas[0] - row), min(BLOCK, surface.canvas[1] - col)  # fmt: skip
            wrote += write_block(part, row, col, surface.layers(vol, row, col, h, w, layers=LAYERS))  # fmt: skip
    part.rename(out)
    return {"new": args.segment, "chunks": wrote}


def label_cmd(args: argparse.Namespace) -> dict:
    """As finding 159's labels: the fine map on the coarse canvas, the cells it covers whole, and each cell's height."""
    import cv2
    import tifffile
    from ct_store import fetch
    from training_data import CELL, usable_cells

    row, s = one_of(args.data, args.scroll, args.segment), moved_surface(args.data, args.scroll, args.segment)  # fmt: skip
    kept = args.data / "fine" / f"{args.segment}.tif"
    kept.parent.mkdir(exist_ok=True)
    if not kept.exists():
        kept.write_bytes(fetch(row["fine"].replace(" ", "%20")) or b"")
    fine, size = tifffile.imread(kept), (s.canvas[1], s.canvas[0])
    ink = cv2.resize(fine.astype(np.float32), size, interpolation=cv2.INTER_AREA)
    there = cv2.resize((fine > 0).astype(np.float32), size, interpolation=cv2.INTER_AREA)  # fmt: skip
    h, w = s.canvas[0] // CELL, s.canvas[1] // CELL
    share = there[: h * CELL, : w * CELL].reshape(h, CELL, w, CELL).mean((1, 3))
    z, on = np.zeros((h, w), np.float32), np.zeros((h, w), bool)
    for r in range(0, h, 256):
        at, _, ok = s.points(r * CELL, 0, min(256, h - r) * CELL, w * CELL)
        z[r : r + 256] = at[CELL // 2 :: CELL, CELL // 2 :: CELL, 0]
        n = ok.shape[0] // CELL
        on[r : r + 256] = ok.reshape(n, CELL, w, CELL).all((1, 3))
    use, out = usable_cells(share, on), args.data / "labels" / f"{args.segment}.npz"
    part = out.with_name(out.name + ".part.npz")
    np.savez_compressed(part, ink=np.rint(ink).astype(np.uint8), use=use, z=z)
    part.rename(out)
    return {"label": args.segment, "fine": fine.shape, "canvas": s.canvas, "usable_cells": int(use.sum()),
            "ink_share": round(float((ink[: h * CELL, : w * CELL].reshape(h, CELL, w, CELL).mean((1, 3))[use] > 127).mean()), 4)}  # fmt: skip


def check_cmd(args: argparse.Namespace) -> dict:
    """Villa's published layers from the old volume, drawn by us at the same depths, on a few whole tiles."""
    import tifffile
    from ct_store import OPEN_DATA, fetch
    from surface import Surface

    row = next(r for r in listed(args.data) if r["scroll"] == args.scroll)
    folder = args.data / "published" / args.scroll / "segments" / row["segment"]
    folder.mkdir(parents=True, exist_ok=True)
    name = json.loads((harmos(args.data) / "segments" / "segments" / args.scroll / row["segment"] / "meta.json").read_text())["moved_from"]  # fmt: skip
    for k in "xyz":
        if not (folder / f"{k}.tif").exists():
            body = fetch(f"{OPEN_DATA}/{args.scroll}/segments/{row['name']}/mesh/{name}/{k}.tif")  # fmt: skip
            if body is None:
                raise SystemExit(f"no mesh {name}")
            (folder / f"{k}.tif").write_bytes(body)
    tifffile.imread(folder / "x.tif")
    surface, vol, rng = Surface(folder), volume(args.data, args.scroll, "old_volume"), np.random.default_rng(161)  # fmt: skip
    equal, most = [], 0
    for i, j in rng.permutation([(i, j) for i in range(surface.canvas[0] // 128) for j in range(surface.canvas[1] // 128)]):  # fmt: skip
        if not surface.points(i * 128, j * 128, 128, 128)[2].all():
            continue
        want = published_tile(published_base(row), int(i), int(j))
        if want is None or (want > 0).mean() < 0.5:
            continue
        off = np.abs(surface.layers(vol, i * 128, j * 128, 128, 128, layers=LAYERS).astype(int) - want)  # fmt: skip
        equal.append(float((off == 0).mean()))
        most = max(most, int(off.max()))
        if len(equal) == 6:
            break
    return {"scroll": args.scroll, "segment": row["segment"], "tiles": len(equal), "equal": round(float(np.mean(equal)), 4), "largest_difference": most}  # fmt: skip


def moved_cmd(args: argparse.Namespace) -> dict:
    """The packed new layers against the packed old ones: what the moved mesh misses, in layers, rows and columns."""
    from align import PEAK, displacement
    from numcodecs import Blosc

    a, b = (args.data / f / f"{args.segment}.zarr" / "0" / "0" for f in ("old_layers", "layers"))  # fmt: skip
    keys = sorted({(p.parent.name, p.name) for p in a.glob("*/*")} & {(p.parent.name, p.name) for p in b.glob("*/*")})  # fmt: skip
    found, rng = [], np.random.default_rng(161)
    for k in rng.permutation(len(keys)):
        old, new = (np.frombuffer(Blosc().decode((f / keys[k][0] / keys[k][1]).read_bytes()), np.uint8).reshape(LAYERS, 128, 128) for f in (a, b))  # fmt: skip
        if (old > 0).mean() < 0.95 or (new > 0).mean() < 0.95:
            continue
        d, peak = displacement(old, new)
        if peak >= PEAK:
            found.append(d)
        if len(found) == args.tiles:
            break
    miss = np.abs(np.array(found))
    return {"scroll": args.scroll, "segment": args.segment, "tiles": len(found), "median_layer_row_col": np.round(np.median(miss, 0), 3).tolist(),
            "p95_layer_row_col": np.round(np.percentile(miss, 95, axis=0), 3).tolist()}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("what", choices=["list", "check", "old", "new", "label", "moved"])
    ap.add_argument("data", type=Path)
    ap.add_argument("scroll", nargs="?", choices=sorted(PAIRS))
    ap.add_argument("segment", nargs="?")
    ap.add_argument("--tiles", type=int, default=40)
    args = ap.parse_args(argv)
    if args.what == "list":
        for r in listed(args.data):
            print(r["scroll"], r["segment"], r["name"], r["cm2"], r["role"])
        return 0
    done = {"old": "old_layers/{}.zarr", "new": "layers/{}.zarr", "label": "labels/{}.npz"}.get(args.what)  # fmt: skip
    if done and (args.data / done.format(args.segment)).exists():
        return 0
    print(json.dumps({"check": check_cmd, "old": old_cmd, "new": new_cmd, "label": label_cmd, "moved": moved_cmd}[args.what](args)))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
