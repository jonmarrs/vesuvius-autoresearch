"""What the equal-training study needs beside the new layers: villa's old layers kept here, and the answer key by pixel.

training_data.py old   SCROLL SURFACE OUT.zarr --data DATA    villa's published 31 old-scan layers, packed
training_data.py label SCROLL SURFACE OUT.npz  --data DATA    the fine scan's ink map on the coarse canvas, which
                                                              4 x 4 pixel cells may be used, and each cell's z
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

CELL = 4


def old_layers(scroll: str, name: str, out: Path) -> int:
    from align import SCROLLS
    from ct_store import OPEN_DATA, fetch
    from render import CHUNK, write_block, write_group
    from surface import LAYERS

    base = f"{OPEN_DATA}/{scroll}/segments/{name}/surface-volumes/{SCROLLS[scroll]['old_layers']}/0"  # fmt: skip
    import json

    meta = json.loads(fetch(f"{base}/.zarray") or b"{}")
    if (meta["chunks"], meta["dtype"], meta["compressor"]) != ([LAYERS, CHUNK, CHUNK], "|u1", None):  # fmt: skip
        raise SystemExit(f"unexpected layout: {meta}")
    canvas = (meta["shape"][1], meta["shape"][2])
    part = out.with_name(out.name + ".part")
    write_group(part, canvas)
    keys = [(i, j) for i in range(-(-canvas[0] // CHUNK)) for j in range(-(-canvas[1] // CHUNK))]  # fmt: skip

    def one(key: tuple[int, int]) -> int:
        raw = fetch(f"{base}/0/{key[0]}/{key[1]}")
        if raw is None:
            return 0
        chunk = np.frombuffer(raw, np.uint8).reshape(LAYERS, CHUNK, CHUNK)
        return write_block(part, key[0] * CHUNK, key[1] * CHUNK, chunk)

    with ThreadPoolExecutor(16) as pool:
        wrote = sum(pool.map(one, keys))
    part.rename(out)
    return wrote


def usable_cells(there: np.ndarray, on_surface: np.ndarray) -> np.ndarray:
    """Cells the fine map covers whole, on the drawn surface."""
    return (there > 0.999) & on_surface


def label(data: Path, scroll: str, name: str, out: Path) -> int:
    import cv2
    import tifffile
    from compare import published
    from surface import Surface

    folder = data / "published" / scroll / "segments" / name
    s = Surface(next((folder / "mesh").glob("*-8.64um.tifxyz")))
    size = (s.canvas[1], s.canvas[0])
    fine = tifffile.imread(published(folder / "ink-detection")["fine"])
    ink = cv2.resize(fine.astype(np.float32), size, interpolation=cv2.INTER_AREA)
    there = cv2.resize((fine > 0).astype(np.float32), size, interpolation=cv2.INTER_AREA)  # fmt: skip
    h, w = s.canvas[0] // CELL, s.canvas[1] // CELL
    share = there[: h * CELL, : w * CELL].reshape(h, CELL, w, CELL).mean((1, 3))
    z, on = np.zeros((h, w), np.float32), np.zeros((h, w), bool)
    for row in range(0, h, 256):
        at, _, ok = s.points(row * CELL, 0, min(256, h - row) * CELL, w * CELL)
        z[row : row + 256] = at[CELL // 2 :: CELL, CELL // 2 :: CELL, 0]
        n = ok.shape[0] // CELL
        on[row : row + 256] = ok.reshape(n, CELL, w, CELL).all((1, 3))
    part = out.with_name(out.name + ".part.npz")
    np.savez_compressed(part, ink=np.rint(ink).astype(np.uint8), use=usable_cells(share, on), z=z)  # fmt: skip
    part.rename(out)
    return int(usable_cells(share, on).sum())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("what", choices=["old", "label"])
    ap.add_argument("scroll")
    ap.add_argument("surface")
    ap.add_argument("out", type=Path)
    ap.add_argument("--data", type=Path, required=True)
    args = ap.parse_args(argv)
    if args.out.exists():
        return 0
    args.out.parent.mkdir(parents=True, exist_ok=True)
    made = old_layers(args.scroll, args.surface, args.out) if args.what == "old" else label(args.data, args.scroll, args.surface, args.out)  # fmt: skip
    print(args.what, args.surface, made)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
