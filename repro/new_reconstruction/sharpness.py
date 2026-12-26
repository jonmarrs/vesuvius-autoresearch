"""Is it the reconstruction, or only its sharpness? Give one volume's layers the other's power spectrum.

    sharpness.py measure OUT.json --pair OLD.zarr NEW.zarr [--pair ...]   how much stronger each spatial frequency is
    sharpness.py filter  OUT.zarr IN.zarr --by OUT.json [--undo]          old layers made as sharp as the new; or, undone,
                                                                          new layers made as soft as the old

The filter depends on the size of the 3D frequency alone, moves nothing, and leaves the mean as it is.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from train_equal import PATCH, Layers

BINS = 32  # shells of |f| from 0 to 0.5 cycles a voxel; corners beyond 0.5 take the last shell's gain
PAD = 16
BLOCK = 512


def shells(shape: tuple[int, int, int], half: bool = True) -> np.ndarray:
    axes = [np.fft.fftfreq(n) for n in shape[:2]] + [np.fft.rfftfreq(shape[2]) if half else np.fft.fftfreq(shape[2])]  # fmt: skip
    return np.sqrt(sum(a * a for a in np.meshgrid(*axes, indexing="ij")))


def power(tile: np.ndarray) -> np.ndarray:
    """Mean power in each shell, the tile's edges faded out."""
    window = np.ones(1)
    for n in tile.shape:
        window = np.multiply.outer(window, np.hanning(n + 2)[1:-1])
    v = tile.astype(np.float64)
    p = np.abs(np.fft.fftn((v - v.mean()) * window[0])) ** 2
    k = np.minimum((shells(tile.shape, half=False) * 2 * BINS).astype(int), BINS - 1)  # type: ignore[arg-type]
    return np.bincount(k.ravel(), p.ravel(), BINS) / np.bincount(k.ravel(), minlength=BINS)  # fmt: skip


def measure(pairs: list[tuple[Path, Path]], tiles: int = 12, seed: int = 158) -> dict:
    rng, total, used = np.random.default_rng(seed), np.zeros((2, BINS)), 0
    for old, new in pairs:
        a, b = Layers(old), Layers(new)
        rows, cols = a.shape[1] // PATCH, a.shape[2] // PATCH
        found = 0
        for n in rng.permutation(rows * cols):
            x, y = a.chunk(n // cols, n % cols), b.chunk(n // cols, n % cols)
            if x is None or y is None or not x.all() or not y.all():
                continue
            total += np.stack([power(x), power(y)])
            found += 1
            if found == tiles:
                break
        used += found
    gain = np.sqrt(total[1] / total[0])
    return {"tiles": used, "gain_by_shell": np.round(gain, 5).tolist(), "shell_centres": ((np.arange(BINS) + 0.5) / (2 * BINS)).tolist()}  # fmt: skip


def response(shape: tuple[int, int, int], record: dict, undo: bool) -> np.ndarray:
    gain = np.asarray(record["gain_by_shell"])
    h = np.interp(shells(shape), record["shell_centres"], 1 / gain if undo else gain)
    h[0, 0, 0] = 1.0
    return h.astype(np.float32)


def apply(layers: np.ndarray, record: dict, undo: bool) -> np.ndarray:
    """A padded box filtered. Places with no CT (0) are filled with the box's mean first and are 0 again after."""
    import torch

    there = layers > 0
    if not there.any():
        return layers
    v = np.where(there, layers, layers[there].mean()).astype(np.float32)
    v = np.pad(v, ((PAD, PAD), (0, 0), (0, 0)), mode="reflect")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    f = torch.fft.rfftn(torch.from_numpy(v).to(device))
    out = torch.fft.irfftn(f * torch.from_numpy(response(v.shape, record, undo)).to(device), s=v.shape)  # fmt: skip
    clipped = np.rint(out[PAD:-PAD].cpu().numpy()).clip(1, 255).astype(np.uint8)
    return np.where(there, clipped, 0).astype(np.uint8)


def box(source: Layers, row: int, col: int, size: int) -> np.ndarray:
    """All 31 layers of a square that may run off the canvas (zeros there)."""
    out = np.zeros((source.shape[0], size, size), np.uint8)
    for i in range(row // PATCH, (row + size - 1) // PATCH + 1):
        for j in range(col // PATCH, (col + size - 1) // PATCH + 1):
            data = source.chunk(i, j) if i >= 0 and j >= 0 else None
            if data is None:
                continue
            r0, r1 = max(row, i * PATCH), min(row + size, (i + 1) * PATCH)
            c0, c1 = max(col, j * PATCH), min(col + size, (j + 1) * PATCH)
            out[:, r0 - row : r1 - row, c0 - col : c1 - col] = data[:, r0 - i * PATCH : r1 - i * PATCH, c0 - j * PATCH : c1 - j * PATCH]  # fmt: skip
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    m = sub.add_parser("measure")
    m.add_argument("out", type=Path)
    m.add_argument("--pair", nargs=2, type=Path, action="append", required=True)
    f = sub.add_parser("filter")
    f.add_argument("out", type=Path)
    f.add_argument("source", type=Path)
    f.add_argument("--by", type=Path, required=True)
    f.add_argument("--undo", action="store_true")
    args = ap.parse_args(argv)
    if args.command == "measure":
        record = measure([tuple(p) for p in args.pair])
        args.out.write_text(json.dumps(record, indent=1) + "\n")
        print(json.dumps(record))
        return 0
    from render import write_block, write_group

    if args.out.exists():
        return 0
    source, record = Layers(args.source, hold=128), json.loads(args.by.read_text())
    part = args.out.with_name(args.out.name + ".part")
    canvas = (source.shape[1], source.shape[2])
    write_group(part, canvas)
    for row in range(0, canvas[0], BLOCK):
        for col in range(0, canvas[1], BLOCK):
            done = apply(box(source, row - PAD, col - PAD, BLOCK + 2 * PAD), record, args.undo)[:, PAD:-PAD, PAD:-PAD]  # fmt: skip
            write_block(part, row, col, done[:, : canvas[0] - row, : canvas[1] - col])
    part.rename(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
