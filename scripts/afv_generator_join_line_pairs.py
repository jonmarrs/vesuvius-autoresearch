"""Finding 140, addendum 10, described: the eighth review's construction for every close pair of distinct ScrollGT fibers.

Scan. In each of ScrollGT's fiber cubes, each annotated fiber's chains (a branched fiber gives several) are resampled
every 0.5 voxels and smoothed over 2 voxels, as villa's 777/261 test fits them. For each two chains of distinct fibers
that come within 1.5 voxels of each other, the distance from each sample of one to the other, and its median over every
24-voxel stretch of the first; the pair's figure is the smallest such median over both orders and all their chains.

Sweep, for each pair whose figure is at most PAIR_LINE: as the review of b8b66c13d builds 777/261, at every seam x
across the pair's closest stretch. The axis the first chain mostly runs along there is the seam's x; each chain's run
through x seam-73..seam+80 around where it crosses the seam, moved so the seam lies on the 512 border of two default
blocks and centred in a 1024 x 160 x 320 zone; block 0 given one chain up to its read limit (x 543) and block 1 the
other from its read start (x 480), each bent 1.6 voxels sideways over its last 4 voxels, opposite ways; both block
roles and both bend orders. For each placement, what main writes and what the trim writes at the checkout's
JOIN_MEDIAN (a3ada154c: 0.8) and at 1.0 (b8b66c13d's stitch.py differs from a3ada154c's only there). A path follows
whichever chain lies nearer its first and its last 10 voxels. Both main_joins and trim_joins count placements with a
path that follows a different chain at each end, regardless of path count. The original spliced measure additionally
requires the trim to write fewer paths than main.

Runs in villa's own package from a checkout of a3ada154c, with its stitch test module's zone(); villa's native readers
are replaced by stand-ins that fail if called (the stitch never calls them).

Usage: python -I scripts/afv_generator_join_line_pairs.py --villa VILLA/vesuvius --data SCROLLGT/data --record OUT
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

LINE_COMMIT = "a3ada154c"
LINE_STITCH_SHA256 = "12e1560b87dbfcbfafdadc357d2b440df9dd1bf6a16f8773990447516f71eb21"
STEP, SIGMA = 0.5, 2.0  # villa's _fitted_run
NEAR = 1.5  # the catalogue's MAX_MEDIAN: pairs never this close cannot join
WINDOW = 24.0  # voxels
PAIR_LINE = 1.0  # swept: pairs whose closest 24-voxel median is at most this
SPAN = 30.0  # voxels either side of the closest stretch's centre
BEFORE, AFTER = 73.0, 80.0  # each chain's run through x seam-73..seam+80
BEND, ENDS = 1.6, 10.0
MEDIANS = (0.8, 1.0)
ZONE = (1024, 160, 320)
STUBS = {
    "vc_object_store/__init__.py": "class _Missing:\n    def __init__(self, *a, **k):\n"
    "        raise RuntimeError('vc_object_store is a stand-in')\n"
    "ObjectStore = RegionSlice = RegionOptions = _Missing\n",
    "vc_reader/__init__.py": "",
    "vc_reader/resident.py": "def sample_array(*a, **k):\n    raise RuntimeError('vc_reader is a stand-in')\n",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def chains(d) -> dict[int, list[np.ndarray]]:
    """Each fiber's nodes as ordered chains between branch points and ends (ZYX), by fiber id."""
    out = {}
    for i, fid in enumerate(d["fiber_ids"]):
        lo, hi = int(d["fiber_offsets"][i]), int(d["fiber_offsets"][i + 1])
        e = d["edges"][d["edge_offsets"][i] : d["edge_offsets"][i + 1]] - lo
        adj: dict[int, list[int]] = {}
        for a, b in e:
            adj.setdefault(int(a), []).append(int(b))
            adj.setdefault(int(b), []).append(int(a))
        seen, runs = set(), []
        for s in [k for k, v in adj.items() if len(v) != 2] or list(adj)[:1]:
            for n in adj[s]:
                if (s, n) in seen:
                    continue
                run, prev, cur = [s, n], s, n
                seen.update({(s, n), (n, s)})
                while len(adj[cur]) == 2:
                    nxt = [k for k in adj[cur] if k != prev][0]
                    if (cur, nxt) in seen:
                        break
                    seen.update({(cur, nxt), (nxt, cur)})
                    run.append(nxt)
                    prev, cur = cur, nxt
                runs.append(run)
        pts = d["coords"][lo:hi].astype(float)
        out[int(fid)] = [pts[r] for r in runs if len(r) >= 2]
    return out


