"""Finding 164, after the fact: do two readers agree more on the windings that hold PHerc. 211's known letters?

    known_text_agreement.py OUT PLACE.json > reports/known_text_v5_agreement.json

Not registered: it was measured after the ranking had failed. OUT is known_text_v5.py's, with both layer orders' maps and
Studio's. Each winding gets Pearson's r of Reader V5's map with Studio's (band_v5_record.maps_agree), and the windings
that hold at least a tenth of the letters are placed in the order of that number. Reader V5's own two scores of the layer
order were tried in the same way and are kept beside it.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from band_v5_record import maps_agree  # noqa: E402
from known_text_chance import letters_windings  # noqa: E402


def standing(values: dict[str, float | None], main: list[str]) -> dict:
    """Where the letters' windings come when the windings are put in order, largest first; ties by winding."""
    known = {w: v for w, v in values.items() if v is not None}
    order = sorted(known, key=lambda w: (-known[w], int(w[1:])))
    ranks = {w: order.index(w) + 1 for w in main}
    last = max(ranks.values())
    luck = math.comb(last, len(main)) / math.comb(len(order), len(main))
    return {
        "windings": len(order),
        "median": round(float(np.median(list(known.values()))), 3),
        "letters": {w: {"value": round(known[w], 3), "rank": ranks[w]} for w in main},
        "luck_that_all_rank_this_high": round(luck, 4),
    }


def agreement(out: Path, place: dict) -> dict:
    import zarr

    main, _ = letters_windings(place)
    log = [json.loads(line) for line in (out / "log.jsonl").read_text().splitlines()]
    finder = {e["winding"]: e["its_own_finder"] for e in log}
    r: dict[str, dict[str, float | None]] = {"reading": {}, "reversed": {}}
    for name in finder:
        sheet = np.asarray(zarr.open(str(out / "sheet" / f"{name}_2.zarr"), mode="r")["0"][1]) > 0  # fmt: skip
        studio = np.load(out / "studio" / "maps" / f"{name}.npy")
        for order, by in r.items():
            by[name] = maps_agree(np.load(out / order / "maps" / f"{name}.npy"), studio, sheet)  # fmt: skip
    return {
        "finding": 164,
        "registered": False,
        "r_with_studio": standing(r["reading"], main),
        "r_of_the_reversed_read_with_studio": standing(r["reversed"], main),
        "its_own_finder_reading": standing({w: f["reading"] for w, f in finder.items()}, main),
        "its_own_finder_reading_less_reversed": standing({w: f["reading"] - f["reversed"] for w, f in finder.items()}, main),
    }  # fmt: skip


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        raise SystemExit(__doc__)
    print(json.dumps(agreement(Path(argv[0]), json.loads(Path(argv[1]).read_text())), indent=1))  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
