"""Finding 165's committed record: the verdict, what the registration says follows from it, and the predictions.

    reader_agreement_report.py FL_ROOT COMMIT > reports/reader_agreement_0358.json

Written before PHerc. 358's new volume was read.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from known_text_v5_report import ABOVE, MISSES, WITHIN  # noqa: E402

RUN = Path("pherc0358_band/work/v5_new_volume")
FOLLOWS = {
    "AGREEMENT_FINDS_THE_PLACE": "the four eligible scrolls' windows are ordered by the same number, as a place to start",
    "AGREEMENT_DOES_NOT_FIND_THE_PLACE": "the lead is closed and the pages keep the order of the windings",
    "NOT_READ": "no verdict",
}
FIRST_SHARE = 0.05


def predictions(v: dict) -> dict:
    ranking = v["described"]["finding_164s_verdict"]["verdict"]
    test = v["agreement"]
    given = dict(zip(FOLLOWS, (0.25, 0.72, 0.03), strict=True))
    return {
        **{k: {"given": g, "came_true": v["verdict"] == k} for k, g in given.items()},
        "a_window_of_the_place_ranks_in_the_first_5_percent": {
            "given": 0.40,
            "came_true": test["first_with_1000_cells"] <= -(-test["windows"] // round(1 / FIRST_SHARE)),
        },
        **{k: {"given": g, "came_true": ranking == k} for k, g in ((MISSES, 0.40), (WITHIN, 0.40), (ABOVE, 0.20))},
    }  # fmt: skip


def report(root: Path, commit: str) -> dict:
    v, record = (json.loads((root / RUN / f"{n}.json").read_text()) for n in ("verdict", "record"))  # fmt: skip
    names = (root / RUN / "windings.txt").read_text().split()
    if record["windings"] != len(names):
        raise SystemExit(f"the record has {record['windings']} of {len(names)} windings")  # fmt: skip
    return {
        "finding": 165,
        "registration": "docs/preregistration/2026-12-30_reader_agreement_0358.md",
        "registration_commit": commit,
        "result": v,
        "what_follows": FOLLOWS[v["verdict"]],
        "predictions": predictions(v),
        "read": record,
    }


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        raise SystemExit(__doc__)
    print(json.dumps(report(Path(argv[0]), argv[1]), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
