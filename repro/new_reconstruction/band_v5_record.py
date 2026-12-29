"""Finding 163's record of one band: numbers only, no picture and no place of anything that looks like text.

band_v5_record.py --placed PLACE.json     exit 0 if the placement check meets its line
band_v5_record.py OUT STUDIO              OUT/record.json; STUDIO is the band's first read (work/studio_fulldense)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

MATCHED, MEDIAN, P90 = 0.9, 0.5, 1.5  # share of tiles; voxels
SMALL = 8  # maps are compared at one pixel per 8


def placed(p: dict) -> bool:
    return bool(p["measured"] >= 20 and p["matched"] >= MATCHED * p["measured"] and p["miss_median"] <= MEDIAN and p["miss_p90"] <= P90)  # fmt: skip


def windows(record: dict) -> dict[tuple[str, int], float]:
    return {(w, x["x0"]): x["glyph"] for w, xs in record["windings"].items() for x in xs if x["glyph"] is not None}  # fmt: skip


def first(scores: dict, n: int = 10) -> set:
    return set(sorted(scores, key=lambda k: (-scores[k], int(k[0][1:]), k[1]))[:n])


def ranks_agree(a: dict, b: dict) -> float | None:
    """Spearman's rank correlation over the windows both have."""
    both = sorted(a.keys() & b.keys())
    if len(both) < 3:
        return None
    x, y = (np.argsort(np.argsort([s[k] for k in both])) for s in (a, b))
    return round(float(np.corrcoef(x, y)[0, 1]), 3)


def small(prob: np.ndarray) -> np.ndarray:
    h, w = (n // SMALL * SMALL for n in prob.shape)
    return prob[:h, :w].astype(np.float32).reshape(h // SMALL, SMALL, w // SMALL, SMALL).mean((1, 3))  # fmt: skip


def maps_agree(a: np.ndarray, b: np.ndarray, sheet: np.ndarray) -> float | None:
    """Pearson's r of two maps of one winding, over cells wholly on the sheet."""
    on = small(sheet) > 0.999
    if on.sum() < 100:
        return None
    x, y = small(a)[on], small(b)[on]
    return round(float(np.corrcoef(x, y)[0, 1]), 3) if x.std() > 0 and y.std() > 0 else None  # fmt: skip


def spread(values: list) -> dict:
    v = np.array([x for x in values if x is not None], float)
    if not len(v):
        return {"n": 0}
    return {"n": len(v), "median": round(float(np.median(v)), 3), "p10": round(float(np.percentile(v, 10)), 3), "p90": round(float(np.percentile(v, 90)), 3)}  # fmt: skip


def record(out: Path, studio: Path) -> dict:
    import zarr

    place = json.loads((out / "place.json").read_text())
    log = [json.loads(line) for line in (out / "log.jsonl").read_text().splitlines()]
    finder = {e["winding"]: e["its_own_finder"] for e in log}
    ours = {o: windows(json.loads((out / o / "glyph.json").read_text())) for o in ("reading", "reversed")}  # fmt: skip
    before = windows(json.loads((studio / "glyph.json").read_text()))
    ink: dict[str, list] = {"reading": [], "reversed": []}
    with_studio, between = [], []
    for name in finder:
        sheet = np.asarray(zarr.open(str(out / "sheet" / f"{name}_2.zarr"), mode="r")["0"][1]) > 0  # fmt: skip
        maps = {o: np.load(out / o / "maps" / f"{name}.npy") for o in ink}
        for o, m in maps.items():
            ink[o].append(float((m[sheet] >= 0.5).mean()) if sheet.any() else None)
        between.append(maps_agree(maps["reading"], maps["reversed"], sheet))
        old = studio / "maps" / f"{name}.npy"
        with_studio.append(maps_agree(maps["reading"], np.load(old), sheet) if old.exists() else None)  # fmt: skip
    top = max(ours["reversed"].values(), default=float("inf"))
    return {
        "place": {k: v for k, v in place.items() if k != "rows"},
        "windings": len(finder),
        "its_own_finder_prefers_the_reading_order": sum(f["reading"] > f["reversed"] for f in finder.values()),
        "share_at_half_or_more": {o: spread(v) for o, v in ink.items()},
        "map_r_with_studio_old_volume": spread(with_studio),
        "map_r_reading_with_reversed": spread(between),
        "windows": {o: len(s) for o, s in ours.items()},
        "glyph": {o: spread(list(s.values())) | {"largest": max(s.values(), default=None)} for o, s in ours.items()},
        "windows_above_every_reversed_one": sum(v > top for v in ours["reading"].values()),
        "glyph_rank_r_with_studio": ranks_agree(ours["reading"], before),
        "first_ten_shared_with_studio": len(first(ours["reading"]) & first(before)),
    }  # fmt: skip


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        raise SystemExit(__doc__)
    if argv[0] == "--placed":
        p = json.loads(Path(argv[1]).read_text())
        ok = placed(p)
        print(json.dumps({k: v for k, v in p.items() if k != "rows"} | {"placed": ok}))
        return 0 if ok else 1
    out = Path(argv[0])
    (out / "record.json").write_text(json.dumps(record(out, Path(argv[1])), indent=1) + "\n")  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
