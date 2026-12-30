"""Finding 164, amended before PHerc. 211 was read: could the letters' windows rank where they do by luck?

Registration: docs/preregistration/2026-12-29_known_text_v5.md, "Amendment".

    known_text_chance.py OUT PLACE.json > chance.json

OUT holds windings.txt and both layer orders' glyph.json, as known_text_v5.py reads them. The windings that hold at least
a tenth of the winner's letters are taken whole. Their windows' mean rank is set against that of every pair of equally
long runs of neighbouring windows on two other windings of the band; windings that hold any of the letters are left out.
"""

from __future__ import annotations

import json
import math
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from band_v5_record import windows  # noqa: E402
from known_text_v5 import Window, best, order, places  # noqa: E402

MAIN_SHARE = 0.10  # of the letters' cells: a winding that holds this much is one of the letters' windings
LINE = 0.05


def letters_windings(place: dict) -> tuple[list[str], set[str]]:
    """The windings that hold the letters, and every winding that holds any part of them."""
    cells = {w: v["place_cells"] for w, v in place["windows"].items()}
    total = sum(cells.values())
    return [w for w, c in cells.items() if c >= MAIN_SHARE * total], {w for w, c in cells.items() if c > 0}  # fmt: skip


def runs(
    ranks: dict[Window, int], length: int, without: set[str]
) -> list[tuple[str, float]]:
    """The mean rank of every run of `length` neighbouring windows on one winding."""
    by: dict[str, list[int]] = {}
    for w, x0 in sorted(ranks, key=lambda k: (int(k[0][1:]), k[1])):
        by.setdefault(w, []).append(ranks[w, x0])
    return [(w, sum(r[i : i + length]) / length) for w, r in by.items() if w not in without for i in range(len(r) - length + 1)]  # fmt: skip


def letters_rank(scores: dict[Window, float], place: dict) -> dict:
    main, touched = letters_windings(place)
    ranks = {k: i for i, k in enumerate(order(scores), 1)}
    held = {w: [r for k, r in ranks.items() if k[0] == w] for w in main}
    lengths = {len(r) for r in held.values()}
    if len(main) != 2 or len(lengths) != 1 or lengths == {0}:
        raise SystemExit(f"the test is for two windings with equally many windows, not {({w: len(r) for w, r in held.items()})}")  # fmt: skip
    seen = sum(map(sum, held.values())) / sum(map(len, held.values()))
    others = runs(ranks, lengths.pop(), touched)
    pairs = np.array([(a + b) / 2 for (v, a), (w, b) in combinations(others, 2) if v != w])  # fmt: skip
    p = (1 + int((pairs <= seen + 1e-9).sum())) / (1 + len(pairs))
    return {"windings": main, "ranks": {w: sorted(r) for w, r in held.items()}, "mean_rank": round(seen, 2), "windows": len(ranks),
            "pairs_elsewhere": len(pairs), "p": round(p, 5)}  # fmt: skip


def luck_of_the_best(rank: int, holding: int, count: int) -> float:
    """How often the best of `holding` windows would rank this high or higher if the ranking were drawn at random."""
    return round(1 - math.comb(count - holding, rank) / math.comb(count, rank), 4)


def check_whole(record: dict, names: list[str], what: str) -> None:
    if record["missing"] or sorted(record["windings"]) != sorted(names):
        raise SystemExit(f"{what}: {len(record['windings'])} of {len(names)} windings are scored, missing {record['missing']}")  # fmt: skip


def judge(reading: dict, reversed_: dict, place: dict, names: list[str]) -> dict:
    for record, what in ((reading, "reading"), (reversed_, "reversed")):
        check_whole(record, names, what)
    ours, control = windows(reading), windows(reversed_)
    held = places(place) & ours.keys()
    found = best(ours, held)
    if found is None:
        raise SystemExit("no scored window holds the place")
    test = letters_rank(ours, place)
    line = max(10, math.ceil(0.05 * len(ours)))
    return {
        "the_order_has_support": test["p"] <= LINE,
        "line": LINE,
        "reading": test,
        "luck_of_the_best_window": luck_of_the_best(found[0], len(held), len(ours)),
        "luck_of_the_registered_line": luck_of_the_best(line, len(held), len(ours)),
        "described": {"reversed": letters_rank(control, place)},
    }


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        raise SystemExit(__doc__)
    out, place = map(Path, argv)
    reading, reversed_, held = (json.loads(p.read_text()) for p in (out / "reading/glyph.json", out / "reversed/glyph.json", place))  # fmt: skip
    names = (out / "windings.txt").read_text().split()
    print(json.dumps(judge(reading, reversed_, held, names), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
