"""Finding 164: does the ranking of finding 163 find PHerc. 211's known letters in Reader V5's maps?

Registration: docs/preregistration/2026-12-29_known_text_v5.md.

    known_text_v5.py OUT PLACE.json STUDIO_GLYPH.json      OUT/verdict.json

OUT holds reading/glyph.json and reversed/glyph.json (triage/glyph.py's scores of both layer orders); PLACE is finding
138's record of the windows that hold the winner's letters; STUDIO_GLYPH is its scores of Studio's maps, described only.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from band_v5_record import windows  # noqa: E402

FIRST = 10  # the look-first page
HIGH_SHARE = 0.05  # finding 138's second line
MIN_PLACE_CELLS = 1000  # finding 138's: the winner's mask cells a window must hold
STANDS = 5  # finding 163's line: windows above every reversed one

Window = tuple[str, int]


def places(place: dict) -> set[Window]:
    return {(w, x["x0"]) for w, v in place["windows"].items() for x in v["by_window"] if x["place_cells"] >= MIN_PLACE_CELLS}  # fmt: skip


def order(scores: dict[Window, float]) -> list[Window]:
    """The look-first page's order: by score, ties by winding and place."""
    return sorted(scores, key=lambda k: (-scores[k], int(k[0][1:]), k[1]))


def best(scores: dict[Window, float], held: set[Window]) -> tuple[int, Window] | None:
    return next(((i, k) for i, k in enumerate(order(scores), 1) if k in held), None)


def verdict(rank: int, count: int, above_control: bool) -> str:
    if rank > max(FIRST, math.ceil(HIGH_SHARE * count)):
        return "RANKING_MISSES_THE_TEXT"
    return "RANKING_FINDS_IT_ABOVE_THE_CONTROL" if above_control else "RANKING_FINDS_IT_WITHIN_THE_CONTROL"  # fmt: skip


def judge(reading: dict, reversed_: dict, place: dict, studio: dict) -> dict:
    ours, control, before = (windows(r) for r in (reading, reversed_, studio))
    if ours.keys() != control.keys():
        raise SystemExit("the two layer orders do not score the same windows")
    held = places(place)
    found = best(ours, held)
    if found is None:
        raise SystemExit("no scored window holds the place")
    rank, window = found
    top = max(control.values())
    above = sum(v > top for v in ours.values())
    return {
        "verdict": verdict(rank, len(ours), ours[window] > top),
        "windows": len(ours),
        "windows_holding_the_place": len(held & ours.keys()),
        "best_place_window": {"winding": window[0], "x0": window[1], "glyph": ours[window], "reversed": control[window]},
        "its_rank": rank,
        "lines": {"first": FIRST, "high": max(FIRST, math.ceil(HIGH_SHARE * len(ours)))},
        "largest_reversed": top,
        "windows_above_every_reversed_one": above,
        "of_them_holding_the_place": sum(ours[k] > top for k in held & ours.keys()),
        "stands_above_the_control": above >= STANDS,
        "described": {
            "rank_in_studios_maps_of_the_old_volume": (best(before, held) or (None,))[0],
            "place_windows": [{"winding": k[0], "x0": k[1], "glyph": ours[k], "rank": i, "reversed": control[k], "studio": before.get(k)}
                              for i, k in enumerate(order(ours), 1) if k in held],
            "best_rank_among_reversed": (best(control, held) or (None,))[0],
        },
    }  # fmt: skip


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        raise SystemExit(__doc__)
    out, place, studio = map(Path, argv)
    read = [json.loads(p.read_text()) for p in (out / "reading/glyph.json", out / "reversed/glyph.json", place, studio)]  # fmt: skip
    result = judge(*read)
    (out / "verdict.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "described"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
