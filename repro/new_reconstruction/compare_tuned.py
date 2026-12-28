"""Does Reader V5 read better after tuning on the new volumes? Scored where neither it nor the tuning was trained.

Two places: PHerc. 1447's windings w058 and w060 against people's ink labels (finding 160's score), and one winding of
PHerc. 0139 against villa's ink map of a finer scan. A score is the pixel ROC AUC. Each comparison is a mean over
places and training runs, first less second; its interval draws, together, squares of 512 pixels within each place and
the training runs. Runs with the same seed are drawn as a pair.

    compare_tuned.py verdict DATA 1447|SEGMENT RUNS OUT.json   RUNS/{old,new}_SEED/PLACE.npy, and for a segment of 0139
                                                               RUNS/v5_{old,new}/SEGMENT.npy (1447's are finding 160's)
    compare_tuned.py maps DATA SEGMENT MAP.npy ...             the score of each map of one of 0139's windings, printed
    compare_tuned.py others DATA 1447|SEGMENT RUNS OUT.json DIR ...   after the verdicts: other readers, one map a place
                                                               in each DIR, against Reader V5 on its better volume
    compare_tuned.py verdict ... --blur 8                      described only: the same with every map blurred first
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from compare_labelled import DRAWS, GAIN, WINDINGS, auc, counts, labels_of
from scipy.ndimage import gaussian_filter

CELL = 4  # pixels a side of the cells in which a surface's labels say what is usable
SURE_INK, SURE_BLANK = (
    128,
    64,
)  # as in the tuning: the fine map between the two is not scored
Parts = dict[
    str, list[np.ndarray]
]  # {place: one table of counts for each training run}


def verdict(change: float, low: float, high: float) -> str:
    if low > 0 and change >= GAIN:
        return "FIRST_READS_BETTER"
    if high < 0 and change <= -GAIN:
        return "SECOND_READS_BETTER"
    if low > -GAIN and high < GAIN:
        return "ABOUT_THE_SAME"
    return "NOT_SETTLED"


def change(first: Parts, second: Parts, seed: int = 161) -> dict:
    """First less second. A reader that was not trained here has one table a place, and stands against every run."""
    rng = np.random.default_rng(seed)
    runs = {len(t) for p in (first, second) for t in p.values()}
    if len(runs - {1}) > 1:
        raise ValueError(f"the two do not have the same number of runs: {sorted(runs)}")
    picked = rng.integers(0, max(runs), (DRAWS, max(runs)))
    places, drawn = {}, []
    for place in first:
        n = len(first[place][0])
        weight = rng.multinomial(n, np.full(n, 1 / n), size=DRAWS).astype(float)
        whole, means = [], []
        for tables in (first[place], second[place]):
            if any(len(t) != n for t in tables):
                raise ValueError(f"{place}: the maps were not scored on the same squares")  # fmt: skip
            whole.append([float(auc(t.sum(0))) for t in tables])
            each = np.stack([auc((weight @ t.reshape(n, -1)).reshape(DRAWS, 2, -1)) for t in tables], 1)  # fmt: skip
            means.append(each[:, 0] if len(tables) == 1 else np.take_along_axis(each, picked, 1).mean(1))  # fmt: skip
        drawn.append(means[0] - means[1])
        places[place] = {"first": np.round(whole[0], 4).tolist(), "second": np.round(whole[1], 4).tolist(),
                         "change": round(float(np.mean(whole[0]) - np.mean(whole[1])), 4), "squares": n}  # fmt: skip
        places[place]["exact"] = float(np.mean(whole[0]) - np.mean(whole[1]))
    mean = float(np.mean([p.pop("exact") for p in places.values()]))
    low, high = (float(v) for v in np.nanpercentile(np.mean(drawn, 0), [2.5, 97.5]))
    return {"places": places, "change": round(mean, 4), "interval": [round(low, 4), round(high, 4)], "verdict": verdict(mean, low, high)}  # fmt: skip


def fine_labels(data: Path, segment: str) -> tuple[np.ndarray, np.ndarray]:
    """(ink, what is scored) of a surface whose labels are villa's ink map of a finer scan."""
    with np.load(data / "labels" / f"{segment}.npz") as f:
        ink, use = f["ink"], f["use"]
    pixels = np.zeros(ink.shape, bool)
    whole = np.repeat(np.repeat(use, CELL, 0), CELL, 1)[: ink.shape[0], : ink.shape[1]]
    pixels[: whole.shape[0], : whole.shape[1]] = whole
    return ink >= SURE_INK, pixels & ((ink >= SURE_INK) | (ink <= SURE_BLANK))


