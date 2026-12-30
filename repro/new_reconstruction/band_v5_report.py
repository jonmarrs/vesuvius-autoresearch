"""Finding 163's committed record: the four bands' numbers, and the predictions that numbers can settle.

band_v5_report.py FL_ROOT COMMIT > reports/band_reads_v5.json

A scroll without a record is listed with what its placement check gave, or as not read. The owner's look is not here: it
is asked for, and written into the report by hand.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from band_v5_record import placed

SCROLLS = ("PHerc0125", "PHerc0257", "PHerc0813", "PHerc0191")
STANDS = 5  # windows above every reversed one
STUDIO_R = (0.2, 0.6)  # predicted for the median map correlation on PHerc. 0125


def scroll(out: Path) -> dict:
    if not (out / "place.json").exists():
        return {"state": "NOT_STARTED"}
    place = {k: v for k, v in json.loads((out / "place.json").read_text()).items() if k != "rows"}  # fmt: skip
    if not placed(place):
        return {"state": "NOT_PLACED", "place": place}
    if not (out / "record.json").exists():
        return {"state": "NOT_READ", "place": place}
    record = json.loads((out / "record.json").read_text())
    stands = record["windows_above_every_reversed_one"] >= STANDS
    return (
        {"state": "READ", "stands_above_the_control": stands}
        | record
        | {"place": place}
    )


def predictions(scrolls: dict) -> dict:
    """True or false once settled, None while it is open. The fourth prediction, letters seen, is the owner's."""
    states = [s["state"] for s in scrolls.values()]
    stands = [s.get("stands_above_the_control") for s in scrolls.values()]
    r = scrolls["PHerc0125"].get("map_r_with_studio_old_volume", {}).get("median")
    checked = all("place" in s for s in scrolls.values())
    all_placed = False if "NOT_PLACED" in states else True if checked else None
    open_still = any(s in ("NOT_STARTED", "NOT_READ") for s in states)
    return {
        "all_four_pass_the_placement_check": {"given": 0.95, "came_true": all_placed},
        "at_least_one_stands_above_the_control": {"given": 0.35, "came_true": True if True in stands else None if open_still else False},
        "median_r_with_studio_on_0125_from_0.2_to_0.6": {"given": 0.65, "came_true": None if r is None else STUDIO_R[0] <= r <= STUDIO_R[1]},
    }  # fmt: skip


def report(root: Path, commit: str) -> dict:
    scrolls = {s: scroll(root / f"pherc{s[5:]}_band" / "work" / "v5_new_volume") for s in SCROLLS}  # fmt: skip
    return {
        "finding": 163,
        "registration": "docs/preregistration/2026-12-28_band_reads_v5.md",
        "registration_commit": commit,
        "scrolls": scrolls,
        "predictions": predictions(scrolls),
    }


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        raise SystemExit(__doc__)
    print(json.dumps(report(Path(argv[0]), argv[1]), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
