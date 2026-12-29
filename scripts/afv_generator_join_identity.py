"""Finding 140, addendum 9: which overlap statistic tells two blocks' copies of one fiber from two distinct fibers.

villa's sixth and seventh reviews of #2711 (2026-12-02) block on ScrollGT fibers 777 and 261 of
s3_03494_01494_00494_512: given one fiber per block with opposing bends at the cut ends, the trim lets the catalogue
join them over an overlap whose median distance (0.86 voxels) passes the join-distance guard's 1 voxel. Over that
overlap the two traces cross: 1.5 voxels apart at one end, 1.0 on the other side at the other. This measures, on the
joins the trim lets the catalogue make on finding 140's cubes, three statistics of the overlap, each sample of one
trace's overlap projected onto the other trace (`apart`):

    max       the largest distance from a sample of either trace's overlap to the other trace (samples STEP apart)
    drift     how far A's offset to B moves between the first and the last END voxels of the overlap
    crossing  the smaller of those two end offsets where they point to opposite sides, else 0

and labels each join by the hand traces: a trace's own part next to the overlap follows an annotated fiber where most
of its samples lie within GT_RADIUS of that fiber and GT_MARGIN nearer it than any other. A join of two traces
following one annotated fiber is `same`, of two following different fibers `different`, else `unassigned`.

The run is addendum 7's (the joins-only trim, `a18fa07c1`, on addendum 2's cached fields and package), every
catalogue recorded; a join is the trim's where it has a trimmed source in any of `trim_zone`'s stitches.

Usage (the generator's venv, CPU), with ARGS = --out DIR --pr PKG_2434 --pr1934 PR_SRC --joins JOINS_STITCH --a6 RECORD:
  python -I scripts/afv_generator_join_identity.py cube SET CUBE --fields DIR ARGS
  python -I scripts/afv_generator_join_identity.py zone --work F107_WORK ARGS
  python -I scripts/afv_generator_join_identity.py record --out DIR --record RECORD
"""

from __future__ import annotations

import argparse
import heapq
import json
import math
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import afv_generator_block_seams as bs  # noqa: E402
import afv_generator_seam_confirmation as sc  # noqa: E402
import afv_generator_seam_repair as sr  # noqa: E402
import afv_generator_trim_join_distances as tjd  # noqa: E402

STEP = 1.0  # voxels between samples of an overlap
END = 4.0  # voxels at each end of an overlap whose offsets are averaged
STATISTICS = ("max", "drift", "crossing")
# The review's 777/261 join, rebuilt (scratch replay at villa 05369de89, before any data): median 0.856, p90 1.355.
REPLAY = {"max": 1.92, "drift": 2.35, "crossing": 1.03}
BUDGET = 0.01  # the share of Scroll 3's `same` trim joins a bound may refuse
GRID = 0.05  # voxels: bounds are multiples of this
FLOOR = (
    0.25  # voxels: no bound below the catalogue's own quarter-voxel jitter tolerance
)
MARGIN = 1.25  # the replay's value must be at least this times the bound
SIDE = 48.0  # voxels of each trace's own part next to the overlap that label the join
GT_RADIUS, GT_MARGIN = 2.0, 0.5
SIDE_SHARE, SIDE_MIN = 0.6, 8


def _oriented(ov, points, flip: bool):
    p, _ = ov._curve(points)
    return ov._curve(p[::-1] if flip else p)


def _samples(ov, points, arc, lo: float, hi: float) -> tuple[np.ndarray, np.ndarray]:
    at = np.r_[np.arange(lo, hi, STEP), hi] if hi > lo else np.asarray([lo])
    return at - lo, ov._at(points, arc, at)


def apart(ov, pa, pb, info: dict) -> dict:
    """The three statistics of the overlap `info` (a catalogue overlap candidate on sources `pa`, `pb`, in the link's
    a/b order) joins two traces by, and the lengths of A's mean offset to B over the first and last END voxels."""
    m = info["metrics"]
    a, sa = _oriented(ov, pa, info["flipA"])
    b, sb = _oriented(ov, pb, info["flipB"])
    along_a, qa = _samples(ov, a, sa, float(m["uniquePrefixA"]), float(sa[-1]))
    _, qb = _samples(ov, b, sb, 0.0, float(sb[-1] - m["uniqueSuffixB"]))
    d_a, on_b = ov._project(qa, b, sb)
    d_b, _ = ov._project(qb, a, sa)
    offset = ov._at(b, sb, on_b) - qa
    first = offset[along_a <= END].mean(axis=0)
    last = offset[along_a >= along_a[-1] - END].mean(axis=0)
    e0, e1 = float(np.linalg.norm(first)), float(np.linalg.norm(last))
    return {
        "max": float(max(d_a.max(), d_b.max())),
        "drift": float(np.linalg.norm(last - first)),
        "crossing": min(e0, e1) if float(first @ last) < 0 else 0.0,
        "ends": [e0, e1],
    }


