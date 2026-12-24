"""Grow surfaces from seed points with villa's published winding surface model (scrollprize/winding_surface_model).

villa's grower (`legacy/winding_surface_v4/patch_grow.py`, villa ecd2c46e6) predicts one sheet in a 192-voxel cube of CT, steps to the
overlapping cubes around it, and refuses a cube whose winding phase, embedding or shape does not agree with what is
already there. It reads the CT alone: no surface prediction, no spiral fit, no correction.

    atlas_grow.py OUT --seeds SEEDS.json [--only NAME ...] [--tiles N] [--radius N] [--skip-within VOXELS]

SEEDS.json: {"seeds": [{"name", "xyz": [x, y, z]}, ...]}, at level 0 of the CT. Without a "normal_xyz" the model's own
normal at the seed gives the first cube's direction.
Writes OUT/<name>/ (a tifxyz, nodes 5 voxels apart), OUT/thinned/<name>/ (every fourth node, the 20-voxel grid our
scoring reads) and OUT/<name>.json (what every cube did). A seed already grown is left alone.
"""

import argparse
import hashlib
import json
import os
import sys
import time
import types
import urllib.error
import urllib.request
from collections import Counter, OrderedDict
from dataclasses import asdict
from pathlib import Path
from threading import Lock

import numpy as np
import tifffile

CT = ("https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com/PHerc0358/volumes/"
      "20250821151737-9.362um-1.2m-113keV-masked.zarr/0")  # fmt: skip
SHAPE = (14744, 7783, 7783)
CHUNK = 128
NEEDS_GIB = 18  # a run beside another on the same GPU has crashed the other


