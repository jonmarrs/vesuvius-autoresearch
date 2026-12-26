"""Finding 158: does the new reconstruction make ink easier to read?

Registration: docs/preregistration/2026-12-25_new_reconstruction_ink.md.

The answer key is villa's published ink map of a SEPARATE, finer scan (2.2 or 2.4 microns) of the same surface, so it
favours neither coarse reconstruction. The score of a coarse map on a surface is Pearson r with that map, over cells of
4 x 4 pixels, after each map's broad background is taken off (finding 118's measure). The change is r(new) - r(old),
averaged over surfaces, each counting once.

    before OUT.json  the old maps only: the lines, fixed before any map of the new volume is made
    run    OUT.json  the registered comparison
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "first_letters" / "pherc343" / "mesh_step"))
import mesh_step_analysis as analysis  # noqa: E402

READERS = {"ink9um": "ink9um-hybrid3d2d-s43-20k", "reader_v3": "reader-v3"}
SCROLLS = ("PHerc0009B", "PHerc0343P")
GAIN = 0.02  # the smallest change in the mean r that is called one
PLACE = 512  # voxels: a cube of the scan is drawn whole by the bootstrap, whatever surfaces cross it
DRAWS = 4000
MIN_CELLS = 5000


def published(folder: Path) -> dict[str, Path]:
    """The fine map and each reader's old map among a surface's published files."""
    out = {}
    for f in sorted(folder.glob("*.tif")):
        m = re.search(r"-(\d\.\d+)um-.*-volume-\d{14}-\d{14}-(.*)-tile\d+", f.name)
        if m is None:
            continue
        if m[1] != "8.64":
            out["fine"] = f
        for reader, name in READERS.items():
            if m[1] == "8.64" and m[2] == name:
                out[reader] = f
    return out


def cells_of(
    image: np.ndarray, canvas: tuple[int, int]
) -> tuple[np.ndarray, np.ndarray]:
    """A map on 4 x 4 pixel cells of the coarse canvas, and the cells it covers whole."""
    import cv2

    value, there = image.astype(np.float32), (image > 0).astype(np.float32)
    if image.shape != canvas:
        size = (canvas[1], canvas[0])
        value, there = (cv2.resize(v, size, interpolation=cv2.INTER_AREA) for v in (value, there))  # fmt: skip
    return analysis.block_mean(value), analysis.block_mean(there) > 0.999


def cube_of_cells(nodes: np.ndarray, shape: tuple[int, int]) -> np.ndarray:
    """Which cube of the scan each cell lies in, by its nearest mesh node: one number a cube."""
    step = 20 / analysis.LATTICE
    i = np.minimum(np.rint((np.arange(shape[0]) + 0.5) / step).astype(int), nodes.shape[0] - 1)  # fmt: skip
    j = np.minimum(np.rint((np.arange(shape[1]) + 0.5) / step).astype(int), nodes.shape[1] - 1)  # fmt: skip
    c = np.maximum(nodes[np.ix_(i, j)], 0).astype(np.int64) // PLACE
    return (c[..., 0] << 20) | (c[..., 1] << 10) | c[..., 2]


def sums(fine: np.ndarray, other: np.ndarray) -> np.ndarray:
    return np.stack([np.ones_like(fine), fine, other, fine * other, fine * fine, other * other], -1)  # fmt: skip


def r_from(s: np.ndarray) -> np.ndarray:
    """Pearson r from summed (n, a, b, ab, aa, bb), along the last axis."""
    n, a, b, ab, aa, bb = (s[..., k] for k in range(6))
    with np.errstate(invalid="ignore", divide="ignore"):
        return (n * ab - a * b) / np.sqrt((n * aa - a * a) * (n * bb - b * b))


def by_cube(values: np.ndarray, cube: np.ndarray, cubes: np.ndarray) -> np.ndarray:
    """The sums within each of `cubes` (sorted): (cubes, 6)."""
    k = np.searchsorted(cubes, cube)
    return np.stack([np.bincount(k, values[:, c], len(cubes)) for c in range(values.shape[1])], -1)  # fmt: skip


def interval(pairs: list[tuple[np.ndarray, np.ndarray]], draws: int = DRAWS, seed: int = 158) -> dict:  # fmt: skip
    """95% interval of the mean change over surfaces, the cubes of the scan drawn with replacement.

    `pairs`: per surface, the (cubes, 6) sums of its old and its new map. A cube two surfaces cross is drawn for both,
    so a sheet that two of villa's surfaces share does not count as two pieces of evidence.
    """
    old, new = (
        np.stack([p[k] for p in pairs], 1) for k in (0, 1)
    )  # cubes, surfaces, 6
    rng, out = np.random.default_rng(seed), []
    for _ in range(draws):
        w = np.bincount(rng.integers(0, len(old), len(old)), minlength=len(old)).astype(float)  # fmt: skip
        out.append(np.nanmean(r_from(np.tensordot(w, new, 1)) - r_from(np.tensordot(w, old, 1))))  # fmt: skip
    low, high = np.percentile(out, [2.5, 97.5])
    return {"cubes": len(old), "low": round(float(low), 4), "high": round(float(high), 4)}  # fmt: skip


def verdict(change: float, ci: dict) -> str:
    """The registered table."""
    if change >= GAIN and ci["low"] > 0:
        return "NEW_READS_BETTER"
    if change <= -GAIN and ci["high"] < 0:
        return "NEW_READS_WORSE"
    if ci["low"] > -GAIN and ci["high"] < GAIN:
        return "ABOUT_THE_SAME"
    return "NOT_SHOWN"


def surfaces(data: Path) -> list[tuple[str, str, Path]]:
    return [(s, f.parent.name, f) for s in SCROLLS for f in sorted((data / "published" / s / "segments").glob("*/ink-detection"))
            if "fine" in published(f)]  # fmt: skip


def fine_cells(
    file: Path, canvas: tuple[int, int], kept: Path
) -> tuple[np.ndarray, np.ndarray]:
    """The fine map on the coarse cells. It is half a billion pixels, so the result is kept beside the data."""
    import tifffile

    if not kept.exists():
        kept.parent.mkdir(parents=True, exist_ok=True)
        value, there = cells_of(tifffile.imread(file), canvas)
        np.savez_compressed(kept, value=value, there=there, canvas=np.array(canvas), name=np.array(file.name))  # fmt: skip
    with np.load(kept) as f:
        if tuple(f["canvas"]) != canvas or str(f["name"]) != file.name:
            raise SystemExit(f"{kept} was made from another map or canvas")
        return f["value"], f["there"]


def load(folder: Path, reader: str, others: list[Path]) -> dict | None:
    """The fine map, the old map and any others on the cells that all of them cover, backgrounds taken off."""
    import tifffile

    files = published(folder)
    old = tifffile.imread(files[reader])
    canvas = (old.shape[0], old.shape[1])
    kept = folder.parents[4] / "cells" / f"{folder.parent.name}.npz"
    maps = [fine_cells(files["fine"], canvas, kept), *(cells_of(m, canvas) for m in (old, *(tifffile.imread(p) for p in others)))]  # fmt: skip
    if any(v.shape != maps[0][0].shape for v, _ in maps):
        raise SystemExit(f"{folder}: maps of different canvases")
    cells = np.logical_and.reduce([ok for _, ok in maps])
    if int(cells.sum()) < MIN_CELLS:
        return None
    return {"cells": cells, "maps": [analysis.highpass(v, cells)[cells] for v, _ in maps]}  # fmt: skip


def slid(folder: Path, reader: str) -> float | None:
    """r with the fine map moved half its canvas down: what two maps share when their letters cannot line up."""
    got = load(folder, reader, [])
    if got is None:
        return None
    c = got["cells"]
    full = [np.zeros(c.shape) for _ in range(2)]
    for f, m in zip(full, got["maps"], strict=True):
        f[c] = m
    k = c.shape[0] // 2
    both = c & np.roll(c, k, 0)
    return round(float(np.corrcoef(np.roll(full[0], k, 0)[both], full[1][both])[0, 1]), 4)  # fmt: skip


def before_cmd(args: argparse.Namespace) -> dict:
    rows = []
    for scroll, name, folder in surfaces(args.data):
        row: dict = {"scroll": scroll, "surface": name}
        for reader in READERS:
            got = load(folder, reader, [])
            if got is not None:
                row[reader] = {"r": round(float(np.corrcoef(*got["maps"])[0, 1]), 4), "cells": int(got["cells"].sum()),
                               "slid": slid(folder, reader)}  # fmt: skip
        rows.append(row)
        print(row, flush=True)
    return {"finding": 158, "step": "before", "surfaces": rows,
            "mean_r": {r: round(float(np.mean([w[r]["r"] for w in rows if r in w])), 4) for r in READERS},
            "mean_slid": {r: round(float(np.mean([w[r]["slid"] for w in rows if r in w])), 4) for r in READERS}}  # fmt: skip


def mesh_nodes(folder: Path) -> np.ndarray:
    import tifffile

    mesh = next((folder.parent / "mesh").glob("*-8.64um.tifxyz"))
    return np.stack([tifffile.imread(mesh / f"{k}.tif") for k in "zyx"], -1)


def one_reader(data: Path, maps: Path, reader: str) -> dict:
    """The change in r on every surface, its mean and interval, and the same by scroll."""
    rows, found = [], []
    for k, (scroll, name, folder) in enumerate(surfaces(data)):
        got = load(folder, reader, [maps / reader / f"{name}.tif"])
        if got is None:
            continue
        fine, old, new = got["maps"]
        cube = cube_of_cells(mesh_nodes(folder), got["cells"].shape)[got["cells"]] | (SCROLLS.index(scroll) << 40)  # fmt: skip
        found.append((k, cube, sums(fine, old), sums(fine, new)))
        r = [float(np.corrcoef(fine, v)[0, 1]) for v in (old, new)]
        rows.append({"scroll": scroll, "surface": name, "cells": len(fine), "old": round(r[0], 4), "new": round(r[1], 4),
                     "change": round(r[1] - r[0], 4), "old_with_new": round(float(np.corrcoef(old, new)[0, 1]), 4)})  # fmt: skip
        print(reader, rows[-1], flush=True)

    def over(keep: list[int]) -> dict:
        cubes = np.unique(np.concatenate([found[i][1] for i in keep]))
        pairs = [(by_cube(found[i][2], found[i][1], cubes), by_cube(found[i][3], found[i][1], cubes)) for i in keep]  # fmt: skip
        mean = {v: round(float(np.mean([rows[i][v] for i in keep])), 4) for v in ("old", "new")}  # fmt: skip
        return {"surfaces": len(keep), "mean_r": mean, "change": round(mean["new"] - mean["old"], 4), "interval_95": interval(pairs),
                "surfaces_better": sum(rows[i]["change"] > 0 for i in keep)}  # fmt: skip

    everything = over(list(range(len(rows))))
    return {"all": everything, "verdict": verdict(everything["change"], everything["interval_95"]),
            "by_scroll": {s: over([i for i, w in enumerate(rows) if w["scroll"] == s]) for s in SCROLLS}, "by_surface": rows}  # fmt: skip


def run_cmd(args: argparse.Namespace) -> dict:
    before = json.loads(args.before.read_text())
    checks = {}
    for scroll in SCROLLS:
        held = json.loads((args.align / f"{scroll}.json").read_text())["rounds"][-1]["surfaces_held_out"]  # fmt: skip
        checks[f"{scroll}_layers_lined_up"] = held["median_absolute"][0] <= 0.25 and held["p95_absolute"][0] <= 1.0  # fmt: skip
    for reader in READERS:
        checks[f"{reader}_all_maps"] = all((args.maps / reader / f"{n}.tif").exists() for _, n, _ in surfaces(args.data))  # fmt: skip
    out: dict = {"finding": 158, "checks": checks}
    if not all(checks.values()):
        return {**out, "verdict": "DOES_NOT_RUN"}
    out["primary_reader"] = "ink9um"
    out["readers"] = {r: one_reader(args.data, args.maps, r) for r in READERS}
    out["verdict"] = out["readers"]["ink9um"]["verdict"]
    out["old_mean_r_before"] = before["mean_r"]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("command", choices=["before", "run"])
    ap.add_argument("out", type=Path)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--maps", type=Path, help="run: the new maps, READER/SURFACE.tif")
    ap.add_argument("--align", type=Path, help="run: the folder of align.py's results")
    ap.add_argument("--before", type=Path, help="run: what `before` wrote")
    args = ap.parse_args(argv)
    if args.command == "run" and None in (args.maps, args.align, args.before):
        ap.error("run needs --maps, --align and --before")
    if args.out.exists():
        print(f"{args.out} exists: this is measured once", file=sys.stderr)
        return 2
    result = {"before": before_cmd, "run": run_cmd}[args.command](args)
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("surfaces", "readers")}))  # fmt: skip
    return 0 if result.get("verdict") != "DOES_NOT_RUN" else 1


if __name__ == "__main__":
    raise SystemExit(main())
