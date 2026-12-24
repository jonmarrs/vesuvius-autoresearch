"""Finding 154's pilot, measured: do surfaces of villa's winding surface model keep to one sheet of PHerc. 0358?

The pilot is the window `w029:1300`, far from the winners' letters. Nothing there says which sheet is right. Two things
can be compared, both with finding 152's measure (`trace_pilot.compare`, on nodes 20 voxels apart):

- the model's surfaces with each other, grown from separate seeds;
- the model's surfaces with the last ones finding 152 made there with villa's older tracers and its patch filter. The two
  methods share no code and no input but the scan: the older one follows the published surface prediction.

    atlas_pilot.py OUT.json --pilot DIR --older DIR --umbilicus JSON
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import trace_pilot as tp  # noqa: E402

RUNS = ("eight", "big", "full")  # full: at the registered size


def grown(pilot: Path, run: str, axis) -> dict[str, tp.Surface]:
    out = {}
    for p in tp.folders(pilot / run / "thinned"):
        xyz, valid = tp.analysis.load_tifxyz(p)
        out[f"{run}/{p.name}"] = tp.Surface(xyz, valid, axis)
    return out


def pairs(a: dict[str, tp.Surface], b: dict[str, tp.Surface]) -> dict[str, dict]:
    """Every pair with something alongside, seen from the first; within one set each pair once."""
    names = [(p, q) for i, p in enumerate(a) for q in (list(b)[i + 1 :] if a is b else b)]  # fmt: skip
    return {f"{p} / {q}": c for p, q in names if (c := tp.compare(a[p], b[q]))}


def summary(found: dict[str, dict]) -> dict:
    kinds = Counter(c["kind"] for c in found.values())
    return {"pairs": len(found), "one_sheet": kinds["one sheet"], "part_one_sheet_part_apart": kinds["both"], "other": kinds["other"]}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)  # fmt: skip
    ap.add_argument("out", type=Path)
    ap.add_argument("--pilot", type=Path, required=True)
    ap.add_argument("--older", type=Path, required=True, help="the older tracers' last round of joined surfaces")  # fmt: skip
    ap.add_argument("--umbilicus", type=Path, required=True)
    a = ap.parse_args(argv)
    axis = tp.axis_of(a.umbilicus)
    notes = {f"{run}/{n.stem}": json.loads(n.read_text()) for run in (*RUNS, "bare") for n in sorted((a.pilot / run).glob("*.json"))}  # fmt: skip
    ours = {run: grown(a.pilot, run, axis) for run in RUNS}
    older = {n: s for n, s in tp.surfaces(a.older, axis).items() if s.nodes >= tp.MIN_NODES}  # fmt: skip
    separate = pairs(ours["eight"], ours["eight"])
    crossed = pairs({**ours["eight"], **ours["big"], **ours["full"]}, older)
    out = {"finding": 154, "window": tp.WINDOW,
           "surfaces": {k: {x: n[x] for x in ("area_vx2", "seconds", "accepted", "attempted", "tiles_max", "guards", "gpu_peak_mib")} for k, n in notes.items()},
           "separate_seeds": {**summary(separate), "each": separate},
           "older_tracers": {"surfaces": {n: round(s.nodes * tp.AREA, 2) for n, s in older.items()}, **summary(crossed), "each": crossed},
           "large_against_the_eight": pairs({**ours["big"], **ours["full"]}, ours["eight"]),
           "large_against_each_other": pairs(ours["full"], ours["big"])}  # fmt: skip
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({"separate_seeds": summary(separate), "older_tracers": summary(crossed)}))  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
