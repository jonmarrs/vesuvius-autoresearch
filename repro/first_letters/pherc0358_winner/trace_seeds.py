"""Finding 152: seed points for villa's patch tracer, from our own windings in the windows the look-first order ranks high.

The rule uses the look-first order (finding 138), our read windings and the published surface prediction. It never
reads the winners' surface or any ink map of theirs.

A window is a winding and an x0: render columns x0 to x0 + 2600, at 20 pixels per node, over the winding's whole
height. Each winding carries one fixed grid of tiles, PITCH nodes (800 voxels) on a side, so overlapping windows share
their seeds. A tile whose centre column lies in a window gives one seed: the valid node nearest the tile's centre,
at most REACH nodes away, where the surface prediction is on at the node's nearest voxel. The tracer needs that: it
grows on the prediction. A tile with no such node gives none and is counted.

    trace_seeds.py OUT.json --order look_first.json --finals READ_DIR --cache DIR (--first N | --windows w053:1300 ...)
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pherc343" / "mesh_step"))
import mesh_step_analysis as analysis  # noqa: E402

SURFACE_URL = (
    "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHerc0358/representations/predictions/surfaces/"
    "20250821151737-surface-20260413222639-surface-m7-L0-th0.2.zarr"
)
CHUNK = 192
WINDOW_PX = 2600  # the look-first order's window (glyph.WIN)
PITCH = 40  # nodes between tile centres: 800 voxels
REACH = 10  # nodes a seed may sit from its tile's centre
ON = 170  # the tracer's own threshold on the prediction (thresholdedDistance::TH)


class Prediction:
    """The published surface prediction at full resolution, one chunk at a time, kept in a cache folder."""

    def __init__(self, cache: Path, url: str = SURFACE_URL):
        self.cache, self.url = cache, url
        self.chunks: dict[tuple[int, int, int], np.ndarray | None] = {}
        cache.mkdir(parents=True, exist_ok=True)

    def chunk(self, key: tuple[int, int, int]) -> np.ndarray | None:
        if key not in self.chunks:
            self.chunks[key] = self._load(key)
        return self.chunks[key]

    def _load(self, key: tuple[int, int, int]) -> np.ndarray | None:
        import numcodecs

        path = self.cache / ".".join(map(str, key))
        if not path.exists():
            try:
                with urllib.request.urlopen(f"{self.url}/0/{'/'.join(map(str, key))}", timeout=60) as r:  # fmt: skip
                    data = r.read()
            except urllib.error.HTTPError as error:
                if error.code != 404:
                    raise
                data = b""  # an absent chunk is all zero (the array's fill value)
            part = path.with_name(
                f"{path.name}.{threading.get_ident()}.part"
            )  # one per chunk and thread
            part.write_bytes(data)
            part.rename(path)
        data = path.read_bytes()
        if not data:
            return None
        return np.frombuffer(numcodecs.Blosc().decode(data), np.uint8).reshape((CHUNK,) * 3)  # fmt: skip

    def at(self, xyz: np.ndarray) -> int:
        """The prediction at the voxel nearest an (x, y, z) position."""
        z, y, x = (int(v) for v in np.rint(xyz)[::-1])
        c = self.chunk((z // CHUNK, y // CHUNK, x // CHUNK))
        return 0 if c is None else int(c[z % CHUNK, y % CHUNK, x % CHUNK])


def window_tiles(
    shape: tuple[int, int], x0: int, pitch: int = PITCH
) -> list[tuple[int, int]]:
    """Tile centres (row, column) of the winding's fixed grid whose column lies in the window."""
    per = analysis.PX_PER_NODE
    rows = range(pitch // 2, shape[0], pitch)
    cols = range(pitch // 2, shape[1], pitch)
    return [(r, c) for r in rows for c in cols if x0 <= c * per < x0 + WINDOW_PX]


def seed_of(centre: tuple[int, int], xyz: np.ndarray, valid: np.ndarray, value, reach: int = REACH) -> tuple[int, int] | None:  # fmt: skip
    """The valid node nearest the tile's centre (ties: lower row, then column), within REACH, with the prediction on."""
    r0, c0 = centre
    near = [
        ((r - r0) ** 2 + (c - c0) ** 2, r, c)
        for r in range(max(0, r0 - reach), min(valid.shape[0], r0 + reach + 1))
        for c in range(max(0, c0 - reach), min(valid.shape[1], c0 + reach + 1))
        if valid[r, c] and (r - r0) ** 2 + (c - c0) ** 2 <= reach**2
    ]
    for _, r, c in sorted(near):
        if value(xyz[r, c]) >= ON:
            return r, c
    return None


def seeds(windows: list[tuple[str, int]], finals: Path, value, pitch: int = PITCH, reach: int = REACH) -> dict:  # fmt: skip
    """Every seed of the windows, each once, with the windows it stands for; and the tiles that gave none."""
    surfaces: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    tiles: dict[tuple[str, int, int], list[int]] = {}
    for w, x0 in windows:
        if w not in surfaces:
            surfaces[w] = analysis.load_tifxyz(finals / f"{w}.tifxyz")
        for r, c in window_tiles(surfaces[w][1].shape, x0, pitch):
            tiles.setdefault((w, r, c), []).append(x0)
    out, empty = [], 0
    for (w, r, c), of in tiles.items():
        xyz, valid = surfaces[w]
        node = seed_of((r, c), xyz, valid, value, reach)
        if node is None:
            empty += 1
            continue
        out.append({"name": f"{w}_r{r:03d}_c{c:03d}", "winding": w, "tile": [r, c], "node": list(node),
                    "xyz": [int(v) for v in np.rint(xyz[node])], "windows_x0": of})  # fmt: skip
    return {"tiles": len(tiles), "tiles_without_a_seed": empty, "seeds": out}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--order", type=Path, required=True)
    ap.add_argument("--finals", type=Path, required=True)
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--pitch", type=int, default=PITCH)
    ap.add_argument("--reach", type=int, default=REACH)
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument("--first", type=int)
    which.add_argument("--windows", nargs="+")
    a = ap.parse_args(argv)
    order = json.loads(a.order.read_text())["order"]
    known = {(r["winding"], r["x0"]): r["rank"] for r in order}
    if a.first is not None:
        windows = [(r["winding"], r["x0"]) for r in order if r["rank"] <= a.first]
    else:
        windows = [(w, int(x)) for w, x in (s.split(":") for s in a.windows)]
        if any(w not in known for w in windows):
            raise SystemExit("a window is not in the look-first order")
    out = {"finding": 152, "windows": [{"winding": w, "x0": x, "rank": known[w, x]} for w, x in windows],
           "pitch": a.pitch, "reach": a.reach,
           **seeds(windows, a.finals, Prediction(a.cache).at, a.pitch, a.reach)}  # fmt: skip
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(
        f"{a.out}: {len(windows)} windows, {out['tiles']} tiles, {len(out['seeds'])} seeds"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
