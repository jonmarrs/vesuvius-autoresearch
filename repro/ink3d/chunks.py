"""Finding 143: sparse local copies of public raw-zarr CT volumes.

The open-data scans are zarr v2, uncompressed, 128-voxel chunks with "/" keys: exactly what stos's
``try_open_raw_zarr`` reads. So a local copy is the chunk files themselves, fetched as stored, under the same keys.

    plan   OUT.json --points NPY --margin M --shape Z Y X [--chunk C] [--below-z Z] [--bbox]
           the chunks within M voxels (per axis) of any point (an (N, 3) z, y, x array), as a JSON list of keys
           (with --bbox, every chunk of the points' bounding box grown by M);
           --below-z refuses a plan that reaches a z chunk at or above Z (the 3D ink prize's reserved region)
    fetch  URL OUT_ZARR PLAN.json [--threads T]
           downloads each planned chunk of URL/0 to OUT_ZARR/0/<z>/<y>/<x>, writes the level's .zarray, and writes an
           all-zero chunk where the bucket holds none (HTTP 404: the scan's masked air), so a later read of a
           missing file means a read outside the plan (the guard in shim/ink3d_guard.py raises on it). Records
           OUT_ZARR/fetch_record.json: counts, bytes, absent keys.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np


def chunk_keys_near(
    points_zyx: np.ndarray, margin: float, shape: tuple[int, int, int], chunk: int = 128
) -> np.ndarray:
    """Unique (K, 3) chunk indices whose chunk box lies within `margin` voxels (per axis) of any point."""
    pts = np.asarray(points_zyx, dtype=np.float64).reshape(-1, 3)
    pts = pts[np.isfinite(pts).all(axis=1)]
    if len(pts) == 0:
        return np.zeros((0, 3), dtype=np.int64)
    hi_chunk = (np.asarray(shape, dtype=np.int64) - 1) // chunk
    lo = np.clip(np.floor((pts - margin) / chunk).astype(np.int64), 0, hi_chunk)
    hi = np.clip(np.floor((pts + margin) / chunk).astype(np.int64), 0, hi_chunk)
    # Coarse first: points that share a (lo, hi) box add the same chunks.
    boxes = np.unique(np.concatenate([lo, hi], axis=1), axis=0)
    out = set()
    for z0, y0, x0, z1, y1, x1 in boxes:
        for z in range(z0, z1 + 1):
            for y in range(y0, y1 + 1):
                for x in range(x0, x1 + 1):
                    out.add((z, y, x))
    return np.array(sorted(out), dtype=np.int64).reshape(-1, 3)


def chunk_keys_bbox(
    points_zyx: np.ndarray, margin: float, shape: tuple[int, int, int], chunk: int = 128
) -> np.ndarray:
    """Every chunk of the points' bounding box grown by `margin` (for a reader that reads whole boxes)."""
    pts = np.asarray(points_zyx, dtype=np.float64).reshape(-1, 3)
    pts = pts[np.isfinite(pts).all(axis=1)]
    if len(pts) == 0:
        return np.zeros((0, 3), dtype=np.int64)
    hi_chunk = (np.asarray(shape, dtype=np.int64) - 1) // chunk
    lo = np.clip(np.floor((pts.min(0) - margin) / chunk).astype(np.int64), 0, hi_chunk)
    hi = np.clip(np.floor((pts.max(0) + margin) / chunk).astype(np.int64), 0, hi_chunk)
    grids = np.meshgrid(
        *[np.arange(a, b + 1) for a, b in zip(lo, hi, strict=False)], indexing="ij"
    )
    return np.stack([g.ravel() for g in grids], axis=1).astype(np.int64)


def check_below(keys: np.ndarray, below_z: int, chunk: int = 128) -> None:
    """Raise if any chunk reaches z >= below_z (its last voxel row is (k + 1) * chunk - 1)."""
    if len(keys) and int(((keys[:, 0] + 1) * chunk - 1).max()) >= below_z:
        top = int(((keys[:, 0] + 1) * chunk - 1).max())
        raise ValueError(f"the plan reads up to z {top}, at or above {below_z}")


