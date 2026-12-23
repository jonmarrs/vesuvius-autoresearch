"""Finding 154: do the surfaces grown at the letters agree with each other? Not registered; needs the frozen surfaces only.

    atlas_pairs.py OUT.json GROWN/thinned --umbilicus JSON

Finding 152's measure (`trace_pilot.compare`), as in the pilot. Nothing of the winners is read.
"""

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import atlas_pilot as ap_  # noqa: E402

tp = ap_.tp


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("surfaces", type=Path)
    ap.add_argument("--umbilicus", type=Path, required=True)
    a = ap.parse_args(argv)
    axis = tp.axis_of(a.umbilicus)
    grown = {}
    for p in tp.folders(a.surfaces):
        xyz, valid = tp.analysis.load_tifxyz(p)
        grown[p.name] = tp.Surface(xyz, valid, axis)
    each = ap_.pairs(grown, grown)
    out = {"finding": 154, "surfaces": len(grown), "pairs_possible": len(grown) * (len(grown) - 1) // 2, **ap_.summary(each), "each": each}  # fmt: skip
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "each"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