def sides(ov, pa, pb, info: dict) -> tuple[np.ndarray, np.ndarray]:
    """Each trace's own part next to the overlap, up to SIDE voxels of it, sampled STEP apart (XYZ)."""
    m = info["metrics"]
    a, sa = _oriented(ov, pa, info["flipA"])
    b, sb = _oriented(ov, pb, info["flipB"])
    start_a, end_b = float(m["uniquePrefixA"]), float(sb[-1] - m["uniqueSuffixB"])
    _, side_a = _samples(ov, a, sa, max(0.0, start_a - SIDE), start_a)
    _, side_b = _samples(ov, b, sb, end_b, min(float(sb[-1]), end_b + SIDE))
    return side_a, side_b


class Annotation:
    """A cube's hand-traced fibers as samples at most 0.5 voxels apart along their edges, in the run's XYZ frame."""

    def __init__(
        self,
        fibers: list[tuple[np.ndarray, np.ndarray]],
        offset_xyz=(0.0, 0.0, 0.0),
        *,
        source_ids: list[int] | None = None,
    ):
        from scipy.spatial import cKDTree

        # Keep the filtered order used by assign(), including rows without edges.
        if source_ids is not None and len(source_ids) != len(fibers):
            raise ValueError("expected one source ID per annotated fiber")
        self.source_ids = tuple(source_ids) if source_ids is not None else None
        pts, owner = [], []
        for k, (coords_zyx, edges) in enumerate(fibers):
            if len(edges) == 0:
                continue
            xyz = np.asarray(coords_zyx, float)[:, ::-1] + np.asarray(offset_xyz, float)
            a, b = xyz[edges[:, 0]], xyz[edges[:, 1]]
            n = np.maximum(1, np.ceil(np.linalg.norm(b - a, axis=1) / 0.5).astype(int))
            rep = np.repeat(np.arange(len(a)), n)
            t = np.concatenate([np.arange(m) for m in n]) / np.repeat(n, n)
            pts.append(np.concatenate([a[rep] + (b - a)[rep] * t[:, None], b]))
            owner.append(np.full(len(rep) + len(b), k))
        self.points = np.concatenate(pts) if pts else np.zeros((0, 3))
        self.owner = np.concatenate(owner) if owner else np.zeros(0, int)
        self.tree = cKDTree(self.points) if len(self.points) else None

    def assign(self, query: np.ndarray) -> np.ndarray:
        """Each sample's annotated fiber: the nearest within GT_RADIUS with every other fiber at least GT_MARGIN
        farther, else -1."""
        out = np.full(len(query), -1)
        if self.tree is None:
            return out
        for i, hits in enumerate(
            self.tree.query_ball_point(query, GT_RADIUS + GT_MARGIN)
        ):
            if not hits:
                continue
            d = np.linalg.norm(self.points[hits] - query[i], axis=1)
            best: dict[int, float] = {}
            for o, x in zip(self.owner[hits].tolist(), d.tolist(), strict=True):
                best[o] = min(best.get(o, math.inf), x)
            ranked = sorted(best.items(), key=lambda kv: kv[1])
            if ranked[0][1] <= GT_RADIUS and (
                len(ranked) == 1 or ranked[1][1] - ranked[0][1] >= GT_MARGIN
            ):
                out[i] = ranked[0][0]
        return out


