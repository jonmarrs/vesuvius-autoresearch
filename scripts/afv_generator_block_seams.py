"""Block seams in villa's automated fiber generator, and a fix that trims the ends a block's border cuts.

villa's `vesuvius.fiber_spline_generator` (PR #1934, merged 2026-11-01; VC3D's "Generate automated fibers...") cuts a
zone into blocks, each read with a 32-voxel margin, and stitches the blocks' splines in a catalogue. This runs one ScrollGT
cube as villa's generator would in three ways, each with villa main's stitching and with the fix:

  one:   the cube as one block (the reference);
  real:  the cube in 8 blocks of half its side, each predicted from its own CT crop (what a multi-block zone gets);
  same:  8 blocks cut from arm one's probability field (the stitching alone).

The fix (`trim_cut_ends`, in the villa patch beside this script's record) drops, at each end of a block's spline, the
points within `CUT_END` voxels of a border of the block that the volume continues past, unless that end lies at the
volume's own border. It is read from the patched villa source given by --patched-stitch, not copied here.

The prediction, spline and stitching code is the #1934 head 2d8577e (pure Python; finding 85 ran it). Its stitching
and prediction modules are byte-identical to villa main's and its spline module differs only by scipy -> vc_reader
calls (villa #2440), which needs villa's native build; `identity()` checks the first against the villa commit given.
Settings are villa's defaults: model Qualzz20/afv_fiber_9um at its recorded revision, threshold 60%, margin 32, no
mirroring, no --extend, join angle 45, minimum length 100, black distance 16 (no cube has any exterior black).

Usage (the generator's venv; CPU unless --device says otherwise):
  python -I scripts/afv_generator_block_seams.py run CUBE --work DIR --pr PR_SRC --villa VILLA --main REV \
      --patched-stitch PATH [--device cpu]
  python -I scripts/afv_generator_block_seams.py verdict --work DIR --out RECORD
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path
from typing import NamedTuple

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SG = Path(
    "/home/jon/openclaw-workspace/Neo-VM/projects/scrollgt"
)  # the sibling checkout, as finding 91 reads it
HELD_OUT = [
    "s3_00994_00494_01994_512",
    "s3_00994_01994_00494_512",
    "s3_00994_02494_01494_512",
    "s3_01994_01494_00994_512",
    "s3_01994_01994_01494_512",
    "s3_02994_02494_01994_512",
    "s3_03494_01494_00494_512",
    "s3_04494_00994_01494_512",
]
CT = Path("/home/jon/openclaw-workspace/Neo-VM/spiral_out/afv_gen/zarr")
REVISION = "e189af7507d16d85d510c372e33d798fc509bb59"
PR_HEAD = "2d8577ed"
# PR-head module -> villa main module, byte-identical
IDENTICAL = {
    f"extend/{m}.py": f"extend/{m}.py"
    for m in ("stitch", "catalog", "overlap", "candidates", "expander")
} | {"predict.py": "predict.py"}
THRESHOLD = 60.0
MAX_JOIN_ANGLE = 45.0
MIN_LENGTH = 100.0
BLACK_DISTANCE = 16.0
TOLS = (2.0, 4.0)
DUPLICATE = 1.5  # voxels: length beside a different same-family fiber
CROSSING_WINDOW = 40.0  # voxels of arclength each side of a face crossing
VARIANTS = ("main", "patched")
ARMS = ("one", "real", "same")


def identity(pr_src: Path, villa: Path, rev: str, patched_stitch: Path) -> list[str]:
    """Problems: the PR-head modules that must equal villa main's, and the patch adding only `trim_cut_ends`."""
    bad = []
    pkg = pr_src / "vesuvius" / "afv_spline_generator"
    for mine, theirs in IDENTICAL.items():
        main = subprocess.run(["git", "-C", str(villa), "show", f"{rev}:vesuvius/src/vesuvius/fiber_spline_generator/{theirs}"],
                              capture_output=True, check=True).stdout  # fmt: skip
        if (pkg / mine).read_bytes() != main:
            bad.append(f"{mine} differs from villa {rev[:9]}")
    main = subprocess.run(["git", "-C", str(villa), "show", f"{rev}:vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py"],
                          capture_output=True, check=True, text=True).stdout  # fmt: skip
    patched = patched_stitch.read_text()
    # The patch adds a comment and CUT_END after FAMILIES, and trim_cut_ends before _Frozen; nothing else.
    head, sep, rest = patched.partition('FAMILIES = {"V": 0, "H": 1}\n')
    constant_end = rest.find("CUT_END = ")
    function = rest.find("def trim_cut_ends(")
    frozen = rest.find("class _Frozen:")
    if not sep or constant_end < 0 or not 0 <= function < frozen:
        return bad + [
            "the patched stitch.py has no CUT_END or trim_cut_ends where the patch puts them"
        ]
    after_constant = rest.index("\n", constant_end) + 1
    restored = head + sep + rest[after_constant:function] + rest[frozen:]
    if restored != main:
        bad.append("the patched stitch.py changes more than CUT_END and trim_cut_ends")
    return bad