def _get(url: str, timeout: float = 120.0, tries: int = 4) -> bytes | None:
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as err:
            if err.code == 404:
                return None
            if attempt == tries - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == tries - 1:
                raise
    raise RuntimeError("unreachable")


def fetch(url: str, out_zarr: Path, keys: np.ndarray, threads: int = 16) -> dict:
    url = url.rstrip("/")
    level = out_zarr / "0"
    level.mkdir(parents=True, exist_ok=True)
    meta_raw = _get(f"{url}/0/.zarray")
    if meta_raw is None:
        raise FileNotFoundError(f"{url}/0/.zarray")
    meta = json.loads(meta_raw)
    if (
        meta.get("compressor") is not None
        or meta.get("dimension_separator") != "/"
        or meta.get("zarr_format") != 2
    ):
        raise ValueError(f"{url}/0 is not an uncompressed zarr v2 level with '/' keys")
    if meta.get("fill_value") not in (0, None):
        # An absent chunk is written as zeros below, which is the array's value there only for a zero fill.
        raise ValueError(
            f"{url}/0 has fill_value {meta.get('fill_value')!r}; absent chunks would be wrong"
        )
    (level / ".zarray").write_bytes(meta_raw)
    (out_zarr / ".zgroup").write_text('{"zarr_format": 2}')
    chunk = tuple(int(c) for c in meta["chunks"])
    nbytes = int(np.prod(chunk)) * np.dtype(meta["dtype"]).itemsize

    def one(key):
        z, y, x = (int(k) for k in key)
        dest = level / str(z) / str(y) / str(x)
        if dest.is_file() and dest.stat().st_size == nbytes:
            return "kept", 0
        data = _get(f"{url}/0/{z}/{y}/{x}")
        absent = data is None
        if absent:
            data = bytes(nbytes)
        if len(data) != nbytes:
            raise ValueError(f"chunk {z}/{y}/{x}: {len(data)} bytes, expected {nbytes}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".part")
        tmp.write_bytes(data)
        tmp.replace(dest)
        return ("absent" if absent else "fetched"), (0 if absent else len(data))

    counts = {"fetched": 0, "absent": 0, "kept": 0}
    absent_keys = []
    total = 0
    with ThreadPoolExecutor(max_workers=threads) as pool:
        for key, (status, n) in zip(
            keys.tolist(), pool.map(one, keys.tolist()), strict=False
        ):
            counts[status] += 1
            total += n
            if status == "absent":
                absent_keys.append(key)
    record = {
        "url": url,
        "chunks": int(len(keys)),
        **counts,
        "bytes_fetched": total,
        "absent_keys": absent_keys,
    }
    previous = out_zarr / "fetch_record.json"
    history = json.loads(previous.read_text()) if previous.is_file() else []
    history.append(record)
    previous.write_text(json.dumps(history, indent=1))
    return record


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan")
    pl.add_argument("out", type=Path)
    pl.add_argument("--points", type=Path, required=True)
    pl.add_argument("--margin", type=float, required=True)
    pl.add_argument("--shape", type=int, nargs=3, required=True)
    pl.add_argument("--chunk", type=int, default=128)
    pl.add_argument("--below-z", type=int, default=None)
    pl.add_argument(
        "--bbox",
        action="store_true",
        help="every chunk of the points' grown bounding box",
    )
    fe = sub.add_parser("fetch")
    fe.add_argument("url")
    fe.add_argument("out_zarr", type=Path)
    fe.add_argument("plan", type=Path)
    fe.add_argument("--threads", type=int, default=16)
    a = p.parse_args(argv)
    if a.cmd == "plan":
        plan = chunk_keys_bbox if a.bbox else chunk_keys_near
        keys = plan(np.load(a.points), a.margin, tuple(a.shape), a.chunk)
        if a.below_z is not None:
            check_below(keys, a.below_z, a.chunk)
        a.out.write_text(json.dumps(keys.tolist()))
        print(f"{len(keys)} chunks, {len(keys) * a.chunk**3 / 2**30:.2f} GiB")
        return 0
    keys = np.array(json.loads(a.plan.read_text()), dtype=np.int64).reshape(-1, 3)
    record = fetch(a.url, a.out_zarr, keys, a.threads)
    print(json.dumps({k: v for k, v in record.items() if k != "absent_keys"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