def strip_trace_support(
    points: np.ndarray, edges: np.ndarray, owners: np.ndarray, *, radius: float
) -> tuple[int, frozenset[int]]:
    """Count supported strip points and return IDs supporting every point.

    Supply retained points and hand-traced edge endpoints in one voxel frame.
    Include all IDs within radius, even at ties. Do not interpolate the strip.
    """
    if not math.isfinite(radius) or radius < 0:
        raise ValueError("expected a finite nonnegative radius")
    if any(np.ma.isMaskedArray(x) for x in (points, edges, owners)):
        raise ValueError("expected unmasked coordinates and IDs")
    if (
        points.ndim != 2
        or not len(points)
        or points.shape[1:] != (3,)
        or edges.ndim != 3
        or edges.shape[1:] != (2, 3)
        or owners.shape != (len(edges),)
        or owners.dtype.kind not in "iu"
    ):
        raise ValueError(
            "expected strip points, edge pairs and one integer ID per edge"
        )
    for xyz in (points, edges):
        if xyz.dtype.kind not in "iuf" or not np.isfinite(xyz).all():
            raise ValueError("expected finite real coordinates")

    points = np.asarray(points, dtype=float)
    # Reject only edges whose bounding box misses the expanded strip box.
    keep = np.all(
        (edges.max(axis=1) >= points.min(axis=0) - radius)
        & (edges.min(axis=1) <= points.max(axis=0) + radius),
        axis=1,
    )
    start, end = np.asarray(edges[keep], dtype=float).transpose(1, 0, 2)
    ids = owners[keep]
    direction = end - start

    def squared_norm(v):
        return np.einsum("ij,ij->i", v, v)

    length2 = squared_norm(direction)
    limit2 = float(radius) ** 2
    covered = 0
    common: set[int] | None = None
    for point in points:
        delta = point - start
        dot = np.einsum("ij,ij->i", delta, direction)
        # Outside the segment (including zero length), use the nearer endpoint.
        near = np.minimum(squared_norm(delta), squared_norm(point - end)) <= limit2
        inside = (dot > 0) & (dot < length2)
        # Avoid rounding a projected point off the inclusive radius boundary.
        cross = np.cross(delta[inside], direction[inside])
        near[inside] = squared_norm(cross) <= limit2 * length2[inside]
        hits = set(ids[near].tolist())
        covered += bool(hits)
        common = hits if common is None else common & hits
    return covered, frozenset(common or ())


def strip_bend_indices(points: np.ndarray, *, count: int) -> np.ndarray:
    """Select exactly count ordered source indices for a chord diagnostic.

    Pass the span between the original retained endpoints, inclusive. Split
    the interval with the largest vertex-to-segment error. For equal errors
    prefer wider index spans, then proximity to the midpoint, then earlier
    indices. This alternative placement does not enforce fitter spacing.
    """
    if (
        np.ma.isMaskedArray(points)
        or points.ndim != 2
        or points.shape[1:] != (3,)
        or points.dtype.kind not in "iuf"
        or not np.isfinite(points).all()
    ):
        raise ValueError("expected unmasked finite real strip coordinates")
    if not isinstance(count, (int, np.integer)) or not 2 <= count <= len(points):
        raise ValueError("expected an integer count from two to the strip length")
    if count == len(points):
        return np.arange(len(points))

    if count == 2:
        return np.array([0, len(points) - 1])

    path = np.asarray(points, dtype=float)
    kept = [0, len(path) - 1]
    pending: list[tuple[float, int, int, int, int, int]] = []

    def queue(lo: int, hi: int) -> None:
        if hi - lo < 2:
            return
        with np.errstate(over="raise", invalid="raise"):
            chord = path[hi] - path[lo]
            inner = path[lo + 1 : hi]
            delta = inner - path[lo]
            length2 = chord @ chord
            dot = delta @ chord
            inside = (dot > 0) & (dot < length2)
            # A rounded projection can invent a bend on a straight line.
            cross = np.cross(delta[inside], chord)
            delta[dot >= length2] = inner[dot >= length2] - path[hi]
            errors = np.sum(delta * delta, axis=1)
            errors[inside] = np.sum(cross * cross, axis=1) / length2
        worst = float(errors.max())
        ties = lo + 1 + np.flatnonzero(errors == worst)
        offsets = np.abs(2 * ties - lo - hi)
        best = offsets.argmin()
        heapq.heappush(
            pending, (-worst, lo - hi, int(offsets[best]), int(ties[best]), lo, hi)
        )

    queue(0, len(path) - 1)
    while len(kept) < count:
        _, _, _, index, lo, hi = heapq.heappop(pending)
        kept.append(index)
        if len(kept) < count:
            queue(lo, index)
            queue(index, hi)
    return np.array(sorted(kept))


