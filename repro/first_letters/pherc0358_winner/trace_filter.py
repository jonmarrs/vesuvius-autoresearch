"""Finding 152: the patches that may be joined, so that no two of them touch in one place and part in another.

Two patches that lie on each other in one place and a sheet apart in another cannot both follow one sheet: one of them
has jumped. On the pilot window 303 of 310 patches were in such a pair, and the surfaces joined from them changed sheet
over a quarter of what they shared. The rule needs no truth and no winners' data. It leaves out patches one at a time,
always the one with the most such pairs for its number of agreeing patches, until no such pair is left. What remains
agrees with itself, which is not proof that it is right: patches that all make the same jump pass.

    trace_filter.py TRACES OUT_DIR       copies the patches that stay, and writes OUT_DIR.json
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pherc343" / "mesh_step"))
import mesh_step_analysis as analysis  # noqa: E402

ON = 3.0  # voxels along the normal: on the same sheet
OFF = (
    8.0  # beyond this: on another (the sheets of this scroll lie about 12 voxels apart)
)
SHARE = 0.1  # of the nodes alongside: enough to count as touching, or as parting
AGREE = 0.9
SIDEWAYS = 15.0  # a node is alongside when the other patch's nearest node is this near sideways,
REACH = 60.0  # and this near along the normal
MIN_ALONGSIDE = 100  # nodes; an 11-generation patch has 400
MARGIN = 20.0

Patch = tuple[np.ndarray, np.ndarray]  # nodes and their normals


def prepare(xyz: np.ndarray, valid: np.ndarray) -> Patch:
    n, ok = analysis.grid_normals(xyz, valid)
    keep = ok & valid
    return xyz[keep], n[keep]


def offsets(a: Patch, b: Patch, tree=None) -> np.ndarray:
    """How far patch B lies from A's nodes along A's normal, at the nodes that have B alongside."""
    from scipy.spatial import cKDTree

    if not len(a[0]) or not len(b[0]):
        return np.zeros(0)
    near = ((a[0] >= b[0].min(0) - MARGIN) & (a[0] <= b[0].max(0) + MARGIN)).all(1)
    p, n = a[0][near], a[1][near]
    if not len(p):
        return np.zeros(0)
    d, i = (tree or cKDTree(b[0])).query(p)
    along = ((b[0][i] - p) * n).sum(1)
    side = np.sqrt(np.maximum(d**2 - along**2, 0.0))
    return np.abs(along[(side < SIDEWAYS) & (np.abs(along) < REACH)])


def relation(off: np.ndarray) -> str | None:
    """agree: on each other all along; conflict: they touch and part; apart: on different sheets."""
    if len(off) < MIN_ALONGSIDE:
        return None
    on, away = float((off <= ON).mean()), float((off > OFF).mean())
    if on >= SHARE and away >= SHARE:
        return "conflict"
    if on >= AGREE:
        return "agree"
    return "apart" if away >= AGREE else None


def relations(patches: dict[str, Patch]) -> dict[str, dict[str, set[str]]]:
    from scipy.spatial import cKDTree

    names = sorted(patches)
    trees = {n: cKDTree(patches[n][0]) if len(patches[n][0]) else None for n in names}
    out = {k: {n: set() for n in names} for k in ("agree", "conflict", "apart")}  # type: dict[str, dict[str, set[str]]]
    for i, p in enumerate(names):
        for q in names[i + 1 :]:
            kind = relation(offsets(patches[p], patches[q], trees[q]))
            if kind:
                out[kind][p].add(q)
                out[kind][q].add(p)
    return out


def leave_out(conflict: dict[str, set[str]], agree: dict[str, set[str]]) -> list[str]:
    """The patches to leave out, in order. Ties: more conflicts first, then the later name."""
    left = {n: set(v) for n, v in conflict.items()}
    gone: list[str] = []
    while any(left.values()):
        worst = max(left, key=lambda n: (len(left[n]) / (1 + len(agree[n] - set(gone))), len(left[n]), n))  # fmt: skip
        gone.append(worst)
        for other in left.pop(worst):
            left[other].discard(worst)
    return gone


def main(argv: list[str] | None = None) -> int:
    traces, out = map(Path, sys.argv[1:] if argv is None else argv)
    if out.exists():
        raise SystemExit(f"{out} exists")
    folders = sorted(p for p in traces.iterdir() if (p / "x.tif").exists())
    rel = relations({p.name: prepare(*analysis.load_tifxyz(p)) for p in folders})
    gone = leave_out(rel["conflict"], rel["agree"])
    out.mkdir(parents=True)
    for p in folders:
        if p.name not in gone:
            shutil.copytree(p, out / p.name, ignore=shutil.ignore_patterns("overlapping.json"))  # fmt: skip
    pairs = {k: sum(map(len, v.values())) // 2 for k, v in rel.items()}
    doc = {"finding": 152, "patches": len(folders), "pairs": pairs, "kept": len(folders) - len(gone),
           "patches_in_a_conflict": sum(map(bool, rel["conflict"].values())), "left_out": gone}  # fmt: skip
    out.with_suffix(".json").write_text(json.dumps(doc, indent=1) + "\n")
    print(
        f"{out}: {doc['kept']} of {len(folders)} patches kept, {pairs['conflict']} conflicting pairs"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
