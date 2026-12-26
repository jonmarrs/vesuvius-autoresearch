"""Where a point of the first reconstruction lies in the new one: measured from the CT alone, no ink map is opened.

The two reconstructions have (almost) the same array shape and different z scales, about 0.33% apart, so an old position is up to 20
voxels off in the new volume. The mapping is new = old + D(old), D a cubic polynomial of the position, fitted to the
displacements between villa's published old-scan layers and the new volume drawn on the same surfaces.

    align.py fit OUT.json SCROLL    three rounds: tiles of every other surface fit D, the other surfaces check it
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from ct_store import OPEN_DATA, Volume, fetch
from scipy import fft
from surface import LAYERS, STEP, Mapping, Surface

SCROLLS = {
    "PHerc0343P": {
        "old": "20250521134555-8.640um-1.2m-116keV-masked.zarr",
        "new": "20261223151716-8.640um-1.2m-116keV-vctomo-pag1000-masked-fast-q1-c64-v0.3.2.vcd3d.zarr",
        "old_layers": "8.64um-1.2m-116keV-volume-20250521134555.zarr",
    },
    "PHerc0009B": {
        "old": "20250521125136-8.640um-1.2m-116keV-masked.zarr",
        "new": "20261223152530-8.640um-1.2m-116keV-vctomo-pag1000-masked-fast-q1-c64-v0.3.2.vcd3d.zarr",
        "old_layers": "8.64um-1.2m-116keV-volume-20250521125136.zarr",
    },
}
TILE = 128  # pixels: one chunk of the published layers
MIDDLE, UNIT = (
    4000.0,
    4000.0,
)  # position / UNIT - 1 keeps the polynomial's terms near one
FAR = 6.0  # voxels: a tile whose match lies farther than this from the current mapping is a wrong match
PEAK = 0.005  # the smallest phase-correlation peak believed: unrelated tiles reach 0.002, true matches 0.012 and more


POWERS = [(a, b, c) for a in range(4) for b in range(4 - a) for c in range(4 - a - b)]


def terms(p: np.ndarray) -> np.ndarray:
    """1, z, y, x, and every product of two or three of them: 20 terms."""
    q = (np.asarray(p, float) - MIDDLE) / UNIT
    z, y, x = q[..., 0], q[..., 1], q[..., 2]
    return np.stack([z**a * y**b * x**c for a, b, c in POWERS], -1)


def mapping_of(coefficients: list | np.ndarray) -> Mapping:
    k = np.asarray(coefficients, float)
    return lambda p: p + terms(p) @ k


def displacement(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, float]:
    """The d with b(x) = a(x - d), to a fraction of a voxel, and the height of the phase-correlation peak."""
    window = np.ones(1)
    for n in a.shape:
        window = np.multiply.outer(window, np.hanning(n + 2)[1:-1])
    window = window[0]
    fa, fb = (fft.rfftn((v - v.mean()) * window) for v in (a.astype(np.float64), b.astype(np.float64)))  # fmt: skip
    cross = fb * np.conj(fa)
    cross /= np.abs(cross) + 1e-6
    f = np.meshgrid(*[fft.fftfreq(n) for n in a.shape[:-1]], fft.rfftfreq(a.shape[-1]), indexing="ij")  # fmt: skip
    cross *= np.exp(-sum(q * q for q in f) / (2 * 0.12**2))
    c = fft.irfftn(cross, a.shape)
    top = np.array(np.unravel_index(int(c.argmax()), c.shape))
    d = top.astype(float)
    for k, n in enumerate(a.shape):
        side = [top.copy(), top, top.copy()]
        side[0][k] -= 1
        side[2][k] += 1
        low, mid, high = (np.log(max(c[tuple(s % a.shape)], 1e-12)) for s in side)
        if 2 * mid > low + high:
            d[k] += 0.5 * (low - high) / (low - 2 * mid + high)
        if d[k] > n / 2:
            d[k] -= n
    return d, float(c.max())


def old_tile(base: str, i: int, j: int, cache: Path) -> np.ndarray | None:
    """One 31 x 128 x 128 chunk of villa's published old-scan layers."""
    kept = cache / f"{i}_{j}"
    if not kept.exists():
        cache.mkdir(parents=True, exist_ok=True)
        kept.write_bytes(fetch(f"{base}/0/0/{i}/{j}") or b"")
    raw = kept.read_bytes()
    return np.frombuffer(raw, np.uint8).reshape(LAYERS, TILE, TILE) if raw else None