def _strip_frames(
    points: np.ndarray, first: float, second: float
) -> tuple[np.ndarray, np.ndarray]:
    if any(not math.isfinite(x) or x < 0 for x in (first, second)):
        raise ValueError("expected finite nonnegative spacings")
    if (
        np.ma.isMaskedArray(points)
        or points.ndim != 2
        or points.shape[1:] != (3,)
        or len(points) < 2
        or points.dtype.kind not in "iuf"
        or not np.isfinite(points).all()
    ):
        raise ValueError("expected at least two finite unmasked real strip points")
    with np.errstate(over="ignore"):
        zyx = np.ascontiguousarray(points, dtype=np.float32)
    if not np.isfinite(zyx).all():
        raise ValueError("strip coordinates exceed float32 range")
    return np.ascontiguousarray(zyx[:, ::-1]), zyx


def _meets_spacing(coords: np.ndarray, i: int, j: int, minimum: float) -> bool:
    # The fitter skips distance calculations when thinning is disabled.
    if minimum == 0:
        return True
    length = np.linalg.norm(coords[j] - coords[i])
    if not np.isfinite(length):
        raise ValueError("strip distance exceeds float32 range")
    return bool(length >= minimum)


def strip_traversal_indices(
    points: np.ndarray, *, first: float, second: float
) -> tuple[np.ndarray, np.ndarray]:
    """Replay greedy thinning from either end of a dense unlinked ZYX strip.

    Supply the entire source line inside the fitter window. Both arrays
    give indices in increasing source order. An empty array marks a line
    dropped because the first pass retained fewer than two vertices.
    """
    xyz, zyx = _strip_frames(points, first, second)

    def sample(order: range) -> np.ndarray:
        # The second pass can force only the last survivor of the first.
        kept = [order[0]]
        for i in order[1:]:
            if _meets_spacing(xyz, kept[-1], i, first):
                kept.append(i)
        if len(kept) < 2:
            return np.empty(0, dtype=np.intp)
        result = [kept[0]]
        for i in kept[1:-1]:
            if _meets_spacing(zyx, result[-1], i, second):
                result.append(i)
        result.append(kept[-1])
        return np.asarray(result, dtype=np.intp)

    order = range(len(points))
    with np.errstate(over="ignore", invalid="ignore"):
        return sample(order), sample(order[::-1])[::-1]


def strip_spacing_edges(
    points: np.ndarray, *, first: float, second: float
) -> np.ndarray:
    """Allowed forward steps for a small unlinked ZYX strip with fixed ends.

    Supply the dense source span between the *retained* endpoints. Match
    the fitter's two float32 scalar norm checks, including the forced last
    point only on the second pass. Allow skipping an eligible vertex.
    """
    xyz, zyx = _strip_frames(points, first, second)
    n = len(points)
    allowed = np.zeros((n, n), dtype=bool)
    with np.errstate(over="ignore", invalid="ignore"):
        for i in range(n - 1):
            for j in range(i + 1, n):
                allowed[i, j] = _meets_spacing(xyz, i, j, first) and (
                    j == n - 1 or _meets_spacing(zyx, i, j, second)
                )
    return allowed


def strip_placement_count(allowed: np.ndarray, *, count: int) -> int:
    """Count increasing index sequences of exactly count vertices from first to last.

    To test support by a specific trace, intersect the spacing matrix with
    its chord mask before counting. Pooling masks can switch traces mid-path.
    """
    if (
        np.ma.isMaskedArray(allowed)
        or allowed.ndim != 2
        or allowed.shape[0] != allowed.shape[1]
        or allowed.dtype.kind != "b"
        or np.tril(allowed).any()
    ):
        raise ValueError("expected a square boolean matrix of forward steps")
    n = len(allowed)
    if not isinstance(count, (int, np.integer)) or not 2 <= count <= n:
        raise ValueError("expected an integer count from two to the strip length")

    # Python integers keep the count exact even when it exceeds 64 bits.
    vertices = int(count)
    predecessors = [np.flatnonzero(column) for column in allowed.T]
    ways = [1] + [0] * (n - 1)
    for rank in range(1, vertices):
        following = [0] * n
        # Leave at least one index for each remaining vertex.
        for j in range(rank, n - vertices + rank + 1):
            following[j] = sum(ways[i] for i in predecessors[j])
        ways = following
    return ways[-1]


