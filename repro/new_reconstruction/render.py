"""Draw a published surface's 31 layers from the new volume (or, as the check, from the old one), as a Zarr v2 group.

    render.py SCROLL SURFACE OUT.zarr --data DATA --align ALIGN.json          the new volume, through the mapping
    render.py SCROLL SURFACE OUT.zarr --data DATA --old [--shift LAYERS]      the old volume, moved along the normal

Chunks of the CT are streamed, not kept: a scroll's worth of them does not fit the disk.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from align import SCROLLS, mapping_of
from ct_store import OPEN_DATA, Volume
from surface import LAYERS, Surface

CHUNK = 128
BLOCK = 512  # pixels drawn at a time


def write_group(out: Path, canvas: tuple[int, int], layers: int = LAYERS) -> None:
    (out / "0").mkdir(parents=True)
    (out / ".zgroup").write_text('{"zarr_format": 2}')
    meta = {"zarr_format": 2, "shape": [layers, *canvas], "chunks": [layers, CHUNK, CHUNK], "dtype": "|u1", "fill_value": 0,
            "order": "C", "filters": None, "dimension_separator": "/",
            "compressor": {"id": "blosc", "cname": "zstd", "clevel": 3, "shuffle": 0, "blocksize": 0}}  # fmt: skip
    (out / "0" / ".zarray").write_text(json.dumps(meta))


def write_block(out: Path, row: int, col: int, layers: np.ndarray) -> int:
    """Whole chunks only: `row` and `col` are multiples of CHUNK, a short edge is padded with zeros."""
    from numcodecs import Blosc

    codec, wrote = Blosc(cname="zstd", clevel=3, shuffle=0), 0
    for i in range(0, layers.shape[1], CHUNK):
        for j in range(0, layers.shape[2], CHUNK):
            part = layers[:, i : i + CHUNK, j : j + CHUNK]
            if not part.any():
                continue
            full = np.zeros((len(layers), CHUNK, CHUNK), np.uint8)
            full[:, : part.shape[1], : part.shape[2]] = part
            path = out / "0" / "0" / str((row + i) // CHUNK) / str((col + j) // CHUNK)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(codec.encode(full.tobytes()))
            wrote += 1
    return wrote


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("scroll", choices=sorted(SCROLLS))
    ap.add_argument("surface")
    ap.add_argument("out", type=Path)
    ap.add_argument("--data", type=Path, required=True)
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument("--align", type=Path)
    which.add_argument("--old", action="store_true")
    ap.add_argument("--shift", type=float, default=0.0)
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists")
        return 2
    folder = args.data / "published" / args.scroll / "segments" / args.surface / "mesh"
    surface = Surface(next(folder.glob("*-8.64um.tifxyz")))
    name = SCROLLS[args.scroll]["old" if args.old else "new"]
    volume = Volume(f"{OPEN_DATA}/{args.scroll}/volumes/{name}", 0, args.data / "cache" / args.scroll / ("old" if args.old else "new"), workers=48, keep=False)  # fmt: skip
    mapping = None
    if args.align is not None:
        fitted = json.loads(args.align.read_text())
        if fitted["scroll"] != args.scroll:
            raise SystemExit(f"{args.align} is for {fitted['scroll']}")
        mapping = mapping_of(fitted["coefficients"])
    part = args.out.with_name(args.out.name + ".part")
    write_group(part, surface.canvas)
    wrote = 0
    for row in range(0, surface.canvas[0], BLOCK):
        for col in range(0, surface.canvas[1], BLOCK):
            h, w = min(BLOCK, surface.canvas[0] - row), min(BLOCK, surface.canvas[1] - col)  # fmt: skip
            wrote += write_block(part, row, col, surface.layers(volume, row, col, h, w, mapping, args.shift))  # fmt: skip
    part.rename(args.out)
    print(json.dumps({"surface": args.surface, "volume": name, "canvas": surface.canvas, "chunks": wrote, "shift": args.shift}))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
