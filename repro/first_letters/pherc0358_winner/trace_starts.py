"""Finding 152: which patch the next joined surface starts from, chosen from the patches alone.

vc_grow_seg_from_segments grows one surface from one start patch. The rule: the patch that overlaps the most others
(vc_seg_add_overlap's lists, both ways; ties by name) starts the first surface; every patch that surface runs along is
then used up; the next start is the same choice among the patches left; and so on, so that each surface is a new sheet.
It stops when the best patch left overlaps fewer than MIN_PARTNERS others, at MAX_SURFACES, or after MAX_STARTS. A
surface of fewer than MIN_NODES nodes is a start that stalled and does not count.

A patch is used up by a surface when at least USED of its nodes lie within finding 110's 2 voxels of it. The patches come
through trace_filter.py, so one that touches a surface's sheet does not leave it elsewhere: a tenth is enough. At one
half, patches on a surface's edge started it over again, and copies of one surface took the places of other sheets.

    trace_starts.py TRACES ROUND_DIR        prints the next start patch's name, or nothing when the rule stops
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pherc343" / "mesh_step"))
import mesh_step_analysis as analysis  # noqa: E402

USED = 0.1
MIN_PARTNERS = 5
MAX_SURFACES = 6  # two sheets per window that holds the letters
MAX_STARTS = 12
MIN_NODES = 1000  # 0.4 million square voxels, two to three patches


def partners(lists: dict[str, set[str]]) -> dict[str, int]:
    """How many other patches each patch overlaps, an overlap named by either side counting once."""
    both: dict[str, set[str]] = {n: set() for n in lists}
    for n, others in lists.items():
        for o in others:
            if o in both and o != n:
                both[n].add(o)
                both[o].add(n)
    return {n: len(v) for n, v in both.items()}


def share_on(patch: tuple[np.ndarray, np.ndarray], surface: tuple[np.ndarray, np.ndarray]) -> float:  # fmt: skip
    """The share of a patch's nodes within 2 voxels of a surface (finding 110's distance)."""
    d = analysis.surface_distance(*patch, *surface)
    return float(d["fraction_within"][str(int(analysis.WITHIN))])


def next_start(counts: dict[str, int], used: set[str], started: set[str], kept: int) -> str | None:  # fmt: skip
    if kept >= MAX_SURFACES or len(started) >= MAX_STARTS:
        return None
    left = [n for n in counts if n not in used and n not in started]
    if not left:
        return None
    best = min(left, key=lambda n: (-counts[n], n))
    return best if counts[best] >= MIN_PARTNERS else None


def main(argv: list[str] | None = None) -> int:
    traces, folder = map(Path, sys.argv[1:] if argv is None else argv)
    patches = sorted(p for p in traces.iterdir() if (p / "x.tif").exists())
    lists = {}
    for p in patches:
        doc = p / "overlapping.json"
        lists[p.name] = set(json.loads(doc.read_text())["overlapping"]) if doc.exists() else set()  # fmt: skip
    started = {p.name for p in (folder / "consensus").iterdir()} if (folder / "consensus").exists() else set()  # fmt: skip
    surfaces = [analysis.load_tifxyz(p) for p in sorted((folder / "surfaces").iterdir())] if (folder / "surfaces").exists() else []  # fmt: skip
    used = set()
    for p in patches:
        one = analysis.load_tifxyz(p)
        if any(share_on(one, s) >= USED for s in surfaces):
            used.add(p.name)
    kept = sum(int(s[1].sum()) >= MIN_NODES for s in surfaces)
    name = next_start(partners(lists), used, started, kept)
    if name:
        print(name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