def strip_chord_support(
    points: np.ndarray, edges: np.ndarray, owners: np.ndarray, *, radius: float
) -> tuple[frozenset[int], frozenset[int]]:
    """Return trace IDs covering every straight chord and those still undecided.

    Supply at least two points in the same voxel frame and use the
    same inclusive radius as strip_trace_support.
    This tests a proposed interpolation between samples. It does not
    establish that the trace follows the strip in order.
    """
    _, candidates = strip_trace_support(points, edges, owners, radius=radius)
    if len(points) < 2:
        raise ValueError("expected at least two points for a chord")
    path = np.asarray(points, dtype=float)

    def covers(trace: np.ndarray) -> bool | None:
        # Use individual edge indices to distinguish edges of this one ID.
        indices = np.arange(len(trace))

        def hits(point):
            return strip_trace_support(point[None], trace, indices, radius=radius)[1]

        def segment(a, b, left, right, depth) -> bool | None:
            # The radius neighborhood of one finite segment is convex.
            if left & right:
                return True
            if depth == 0:
                return None
            mid = (a + b) / 2
            middle = hits(mid)
            if not middle:
                return False
            first = segment(a, mid, left, middle, depth - 1)
            if first is False:
                return False
            second = segment(mid, b, middle, right, depth - 1)
            if second is False:
                return False
            return True if first and second else None

        left = hits(path[0])
        complete = True
        for a, b in zip(path[:-1], path[1:], strict=True):
            right = hits(b)
            verdict = segment(a, b, left, right, 12)
            if verdict is False:
                return False
            if verdict is None:
                complete = False
            left = right
        return True if complete else None

    supported, undecided = set(), set()
    for candidate in candidates:
        result = covers(edges[owners == candidate])
        if result is True:
            supported.add(candidate)
        elif result is None:
            undecided.add(candidate)
    return frozenset(supported), frozenset(undecided)


def side_fiber(owners: np.ndarray) -> int | None:
    """The annotated fiber a side follows: the one holding at least SIDE_MIN and SIDE_SHARE of its samples."""
    hit = owners[owners >= 0]
    if len(hit) == 0:
        return None
    values, counts = np.unique(hit, return_counts=True)
    k = int(np.argmax(counts))
    return (
        int(values[k])
        if counts[k] >= SIDE_MIN and counts[k] >= SIDE_SHARE * len(owners)
        else None
    )


def label(fiber_a: int | None, fiber_b: int | None) -> str:
    if fiber_a is None or fiber_b is None:
        return "unassigned"
    return "same" if fiber_a == fiber_b else "different"


def snapshot(catalog) -> dict:
    """A closing catalogue's accepted joins in its own a/b order, each overlap with both sources' geometry, and every
    source's length by (block, source index)."""
    db = catalog.db
    sources = {int(sid): (str(job), int(index), float(length))
               for sid, job, index, length in db.execute("SELECT id, job_id, source_index, length FROM sources")}  # fmt: skip
    links = []
    for cid, a, ea, b, eb in db.execute(
        "SELECT id, a, ea, b, eb FROM links ORDER BY id"
    ):
        kind, info = db.execute(
            "SELECT kind, info FROM candidates WHERE id=?", (cid,)
        ).fetchone()
        link = {"kind": str(kind), "a": sources[a][:2], "b": sources[b][:2],
                "ends": [list(e) for e in sorted([(*sources[a][:2], int(ea)), (*sources[b][:2], int(eb))])],
                "info": json.loads(info)}  # fmt: skip
        if link["kind"] == "overlap":
            link["pa"] = np.asarray(catalog.source(a)["geometry"], float)
            link["pb"] = np.asarray(catalog.source(b)["geometry"], float)
        links.append(link)
    return {
        "lengths": {
            f"{job}:{index}": length for job, index, length in sources.values()
        },
        "links": links,
    }


@contextmanager
def recording(mod):
    """Every Stitcher `mod` builds while this holds is snapshotted as it closes, in order."""
    shots: list[dict] = []
    base = mod.Stitcher

    class Recording(base):  # type: ignore[misc, valid-type]
        def close(self):
            shots.append(snapshot(self.catalog))
            super().close()

    mod.Stitcher = Recording
    try:
        yield shots
    finally:
        mod.Stitcher = base


def trimmed_ends(link: dict, main_lengths: dict, lengths: dict) -> int:
    return sum(
        abs(lengths[f"{e[0]}:{e[1]}"] - main_lengths.get(f"{e[0]}:{e[1]}", -1.0)) > 1e-6
        for e in link["ends"]
    )


