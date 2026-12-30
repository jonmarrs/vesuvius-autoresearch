"""Finding 164's committed record: the verdict, the test against luck, what the registration says follows, the predictions.

known_text_v5_report.py FL_ROOT COMMIT AMENDMENT_COMMIT > reports/known_text_v5.json

Written before PHerc. 211 was read. The look at the best place window is described in the report by hand.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from band_v5_report import SCROLLS
from known_text_chance import LINE, judge

RUN = Path("pherc0211_band_z7650/work/v5_new_volume")
PLACE = Path("pherc0211_control/work/band_triage/place.json")
ABOVE, WITHIN, MISSES = "RANKING_FINDS_IT_ABOVE_THE_CONTROL", "RANKING_FINDS_IT_WITHIN_THE_CONTROL", "RANKING_MISSES_THE_TEXT"  # fmt: skip


def follows(verdict: str, stands: bool, p: float) -> dict[str, bool]:
    """The registration's consequences for finding 163, with its amendment."""
    if verdict not in (ABOVE, WITHIN, MISSES):
        raise SystemExit(f"unknown verdict {verdict}")
    return {
        "a_low_count_above_the_control_is_weak_evidence_against_such_text": verdict == ABOVE,
        "the_order_of_the_look_first_pages_has_support": verdict != MISSES and p <= LINE,
        "known_text_reaches_the_line_of_five_windows": stands,
    }  # fmt: skip


def predictions(v: dict, p: float) -> dict:
    return {
        "the_place_ranks_in_the_first_ten": {"given": 0.50, "came_true": v["its_rank"] <= 10},
        "the_place_ranks_within_the_line": {"given": 0.70, "came_true": v["verdict"] != MISSES},
        **{k: {"given": g, "came_true": v["verdict"] == k} for k, g in ((ABOVE, 0.45), (WITHIN, 0.25), (MISSES, 0.30))},
        "the_band_stands_above_the_control": {"given": 0.40, "came_true": v["stands_above_the_control"]},
        "p_is_at_most_0.05": {"given": 0.65, "came_true": p <= LINE},
    }  # fmt: skip


def report(root: Path, commit: str, amendment: str) -> dict:
    def load(path: Path) -> dict:
        return json.loads((root / path).read_text())

    verdict, record = load(RUN / "verdict.json"), load(RUN / "record.json")
    names = (root / RUN / "windings.txt").read_text().split()
    if record["windings"] != len(names):
        raise SystemExit(f"the record has {record['windings']} of {len(names)} windings")  # fmt: skip
    chance = judge(load(RUN / "reading/glyph.json"), load(RUN / "reversed/glyph.json"), load(PLACE), names)  # fmt: skip
    p = chance["reading"]["p"]
    ink = {}
    for s in SCROLLS:
        path = root / f"pherc{s[5:]}_band/work/v5_new_volume/record.json"
        ink[s] = json.loads(path.read_text())["share_at_half_or_more"] if path.exists() else None  # fmt: skip
    return {
        "finding": 164,
        "registration": "docs/preregistration/2026-12-29_known_text_v5.md",
        "registration_commit": commit,
        "amendment_commit": amendment,
        "result": verdict,
        "against_luck": chance,
        "what_follows": follows(verdict["verdict"], verdict["stands_above_the_control"], p),
        "predictions": predictions(verdict, p),
        "read": record,
        "ink_share_of_finding_163s_bands": ink,
    }  # fmt: skip


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        raise SystemExit(__doc__)
    print(json.dumps(report(Path(argv[0]), *argv[1:]), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