def fitted(nodes: np.ndarray) -> np.ndarray | None:
    """Resampled every STEP voxels of arc and smoothed over SIGMA, or None if shorter than WINDOW."""
    s = np.concatenate(
        [[0.0], np.cumsum(np.linalg.norm(np.diff(nodes, axis=0), axis=1))]
    )
    if s[-1] < WINDOW:
        return None
    t = np.arange(0.0, s[-1], STEP)
    q = np.stack([np.interp(t, s, nodes[:, k]) for k in range(3)], axis=1)
    return gaussian_filter1d(q, SIGMA / STEP, axis=0, mode="nearest")


def window_medians(dist: np.ndarray) -> np.ndarray:
    w = int(WINDOW / STEP)
    return np.array([np.median(dist[i : i + w]) for i in range(len(dist) - w + 1)])


def scan(d) -> list[dict]:
    """Every pair of distinct fibers within NEAR, with its smallest 24-voxel median and the two chains giving it."""
    runs = [
        (fid, q)
        for fid, cs in chains(d).items()
        for c in cs
        if (q := fitted(c)) is not None
    ]
    owner = np.concatenate([np.full(len(q), k) for k, (_f, q) in enumerate(runs)])
    tree = cKDTree(np.concatenate([q for _f, q in runs]))
    trees: dict[int, cKDTree] = {}
    best: dict[tuple[int, int], dict] = {}
    for k, (fa, qa) in enumerate(runs):
        near = {int(owner[i]) for hits in tree.query_ball_point(qa, NEAR) for i in hits}
        for j in sorted(near):
            fb = runs[j][0]
            if fb == fa:
                continue
            dist = trees.setdefault(j, cKDTree(runs[j][1])).query(qa)[0]
            if len(dist) < int(WINDOW / STEP):
                continue
            med = window_medians(dist)
            key = tuple(sorted((fa, fb)))
            if key not in best or med.min() < best[key]["closest"]:
                best[key] = {"pair": [fa, fb], "closest": float(med.min()), "chains": (k, j),
                             "within_1_vx": float(np.sum(dist <= 1.0) * STEP)}  # fmt: skip
    for b in best.values():
        b["runs"] = [runs[i][1] for i in b.pop("chains")]
    return list(best.values())


def run_through(p: np.ndarray, seam: float, near: np.ndarray) -> np.ndarray:
    """The run of ``p`` within x seam-BEFORE..seam+AFTER around its sample nearest x = seam among ``near``, in
    increasing x."""
    k = near[int(np.argmin(np.abs(p[near, 2] - seam)))]
    lo = hi = k
    while lo > 0 and seam - BEFORE <= p[lo - 1, 2] <= seam + AFTER:
        lo -= 1
    while hi < len(p) - 1 and seam - BEFORE <= p[hi + 1, 2] <= seam + AFTER:
        hi += 1
    r = p[lo : hi + 1]
    return r if r[0, 2] < r[-1, 2] else r[::-1]