def trim_overlaps(main: dict, rounds: list[dict]) -> list[tuple[dict, list[int], int]]:
    """Every overlap join with a trimmed source in any of the trim's stitches, once (by its ends), with the stitches
    that make it and its number of trimmed sources where first made."""
    made = {}
    for r, shot in enumerate(rounds):
        for link in shot["links"]:
            if link["kind"] != "overlap":
                continue
            cut = trimmed_ends(link, main["lengths"], shot["lengths"])
            if not cut:
                continue
            key = tjd.link_key(link)
            if key in made:
                made[key][1].append(r)
            else:
                made[key] = (link, [r], cut)
    return list(made.values())


def describe(ov, link: dict, annotation: Annotation) -> dict:
    """Report filtered indices in fibers and original trace IDs in source_fiber_ids.

    A missing assignment or unavailable source ID is represented by None.
    """
    m = link["info"]["metrics"]
    stats = apart(ov, link["pa"], link["pb"], link["info"])
    side_a, side_b = sides(ov, link["pa"], link["pb"], link["info"])
    fa, fb = (
        side_fiber(annotation.assign(side_a)),
        side_fiber(annotation.assign(side_b)),
    )
    ids = annotation.source_ids
    source_ids = [
        ids[k] if ids is not None and k is not None else None for k in (fa, fb)
    ]
    return {
        "source_fiber_ids": source_ids,
        "median": m["medianDistance"],
        "p90": m["p90Distance"],
        "angle": m["endpointTangentAngle"],
        "overlap": link["info"]["overlapLength"],
        **stats,
        "label": label(fa, fb),
        "fibers": [fa, fb],
    }


def measure(blocks, joins, reach_low, reach_high, annotation: Annotation) -> dict:
    """The joins-only arm as addendum 6 ran it, every catalogue recorded; each trim overlap join and each of main's
    overlap joins described."""
    from vesuvius.afv_spline_generator.cleanup import ExteriorBlack
    from vesuvius.afv_spline_generator.extend import overlap as ov

    with recording(joins) as shots:
        main, written, check = sr.stitch_joins(
            blocks, joins, reach_low, reach_high, ExteriorBlack(reach_low, reach_high)
        )
    if len(shots) - 1 != check["rounds"]:
        raise RuntimeError(
            f"{len(shots) - 1} trim catalogues recorded for {check['rounds']} rounds"
        )
    main_links = {tjd.link_key(link) for link in shots[0]["links"]}
    trim = [{"rounds": r, "trimmed_sources": cut, "in_main": tjd.link_key(link) in main_links,
             **describe(ov, link, annotation)} for link, r, cut in trim_overlaps(shots[0], shots[1:])]  # fmt: skip
    main_rows = [
        describe(ov, link, annotation)
        for link in shots[0]["links"]
        if link["kind"] == "overlap"
    ]
    return {"rows": {"main": tjd.written_row(main), "joins": tjd.written_row(written)}, "check": check,
            "trim_overlaps": trim, "main_overlaps": main_rows}  # fmt: skip


def annotation_of(set_name: str, cube: str, offset_xyz=(0.0, 0.0, 0.0)) -> Annotation:
    sc.scrollgt_on_path()
    if set_name == "scroll3":
        from scrollgt.fibers.target import load_fiber_target

        skel, _, _ = load_fiber_target(bs.SG / "data" / f"fibers_{cube}")
    else:
        skel = sc.ground_truth(cube)
    return Annotation(
        [
            (np.asarray(f.coords, float), np.asarray(f.edges, int).reshape(-1, 2))
            for f in skel.fibers
        ],
        offset_xyz,
        source_ids=[int(f.id) for f in skel.fibers],
    )


def write(path: Path, out: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1))
    labels = [j["label"] for j in out["trim_overlaps"]]
    print(f"{path.parent.name}: trim overlaps {len(labels)} (same {labels.count('same')}, different "
          f"{labels.count('different')}), main overlaps {len(out['main_overlaps'])}: {out['problems'] or 'reproduced'}",
          flush=True)  # fmt: skip


