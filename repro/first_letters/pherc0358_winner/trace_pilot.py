"""Finding 152's pilot, measured: do villa's automatic tracers follow one sheet of PHerc. 0358, and how far?

The pilot traced one window away from the winners' letters (w029:1300). This reads what it left and writes one record:

- long_traces: single traces of 100 generations, and how much two of them on one winding agree;
- patches: pairs of patches that agree, lie on different sheets, or touch and part (trace_filter.py), whole and cut
  back to the rings nearest their seed;
- rounds: the joined surfaces of each round, their area, and for every two of them how they lie to each other;
- halves: the same comparison between surfaces joined from two random halves of the patches;
- crowding: how far apart the predicted sheets lie in the pilot window and in the windows that hold the letters. It
  uses our windings and the published surface prediction, and no surface or map of the winners;
- known_answer: the winners' surface put through the page pipeline (trace_pages.py to trace_vs_winners.py).

Two surfaces are compared on the same turn only. A node a sheet away can be the next turn of the same spiral, so the
angle about the scroll's axis is followed from node to node over each surface.

    trace_pilot.py OUT.json --pilot DIR --umbilicus JSON --finals READ_DIR --cache DIR
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import deque
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import trace_filter as tf  # noqa: E402
import trace_seeds as ts  # noqa: E402

analysis = tf.analysis
MIN_NODES = 1000  # smaller surfaces are counted, not compared
SAME, NEXT = 2.0, 10.0  # voxels: on the same sheet; at least about one sheet away
SIDEWAYS, REACH = 20.0, 60.0
RINGS = (8, 10, 12, 15, 19)
PLACE = ("w053:0", "w053:1300", "w054:1300")
WINDOW = "w029:1300"
PROFILE = 40  # voxels each way along the normal
SCRIPTS = ("trace_filter.py", "trace_starts.py", "trace_expand.py", "trace_seeds.py", "trace_pages.py",
           "trace_vs_winners.py", "trace_pilot.py", "run_trace.sh", "run_consensus.sh", "Dockerfile.tracer")  # fmt: skip
AREA = analysis.PX_PER_NODE**2 / 1e6  # million square voxels a node


def axis_of(umbilicus: Path) -> np.ndarray:
    points = json.loads(umbilicus.read_text())["control_points"]
    return np.array(sorted((p["z"], p["y"], p["x"]) for p in points), float)


def followed_angle(xyz: np.ndarray, valid: np.ndarray, axis: np.ndarray) -> np.ndarray:
    """Degrees about the axis, followed from node to node over the largest connected piece; NaN elsewhere."""
    from scipy import ndimage

    y = xyz[..., 1] - np.interp(xyz[..., 2], axis[:, 0], axis[:, 1])
    x = xyz[..., 0] - np.interp(xyz[..., 2], axis[:, 0], axis[:, 2])
    angle = np.degrees(np.arctan2(y, x))
    out = np.full(valid.shape, np.nan)
    label, count = ndimage.label(valid)
    if not count:
        return out
    piece = label == 1 + int(np.argmax(np.bincount(label.ravel())[1:]))
    start = tuple(int(v) for v in np.argwhere(piece)[0])
    out[start] = angle[start]
    todo = deque([start])
    while todo:
        r, c = todo.popleft()
        for a, b in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
            if 0 <= a < valid.shape[0] and 0 <= b < valid.shape[1] and piece[a, b] and np.isnan(out[a, b]):  # fmt: skip
                out[a, b] = out[r, c] + (angle[a, b] - angle[r, c] + 180) % 360 - 180
                todo.append((a, b))
    return out


class Surface:
    def __init__(self, xyz: np.ndarray, valid: np.ndarray, axis: np.ndarray):
        n, ok = analysis.grid_normals(xyz, valid)
        angle = followed_angle(xyz, valid, axis)
        keep = ok & valid & np.isfinite(angle)
        self.nodes = int(valid.sum())
        self.p, self.n, self.angle = xyz[keep], n[keep], angle[keep]

    @property
    def turns(self) -> float:
        return round(float(np.ptp(self.angle)) / 360, 2) if len(self.angle) else 0.0


def compare(a: Surface, b: Surface) -> dict | None:
    """Of A's nodes with B alongside on the same turn: the shares on B's sheet and at least about a sheet away."""
    from scipy.spatial import cKDTree

    off, turn = [], []
    for i, near in enumerate(cKDTree(b.p).query_ball_point(a.p, REACH + 5)):
        j = np.asarray(near, int)
        if not len(j):
            continue
        step = b.p[j] - a.p[i]
        along = step @ a.n[i]
        side = np.sqrt(np.maximum((step**2).sum(1) - along**2, 0.0))
        k = np.round((b.angle[j] - a.angle[i]) / 360)
        ok = (side < SIDEWAYS) & (np.abs(along) < REACH)
        for t in np.unique(k[ok]):
            m = np.flatnonzero(ok & (k == t))
            off.append(abs(along[m[np.argmin(side[m] ** 2 + along[m] ** 2)]]))
            turn.append(t)
    if not off:
        return None
    d, t = np.array(off), np.array(turn)
    # Whole turns are arbitrary per surface: take the turn on which most of A lies on B, else the one it is most beside.
    turns = np.unique(t)
    best = max(turns, key=lambda k: (int((d[t == k] <= SAME).sum()), int((t == k).sum())))  # fmt: skip
    d = d[t == best]
    same, away = float((d <= SAME).mean()), float((d > NEXT).mean())
    kind = (
        "both"
        if same >= tf.SHARE and away >= tf.SHARE
        else "one sheet"
        if same >= tf.AGREE
        else "other"
    )
    return {"alongside": round(len(d) / len(a.p), 2), "within_2": round(same, 2), "beyond_10": round(away, 2),
            "kind": kind}  # fmt: skip


def folders(path: Path) -> list[Path]:
    return sorted(p for p in path.iterdir() if (p / "x.tif").exists())


def surfaces(path: Path, axis: np.ndarray) -> dict[str, Surface]:
    out = {}
    for p in folders(path):
        xyz, valid = analysis.load_tifxyz(p)
        out[p.name.removeprefix("auto_grown_")] = Surface(xyz, valid, axis)
    return out


def tool_area(log: Path) -> float | None:
    """The joining tool's own estimate of what it made, in million square voxels: it also counts a surface's rim."""
    found = re.findall(r"area est: ([0-9.e+]+)", log.read_text(errors="replace"))
    return round(float(found[-1]) / 1e6, 2) if found else None


def round_of(path: Path, axis: np.ndarray) -> dict:
    s = surfaces(path / "surfaces", axis)
    big = [n for n in s if s[n].nodes >= MIN_NODES]
    pairs = {f"{p} / {q}": c for i, p in enumerate(big) for q in big[i + 1 :] if (c := compare(s[p], s[q]))}  # fmt: skip
    out = {"surfaces": {n: {"area": round(s[n].nodes * AREA, 2), "turns": s[n].turns,
                            "tool_area": tool_area(path / f"logs/consensus_auto_grown_{n}.log")} for n in big},
           "smaller_surfaces": len(s) - len(big), "pairs": pairs}  # fmt: skip
    if (path / "patches.json").exists():
        d = json.loads((path / "patches.json").read_text())
        out["patches"] = {k: d[k] for k in ("patches", "kept", "pairs", "patches_in_a_conflict")}  # fmt: skip
    return out


def round_of_links(path: Path, axis: np.ndarray) -> dict:
    """The comparison of one folder of surfaces (the two stricter settings)."""
    s = surfaces(path, axis)
    names = sorted(s)
    return {f"{p} / {q}": c for i, p in enumerate(names) for q in names[i + 1 :] if (c := compare(s[p], s[q]))}  # fmt: skip


def rounds(path: Path, axis: np.ndarray) -> dict:
    out = {}
    for n in range(20):
        if not (path / f"round_{n}").exists():
            break
        seeds = json.loads((path / f"seeds_{n}.json").read_text())["seeds"]
        out[f"round_{n}"] = {
            "new_seeds": len(seeds),
            **round_of(path / f"round_{n}", axis),
        }
    return out


def halves(repair: Path, kind: str, axis: np.ndarray) -> dict:
    out = {}
    for k in range(3):
        a, b = (
            surfaces(repair / f"{kind}{k}{h}" / "round_0/surfaces", axis) for h in "ab"
        )
        out[f"split_{k}"] = {f"{p} / {q}": c for p in a for q in b
                             if a[p].nodes >= MIN_NODES and b[q].nodes >= MIN_NODES and (c := compare(a[p], b[q]))
                             and c["alongside"] >= 0.1}  # fmt: skip
    kinds = [c["kind"] for s in out.values() for c in s.values()]
    return {**out, "count": {k: kinds.count(k) for k in ("one sheet", "both", "other")}}


def cut_back(traces: Path) -> dict:
    """The filter's counts on the patches as traced, and cut back to the rings nearest the seed."""
    import tifffile

    raw = {p.name: (*analysis.load_tifxyz(p), tifffile.imread(p / "generations.tif").astype(int)) for p in folders(traces)}  # fmt: skip
    out: dict = {"patches": len(raw), "rings": {}}
    for g in RINGS:
        patch = {n: tf.prepare(x, v & (q <= g)) for n, (x, v, q) in raw.items()}
        rel = tf.relations(patch)
        gone = set(tf.leave_out(rel["conflict"], rel["agree"]))
        pairs = {k: sum(map(len, v.values())) // 2 for k, v in rel.items()}
        nodes = sum(len(p[0]) for p in patch.values())
        out["rings"][str(g)] = {
            "pairs": pairs, "conflict_share": round(pairs["conflict"] / max(sum(pairs.values()), 1), 2),
            "patches_in_a_conflict": sum(map(bool, rel["conflict"].values())), "kept": len(raw) - len(gone),
            "area_kept_share": round(sum(len(p[0]) for n, p in patch.items() if n not in gone) / nodes, 2)}  # fmt: skip
    return out


def gaps(profile: np.ndarray) -> tuple[int, int | None] | None:
    """One line of the prediction across a sheet: the width of the sheet at its middle, and the gap to the nearest other."""
    mid = len(profile) // 2
    edge = np.diff(np.r_[0, profile.astype(int), 0])
    start, stop = np.flatnonzero(edge == 1), np.flatnonzero(edge == -1)
    here = [i for i in range(len(start)) if start[i] <= mid + 2 and stop[i] > mid - 2]
    if not here:
        return None
    i = min(here, key=lambda k: abs((start[k] + stop[k] - 1) / 2 - mid))
    gap = [int(start[i + 1] - stop[i])] if i + 1 < len(start) else []
    gap += [int(start[i] - stop[i - 1])] if i > 0 else []
    return int(stop[i] - start[i]), min(gap) if gap else None


def crowding(
    window: str, finals: Path, prediction: ts.Prediction, count: int = 3000
) -> dict:
    name, x0 = window.split(":")
    xyz, valid = analysis.load_tifxyz(finals / f"{name}.tifxyz")
    n, ok = analysis.grid_normals(xyz, valid)
    col = np.arange(valid.shape[1]) * analysis.PX_PER_NODE
    ok &= valid & (col >= int(x0)) & (col < int(x0) + ts.WINDOW_PX)
    nodes = np.flatnonzero(ok.ravel())
    nodes = np.random.default_rng(0).choice(
        nodes, min(count, len(nodes)), replace=False
    )
    p, m = xyz.reshape(-1, 3)[nodes], n.reshape(-1, 3)[nodes]
    line = np.arange(-PROFILE, PROFILE + 1)
    at = (
        np.rint(p[:, None] + line[None, :, None] * m[:, None])
        .astype(int)
        .reshape(-1, 3)
    )
    on = np.zeros(len(at), bool)
    keys, which = np.unique(at[:, ::-1] // ts.CHUNK, axis=0, return_inverse=True)
    which = which.ravel()
    for i, key in enumerate(keys):
        chunk = prediction._load((int(key[0]), int(key[1]), int(key[2])))
        if chunk is not None:
            q = at[which == i] % ts.CHUNK
            on[which == i] = chunk[q[:, 2], q[:, 1], q[:, 0]] >= ts.ON
    found = [g for row in on.reshape(len(nodes), -1) if (g := gaps(row)) is not None]
    gap = np.array([g for _, g in found if g is not None])
    return {"nodes": len(nodes), "on_the_prediction": round(len(found) / len(nodes), 2),
            "sheet_width_median": float(np.median([w for w, _ in found])),
            "gap_p10_p25_p50_p75": [float(v) for v in np.percentile(gap, [10, 25, 50, 75])],
            "share_with_a_gap_of_3_or_less": round(float((gap <= 3).sum() / len(found)), 2)}  # fmt: skip


def seconds(tsv: Path) -> dict:
    rows = [line.split("\t") for line in tsv.read_text().splitlines()]
    return {"traces": len(rows), "failed": sum(r[1] != "0" for r in rows),
            "seconds_each": round(sum(int(r[2]) for r in rows) / len(rows), 1)}  # fmt: skip


def long_traces(path: Path) -> dict:
    t = {p.name: analysis.load_tifxyz(p) for p in folders(path / "traces")}
    a, b = (t[n] for n in ("w029_r060_c100", "w029_r060_c140"))
    d = analysis.surface_distance(*a, *b)
    return {"generations": 100, "nodes": {n: int(v.sum()) for n, (_, v) in t.items()},
            "two_on_w029": {"covered": d["covered_fraction"], "within_2": d["fraction_within"]["2"]}}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("out", type=Path)
    ap.add_argument("--pilot", type=Path, required=True)
    ap.add_argument("--umbilicus", type=Path, required=True)
    ap.add_argument("--finals", type=Path, required=True)
    ap.add_argument("--cache", type=Path, required=True)
    a = ap.parse_args(argv)
    axis, prediction = axis_of(a.umbilicus), ts.Prediction(a.cache)
    known = json.loads((a.pilot / "x5c_page/run.json").read_text())
    out = {
        "finding": 152, "step": "pilot", "window": WINDOW, "registered_run": None,
        "long_traces": long_traces(a.pilot / "g100"),
        "patches_20_generations": {**seconds(a.pilot / "expand2/logs/traces.tsv"), **cut_back(a.pilot / "expand2/traces")},
        "unfiltered": rounds(a.pilot / "expand2", axis),
        "stricter_agreement": {k: round_of_links(a.pilot / f"repair/th/{k}_surfaces", axis) for k in ("d5l2", "d10l2")},
        "halves_filtered": halves(a.pilot / "repair", "half", axis),
        "halves_unfiltered": halves(a.pilot / "repair", "raw", axis),
        "filtered_20_generations": rounds(a.pilot / "expand3", axis),
        "filtered_11_generations": {**seconds(a.pilot / "expand4/logs/traces.tsv"), **rounds(a.pilot / "expand4", axis)},
        "crowding": {w: crowding(w, a.finals, prediction) for w in (WINDOW, *PLACE)},
        "known_answer": {"verdict": known["verdict"], **known["registered"]},
        "scripts_sha256": {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in SCRIPTS},
    }  # fmt: skip
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1) + "\n")
    print(a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