def follows(points: np.ndarray, a: np.ndarray, b: np.ndarray) -> tuple[str, str]:
    """Which of the chains a and b (ZYX) lies nearer a written path's (XYZ) first and last ENDS voxels."""
    s = np.concatenate(
        [[0.0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    )
    out = []
    for part in (points[s <= ENDS], points[s >= s[-1] - ENDS]):
        da, db = (float(np.median(cKDTree(r[:, ::-1]).query(part)[0])) for r in (a, b))
        out.append("a" if da < db else "b")
    return out[0], out[1]


def placements(a_run: np.ndarray, b_run: np.ndarray):
    """Each placement of the pair: (seam, roles, bend, chain a, chain b, fitted blocks)."""
    dist = cKDTree(b_run).query(a_run)[0]
    w = int(WINDOW / STEP)
    c = int(np.argmin(window_medians(dist))) + w // 2
    half = int(SPAN / STEP)
    span = slice(max(0, c - half), min(len(a_run), c + half))
    axis = int(np.argmax(np.abs(a_run[span][-1] - a_run[span][0])))
    perm = [k for k in (0, 1, 2) if k != axis] + [axis]
    A, B = a_run[:, perm], b_run[:, perm]
    near_a = np.arange(len(A))[span]
    near_b = np.unique(cKDTree(B).query(A[span])[1])
    xs = A[span][:, 2]
    for seam in range(int(xs.min()) - 10, int(xs.max()) + 11):
        try:
            a = run_through(A, seam, near_a) + [0.0, 0.0, 512.0 - seam]
            b = run_through(B, seam, near_b) + [0.0, 0.0, 512.0 - seam]
        except ValueError:
            continue
        both = np.concatenate([a, b])
        if np.ptp(both[:, 0]) > ZONE[2] - 20 or np.ptp(both[:, 1]) > ZONE[1] - 10:
            continue
        centre = np.array([ZONE[2] / 2, ZONE[1] / 2, 0.0]) - np.array(
            [*(both[:, :2].min(0) + both[:, :2].max(0)) / 2, 0.0]
        )
        a, b = a + centre, b + centre
        for first, second, roles in ((a, b, "a|b"), (b, a, "b|a")):
            p0, p1 = first[first[:, 2] <= 543], second[second[:, 2] >= 480]
            if (
                len(p0) < 20
                or len(p1) < 20
                or p0[:, 2].max() < 530
                or p1[:, 2].min() > 495
            ):
                continue
            for bend in (BEND, -BEND):
                yield seam, roles, bend, a, b, (p0, p1)


def _joins(paths, a, b) -> bool:
    return any(
        len(set(follows(np.asarray(f["points"], float), a, b))) == 2 for f in paths
    )


def sweep(ts, stitch, a_run, b_run, tmp: Path) -> dict:
    """Each placement stitched in its own directories: a catalogue imports each block once."""
    rows = []
    for i, (seam, roles, bend, a, b, (p0, p1)) in enumerate(placements(a_run, b_run)):
        fit = [
            [("V", ts.hooked(p0, 543, offset=bend))],
            [("V", ts.hooked(p1, 480, offset=-bend))],
        ]
        main = ts.zone(tmp / f"{i}-main", ts.TALL_BLOCKS, fit, ZONE, trim=False)
        row = {
            "seam": seam,
            "roles": roles,
            "bend": bend,
            "main": ts.spans(main),
            "main_joins": _joins(main, a, b),
        }
        original = stitch.JOIN_MEDIAN
        try:
            for jm in MEDIANS:
                stitch.JOIN_MEDIAN = jm
                trimmed = ts.zone(tmp / f"{i}-trim-{jm}", ts.TALL_BLOCKS, fit, ZONE)
                joins = _joins(trimmed, a, b)
                row[str(jm)] = {
                    "trim": ts.spans(trimmed),
                    "trim_joins": joins,
                    "spliced": len(trimmed) < len(main) and joins,
                }
        finally:
            stitch.JOIN_MEDIAN = original
        rows.append(row)
    return {"placements": len(rows), "main_joins": sum(r["main_joins"] for r in rows),
            "trim_joins": {str(jm): sum(r[str(jm)]["trim_joins"] for r in rows) for jm in MEDIANS},
            "spliced": {str(jm): sum(r[str(jm)]["spliced"] for r in rows) for jm in MEDIANS},
            "rows": rows}  # fmt: skip


def villa_modules(villa: Path):
    """villa's stitch test module and stitch module from the checkout at ``villa`` (its vesuvius/ directory), with
    stand-ins for the native readers; the held temporary directory must outlive their use."""
    stitch_file = villa / "src/vesuvius/fiber_spline_generator/extend/stitch.py"
    test_file = villa / "tests/fiber_spline_generator/test_stitch.py"
    if sha(stitch_file) != LINE_STITCH_SHA256:
        raise SystemExit(f"gate failed: {stitch_file} is not {LINE_COMMIT}'s")
    held = tempfile.TemporaryDirectory(
        prefix="native_stubs_"
    )  # removed at exit, never moved
    stubs = Path(held.name)
    for name, text in STUBS.items():
        (stubs / name).parent.mkdir(parents=True, exist_ok=True)
        (stubs / name).write_text(text)
    sys.path[:0] = [str(villa / "src"), str(stubs), str(test_file.parent)]
    import test_stitch as ts  # noqa: PLC0415  (villa's)
    from vesuvius.fiber_spline_generator.extend import stitch  # noqa: PLC0415

    if (
        MEDIANS[0] != stitch.JOIN_MEDIAN
        or Path(stitch.__file__).resolve() != stitch_file.resolve()
    ):
        raise SystemExit("gate failed: the loaded stitch is not the checkout's")
    return held, ts, stitch


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "--villa", type=Path, required=True, help="a checkout's vesuvius/ directory"
    )
    ap.add_argument(
        "--data", type=Path, required=True, help="ScrollGT's data/ directory"
    )
    ap.add_argument("--record", type=Path, required=True)
    args = ap.parse_args()
    if args.record.exists():
        raise SystemExit(f"{args.record} exists: the record is written once")
    stitch_file = args.villa / "src/vesuvius/fiber_spline_generator/extend/stitch.py"
    test_file = args.villa / "tests/fiber_spline_generator/test_stitch.py"
    _held, ts, stitch = villa_modules(args.villa)
    cubes = sorted(
        p.name.removeprefix("fibers_")
        for p in args.data.glob("fibers_*")
        if (p / "skeleton.npz").exists()
    )
    start = time.perf_counter()
    out = {"finding": 140, "addendum": 10, "part": "pairs", "line_commit": LINE_COMMIT,
           "lines": {"step": STEP, "sigma": SIGMA, "near": NEAR, "window": WINDOW, "pair_line": PAIR_LINE,
                     "span": SPAN, "run": [BEFORE, AFTER], "bend": BEND, "ends": ENDS, "medians": list(MEDIANS)},
           "sha256": {"stitch": sha(stitch_file), "test_stitch": sha(test_file)},
           "cubes": cubes, "pairs_by_cube": {}, "swept": []}  # fmt: skip
    for cube in cubes:
        d = np.load(args.data / f"fibers_{cube}" / "skeleton.npz", allow_pickle=True)
        found = scan(d)
        v = np.array([p["closest"] for p in found]) if found else np.zeros(0)
        out["pairs_by_cube"][cube] = {"within_near": len(found), **{f"at_most_{t}": int((v <= t).sum())
                                                                     for t in (0.5, 0.75, 1.0)}}  # fmt: skip
        for p in sorted(found, key=lambda p: p["closest"]):
            if p["closest"] > PAIR_LINE:
                continue
            with tempfile.TemporaryDirectory() as tmp:
                a_run, b_run = p["runs"]
                result = sweep(ts, stitch, a_run, b_run, Path(tmp))
            row = {"cube": cube, "pair": p["pair"], "closest": round(p["closest"], 3),
                   "within_1_vx": p["within_1_vx"], **result}  # fmt: skip
            out["swept"].append(row)
            print(cube, p["pair"], f"closest {p['closest']:.3f}", "placements", result["placements"], "main joins",
                  result["main_joins"], "spliced", result["spliced"], flush=True)  # fmt: skip
    out["seconds"] = round(time.perf_counter() - start, 1)
    out["totals"] = {"pairs": len(out["swept"]), "placements": sum(r["placements"] for r in out["swept"]),
                     "spliced": {str(jm): sum(r["spliced"][str(jm)] for r in out["swept"]) for jm in MEDIANS},
                     "pairs_spliced": {str(jm): sum(r["spliced"][str(jm)] > 0 for r in out["swept"]) for jm in MEDIANS}}  # fmt: skip
    args.record.parent.mkdir(parents=True, exist_ok=True)
    args.record.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out["totals"]), flush=True)


if __name__ == "__main__":
    main()