def cube(args) -> None:
    cubes, _key = sr.SETS[args.set]
    if args.cube not in cubes:
        raise SystemExit(f"{args.cube} is not in set {args.set}")
    out_file = args.out / args.set / args.cube / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: each cube runs once")
    recorded = json.loads(args.a6.read_text())["cubes"][args.set][args.cube]
    joins = tjd.load(args)
    from vesuvius.afv_spline_generator import cli

    if args.set == "scroll3":
        import zarr

        ct = np.asarray(zarr.open(str(bs.CT / f"{args.cube}.zarr"), mode="r")[:])
    else:
        ct = sc.cube_image(args.cube)
    fields = args.fields / args.cube
    blocks = sc.blocks_of(
        cli, "real", ct, lambda arm, i, sl: np.load(fields / f"prob_real_{i}.npy")
    )
    blocks = [(lo, hi, o, s, c, (lambda i=i: np.load(fields / f"prob_real_{i}.npy")))
              for i, (lo, hi, o, s, c, _f) in enumerate(blocks)]  # fmt: skip
    result = measure(
        blocks,
        joins,
        np.zeros(3, int),
        np.asarray(ct.shape[::-1]),
        annotation_of(args.set, args.cube),
    )
    problems = tjd.problems_of(result, recorded["rows"], recorded["check"]["joins"])
    write(out_file, {"set": args.set, "cube": args.cube, "size": ct.shape[0], **result,
                     "reproduced": not problems, "problems": problems})  # fmt: skip


def zone(args) -> None:
    import afv_generator_default_zone as dz

    out_file = args.out / "zone" / "result.json"
    if out_file.exists():
        raise SystemExit(f"{out_file} exists: the zone runs once")
    work = args.work
    recorded_zone = json.loads((work / "result.json").read_text())
    missing = [i for i in range(8) if not (work / f"prob_block_{i}.npy").exists()]
    if missing or recorded_zone["identity_problems"]:
        raise SystemExit(
            f"gate failed: fields missing {missing}, identity {recorded_zone['identity_problems']}"
        )
    recorded = json.loads(args.a6.read_text())["zone"]
    joins = tjd.load(args)
    from vesuvius.afv_spline_generator import cli

    ct = np.load(work / "context.npy", mmap_mode="r")
    if dz.file_sha256(work / "context.npy") != recorded_zone["context_sha256"]:
        raise SystemExit("gate failed: the scan is not finding 107's")
    shape_xyz = np.asarray(ct.shape[::-1])
    reach_low, reach_high = dz.read_box(shape_xyz)
    blocks = []
    for i, (origin, size, low, high) in enumerate(dz.block_crops(cli, shape_xyz)):
        sl = tuple(
            slice(int(a), int(b)) for a, b in zip(low[::-1], high[::-1], strict=True)
        )
        blocks.append(
            (
                low,
                high,
                origin,
                size,
                np.asarray(ct[sl]),
                (lambda i=i: np.load(work / f"prob_block_{i}.npy")),
            )
        )
    result = measure(
        blocks,
        joins,
        reach_low,
        reach_high,
        annotation_of("scroll3", dz.CUBE, (dz.PAD,) * 3),
    )
    problems = tjd.problems_of(
        result, recorded["rows"], recorded["check"]["joins"], row=lambda r: r["zone"]
    )
    write(
        out_file,
        {"cube": dz.CUBE, **result, "reproduced": not problems, "problems": problems},
    )


def bound(values: list[float]) -> float:
    """The smallest multiple of GRID, at least FLOOR, that at most BUDGET of `values` exceed."""
    v = np.asarray(values, float)
    b = FLOOR
    while len(v) and float((v > b + 1e-9).mean()) > BUDGET:
        b = round(b + GRID, 10)
    return b


def spread(values: list[float]) -> dict:
    if not values:
        return {"n": 0}
    v = np.asarray(values, float)
    return {"n": len(v), **{f"q{q}": round(float(np.percentile(v, q)), 3) for q in (50, 90, 95, 99)},
            "max": round(float(v.max()), 3)}  # fmt: skip


def choose(same: list[dict]) -> dict:
    """Each statistic's bound on Scroll 3's `same` trim joins, the replay's value over it, and the statistic chosen:
    of those whose replay value is at least MARGIN times the bound, the one with the largest such ratio."""
    out = {}
    for s in STATISTICS:
        b = bound([j[s] for j in same])
        out[s] = {
            "bound": b,
            "replay": REPLAY[s],
            "ratio": round(REPLAY[s] / b, 3),
            "separates": REPLAY[s] >= MARGIN * b,
        }
    ok = [s for s in STATISTICS if out[s]["separates"]]
    return {
        "by_statistic": out,
        "chosen": max(ok, key=lambda s: out[s]["ratio"]) if ok else None,
    }


