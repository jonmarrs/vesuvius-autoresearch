"""Train villa's 9-micron reader network from nothing on one of the two volumes, and map the papyrus it never saw.

The two arms differ in the CT alone: for one seed and fold the starting weights, the crops, their order, the flips and
the labels are the same. The network and its input normalisation are villa's (`ink_9um`'s own configuration); its
released weights are not used, because they were learned from volumes of the old kind.

    train_equal.py OUT --data DATA --arm old|new --fold low|high --seed N --steps N

Fold `low` trains on the part of PHerc. 0009B below the cut in z and maps the part above it; `high` the reverse. Both
map PHerc. 0343P, which is never trained on. OUT gets one map a surface (cells of 4 x 4 pixels) and `record.json`.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

import numpy as np

CELL = 4
PATCH = 128
DEPTH = 17
FIRST = 7  # villa's window: layers 7 to 23 of the 31
JITTER = 2
CUT = 5150.0  # voxels in z, old volume: halves the area of PHerc. 0009B's surfaces
GAP = 100.0  # nothing within this of the cut is trained on or scored; a tile that holds a scored cell stays clear of training
TRAINED = "PHerc0009B"
INK_SHARE = 0.05  # a crop with this much of it over half certain counts as inked
BATCH = 32


class Layers:
    """A 31-layer group of packed 128-pixel chunks, the last few hundred held unpacked."""

    def __init__(self, folder: Path, hold: int = 256) -> None:
        meta = json.loads((folder / "0" / ".zarray").read_text())
        self.folder, self.shape, self.hold = folder / "0" / "0", tuple(meta["shape"]), hold  # fmt: skip
        self.packed = meta["compressor"] is not None
        self.held: OrderedDict[tuple[int, int], np.ndarray | None] = OrderedDict()
        self.lock = Lock()

    def chunk(self, i: int, j: int) -> np.ndarray | None:
        with self.lock:
            if (i, j) in self.held:
                self.held.move_to_end((i, j))
                return self.held[i, j]
        path, data = self.folder / str(i) / str(j), None
        if path.exists():
            raw = path.read_bytes()
            if self.packed:
                from numcodecs import Blosc

                raw = Blosc().decode(raw)
            data = np.frombuffer(raw, np.uint8).reshape(self.shape[0], PATCH, PATCH)
        with self.lock:
            self.held[i, j] = data
            while len(self.held) > self.hold:
                self.held.popitem(last=False)
        return data

    def crop(self, row: int, col: int, first: int) -> np.ndarray:
        out = np.zeros((DEPTH, PATCH, PATCH), np.uint8)
        for i in range(row // PATCH, (row + PATCH - 1) // PATCH + 1):
            for j in range(col // PATCH, (col + PATCH - 1) // PATCH + 1):
                data = self.chunk(i, j)
                if data is None:
                    continue
                r0, r1 = max(row, i * PATCH), min(row + PATCH, (i + 1) * PATCH)
                c0, c1 = max(col, j * PATCH), min(col + PATCH, (j + 1) * PATCH)
                out[:, r0 - row : r1 - row, c0 - col : c1 - col] = data[first : first + DEPTH, r0 - i * PATCH : r1 - i * PATCH, c0 - j * PATCH : c1 - j * PATCH]  # fmt: skip
        return out


def side(z: np.ndarray, use: np.ndarray, which: str) -> np.ndarray:
    """The usable cells on one side of the cut."""
    return use & ((z < CUT - GAP) if which == "low" else (z > CUT + GAP))


def whole_crops(cells: np.ndarray, step: int = 8) -> np.ndarray:
    """Top-left cells, every `step`, of the crops that lie wholly on `cells`: (n, 2)."""
    k = PATCH // CELL
    if min(cells.shape) < k:
        return np.zeros((0, 2), np.int64)
    total = np.pad(cells.astype(np.int64), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    full = total[k:, k:] - total[:-k, k:] - total[k:, :-k] + total[:-k, :-k] == k * k
    at = np.argwhere(full[::step, ::step]) * step
    return at


def inked(ink: np.ndarray, at: np.ndarray) -> np.ndarray:
    """Which of these crops hold enough ink, by the fine map."""
    h, w = ink.shape[0] // CELL, ink.shape[1] // CELL
    share = (ink[: h * CELL, : w * CELL] > 127).reshape(h, CELL, w, CELL).mean((1, 3))
    total = np.pad(share, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    k, (r, c) = PATCH // CELL, at.T
    return (total[r + k, c + k] - total[r, c + k] - total[r + k, c] + total[r, c]) / k**2 >= INK_SHARE  # fmt: skip


def draw(rng: np.random.Generator, every: np.ndarray, with_ink: np.ndarray, count: int) -> np.ndarray:  # fmt: skip
    """`count` crops (surface, row, col, first layer, turn, mirror): half of them from the inked ones."""
    half = count // 2
    rows = np.concatenate([every[rng.integers(0, len(every), count - half)], with_ink[rng.integers(0, len(with_ink), half)]])  # fmt: skip
    first = FIRST + rng.integers(-JITTER, JITTER + 1, count)
    return np.column_stack([rows, first, rng.integers(0, 4, count), rng.integers(0, 2, count)])  # fmt: skip


def turned(a: np.ndarray, turn: int, mirror: int) -> np.ndarray:
    a = np.rot90(a, turn, axes=(-2, -1))
    return a[..., ::-1] if mirror else a


def normalise(x):  # type: ignore[no-untyped-def]
    """villa's `normalize_robust` on a batch, on the GPU: cut at the 1st and 99th percentile, then median and MAD."""
    import torch

    flat = x.reshape(len(x), -1).float()
    n = flat.shape[1]

    def at(s, q):  # type: ignore[no-untyped-def]
        p = q * (n - 1)
        low = math.floor(p)
        return s[:, low] + (p - low) * (s[:, min(low + 1, n - 1)] - s[:, low])

    ordered = flat.sort(1).values
    low, high = at(ordered, 0.01)[:, None], at(ordered, 0.99)[:, None]
    before = flat.std(1, correction=0)[:, None]
    flat = flat.clamp(low, high)
    middle = at(ordered.clamp(low, high), 0.5)[:, None]
    mad = 1.4826 * at((flat - middle).abs().sort(1).values, 0.5)[:, None]
    spread = torch.where(before >= 1e-6, before, torch.where((high - low) / 2 >= 1e-6, (high - low) / 2, torch.ones_like(mad)))  # fmt: skip
    return ((flat - middle) / torch.where(mad < 1e-6, spread, mad)).reshape(x.shape)


