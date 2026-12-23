"""The starts of finding 154: finding 152's seeds at the letters' place, in a fixed order.

    atlas_seeds.py OUT.json --seeds PLACE_SEEDS.json

Finding 152 chose them by rule (`trace_seeds.py`: a node about every 40 in the three high-ranked windows, where the published
prediction is on) before anything was traced there. Order: the window ranked first in our look-first order, then the seed
nearest the window's middle. A start is a position only: our windings' normals are not passed on, because in the
crumpled parts they point anywhere.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import trace_seeds as ts  # noqa: E402


def order(seeds: list[dict], windows: list[dict]) -> list[dict]:
    """Each seed under its best-ranked window; within a window, by distance in nodes from the window's middle."""
    rank = {(w["winding"], w["x0"]): w["rank"] for w in windows}
    rows = [s["tile"][0] for s in seeds]
    middle = (min(rows) + max(rows)) / 2

    def key(s: dict) -> tuple:
        x0 = min(s["windows_x0"], key=lambda x: rank[(s["winding"], x)])
        column = (x0 + ts.WINDOW_PX / 2) / ts.analysis.PX_PER_NODE
        away = float(np.hypot(s["tile"][0] - middle, s["tile"][1] - column))
        return rank[(s["winding"], x0)], away, s["name"]

    return sorted(seeds, key=key)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)  # fmt: skip
    ap.add_argument("out", type=Path)
    ap.add_argument("--seeds", type=Path, required=True)
    a = ap.parse_args()
    place = json.loads(a.seeds.read_text())
    out = [{"name": s["name"], "xyz": s["xyz"]} for s in order(place["seeds"], place["windows"])]  # fmt: skip
    a.out.write_text(json.dumps({"finding": 154, "windows": place["windows"], "seeds": out}, indent=1) + "\n")  # fmt: skip
    print(len(out), "seeds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