def places(surface: Surface, count: int, rng: np.random.Generator) -> list[tuple[int, int]]:  # fmt: skip
    """Tiles whose every pixel lies on the surface."""
    good = [(i, j) for i in range(surface.canvas[0] // TILE) for j in range(surface.canvas[1] // TILE)
            if surface.points(i * TILE, j * TILE, TILE, TILE)[2].all()]  # fmt: skip
    pick = rng.permutation(len(good))[:count]
    return [good[k] for k in sorted(pick)]


def measure(surface: Surface, tile: tuple[int, int], old: np.ndarray, volume: Volume, mapping: Mapping) -> dict | None:  # fmt: skip
    """How far the new volume's layers lie from the old ones on this tile, in layers, rows and columns, and in zyx."""
    row, col = tile[0] * TILE, tile[1] * TILE
    new = surface.layers(volume, row, col, TILE, TILE, mapping)
    if (old > 0).mean() < 0.95 or (new > 0).mean() < 0.95:
        return None
    d, peak = displacement(old, new)
    at, normal, _ = surface.points(row, col, TILE, TILE)
    c = TILE // 2
    down, right = (at[c + STEP, c] - at[c - STEP, c]) / (2 * STEP), (at[c, c + STEP] - at[c, c - STEP]) / (2 * STEP)  # fmt: skip
    moved = d[0] * normal[c, c] + d[1] * down + d[2] * right
    a, b = old[4:-4, 8:-8, 8:-8].ravel().astype(float), new[4:-4, 8:-8, 8:-8].ravel().astype(float)  # fmt: skip
    return {"at": at[c, c].tolist(), "flat": d.tolist(), "zyx": moved.tolist(), "peak": peak,
            "r_in_place": float(np.corrcoef(a, b)[0, 1])}  # fmt: skip


def fit(at: np.ndarray, want: np.ndarray) -> np.ndarray:
    """Least squares with the worst places down-weighted (Huber, half a voxel)."""
    x, weight = terms(at), np.ones(len(at))
    k = np.zeros((x.shape[1], 3))
    for _ in range(20):
        w = np.sqrt(weight)[:, None]
        k = np.linalg.lstsq(np.vstack([x * w, 1e-3 * np.eye(x.shape[1])]), np.vstack([want * w, k * 0]), rcond=None)[0]  # fmt: skip
        miss = np.linalg.norm(want - x @ k, axis=1)
        weight = np.minimum(1.0, 0.5 / np.maximum(miss, 1e-9))
    return k


def spread(rows: list[dict]) -> dict:
    flat = np.abs(np.array([r["flat"] for r in rows]))
    signed = np.array([r["flat"] for r in rows])
    return {"tiles": len(rows), "median_signed_layer_row_col": np.round(np.median(signed, 0), 3).tolist(),
            "median_absolute": np.round(np.median(flat, 0), 3).tolist(), "p95_absolute": np.round(np.percentile(flat, 95, axis=0), 3).tolist(),
            "median_r_in_place": round(float(np.median([r["r_in_place"] for r in rows])), 4)}  # fmt: skip


def believed(rows: list[dict]) -> list[dict]:
    return [
        r for r in rows if r["peak"] >= PEAK and max(abs(v) for v in r["flat"]) <= FAR
    ]


def fit_cmd(args: argparse.Namespace) -> dict:
    names = SCROLLS[args.scroll]
    volume = Volume(f"{OPEN_DATA}/{args.scroll}/volumes/{names['new']}", 0, args.data / "cache" / args.scroll / "new")  # fmt: skip
    folders = sorted((args.data / "published" / args.scroll / "segments").glob("*/mesh/*-8.64um.tifxyz"))  # fmt: skip
    surfaces = {f.parts[-3]: Surface(f) for f in folders}
    rng = np.random.default_rng(158)
    tiles = {n: places(s, args.tiles, rng) for n, s in surfaces.items()}
    start = json.loads(args.start.read_text())[args.scroll]
    at, want = np.array([r["p"] for r in start]), np.array([r["d"] for r in start])
    keep = np.abs(want - np.median(want, 0)).max(1) < 25
    # few places so far: a constant and a slope in z bring every tile within FAR
    line, few = np.zeros((len(POWERS), 3)), [POWERS.index((0, 0, 0)), POWERS.index((1, 0, 0))]  # fmt: skip
    line[few] = np.linalg.lstsq(terms(at[keep])[:, few], want[keep], rcond=None)[0]
    k, rounds = line, []
    for turn in range(3):
        rows: dict[str, list[dict]] = {}
        for name, surface in surfaces.items():
            base = f"{OPEN_DATA}/{args.scroll}/segments/{name}/surface-volumes/{names['old_layers']}"  # fmt: skip
            found = []
            for t in tiles[name]:
                old = old_tile(base, *t, args.data / "cache" / args.scroll / "old_layers" / name)  # fmt: skip
                got = measure(surface, t, old, volume, mapping_of(k)) if old is not None else None  # fmt: skip
                if got is not None:
                    found.append(got)
            rows[name] = found
            print(turn, name, spread(believed(found)) if believed(found) else "none", flush=True)  # fmt: skip
        order = sorted(rows)
        fitted = [r for n in order[::2] for r in believed(rows[n])]
        held = [r for n in order[1::2] for r in believed(rows[n])]
        rounds.append({"used": k.tolist(), "believed": len(fitted) + len(held), "measured": sum(map(len, rows.values())),
                       "surfaces_fitted": spread(fitted), "surfaces_held_out": spread(held),
                       "by_surface": {n: spread(believed(r)) for n, r in rows.items() if believed(r)}})  # fmt: skip
        if turn < 2:
            p = np.array([r["at"] for r in fitted])
            k = fit(p, terms(p) @ k + np.array([r["zyx"] for r in fitted]))
    return {"scroll": args.scroll, "mapping": "new = old + terms(old) @ coefficients, zyx voxels", "coefficients": k.tolist(),
            "tiles_a_surface": args.tiles, "rounds": rounds}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("command", choices=["fit"])
    ap.add_argument("out", type=Path)
    ap.add_argument("scroll", choices=sorted(SCROLLS))
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--start", type=Path, required=True, help="the first probe's shifts")  # fmt: skip
    ap.add_argument("--tiles", type=int, default=24)
    args = ap.parse_args(argv)
    result = fit_cmd(args)
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    for r in result["rounds"]:
        print({k: v for k, v in r.items() if k not in ("used", "by_surface")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