def rate(step: int, steps: int, top: float, warm: int = 500) -> float:
    if step < warm:
        return top * (step + 1) / warm
    return top * 0.5 * (1 + math.cos(math.pi * (step - warm) / max(steps - warm, 1)))


def tiles_over(cells: np.ndarray, step: int = 64) -> list[tuple[int, int]]:
    """Every tile on the `step` grid that holds at least one of these cells."""
    h, w = cells.shape[0] * CELL, cells.shape[1] * CELL
    rows, cols = (range(0, max(n - PATCH, 0) + step, step) for n in (h, w))
    return [(r, c) for r in rows for c in cols if cells[r // CELL : (r + PATCH) // CELL, c // CELL : (c + PATCH) // CELL].any()]  # fmt: skip


class Study:
    """The surfaces, their layers in one arm, and what each may be used for in one fold."""

    def __init__(self, data: Path, arm: str, fold: str) -> None:
        self.names, self.layers, self.ink, self.score = [], [], [], []
        every, with_ink = [], []
        other = "high" if fold == "low" else "low"
        for scroll in (TRAINED, "PHerc0343P"):
            for folder in sorted((data / "published" / scroll / "segments").iterdir()):
                k = len(self.names)
                with np.load(data / "labels" / f"{folder.name}.npz") as f:
                    ink, use, z = f["ink"], f["use"], f["z"]
                self.names.append((scroll, folder.name))
                self.layers.append(Layers(data / ("old_layers" if arm == "old" else "layers") / f"{folder.name}.zarr"))  # fmt: skip
                self.ink.append(ink)
                self.score.append(side(z, use, other) if scroll == TRAINED else use)
                if scroll != TRAINED:
                    continue
                at = whole_crops(side(z, use, fold))
                rows = np.column_stack([np.full(len(at), k), at * CELL])
                every.append(rows)
                with_ink.append(rows[inked(ink, at)])
        self.every, self.with_ink = np.concatenate(every), np.concatenate(with_ink)

    def batch(self, drawn: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        x = np.empty((len(drawn), DEPTH, PATCH, PATCH), np.uint8)
        y = np.empty((len(drawn), PATCH, PATCH), np.uint8)
        for n, (k, r, c, first, turn, mirror) in enumerate(drawn.tolist()):
            x[n] = turned(self.layers[k].crop(r, c, first), turn, mirror)
            y[n] = turned(self.ink[k][r : r + PATCH, c : c + PATCH], turn, mirror)
        return x, y


def build(config: dict, seed: int):  # type: ignore[no-untyped-def]
    import torch
    from vesuvius.ink_detection.config import InkConfig
    from vesuvius.ink_detection.models.model import make_model

    torch.manual_seed(seed)
    return make_model(InkConfig.from_mapping(config))


def logits_of(model, x):  # type: ignore[no-untyped-def]
    import torch

    with torch.autocast("cuda", dtype=torch.bfloat16):
        out = model(normalise(x)[:, None])
    out = out["ink"] if isinstance(out, dict) else out
    out = out[0] if isinstance(out, (list, tuple)) else out
    return out.float().reshape(len(x), PATCH, PATCH)


def train(study: Study, model, seed: int, steps: int, top: float) -> list[float]:  # type: ignore[no-untyped-def]
    import torch

    optimiser = torch.optim.AdamW(model.parameters(), lr=top, weight_decay=1e-2)
    losses: list[float] = []

    def make(step: int) -> tuple[np.ndarray, np.ndarray]:
        return study.batch(draw(np.random.default_rng([seed, step]), study.every, study.with_ink, BATCH))  # fmt: skip

    model.train()
    with ThreadPoolExecutor(3) as pool:
        ahead = [pool.submit(make, s) for s in range(min(8, steps))]
        running = 0.0
        for step in range(steps):
            x, y = ahead.pop(0).result()
            if step + 8 < steps:
                ahead.append(pool.submit(make, step + 8))
            for group in optimiser.param_groups:
                group["lr"] = rate(step, steps, top)
            want = torch.from_numpy(y).cuda(non_blocking=True).float() / 255
            out = logits_of(model, torch.from_numpy(x).cuda(non_blocking=True))
            loss = torch.nn.functional.binary_cross_entropy_with_logits(out, want)
            optimiser.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimiser.step()
            running += float(loss.detach())
            if (step + 1) % 250 == 0:
                losses.append(round(running / 250, 5))
                running = 0.0
                print(f"step {step + 1} loss {losses[-1]}", flush=True)
    return losses


def infer(study: Study, model, k: int, batch: int = 64) -> np.ndarray:  # type: ignore[no-untyped-def]
    """The surface's map on 4 x 4 cells (0 to 1), NaN where no scored tile reached."""
    import torch

    cells, layers = study.score[k], study.layers[k]
    size = (cells.shape[0] * CELL + PATCH, cells.shape[1] * CELL + PATCH)
    total, weight = np.zeros(size, np.float32), np.zeros(size, np.float32)
    ramp = np.hanning(PATCH + 2)[1:-1].astype(np.float32)
    window = np.outer(ramp, ramp)
    tiles = tiles_over(cells)
    model.eval()
    with torch.no_grad(), ThreadPoolExecutor(3) as pool:
        groups = [tiles[i : i + batch] for i in range(0, len(tiles), batch)]
        for group, x in zip(groups, pool.map(lambda g: np.stack([layers.crop(r, c, FIRST) for r, c in g]), groups), strict=True):  # fmt: skip
            p = torch.sigmoid(logits_of(model, torch.from_numpy(x).cuda())).cpu().numpy()  # fmt: skip
            for (r, c), one in zip(group, p, strict=True):
                total[r : r + PATCH, c : c + PATCH] += one * window
                weight[r : r + PATCH, c : c + PATCH] += window
    with np.errstate(invalid="ignore", divide="ignore"):
        full = np.where(weight > 0, total / weight, np.nan)[: cells.shape[0] * CELL, : cells.shape[1] * CELL]  # fmt: skip
    return full.reshape(cells.shape[0], CELL, cells.shape[1], CELL).mean((1, 3))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--arm", choices=["old", "new"], required=True)
    ap.add_argument("--fold", choices=["low", "high"], required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--steps", type=int, required=True)
    ap.add_argument("--rate", type=float, default=3e-4)
    args = ap.parse_args(argv)
    if (args.out / "record.json").exists():
        print("already done")
        return 0
    import torch

    started = time.time()
    study = Study(args.data, args.arm, args.fold)
    config = torch.load(args.data / "models" / "ink9um-s43-020000.pth", map_location="cpu", weights_only=True)["config"]  # fmt: skip
    model = build(config, args.seed).cuda()
    print(f"crops {len(study.every)}, with ink {len(study.with_ink)}", flush=True)
    losses = train(study, model, args.seed, args.steps, args.rate)
    trained = time.time()
    args.out.mkdir(parents=True, exist_ok=True)
    for k, (_, name) in enumerate(study.names):
        if study.score[k].any():
            np.save(args.out / f"{name}.npy", infer(study, model, k).astype(np.float16))
    record = {"arm": args.arm, "fold": args.fold, "seed": args.seed, "steps": args.steps, "rate": args.rate, "batch": BATCH,
              "crops": len(study.every), "crops_with_ink": len(study.with_ink), "loss_by_250": losses,
              "seconds": {"train": round(trained - started), "map": round(time.time() - trained)},
              "gpu_gib": round(torch.cuda.max_memory_allocated() / 2**30, 2)}  # fmt: skip
    (args.out / "record.json").write_text(json.dumps(record, indent=1) + "\n")
    print(json.dumps({k: v for k, v in record.items() if k != "loss_by_250"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