class Chunks:
    """The CT at level 0 as an array that is read by slices: uncompressed 128-voxel chunks, kept on disk once fetched.

    A chunk the bucket does not hold is the mask's zero fill (404), and is recorded as an empty file.
    """

    def __init__(self, folder: Path, shape=SHAPE, url: str = CT, keep: int = 600):
        self.folder, self.shape, self.url, self.keep = folder, tuple(shape), url, keep
        self.held: OrderedDict[tuple, np.ndarray] = OrderedDict()
        self.lock = Lock()
        self.fetched = 0
        folder.mkdir(parents=True, exist_ok=True)

    def raw(self, key: tuple[int, int, int]) -> bytes:
        path = self.folder / ".".join(map(str, key))
        if path.exists():
            return path.read_bytes()
        for attempt in range(5):
            try:
                with urllib.request.urlopen(f"{self.url}/{'/'.join(map(str, key))}", timeout=60) as r:  # fmt: skip
                    data = r.read()
                if len(data) != CHUNK**3:
                    raise OSError(f"chunk {key}: {len(data)} bytes")
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    data = b""
                    break
                if attempt == 4:
                    raise
            except OSError:
                if attempt == 4:
                    raise
            time.sleep(2**attempt)
        part = path.with_name(f"{path.name}.{os.getpid()}.{id(data)}.part")
        part.write_bytes(data)
        part.replace(path)
        self.fetched += 1
        return data

    def chunk(self, key: tuple[int, int, int]) -> np.ndarray:
        with self.lock:
            if key in self.held:
                self.held.move_to_end(key)
                return self.held[key]
        data = self.raw(key)
        a = np.frombuffer(data, np.uint8).reshape((CHUNK,) * 3) if data else np.zeros((CHUNK,) * 3, np.uint8)  # fmt: skip
        with self.lock:
            self.held[key] = a
            while len(self.held) > self.keep:
                self.held.popitem(last=False)
        return a

    def __getitem__(self, box: tuple[slice, slice, slice]) -> np.ndarray:
        lo, hi = [s.start for s in box], [s.stop for s in box]
        out = np.zeros([b - a for a, b in zip(lo, hi, strict=True)], np.uint8)
        ranges = [range(a // CHUNK, (b - 1) // CHUNK + 1) for a, b in zip(lo, hi, strict=True)]  # fmt: skip
        for key in ((i, j, k) for i in ranges[0] for j in ranges[1] for k in ranges[2]):
            a = self.chunk(key)
            src, dst = [], []
            for n, low, high in zip(key, lo, hi, strict=True):
                b, e = max(low, n * CHUNK), min(high, (n + 1) * CHUNK)
                src.append(slice(b - n * CHUNK, e - n * CHUNK))
                dst.append(slice(b - low, e - low))
            out[tuple(dst)] = a[tuple(src)]
        return out


def write_tifxyz(folder: Path, xyz: np.ndarray, spacing: float, name: str) -> None:
    folder.mkdir(parents=True)
    for i, axis in enumerate("xyz"):
        tifffile.imwrite(folder / f"{axis}.tif", xyz[..., i].astype(np.float32), compression="zlib")  # fmt: skip
    ok = xyz[..., 2] > 0
    meta = {"type": "seg", "format": "tifxyz", "uuid": name, "scale": [1 / spacing] * 2,
            "bbox": [xyz[ok].min(0).tolist(), xyz[ok].max(0).tolist()], "source": "winding_surface_model"}  # fmt: skip
    (folder / "meta.json").write_text(json.dumps(meta))


def cropped(pts_zyx: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """The valid part of a grown grid, x y z last, with -1 where there is no surface."""
    r, c = np.where(valid)
    box = slice(r.min(), r.max() + 1), slice(c.min(), c.max() + 1)
    xyz = pts_zyx[box][..., ::-1].astype(np.float32).copy()
    xyz[~valid[box]] = -1
    return xyz


def thinned(xyz: np.ndarray, by: int = 4) -> np.ndarray:
    """Every `by`-th node each way, from the phase that keeps the most: the 20-voxel grid that findings 152 and 153 score."""
    grids = [xyz[i::by, j::by] for i in range(by) for j in range(by)]
    return max(grids, key=lambda g: int((g[..., 2] > 0).sum()))


def covered(xyz: list[float], folder: Path, within: float) -> str | None:
    """The first surface already grown in `folder` that passes within `within` voxels of a seed: its sheet is done."""
    for path in sorted(folder.glob("*.json")):
        surface = folder / path.stem
        if not surface.is_dir():
            continue
        p = np.stack([tifffile.imread(surface / f"{a}.tif") for a in "xyz"], -1)
        p = p[p[..., 2] > 0]
        if (
            len(p)
            and float(np.sqrt(((p - np.asarray(xyz)) ** 2).sum(1).min())) <= within
        ):
            return path.stem
    return None


def load(villa: Path, model: Path):
    """villa's grower and its model. The grower's own writer needs villa's compiled reader; ours stands in for it."""
    reader, tifxyz = types.ModuleType("vc_reader"), types.ModuleType("vc_reader.tifxyz")
    tifxyz.Surface = object  # type: ignore[attr-defined]
    reader.tifxyz = tifxyz  # type: ignore[attr-defined]
    sys.modules.update({"vc_reader": reader, "vc_reader.tifxyz": tifxyz})
    sys.path[:0] = [str(villa / "vesuvius/src"), str(villa / "dinovol")]
    from vesuvius.neural_tracing.winding_models.legacy.winding_surface_v4 import (
        patch_grow,  # fmt: skip
    )

    return patch_grow, patch_grow.load_surface_model(model, device="cuda")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)  # fmt: skip
    ap.add_argument("out", type=Path)
    ap.add_argument("--seeds", type=Path, required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--tiles", type=int, default=81)
    ap.add_argument("--radius", type=int, default=4)
    ap.add_argument("--skip-within", type=float, default=0.0, help="leave out a seed this close to a grown surface")  # fmt: skip
    ap.add_argument("--villa", type=Path, required=True)
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--ct", type=Path, required=True)
    a = ap.parse_args()
    import torch

    free = torch.cuda.mem_get_info()[0] / 2**30
    if free < NEEDS_GIB:
        print(f"{free:.1f} GiB of GPU memory free, {NEEDS_GIB} needed: pause what is using it first", file=sys.stderr)  # fmt: skip
        return 3
    a.out.mkdir(parents=True, exist_ok=True)
    grower, model = load(a.villa, a.model)
    ct = Chunks(a.ct)
    digest = hashlib.sha256(a.model.read_bytes()).hexdigest()
    for s in json.loads(a.seeds.read_text())["seeds"]:
        if (a.only and s["name"] not in a.only) or (
            a.out / f"{s['name']}.json"
        ).exists():
            continue
        on = covered(s["xyz"], a.out, a.skip_within) if a.skip_within else None
        if on:
            print(json.dumps({"skipped": s["name"], "already_on": on}), flush=True)
            continue
        t0, before = time.time(), ct.fetched
        torch.cuda.reset_peak_memory_stats()
        torch.manual_seed(0)
        normal = np.array(s["normal_xyz"][::-1], np.float32) if "normal_xyz" in s else None  # fmt: skip
        cfg = grower.GrowConfig(max_tiles=a.tiles, radius_tiles=a.radius)
        res = grower.grow_surface_from_seed(model, ct, np.array(s["xyz"][::-1], np.float32),
                                            seed_normal_zyx=normal, config=cfg)  # fmt: skip
        note = {"seed": s, "model_sha256": digest, "tiles_max": a.tiles, "radius_tiles": a.radius, "spacing": float(res.spacing),
                "nodes": int(res.valid.sum()), "area_vx2": int(res.valid.sum() * res.spacing**2), "seconds": round(time.time() - t0, 1),
                "chunks_fetched": ct.fetched - before, "gpu_peak_mib": round(torch.cuda.max_memory_allocated() / 2**20),
                "accepted": sum(t.accepted for t in res.tiles), "attempted": len(res.tiles),
                "reasons": dict(Counter(t.reason or "accepted" for t in res.tiles)), "seed_rc": list(map(int, res.seed_rc)),
                "guards": dict(Counter(e.kind for e in res.loop_closures)), "tiles": [asdict(t) for t in res.tiles]}  # fmt: skip
        if res.valid.any():
            xyz = cropped(res.pts_zyx, res.valid)
            write_tifxyz(a.out / s["name"], xyz, float(res.spacing), s["name"])
            write_tifxyz(a.out / "thinned" / s["name"], thinned(xyz), 4 * float(res.spacing), s["name"])  # fmt: skip
        (a.out / f"{s['name']}.json").write_text(json.dumps(note, default=float))
        print(json.dumps({"name": s["name"], **{k: v for k, v in note.items() if k not in ("tiles", "seed", "model_sha256")}}, default=float), flush=True)  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
