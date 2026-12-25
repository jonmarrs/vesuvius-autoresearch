"""Finding 157, looked at after the verdict: did the edge-following surfaces leave the winner's sheet, or lie beside it?

    posthoc_offsets.py OUT.json --winner-mesh TIFXYZ (--z BEGIN END | --zone JSON) --pair NAME OURS NEW ...

For each winding: the share of the winner's nodes that each surface passes within SAME_SHEET voxels, how far along the
winner's normal it lies there (the median) and its spread, and the share within 2 and 4 voxels once each surface's own
median offset is taken off (about what a constant depth shift could repair). --z takes PHerc. 211's surface in the band, --zone PHerc.
0358's letter zone. It changes no verdict.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare_0358 as f156  # noqa: E402
import geometry_0211 as g57  # noqa: E402

SAME_SHEET = 6.0  # voxels, as face_follow.py's NEAR_SHEET


def side_by_side(ours: np.ndarray, new: np.ndarray) -> dict:
    """ours, new: signed distances from the winner's nodes along their normals, inf where there is no surface."""
    out: dict = {}
    for name, d in (("ours", ours), ("new", new)):
        near = np.abs(d) <= SAME_SHEET
        middle = float(np.median(d[near]))
        q = np.percentile(d[near], [25, 75])
        out[name] = {"on_this_sheet": round(float(near.mean()), 4), "offset": round(middle, 2), "spread": round(float(q[1] - q[0]), 2),
                     "within": {str(t): round(float((np.abs(d) <= t).mean()), 4) for t in (2, 4)},
                     "within_after_its_offset": {str(t): round(float((np.abs(d - middle) <= t).mean()), 4) for t in (2, 4)}}  # fmt: skip
    a, b = np.abs(ours) <= SAME_SHEET, np.abs(new) <= SAME_SHEET
    out["left_the_sheet"], out["joined_the_sheet"] = round(float((a & ~b).mean()), 4), round(float((b & ~a).mean()), 4)  # fmt: skip
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--winner-mesh", type=Path, required=True)
    where = ap.add_mutually_exclusive_group(required=True)
    where.add_argument("--z", type=float, nargs=2)
    where.add_argument("--zone", type=Path)
    ap.add_argument("--pair", nargs=3, action="append", required=True, metavar=("NAME", "OURS", "NEW"))  # fmt: skip
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"{args.out} exists: it is not written over", file=sys.stderr)
        return 2
    if args.zone:
        nodes = f156.zone_nodes(args.winner_mesh, args.zone)
    else:
        nodes = g57.winner_nodes(args.winner_mesh, tuple(args.z))
    result = {"nodes": len(nodes["xyz"]), "windings": {}}
    for name, ours, new in args.pair:
        d = [f156.off(nodes, *f156.read_surface(Path(p))) for p in (ours, new)]
        result["windings"][name] = side_by_side(*d)
    args.out.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
