"""How much of finding 158's gain does sharpness alone explain? Scores the two filtered arms of run_sharpness.sh.

    compare_sharpness.py OUT.json --data DATA

S is the old volume made as sharp as the new, B the new made as soft as the old. The shares are (S - old) / (new - old)
and (B - old) / (new - old), of the mean r over the surfaces, each score taken as in compare.py on the cells that all
four maps cover.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare as f158  # noqa: E402

ARMS = ("old", "new", "S", "B")


def shares(mean: dict[str, float]) -> dict[str, float]:
    gain = mean["new"] - mean["old"]
    return {k: round((mean[k] - mean["old"]) / gain, 3) for k in ("S", "B")}


def reading(share: dict[str, float]) -> str:
    """The plan's three readings, written before either arm was read."""
    if share["S"] >= 2 / 3 and share["B"] <= 1 / 3:
        return "SHARPNESS_EXPLAINS_IT"
    if share["S"] <= 1 / 3 and share["B"] >= 2 / 3:
        return "SHARPNESS_DOES_NOT_EXPLAIN_IT"
    return "IN_BETWEEN"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--data", type=Path, required=True)
    args = ap.parse_args(argv)
    if args.out.exists():
        return 2
    rows, sums = [], []
    for scroll, name, folder in f158.surfaces(args.data):
        maps = [args.data / "maps" / "ink9um" / f"{name}.tif", *(args.data / "sharpness" / a / f"{name}.tif" for a in ("S", "B"))]  # fmt: skip
        if not all(p.exists() for p in maps):
            continue
        got = f158.load(folder, "ink9um", maps)
        if got is None:
            continue
        fine, *each = got["maps"]
        cube = f158.cube_of_cells(f158.mesh_nodes(folder), got["cells"].shape)[got["cells"]] | (f158.SCROLLS.index(scroll) << 40)  # fmt: skip
        sums.append((cube, [f158.sums(fine, m) for m in each]))
        rows.append({"scroll": scroll, "surface": name, **{a: round(float(np.corrcoef(fine, m)[0, 1]), 4) for a, m in zip(ARMS, each, strict=True)}})  # fmt: skip
        print(rows[-1], flush=True)
    cubes = np.unique(np.concatenate([c for c, _ in sums]))
    table = [[f158.by_cube(s, c, cubes) for s in each] for c, each in sums]

    def between(a: str, b: str) -> dict:
        i, j = ARMS.index(a), ARMS.index(b)
        return f158.interval([(t[i], t[j]) for t in table])

    def over(scroll: str | None) -> dict:
        mean = {a: round(float(np.mean([w[a] for w in rows if scroll in (None, w["scroll"])])), 4) for a in ARMS}  # fmt: skip
        return {"mean_r": mean, "share_of_the_gain": shares(mean)}

    result = {"surfaces": len(rows), "all": over(None), "by_scroll": {s: over(s) for s in f158.SCROLLS},
              "interval_S_less_old": between("old", "S"), "interval_new_less_S": between("S", "new"),
              "interval_B_less_old": between("old", "B"), "interval_new_less_B": between("B", "new"), "by_surface": rows}  # fmt: skip
    result["reading"] = reading(result["all"]["share_of_the_gain"])
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "by_surface"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