def load(pr_src: Path, patched_stitch: Path):
    sys.path.insert(0, str(pr_src))
    sys.path.insert(0, str(SG / "src"))
    sys.path.insert(0, str(ROOT / "scripts"))
    from vesuvius.afv_spline_generator import cli  # noqa: F401  (PR-head package)

    spec = importlib.util.spec_from_file_location(
        "vesuvius.afv_spline_generator.extend.stitch_patched", patched_stitch
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.trim_cut_ends, mod.CUT_END


def dense(points: np.ndarray, step: float = 0.5) -> tuple[np.ndarray, np.ndarray]:
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    t = np.arange(0.0, s[-1] + 1e-9, step)
    return np.column_stack([np.interp(t, s, points[:, k]) for k in range(3)]), t


def _polyline(line: np.ndarray) -> np.ndarray:
    points = np.asarray(line, dtype=float)
    if (
        points.ndim != 2
        or points.shape[1] != 3
        or len(points) < 2
        or not np.isfinite(points).all()
        or not np.any(points != points[0])
    ):
        raise ValueError("expected a finite nonconstant N x 3 polyline")
    return points


def sample_trace_vertices(line: np.ndarray) -> np.ndarray:
    """Subdivide each XYZ edge into steps of at most half a voxel.

    Retain every turn and both ends for ordered_trace_match. Consecutive
    duplicates add no step. The resulting spacing varies between edges,
    so sample counts are unsuitable for length-weighted coverage.
    """
    points = _polyline(line)
    with np.errstate(over="ignore"):
        delta = np.diff(points, axis=0)
        steps = np.ceil(2 * np.hypot.reduce(delta, axis=1))
    # Bound the expanded array before allocating any per-sample indices.
    if steps.sum() > 1_000_000:
        raise ValueError("trace requires more than one million steps")
    counts = steps.astype(np.intp)
    edges = np.repeat(np.arange(len(counts)), counts)
    starts = np.cumsum(counts) - counts
    fraction = (np.arange(len(edges)) - starts[edges]) / counts[edges]
    samples = points[edges] + delta[edges] * fraction[:, None]
    return np.vstack((samples, points[-1]))


def ordered_trace_match(reference: np.ndarray, path: np.ndarray) -> bool:
    """Test discrete Fréchet distance <= 2 voxels in either orientation.

    Supply two complete ordered XYZ sample sequences in the same voxel
    frame, including their endpoints. This compares the supplied samples
    directly without interpolation. Both endpoint pairs must be within range.
    """
    from scipy.spatial import cKDTree

    ref, points = _polyline(reference), _polyline(path)
    tree = cKDTree(points)

    def matches(samples: np.ndarray) -> bool:
        # Reachable pairs advance in either sequence or both. Only retain
        # the previous row and visit nearby path indices in increasing order.
        previous = {-1}
        for sample in samples:
            current: set[int] = set()
            for j in tree.query_ball_point(sample, 2.0, return_sorted=True):
                if j in previous or j - 1 in previous or j - 1 in current:
                    current.add(j)
            if not current:
                return False
            previous = current
        return len(points) - 1 in previous

    return matches(ref) or matches(ref[::-1])


_INTERIOR_STEP = 0.5
_INTERIOR_SPAN = 10.0


def _interior_distances(
    path: np.ndarray, assigned: np.ndarray, neighbor: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Distances to both sampled references on a common interior grid."""
    from scipy.spatial import cKDTree

    step, end_window = _INTERIOR_STEP, 10.0

    def sample(line: np.ndarray, *, interior: bool = False) -> np.ndarray:
        points = _polyline(line)
        arc = np.r_[0.0, np.linalg.norm(np.diff(points, axis=0), axis=1).cumsum()]
        length = arc[-1]
        if interior:
            # Center a half-voxel grid so reversing the path keeps its samples.
            available = length - 2 * end_window
            if available < _INTERIOR_SPAN:
                return np.empty((0, 3))
            intervals = int(np.floor(available / step))
            at = length / 2 + (np.arange(intervals + 1) - intervals / 2) * step
        else:
            # Both reference endpoints are included, at most 0.5 apart in arc.
            at = np.linspace(0, length, int(np.ceil(length / step)) + 1)
        return np.column_stack([np.interp(at, arc, column) for column in points.T])

    own, other = sample(assigned), sample(neighbor)
    middle = sample(path, interior=True)
    return cKDTree(own).query(middle)[0], cKDTree(other).query(middle)[0]


def _nearer_runs(near: np.ndarray, far: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Start indices and arc spans of consecutive, unambiguous samples."""
    hit = (near <= 2.0) & (near + 0.5 <= far)
    edges = np.flatnonzero(np.diff(np.r_[False, hit, False]))
    starts = edges[::2]
    return starts, (edges[1::2] - starts - 1) * _INTERIOR_STEP


def interior_neighbor_span(
    path: np.ndarray, assigned: np.ndarray, neighbor: np.ndarray
) -> float | None:
    """Longest interior run near a neighbor, in voxels, for an endpoint-assigned path.

    Supply ordered XYZ polylines in one voxel frame. Exclude ten voxels
    at each end. Return None if a ten-voxel run cannot fit. A run spans
    its first to last sample within two voxels of the neighbor and at
    least half a voxel nearer to it. This measures proximity only.
    """
    own, other = _interior_distances(path, assigned, neighbor)
    if not len(own):
        return None
    _, spans = _nearer_runs(other, own)
    return float(spans.max(initial=0))


def interior_trace_order(
    path: np.ndarray, a: np.ndarray, b: np.ndarray
) -> tuple[bool, bool] | None:
    """Check for ten-voxel interior runs in (A then B, B then A) order.

    Use the same grid, radius and margin as interior_neighbor_span.
    Gaps are allowed between runs. A return trip can support both
    orders. Return None if two disjoint runs cannot fit on the grid.
    """
    da, db = _interior_distances(path, a, b)
    if len(da) < 2 * (1 + _INTERIOR_SPAN / _INTERIOR_STEP):
        return None
    first, span_a = _nearer_runs(da, db)
    second, span_b = _nearer_runs(db, da)
    first = first[span_a >= _INTERIOR_SPAN]
    second = second[span_b >= _INTERIOR_SPAN]
    if not len(first) or not len(second):
        return False, False
    # The positive margin makes the two sets of runs disjoint.
    return bool(first[0] < second[-1]), bool(second[0] < first[-1])


class SeamDistanceBounds(NamedTuple):
    """Lower and upper bounds in voxels for two directed path distances."""

    union: tuple[float, float]
    fixed: tuple[float, float]


def seam_distance_bounds(
    path: np.ndarray, a: np.ndarray, b: np.ndarray
) -> SeamDistanceBounds:
    """Bound the greatest distance along the path to either trace or one fixed trace.

    Union permits changing the nearer trace anywhere. Fixed chooses the
    better single trace for the entire path. Neither requires covering
    the reference. Supply ordered XYZ polylines in the same voxel frame.
    """
    from scipy.spatial import cKDTree

    points = sample_trace_vertices(path)
    da, db = [cKDTree(sample_trace_vertices(ref)).query(points)[0] for ref in (a, b)]

    # Every point lies within 0.25 voxel of a sample on its own line.
    # Sampling references can inflate the maximum by that much, while
    # sampling the path can miss a peak by at most the same amount.
    def interval(peak: float) -> tuple[float, float]:
        return max(0.0, peak - 0.25), peak + 0.25

    return SeamDistanceBounds(
        union=interval(float(np.minimum(da, db).max())),
        fixed=interval(float(min(da.max(), db.max()))),
    )


def pair_overlap(
    a: np.ndarray, b: np.ndarray, *, radius: float = DUPLICATE
) -> tuple[dict[str, int | float], dict[str, int | float]]:
    """Measure A beside B and B beside A on the same sampling grid as duplicated_share.

    Pass ordered polylines in one voxel frame. Each span is the distance along
    the sampled path from the first to the last hit of a consecutive run.
    The two longest runs need not correspond. Proximity alone cannot determine
    fiber identity or sheet membership.
    """
    from scipy.spatial import cKDTree

    if not np.isfinite(radius) or radius < 0:
        raise ValueError("radius must be finite and nonnegative")

    def direction(source, target):
        points, arc = source
        hit = cKDTree(target[0]).query(points)[0] <= radius
        # Pad to include runs touching either endpoint. Stops are exclusive.
        edges = np.flatnonzero(np.diff(np.r_[False, hit, False]))
        spans = arc[edges[1::2] - 1] - arc[edges[::2]]
        return {
            "samples": len(points),
            "hits": int(hit.sum()),
            "longest_span": float(spans.max(initial=0)),
        }

    first, second = dense(_polyline(a)), dense(_polyline(b))
    return direction(first, second), direction(second, first)


def duplicated_share(
    fibers: list[np.ndarray],
    families: list[int],
    *,
    bounds: tuple[np.ndarray, np.ndarray] | None = None,
) -> float:
    """Fraction of samples near a different fiber of the same family.

    Optional half-open XYZ bounds restrict queries, never neighbors.
    """
    from scipy.spatial import cKDTree

    dup = total = 0
    for fam in set(families):
        idx = [i for i, f in enumerate(families) if f == fam]
        pts = [dense(fibers[i])[0] for i in idx]
        tree = cKDTree(np.concatenate(pts))
        start = 0
        for p in pts:
            stop = start + len(p)
            if bounds is not None:
                lo, hi = bounds
                p = p[np.all((p >= lo) & (p < hi), axis=1)]
            if len(p):
                # A query always finds itself. This fiber occupies [start, stop)
                # in the full tree, so only the extremes of the sorted indices
                # can be needed to detect a neighbor from another fiber.
                near = tree.query_ball_point(p, DUPLICATE, return_sorted=True)
                dup += sum(ids[0] < start or ids[-1] >= stop for ids in near)
                total += len(p)
            start = stop
    return dup / total if total else 0.0


def crossings(
    reference: list[np.ndarray], ref_families: list[int], size: int
) -> list[tuple[int, np.ndarray]]:
    """(family, window) for each reference fiber crossing a mid plane with CROSSING_WINDOW voxels on both sides."""
    h, out = size / 2, []
    for p, fam in zip(reference, ref_families, strict=True):
        d, s = dense(p)
        for ax in range(3):
            side = np.where(
                d[:, ax] >= h, 1, -1
            )  # a sample on the plane counts on its far side
            for j in np.flatnonzero(side[:-1] * side[1:] < 0):
                if s[j] >= CROSSING_WINDOW and s[-1] - s[j] >= CROSSING_WINDOW:
                    out.append(
                        (
                            fam,
                            d[
                                (s >= s[j] - CROSSING_WINDOW)
                                & (s <= s[j] + CROSSING_WINDOW)
                            ],
                        )
                    )
    return out


def _crossing_hits(xs, fibers, families, *, reciprocal=False):
    from scipy.spatial import cKDTree

    if len(fibers) != len(families):
        raise ValueError("expected one family per written fiber")
    trees = [cKDTree(dense(f)[0]) for f in fibers]
    for fam, win in xs:
        if not len(win):
            raise ValueError("expected a nonempty crossing window")
        candidates = []
        reference = cKDTree(win) if reciprocal else None
        cover = np.zeros(len(win), bool)
        for i, (tree, family) in enumerate(zip(trees, families, strict=True)):
            if family == fam:
                hit = tree.query(win)[0] <= 2.0
                cover |= hit
                if hit.mean() < 0.95:
                    continue
                if reference is not None:
                    reverse = reference.query(tree.data)[0] <= 2.0
                    if reverse.mean() < 0.95:
                        continue
                candidates.append(i)
        yield candidates, cover


_KINDS = ("whole", "broken", "lost")


def _crossing_labels(xs, fibers, families):
    for candidates, cover in _crossing_hits(xs, fibers, families):
        yield "whole" if candidates else ("broken" if cover.mean() >= 0.8 else "lost")


def crossing_kinds(xs, fibers, families) -> dict:
    """Whole if one fiber covers 95% within two voxels, broken if pooled coverage reaches 80%."""
    counts = Counter(_crossing_labels(xs, fibers, families))
    return {kind: counts[kind] for kind in _KINDS}


def crossing_transitions(
    xs, main_fibers, main_families, line_fibers, line_families
) -> dict:
    """Count main (row) to line (column) changes on one shared set of reference windows.

    Supply both sets of written paths in the reference voxel frame. Each
    reference window contributes once, even if one path covers several.
    """
    windows = tuple(xs)
    # Finish one arm before building the other arm's spatial indexes.
    before = list(_crossing_labels(windows, main_fibers, main_families))
    after = _crossing_labels(windows, line_fibers, line_families)
    matrix = {kind: dict.fromkeys(_KINDS, 0) for kind in _KINDS}
    for start, end in zip(before, after, strict=True):
        matrix[start][end] += 1
    return matrix


def crossing_matches(xs, fibers, families, *, reciprocal: bool = False) -> dict:
    """Count how many distinct reference windows can each claim a different written path.

    Use one sampled window per reference in the same voxel frame. Candidate
    lists contain zero-based output indices meeting the crossing_kinds whole
    criterion. For full traces of comparable extent, reciprocal=True also
    requires 95% of each path's half-voxel samples within two voxels of
    the supplied reference samples. Leave it off for short crossing windows
    inside longer paths. Maximum matching gives an upper bound on recovery,
    without inferring identity from proximity or choosing between tied matches.
    """
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import maximum_bipartite_matching

    candidates = [
        ids for ids, _ in _crossing_hits(xs, fibers, families, reciprocal=reciprocal)
    ]
    indices = [i for row in candidates for i in row]
    distinct = 0
    if indices:
        offsets = np.cumsum([0] + [len(row) for row in candidates])
        graph = csr_matrix(
            (np.ones(len(indices), dtype=bool), indices, offsets),
            shape=(len(candidates), len(fibers)),
        )
        matches = maximum_bipartite_matching(graph, perm_type="column")
        distinct = int(np.count_nonzero(matches >= 0))
    return {"candidates": candidates, "distinct": distinct}


def run(args) -> None:
    import torch
    import zarr

    trim_cut_ends, cut_end = load(args.pr, args.patched_stitch)
    import afv_to_labels
    from scrollgt.fibers.eval_trace import score_tracing
    from scrollgt.fibers.target import load_fiber_target
    from vesuvius.afv_spline_generator import cli
    from vesuvius.afv_spline_generator.cleanup import ExteriorBlack, clean
    from vesuvius.afv_spline_generator.extend.stitch import Stitcher
    from vesuvius.afv_spline_generator.predict import predict_fibers
    from vesuvius.afv_spline_generator.splines import extract_splines, threshold_to_u8

    c = args.cube
    n = int(c.rsplit("_", 1)[1])
    work = args.work / c
    work.mkdir(parents=True, exist_ok=True)
    problems = identity(args.pr, args.villa, args.main, args.patched_stitch)
    ct = np.asarray(zarr.open(str(CT / f"{c}.zarr"), mode="r")[:])
    shape_xyz = np.asarray(ct.shape[::-1])
    device = torch.device(args.device)
    folder, provenance = cli.resolve_model(cli.DEFAULT_MODEL)
    if provenance.get("revision", REVISION) != REVISION:
        problems.append(
            f"model revision {provenance.get('revision')} is not {REVISION}"
        )
    network, patch = cli.load_network(folder, device)
    threshold = threshold_to_u8(THRESHOLD)
    timing = {}

    def predicted(name: str, sl) -> np.ndarray:
        f = work / f"prob_{name}.npy"
        if f.exists():
            return np.load(f)
        t = time.time()
        p = predict_fibers(network, ct[sl], patch, device=device, mirror=False)
        timing[name] = round(time.time() - t, 1)
        np.save(f, p)
        return p

    whole = predicted("one", (slice(None),) * 3)

    def generate(arm: str, variant: str) -> list[dict]:
        block = n if arm == "one" else n // 2
        black = ExteriorBlack(np.zeros(3, int), shape_xyz)
        with tempfile.TemporaryDirectory(prefix="afv-stitch-") as scratch:
            st = Stitcher(scratch)
            try:
                for i, (origin, size) in enumerate(
                    cli.zone_blocks([0, 0, 0], list(shape_xyz), block)
                ):
                    low = np.maximum(np.asarray(origin) - cli.BLOCK_MARGIN, 0)
                    high = np.minimum(
                        np.asarray(origin) + np.asarray(size) + cli.BLOCK_MARGIN,
                        shape_xyz,
                    )
                    sl = tuple(
                        slice(int(a), int(b))
                        for a, b in zip(low[::-1], high[::-1], strict=False)
                    )
                    black.add(ct[sl], low)
                    if arm == "real" and block < n:
                        prob = predicted(f"real_{i}", sl)
                    else:
                        prob = whole[sl]
                    traces = extract_splines(prob, threshold)
                    if variant == "patched":
                        traces = trim_cut_ends(
                            traces, low[::-1], high[::-1], shape_xyz[::-1]
                        )
                    st.add_block(f"block-{i}", low.tolist(), (high - low).tolist(), traces,
                                 (np.asarray(origin), np.asarray(origin) + np.asarray(size)))  # fmt: skip
                traces = st.stitched()
            finally:
                st.close()
        return clean(traces, MAX_JOIN_ANGLE, MIN_LENGTH, black, BLACK_DISTANCE)

    skel, _, _ = load_fiber_target(SG / "data" / f"fibers_{c}")
    out = {
        "cube": c,
        "size": n,
        "block": n // 2,
        "cut_end": cut_end,
        "identity_problems": problems,
        "rows": {},
    }
    reference: tuple[list[np.ndarray], list[int]] | None = (
        None  # arm one at main, which ARMS runs first
    )
    for arm in ARMS:
        for variant in VARIANTS:
            traces = generate(arm, variant)
            fibers = [np.asarray(t["points"], np.float64) for t in traces]
            families = [int(t["family"]) for t in traces]
            if arm == "one" and variant == "main":
                reference = (fibers, families)
            assert reference is not None
            if arm == "one" and variant == "patched":
                # one block has no inner border: the patch must change nothing (gate 3); not scored again
                same = families == reference[1] and all(
                    np.array_equal(a, b)
                    for a, b in zip(fibers, reference[0], strict=False)
                )
                if not same or len(fibers) != len(reference[0]):
                    problems.append(
                        "the one-block arm differs between main and patched (it has no inner border)"
                    )
                continue
            if arm == "one" and variant == "main":
                np.savez(work / "one_main_fibers.npz", points=np.concatenate(fibers),
                         offsets=np.r_[0, np.cumsum([len(f) for f in fibers])], family=np.array(families))  # fmt: skip
            labels = afv_to_labels.rasterize(
                {
                    k: afv_to_labels.to_cube_zyx(v, (0, 0, 0))
                    for k, v in enumerate(fibers)
                },
                (n,) * 3,
            )
            row = {
                f"tol{int(t)}": score_tracing(skel, labels, tolerance=t).as_row()
                for t in TOLS
            }
            row["written"] = len(fibers)
            row["length"] = round(float(sum(dense(f)[1][-1] for f in fibers)), 1)
            row["duplicated_share"] = round(duplicated_share(fibers, families), 4)
            row["crossings"] = crossing_kinds(
                crossings(reference[0], reference[1], n), fibers, families
            )
            out["rows"][f"{arm}/{variant}"] = row
            r2, r4 = row["tol2"], row["tol4"]
            print(f"{c} {arm:4s} {variant:7s} written {row['written']:4d} dup {row['duplicated_share']:.3f} "
                  f"crossings {row['crossings']} | t2 {r2['erl_merge_penalized']} m{r2['merges']} | "
                  f"t4 {r4['erl_merge_penalized']} m{r4['merges']}", flush=True)  # fmt: skip
    out["patched_stitch_sha256"] = hashlib.sha256(
        args.patched_stitch.read_bytes()
    ).hexdigest()
    out["timing_s"] = timing
    out["settings"] = {"threshold": THRESHOLD, "margin": cli.BLOCK_MARGIN, "mirror": False, "extend": False,
                       "max_join_angle": MAX_JOIN_ANGLE, "min_length": MIN_LENGTH, "black_distance": BLACK_DISTANCE,
                       "model": cli.DEFAULT_MODEL, "revision": REVISION, "pr_head": PR_HEAD, "villa_main": args.main,
                       "device": args.device}  # fmt: skip
    (work / "result.json").write_text(json.dumps(out, indent=1))
    print(f"{c}: identity problems {problems or 'none'}", flush=True)


def gain(rows: dict, arm: str, tol: str) -> float:
    return (
        rows[f"{arm}/patched"][tol]["erl_merge_penalized"]
        / rows[f"{arm}/main"][tol]["erl_merge_penalized"]
        - 1
    )


def verdict(results: dict) -> dict:
    """The registered predictions on the held-out cubes (docs/preregistration/2026-11-06_afv_generator_block_seams.md)."""
    if sorted(results) != sorted(HELD_OUT):
        return {"decision": "NO_VERDICT", "why": "not every held-out cube was run"}
    bad = {
        c: r["identity_problems"] for c, r in results.items() if r["identity_problems"]
    }
    if bad:
        return {"decision": "NO_VERDICT", "why": f"identity problems: {bad}"}
    rows = {c: r["rows"] for c, r in results.items()}
    g4 = {c: gain(r, "real", "tol4") for c, r in rows.items()}
    g2 = {c: gain(r, "real", "tol2") for c, r in rows.items()}
    m_main = sum(r["real/main"]["tol2"]["merges"] for r in rows.values())
    m_fix = sum(r["real/patched"]["tol2"]["merges"] for r in rows.values())
    p1 = sum(v > 0 for v in g4.values()) >= 6
    p2 = statistics.median(g4.values()) >= 0.10
    p3 = m_fix <= 1.05 * m_main
    p4 = statistics.median(g2.values()) >= 0.05
    if not p3:
        decision = "COSTS_MERGES"
    elif p1 and p2:
        decision = "SUPPORTED"
    else:
        decision = "NOT_SUPPORTED"
    return {
        "decision": decision,
        "P1_gain_tol4_cubes_up": [sum(v > 0 for v in g4.values()), p1],
        "P2_median_gain_tol4": [round(statistics.median(g4.values()), 4), p2],
        "P3_merges_tol2": [m_main, m_fix, p3],
        "P4_median_gain_tol2": [round(statistics.median(g2.values()), 4), p4],
        "gain_tol4": {c: round(v, 4) for c, v in g4.items()},
        "gain_tol2": {c: round(v, 4) for c, v in g2.items()},
        "defect_real_vs_one_tol4": {
            c: round(
                r["real/main"]["tol4"]["erl_merge_penalized"]
                / r["one/main"]["tol4"]["erl_merge_penalized"],
                4,
            )
            for c, r in rows.items()
        },  # fmt: skip
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("cube")
    r.add_argument("--work", type=Path, required=True)
    r.add_argument(
        "--pr", type=Path, required=True, help="the #1934 head's vesuvius/src"
    )
    r.add_argument("--villa", type=Path, required=True)
    r.add_argument(
        "--main", required=True, help="villa main commit the PR-head modules must equal"
    )
    r.add_argument("--patched-stitch", type=Path, required=True)
    r.add_argument("--device", default="cpu")
    v = sub.add_parser("verdict")
    v.add_argument("--work", type=Path, required=True)
    v.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if a.cmd == "run":
        run(a)
    else:
        results = {
            p.parent.name: json.loads(p.read_text())
            for p in sorted(a.work.glob("*/result.json"))
            if p.parent.name in HELD_OUT
        }
        record = {"verdict": verdict(results), "cubes": results}
        if a.out.exists():
            raise SystemExit(f"{a.out} exists: the record is written once")
        a.out.write_text(json.dumps(record, indent=1))
        print(json.dumps(record["verdict"], indent=1))


if __name__ == "__main__":
    main()
