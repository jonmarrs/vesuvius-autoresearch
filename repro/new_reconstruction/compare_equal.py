"""Which volume teaches a fresh reader more? The equal-training runs of train_equal.py, scored on unseen papyrus.

A unit is one surface's part on the side of the cut that a fold did not train on. Its score is finding 158's: Pearson r
with the fine scan's map over 4 x 4 pixel cells, backgrounds taken off. The change is r(new) - r(old), averaged over
units and seeds. Two intervals guard it: one draws the scan's cubes again (would other papyrus say the same?), the
other is Student's t over the pairs of runs, one for each fold and seed (would other training runs say the same?).

    compare_equal.py OUT.json --data DATA --runs RUNS --seeds 1 2 3
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare as f158  # noqa: E402

FOLDS = ("low", "high")
GAIN = f158.GAIN


def t_interval(changes: np.ndarray) -> dict:
    """95% interval of the mean of the pairs' changes."""
    from scipy import stats

    n = len(changes)
    half = stats.t.ppf(0.975, n - 1) * changes.std(ddof=1) / np.sqrt(n)
    return {"pairs": n, "low": round(float(changes.mean() - half), 4), "high": round(float(changes.mean() + half), 4)}  # fmt: skip


def verdict(change: float, papyrus: dict, training: dict) -> str:
    """The registered table. A number that is not one is refused, not given a verdict."""
    given = (change, papyrus["low"], papyrus["high"], training["low"], training["high"])
    if not np.isfinite(given).all():
        raise ValueError(f"not finite: {given}")
    if change >= GAIN and min(papyrus["low"], training["low"]) > 0:
        return "NEW_TEACHES_MORE"
    if change <= -GAIN and max(papyrus["high"], training["high"]) < 0:
        return "NEW_TEACHES_LESS"
    if min(papyrus["low"], training["low"]) > -GAIN and max(papyrus["high"], training["high"]) < GAIN:  # fmt: skip
        return "ABOUT_THE_SAME"
    return "NOT_SHOWN"


def unit(ink: np.ndarray, cells: np.ndarray, maps: list[np.ndarray], cube: np.ndarray) -> dict | None:  # fmt: skip
    """The fine map and each run's map on the cells all of them cover, as sums by cube."""
    cells = np.logical_and.reduce([cells, *(np.isfinite(m) for m in maps)])
    if int(cells.sum()) < f158.MIN_CELLS:
        return None
    fine = f158.analysis.highpass(ink, cells)[cells]
    each = [f158.analysis.highpass(np.where(cells, m, 0.0), cells)[cells] for m in maps]
    return {"cells": int(cells.sum()), "cube": cube[cells], "sums": [f158.sums(fine, m) for m in each],
            "r": [float(np.corrcoef(fine, m)[0, 1]) for m in each]}  # fmt: skip


def measure(data: Path, runs: Path, seeds: list[int], scroll: str) -> dict:
    import train_equal

    units, labels = [], []
    for fold in FOLDS:
        for s, name, folder in f158.surfaces(data):
            if s != scroll:
                continue
            with np.load(data / "labels" / f"{name}.npz") as f:
                ink, use, z = f["ink"], f["use"], f["z"]
            other = "high" if fold == "low" else "low"
            cells = train_equal.side(z, use, other) if s == train_equal.TRAINED else use
            files = [runs / f"{arm}_{fold}_{seed}" / f"{name}.npy" for arm in ("old", "new") for seed in seeds]  # fmt: skip
            if not files[0].exists():
                continue
            ink = f158.analysis.block_mean(ink)
            got = unit(ink, cells, [np.load(p).astype(np.float32) for p in files], f158.cube_of_cells(f158.mesh_nodes(folder), cells.shape))  # fmt: skip
            if got is not None:
                units.append(got)
                labels.append((fold, name))
    n = len(seeds)
    r = np.array([u["r"] for u in units]).reshape(len(units), 2, n)
    of = {f: [k for k, (g, _) in enumerate(labels) if g == f] for f in FOLDS}
    if not all(of.values()):
        raise SystemExit(f"{scroll}: a fold has no surface to score")
    # one change for each fold and seed, over that fold's surfaces
    pairs = np.array([(r[of[f], 1] - r[of[f], 0]).mean(0) for f in FOLDS])
    cubes = np.unique(np.concatenate([u["cube"] for u in units]))
    summed = [(f158.by_cube(u["sums"][j], u["cube"], cubes), f158.by_cube(u["sums"][n + j], u["cube"], cubes)) for u in units for j in range(n)]  # fmt: skip
    mean = {arm: round(float(r[:, k].mean()), 4) for k, arm in enumerate(("old", "new"))}  # fmt: skip
    change = round(float((r[:, 1] - r[:, 0]).mean()), 4)
    papyrus, training = f158.interval(summed), t_interval(pairs.ravel())
    return {"units": len(units), "mean_r": mean, "change": change, "interval_papyrus": papyrus, "interval_training": training,
            "change_by_fold_and_seed": np.round(pairs, 4).tolist(), "verdict": verdict(change, papyrus, training),
            "by_unit": [{"fold": f, "surface": s, "cells": u["cells"], "old": np.round(x[0], 4).tolist(), "new": np.round(x[1], 4).tolist()}
                        for (f, s), u, x in zip(labels, units, r, strict=True)]}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--runs", type=Path, required=True)
    ap.add_argument("--seeds", type=int, nargs="+", required=True)
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists: this is measured once", file=sys.stderr)
        return 2
    records = {}
    for arm in ("old", "new"):
        for fold in FOLDS:
            for seed in args.seeds:
                r = json.loads((args.runs / f"{arm}_{fold}_{seed}" / "record.json").read_text())  # fmt: skip
                if (r["arm"], r["fold"], r["seed"]) != (arm, fold, seed):
                    raise SystemExit(f"{arm}_{fold}_{seed} holds another run")
                records[f"{arm}_{fold}_{seed}"] = r
    same = ("steps", "rate", "batch", "crops", "crops_with_ink")
    if any(len({r[k] for n, r in records.items() if f"_{fold}_" in n}) != 1 for k in same for fold in FOLDS):  # fmt: skip
        raise SystemExit("the arms were not trained alike")
    result: dict = {"runs": {n: {"last_loss": r["loss_by_250"][-1], "seconds": r["seconds"]} for n, r in records.items()}}  # fmt: skip
    for scroll in f158.SCROLLS:
        result[scroll] = measure(args.data, args.runs, args.seeds, scroll)
    result["verdict"] = result["PHerc0009B"]["verdict"]
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({s: {k: v for k, v in result[s].items() if k != "by_unit"} for s in f158.SCROLLS} | {"verdict": result["verdict"]}, indent=1))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