def pages(data: Path, runs: Path, where: str) -> dict:
    """{place: (ink, what is scored, {arm: Reader V5's own map})}"""
    if where != "1447":
        return {where: (*fine_labels(data, where), {a: runs / f"v5_{a}" / f"{where}.npy" for a in ("old", "new")})}  # fmt: skip
    base, out = data / "p1447", {}
    for w in WINDINGS:
        ink, mask = labels_of(data, w)
        for a in ("old", "new"):
            layers = np.load(base / "layers" / a / f"{w}.npy", mmap_mode="r")
            mask = mask & (np.asarray(layers[layers.shape[0] // 2]) > 0)
        out[w] = (ink, mask, {a: base / "maps" / "v5" / f"{a}_{w}.npy" for a in ("old", "new")})  # fmt: skip
    return out


def blurred(path: Path, sigma: float) -> np.ndarray:
    m = np.load(path)
    return gaussian_filter(m.astype(np.float32), sigma) if sigma else m


def score(data: Path, runs: Path, where: str, blur: float = 0) -> dict:
    seeds = {a: sorted(p.name.split("_")[1] for p in runs.glob(f"{a}_*")) for a in ("old", "new")}  # fmt: skip
    if seeds["old"] != seeds["new"] or not seeds["old"]:
        raise SystemExit(f"the two arms do not have the same runs: {seeds}")
    tables: dict[str, Parts] = {}
    for place, (ink, use, v5) in pages(data, runs, where).items():
        for a in ("old", "new"):
            maps = {f"v5_{a}": [v5[a]], f"tuned_{a}": [runs / f"{a}_{s}" / f"{place}.npy" for s in seeds[a]]}  # fmt: skip
            for name, files in maps.items():
                tables.setdefault(name, {})[place] = [counts(blurred(f, blur), ink, use) for f in files]  # fmt: skip
    own = {a: float(np.mean([auc(t[0].sum(0)) for t in tables[f"v5_{a}"].values()])) for a in ("old", "new")}  # fmt: skip
    better = max(own, key=own.__getitem__)
    return {"seeds": seeds["new"], "v5_as_released": {a: round(v, 4) for a, v in own.items()}, "v5_better_on": better,
            "tuned_on_new_against_v5": change(tables["tuned_new"], tables[f"v5_{better}"]),
            "tuned_on_new_against_tuned_on_old": change(tables["tuned_new"], tables["tuned_old"]),
            "tuned_on_old_against_v5_on_old": change(tables["tuned_old"], tables["v5_old"])}  # fmt: skip


def score_others(data: Path, runs: Path, where: str, folders: list[Path]) -> dict:
    """Readers that no verdict is about, each against Reader V5 as released on the volume it reads best."""
    v5: dict[str, Parts] = {"old": {}, "new": {}}
    own: dict[str, Parts] = {f.name: {} for f in folders}
    for place, (ink, use, maps) in pages(data, runs, where).items():
        for a, path in maps.items():
            v5[a][place] = [counts(np.load(path), ink, use)]
        for f in folders:
            own[f.name][place] = [counts(np.load(f / f"{place}.npy"), ink, use)]
    better = max(v5, key=lambda a: float(np.mean([auc(t[0].sum(0)) for t in v5[a].values()])))  # fmt: skip
    return {"v5_better_on": better, "others": {n: change(p, v5[better]) for n, p in own.items()}}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = ap.add_subparsers(dest="what", required=True)
    v, m, o = (sub.add_parser(c) for c in ("verdict", "maps", "others"))
    for p in (v, m, o):
        p.add_argument("data", type=Path)
        p.add_argument("where", help="1447, or a segment of PHerc. 0139")
    for p in (v, o):
        p.add_argument("runs", type=Path)
        p.add_argument("out", type=Path)
    v.add_argument("--blur", type=float, default=0, help="pixels")
    o.add_argument("folders", type=Path, nargs="+")
    m.add_argument("maps", type=Path, nargs="+")
    args = ap.parse_args(argv)
    if args.what == "maps":
        ink, use = fine_labels(args.data, args.where)
        for path in args.maps:
            got = float(auc(counts(np.load(path), ink, use).sum(0)))
            print(json.dumps({"map": f"{path.parent.name}/{path.name}", "auc": round(got, 4)}))  # fmt: skip
        return 0
    if args.out.exists():
        print(f"{args.out} exists")
        return 2
    found = score(args.data, args.runs, args.where, args.blur) if args.what == "verdict" else score_others(args.data, args.runs, args.where, args.folders)  # fmt: skip
    result = {
        "gain_line": GAIN,
        "draws": DRAWS,
        "where": args.where,
        **({"blur": args.blur} if getattr(args, "blur", 0) else {}),
        **found,
    }
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