def summary(results: dict, gate: dict | None) -> dict:
    """One set's trim overlap joins and main's overlap joins, pooled over its cubes, by label."""
    trim = [j for r in results.values() for j in r["trim_overlaps"]]
    main = [j for r in results.values() for j in r["main_overlaps"]]

    def by_label(rows):
        return {lab: {"n": sum(j["label"] == lab for j in rows),
                      **{s: spread([j[s] for j in rows if j["label"] == lab]) for s in ("median", "p90", *STATISTICS)}}
                for lab in ("same", "different", "unassigned")}  # fmt: skip

    out = {"cubes": len(results), "trim": by_label(trim), "main": by_label(main)}
    if gate and gate["chosen"]:
        s, b = gate["chosen"], gate["by_statistic"][gate["chosen"]]["bound"]
        out["refused"] = {
            "statistic": s, "bound": b,
            "trim": {lab: sum(j[s] > b + 1e-9 for j in trim if j["label"] == lab) for lab in ("same", "different", "unassigned")},
            "trim_not_by_median": sum(j[s] > b + 1e-9 and j["median"] <= tjd.LINE for j in trim),
            "by_cube": {c: sum(j[s] > b + 1e-9 for j in r["trim_overlaps"]) for c, r in results.items()},
        }  # fmt: skip
    out["different_trim"] = [{k: j[k] for k in ("median", "p90", *STATISTICS, "in_main", "rounds")}
                             for j in trim if j["label"] == "different"]  # fmt: skip
    return out


def verdict(gate: dict | None) -> str:
    if gate is None:
        return "DOES_NOT_RUN"
    return "GATE_SEPARATES" if gate["chosen"] else "NO_CLEAN_GATE"


def record(args) -> None:
    if args.record.exists():
        raise SystemExit(f"{args.record} exists: the record is written once")
    results, missing = {}, []
    for s, (cubes, _k) in sr.SETS.items():
        for c in cubes:
            f = args.out / s / c / "result.json"
            if f.exists():
                results.setdefault(s, {})[c] = json.loads(f.read_text())
            else:
                missing.append(f"{s}/{c}")
    zf = args.out / "zone" / "result.json"
    zone_result = json.loads(zf.read_text()) if zf.exists() else None
    if zone_result is None:
        missing.append("zone")
    runs = [r for s in results.values() for r in s.values()] + (
        [zone_result] if zone_result else []
    )
    problems = [
        f"{r.get('set', 'zone')}/{r['cube']}: {p}" for r in runs for p in r["problems"]
    ]
    gate = None
    if not problems and not missing:
        gate = choose(
            [
                j
                for r in results["scroll3"].values()
                for j in r["trim_overlaps"]
                if j["label"] == "same"
            ]
        )
    out = {"finding": 140, "addendum": 9, "verdict": verdict(gate), "problems": problems, "missing": missing,
           "lines": {"step": STEP, "end": END, "budget": BUDGET, "grid": GRID, "floor": FLOOR, "margin": MARGIN,
                     "side": SIDE, "gt_radius": GT_RADIUS, "gt_margin": GT_MARGIN, "side_share": SIDE_SHARE,
                     "side_min": SIDE_MIN, "replay": REPLAY},
           "gate": gate, **{s: summary(results[s], gate) for s in results},
           "zone": summary({"zone": zone_result}, gate) if zone_result else None,
           "sha256": {"joins_stitch": sr.JOINS_STITCH_SHA256, **sr.PACKAGE_2434_SHA256},
           "cubes": results, "zone_run": zone_result}  # fmt: skip
    args.record.write_text(json.dumps(out, indent=1))
    print(
        json.dumps(
            {k: out[k] for k in ("verdict", "problems", "missing", "gate")}, indent=1
        ),
        flush=True,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = ("--out", "--pr", "--pr1934", "--joins", "--a6")
    c = sub.add_parser("cube")
    c.add_argument("set", choices=sorted(sr.SETS))
    c.add_argument("cube")
    for name in ("--fields", *common):
        c.add_argument(name, type=Path, required=True)
    z = sub.add_parser("zone")
    for name in ("--work", *common):
        z.add_argument(name, type=Path, required=True)
    r = sub.add_parser("record")
    for name in ("--out", "--record"):
        r.add_argument(name, type=Path, required=True)
    args = ap.parse_args()
    {"cube": cube, "zone": zone, "record": record}[args.cmd](args)


if __name__ == "__main__":
    main()
