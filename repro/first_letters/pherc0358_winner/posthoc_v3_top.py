"""Finding 150, post hoc (after its record, not registered): question 2's ratio at smaller brightest shares.

The registered ratio uses the brightest 5% of a window's surface. In Reader V3's maps the place's letters are thin
strokes on a dim ground, far fewer pixels than 5% of a window, so this repeats the same measure
(`v3_vs_winners.stands_out`, finding 149's windows, place pixels and surface) at the brightest 1% and 0.5%, for V3
and Studio. It changes no verdict. Images are written to a scratch folder given as OUT_DIR and not kept.

usage: posthoc_v3_top.py OUT.json OUT_DIR --winner --zone --read --renders --maps --v3 --order ORDER.json --summary S
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v3_vs_winners as v3m  # noqa: E402

TOPS = (0.05, 0.01, 0.005)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("scratch", type=Path)
    for flag in (
        "--winner",
        "--zone",
        "--read",
        "--renders",
        "--maps",
        "--v3",
        "--order",
        "--summary",
    ):
        ap.add_argument(flag, type=Path, required=True)
    args = ap.parse_args(argv)
    order = json.loads(args.order.read_text())["order"]
    p = v3m.sv.place(args.winner, args.zone, args.read, args.renders, args.maps)
    look_args = argparse.Namespace(**vars(args))
    look_args.out = args.scratch / "unused.json"
    args.scratch.mkdir(parents=True, exist_ok=True)
    result = {}
    registered = v3m.stands_out
    for top in TOPS:
        # only the brightest share changes: TOP also sets look()'s window cutoff (the first 5%), which stays
        def at_top(values, surface, mask, top=top):
            saved, v3m.TOP = v3m.TOP, top
            try:
                return registered(values, surface, mask)
            finally:
                v3m.TOP = saved

        v3m.stands_out = at_top
        q2 = v3m.look(p, look_args, order)
        v3m.stands_out = registered
        result[str(top)] = [{"rank": w["rank"], "winding": w["winding"], "v3": w["v3"], "studio": w["studio"]}
                            for w in q2["windows"]]  # fmt: skip
    args.out.write_text(json.dumps({"finding": 150, "step": "post hoc: smaller brightest shares", **result}, indent=1)
                        + "\n")  # fmt: skip
    for top, ws in result.items():
        print(top, [(w["rank"], w["v3"]["ratio"], w["studio"]["ratio"]) for w in ws])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
