"""Finding 140's addendum 9: the overlap statistics, the labels from the hand traces, and the registered choice."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "afv_generator_join_identity", ROOT / "scripts/afv_generator_join_identity.py"
)
assert _spec and _spec.loader
ji = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ji)
REG = " ".join(
    (ROOT / "docs/preregistration/2026-11-27_afv_generator_seam_repair.md")
    .read_text()
    .split()
)
OVERLAP = Path(
    "/home/jon/openclaw-workspace/Neo-VM/spiral_out/afv_gen/pr1934_2434/vesuvius/src/vesuvius/afv_spline_generator/extend/overlap.py"
)


def _overlap_module():
    spec = importlib.util.spec_from_file_location("overlap_1934", OVERLAP)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_registered_lines_are_the_scripts():
    assert "Addendum 9 (2026-12-05" in REG
    for text in (
        "every 1 voxel",
        "first and the last 4 voxels",
        "within 2 voxels",
        "0.5 voxels nearer",
        "48 voxels",
        "at least 8 samples and 60%",
        "at most 1% of Scroll 3's `same` trim joins",
        "multiple of 0.05 voxels, at least 0.25",
        "at least 1.25 times its bound",
        "max 1.92, drift 2.35 and crossing 1.03",
    ):
        assert text in REG, text
    assert (ji.STEP, ji.END, ji.GT_RADIUS, ji.GT_MARGIN, ji.SIDE) == (
        1.0,
        4.0,
        2.0,
        0.5,
        48.0,
    )
    assert (ji.SIDE_MIN, ji.SIDE_SHARE, ji.BUDGET, ji.GRID, ji.FLOOR, ji.MARGIN) == (
        8,
        0.6,
        0.01,
        0.05,
        0.25,
        1.25,
    )
    assert ji.REPLAY == {"max": 1.92, "drift": 2.35, "crossing": 1.03}


def test_the_bound_is_the_smallest_grid_value_the_budget_allows():
    # 200 values: two above 0.5 is 1%, allowed; three above 0.45 is 1.5%, not.
    values = [0.1] * 197 + [0.47, 0.6, 0.7]
    assert ji.bound(values) == 0.5
    assert ji.bound([0.0] * 100) == ji.FLOOR
    assert ji.bound([]) == ji.FLOOR
    assert ji.bound([1.0] * 100) == 1.0


def test_the_chosen_statistic_separates_the_replay_by_the_widest_ratio():
    same = [{"max": 0.3, "drift": 0.2, "crossing": 0.0} for _ in range(99)] + [
        {"max": 1.3, "drift": 1.2, "crossing": 0.4}
    ]
    gate = ji.choose(same)
    by = gate["by_statistic"]
    assert (
        by["max"]["bound"] == 0.3
        and by["drift"]["bound"] == 0.25
        and by["crossing"]["bound"] == 0.25
    )
    assert all(by[s]["separates"] for s in ji.STATISTICS)
    assert (
        gate["chosen"] == "drift"
    )  # 2.35 / 0.25 = 9.4 beats 1.92 / 0.3 and 1.03 / 0.25
    # When copies spread past the replay's values over the budget, nothing separates.
    wide = [{"max": 3.0, "drift": 3.0, "crossing": 2.0}] * 5 + same[:95]
    assert ji.choose(wide)["chosen"] is None
    assert (
        ji.verdict(ji.choose(wide)) == "NO_CLEAN_GATE"
        and ji.verdict(gate) == "GATE_SEPARATES"
    )
    assert ji.verdict(None) == "DOES_NOT_RUN"


def test_a_side_follows_the_fiber_holding_most_of_its_samples():
    assert ji.side_fiber(np.array([3] * 8 + [-1] * 4)) == 3  # 8 of 12 = 67%
    assert ji.side_fiber(np.array([3] * 7)) is None  # under 8 samples
    assert ji.side_fiber(np.array([3] * 8 + [-1] * 6)) is None  # 57%
    assert ji.side_fiber(np.array([3] * 8 + [4] * 2)) == 3
    assert ji.side_fiber(np.array([-1] * 10)) is None
    assert ji.label(3, 3) == "same" and ji.label(3, 4) == "different"
    assert ji.label(None, 3) == "unassigned" and ji.label(3, None) == "unassigned"


def _fiber_zyx(x0, x1, y, z):
    xs = np.arange(x0, x1 + 1, 1.0)
    coords = np.stack([np.full_like(xs, z), np.full_like(xs, y), xs], axis=1)
    return coords, np.c_[np.arange(len(xs) - 1), np.arange(1, len(xs))]


def test_a_sample_is_assigned_only_where_one_fiber_is_clearly_nearest():
    ann = ji.Annotation(
        [_fiber_zyx(0, 100, 10.0, 10.0), _fiber_zyx(0, 100, 12.0, 10.0)]
    )
    q = np.array(
        [[50.0, 9.5, 10.0], [50.0, 11.0, 10.0], [50.0, 12.4, 10.0], [50.0, 20.0, 10.0]]
    )  # XYZ
    # 0.5 from fiber 0 and 2.5 from fiber 1; halfway; 0.4 from 1 and 2.4 from 0; far from both
    assert ann.assign(q).tolist() == [0, -1, 1, -1]
    shifted = ji.Annotation(
        [_fiber_zyx(0, 100, 10.0, 10.0)], offset_xyz=(5.0, 0.0, 0.0)
    )
    assert shifted.points[:, 0].min() == 5.0


def _shot(lengths, links):
    return {"lengths": lengths, "links": links}


def test_a_trim_join_is_an_overlap_with_a_trimmed_source_counted_once():
    main = _shot({"block-0:0": 100.0, "block-1:0": 90.0, "block-1:1": 50.0}, [])
    overlap = {"kind": "overlap", "ends": [["block-0", 0, 1], ["block-1", 0, 0]]}
    untouched = {"kind": "overlap", "ends": [["block-0", 0, 1], ["block-1", 1, 0]]}
    gap = {"kind": "gap", "ends": [["block-0", 0, 0], ["block-1", 0, 1]]}
    r0 = _shot(
        {"block-0:0": 84.0, "block-1:0": 74.0, "block-1:1": 50.0}, [overlap, gap]
    )
    r1 = _shot({"block-0:0": 100.0, "block-1:0": 74.0, "block-1:1": 50.0}, [overlap])
    r2 = _shot({"block-0:0": 100.0, "block-1:0": 90.0, "block-1:1": 50.0}, [untouched])
    found = ji.trim_overlaps(main, [r0, r1, r2])
    assert [(r, cut) for _link, r, cut in found] == [([0, 1], 2)]


@pytest.mark.skipif(
    not OVERLAP.exists(), reason="the generator package is not on this host"
)
def test_the_statistics_tell_a_parallel_pair_from_a_crossing():
    ov = _overlap_module()
    xs = np.arange(0.0, 120.0, 0.5)

    def trace(x0, x1, y_at):
        x = xs[(xs >= x0) & (xs <= x1)]
        return np.stack([x, y_at(x), np.full_like(x, 20.0)], axis=1)

    parallel_a = trace(0, 70, lambda x: np.full_like(x, 10.0))
    parallel_b = trace(40, 119, lambda x: np.full_like(x, 10.8))
    crossing_a = trace(0, 70, lambda x: 10.0 + 0.03 * (x - 55))
    crossing_b = trace(40, 119, lambda x: 10.0 - 0.03 * (x - 55))
    for a, b, want in (
        (parallel_a, parallel_b, "parallel"),
        (crossing_a, crossing_b, "crossing"),
    ):
        info = ov.compare(a, b)
        assert info and info["kind"] == "overlap"
        s = ji.apart(ov, a, b, info)
        if want == "parallel":
            assert s["max"] == pytest.approx(0.8, abs=0.01)
            assert s["drift"] < 0.01 and s["crossing"] == 0.0
        else:
            # 30 voxels of overlap at 0.06 voxels a voxel apart: about 0.9 at one end, -0.9 at the other
            assert s["crossing"] > 0.5 and s["drift"] > 1.2 and s["max"] < 1.1
        side_a, side_b = ji.sides(ov, a, b, info)
        assert side_a[:, 0].max() <= 41.0 and side_b[:, 0].min() >= 69.0
        assert (
            len(side_a) <= ji.SIDE / ji.STEP + 1
            and len(side_b) <= ji.SIDE / ji.STEP + 1
        )


@pytest.mark.parametrize(
    "second_y, indices, ids, label",
    [
        (20, [0, 2], [91, 0], "different"),
        (10, [0, 0], [91, 91], "same"),
        (40, [0, None], [91, None], "unassigned"),
    ],
)
def test_join_records_source_ids_alongside_filtered_indices(
    monkeypatch, second_y, indices, ids, label
):
    from types import SimpleNamespace

    fibers = []
    for fid, y in [(91, 10), (64, 15), (0, 20)]:
        coords, edges = _fiber_zyx(0, 100, y, 10)
        fibers.append(SimpleNamespace(id=fid, coords=coords, edges=edges))
    # A trace without edges must not shift the remaining indices.
    fibers[1].edges = []
    monkeypatch.setattr(ji.sc, "scrollgt_on_path", lambda: None)
    monkeypatch.setattr(
        ji.sc, "ground_truth", lambda cube: SimpleNamespace(fibers=fibers)
    )
    annotation = ji.annotation_of("confirm", "test")
    sides = tuple(np.tile([50, y, 10], (10, 1)) for y in (10, second_y))
    monkeypatch.setattr(ji, "sides", lambda *args: sides)
    monkeypatch.setattr(ji, "apart", lambda *args: {})
    metrics = dict.fromkeys(
        ("medianDistance", "p90Distance", "endpointTangentAngle"), 0.0
    )
    link = {"pa": None, "pb": None, "info": {"metrics": metrics, "overlapLength": 30}}
    row = ji.describe(None, link, annotation)
    assert row["fibers"] == indices
    assert row["label"] == label
    assert row["source_fiber_ids"] == ids


def test_source_ids_must_match_the_annotation_count():
    with pytest.raises(ValueError, match="one source ID"):
        ji.Annotation([_fiber_zyx(0, 100, 10, 10)], source_ids=[])


def test_source_ids_reject_more_ids_than_annotated_fibers():
    # An extra ID would shift no index, but it means the IDs came from another list.
    with pytest.raises(ValueError, match="one source ID"):
        ji.Annotation([_fiber_zyx(0, 100, 10, 10)], source_ids=[91, 64])


def test_strip_support_intersects_all_hits_instead_of_assigning_nearest():
    points = np.array([[0, 0, 0], [10, 0, 0]])
    edges = np.array(
        [
            [[0, 0, 0], [1, 0, 0]],
            [[9, 0, 0], [10, 0, 0]],
            [[-1, 2, 0], [11, 2, 0]],
        ]
    )
    ids = np.array([4, 5, 6])
    assert ji.strip_trace_support(points, edges, ids, radius=1) == (2, set())
    assert ji.strip_trace_support(points, edges, ids, radius=2) == (2, {6})
    # Two edges from one ID can support different points on the strip.
    ids[1] = 4
    assert ji.strip_trace_support(points, edges, ids, radius=2) == (2, {4, 6})


def test_strip_support_uses_only_retained_points_and_clips_to_segments():
    points = np.array([[0, 0, 0], [10, 0, 0]])
    edges = np.array([[[0, 0, 0], [0, 0, 0]], [[6, 0, 0], [9, 0, 0]]])
    ids = np.array([5, 5])
    assert ji.strip_trace_support(points, edges, ids, radius=0) == (1, set())
    assert ji.strip_trace_support(points, edges, ids, radius=1) == (2, {5})
    assert ji.strip_trace_support(points, edges[:0], ids[:0], radius=1) == (0, set())


def test_strip_support_requires_complete_geometry_and_one_id_per_edge():
    p = np.zeros((2, 3))
    e = p[None]
    ids = np.array([1])
    for points, edges, owners, radius in [
        (p[:0], e, ids, 1),
        (p, p, ids, 1),
        (p, e, ids[:0], 1),
        (p, e, ids.astype(float), 1),
        (p, e, ids, -1),
        (p, e, ids, np.nan),
        (p + np.nan, e, ids, 1),
        (p, e + np.inf, ids, 1),
        (np.ma.array(p, mask=True), e, ids, 1),
    ]:
        with pytest.raises(ValueError):
            ji.strip_trace_support(points, edges, owners, radius=radius)


@pytest.mark.parametrize(
    "radius,end,point",
    [
        (0, [22, 22, 0], [15, 15, 0]),
        (2, [9, 12, 0], [5, 10, 0]),
        (4, [15, 20, 0], [17, 16, 0]),
    ],
)
def test_strip_support_includes_exact_diagonal_boundary(radius, end, point):
    edge = np.array([[[0, 0, 0], end]])
    # The second point is slightly beyond the cutoff along the third axis.
    points = np.array([point, point], dtype=float)
    points[1, 2] += 0.001
    assert ji.strip_trace_support(points, edge, np.array([5]), radius=radius) == (
        1,
        set(),
    )


def test_chord_can_leave_one_trace_between_two_supported_points():
    points = np.array([[0, 0, 0], [8, 8, 0]])
    edges = np.array([[[0, 0, 0], [8, 0, 0]], [[8, 0, 0], [8, 8, 0]]])
    owners = np.array([7, 7])
    assert ji.strip_trace_support(points, edges, owners, radius=3) == (2, {7})
    assert ji.strip_chord_support(points, edges, owners, radius=3) == (set(), set())
    assert ji.strip_chord_support(points, edges, owners, radius=4) == ({7}, set())
    # Even when the union covers the chord, different IDs cannot cooperate.
    assert ji.strip_chord_support(points, edges, np.array([7, 8]), radius=4) == (
        set(),
        set(),
    )


def test_chord_checks_both_halves_and_keeps_distinct_verdicts():
    points = np.array([[0, 0, 0], [12, 0, 0]])
    intervals = [(0, 4), (4, 12), (0, 12), (0, 8), (10, 12)]
    edges = np.array([[[x, 0, 0], [y, 0, 0]] for x, y in intervals])
    owners = np.array([1, 1, 2, 3, 3])
    # The first two edges meet at 1/3, never reached by bisection.
    # The gap for ID 3 misses the midpoint but contains the 3/4 point.
    for order in (points, points[::-1]):
        assert ji.strip_chord_support(order, edges, owners, radius=0) == ({2}, {1})
    assert ji.strip_chord_support(points, edges, owners, radius=1) == ({1, 2, 3}, set())


def test_chord_miss_overrides_an_unresolved_interval():
    points = np.array([[0, 0, 0], [3, 0, 0], [5, 0, 0]])
    edges = np.array(
        [[[0, 0, 0], [1, 0, 0]], [[1, 0, 0], [3, 0, 0]], [[5, 0, 0], [5, 0, 0]]]
    )
    owners = np.full(3, 9)
    assert ji.strip_chord_support(points, edges, owners, radius=0) == (set(), set())
    assert ji.strip_chord_support(points[[2, 2]], edges, owners, radius=0) == (
        {9},
        set(),
    )
    with pytest.raises(ValueError, match="radius"):
        ji.strip_chord_support(points, edges, owners, radius=-1)


def test_chord_requires_an_interval_even_when_a_single_point_has_support():
    points = np.array([[1, 0, 0]])
    edges = np.array([[[0, 0, 0], [2, 0, 0]]])
    owners = np.array([7])
    assert ji.strip_trace_support(points, edges, owners, radius=0) == (1, {7})
    with pytest.raises(ValueError, match="at least two"):
        ji.strip_chord_support(points, edges, owners, radius=0)


# --- review of #1296: a later chord is checked from its own first point ---


def test_a_later_chord_is_checked_from_its_own_start():
    # The first and last points share the bottom edge. The second chord
    # still leaves the trace at its midpoint (6, 2, 0).
    points = np.array([[0, 0, 0], [4, 4, 0], [8, 0, 0]])
    edges = np.array([[[0, 0, 0], [8, 0, 0]], [[0, 0, 0], [4, 4, 0]]])
    owners = np.array([7, 7])
    assert ji.strip_trace_support(points, edges, owners, radius=0) == (3, {7})
    assert ji.strip_chord_support(points, edges, owners, radius=0) == (set(), set())


def test_bend_placement_changes_chord_support_at_the_same_count_and_span():
    path = np.array([[0, 0, 0], [1, 0, 0], [8, 0, 0], [8, 8, 0]])
    edges = path[[[0, 2], [2, 3]]]
    ids = np.array([5, 5])
    even = path[[0, 1, 3]]
    assert ji.strip_trace_support(even, edges, ids, radius=2) == (3, {5})
    assert ji.strip_chord_support(even, edges, ids, radius=2) == (set(), set())
    keep = ji.strip_bend_indices(path, count=3)
    np.testing.assert_array_equal(keep, [0, 2, 3])
    assert ji.strip_chord_support(path[keep], edges, ids, radius=2) == ({5}, set())


def test_bend_uses_finite_segments_and_handles_return_to_start():
    path = np.array([[0, 0, 0], [0, 3, 0], [9, 0, 0], [4, 0, 0]])
    for end in (4, 0):
        path[-1, 0] = end
        np.testing.assert_array_equal(ji.strip_bend_indices(path, count=3), [0, 2, 3])


def test_bend_ties_balance_intervals_and_preserve_repeated_vertices():
    path = np.zeros((10, 3), dtype=np.float32)
    for count, expected in [
        (2, [0, 9]),
        (3, [0, 4, 9]),
        (4, [0, 4, 6, 9]),
        (5, [0, 2, 4, 6, 9]),
        (10, list(range(10))),
    ]:
        np.testing.assert_array_equal(
            ji.strip_bend_indices(path, count=np.int64(count)), expected
        )


@pytest.mark.parametrize("count", [1, 4, 2.5, True])
def test_bend_requires_a_feasible_integer_count(count):
    with pytest.raises(ValueError):
        ji.strip_bend_indices(np.zeros((3, 3)), count=count)


@pytest.mark.parametrize(
    "path",
    [
        np.zeros(3),
        np.zeros((2, 2)),
        np.zeros((2, 3), complex),
        np.ma.zeros((2, 3)),
        np.full((2, 3), np.nan),
        np.full((2, 3), np.inf),
    ],
)
def test_bend_rejects_invalid_geometry_even_without_thinning(path):
    with pytest.raises(ValueError):
        ji.strip_bend_indices(path, count=2)


def test_bend_straight_line_keeps_midpoint_despite_projection_roundoff():
    path = np.arange(23)[:, None] * np.array([1, 0, 0])
    np.testing.assert_array_equal(ji.strip_bend_indices(path, count=3), [0, 11, 22])


def test_bend_splits_the_worst_remaining_interval_before_a_wider_one():
    # The two highest points tie. Index 3 is nearer the midpoint.
    # Its shorter right interval has the only remaining bend.
    path = np.array([[0, 0, 0], [1, 1, 0], [2, 2, 0], [3, 3, 0], [4, 3, 0], [5, 0, 0]])
    np.testing.assert_array_equal(ji.strip_bend_indices(path, count=3), [0, 3, 5])
    np.testing.assert_array_equal(ji.strip_bend_indices(path, count=4), [0, 3, 4, 5])


# --- review of #1298: ties across intervals, the far end, a split next to an end, exact zeros ---


def test_bend_prefers_the_interval_whose_worst_vertex_is_nearer_its_midpoint():
    # After the split at 4, each half has span 4 and one vertex at distance 1.
    # Vertex 6 is at the midpoint of its half, and vertex 1 is not.
    path = np.array(
        [[0, 0, 0], [1, 1, 0], [2, 0, 0], [3, 0, 0], [4, 0, 0]]
        + [[3, 0, 0], [2, 1, 0], [1, 0, 0], [0, 0, 0]]
    )
    np.testing.assert_array_equal(ji.strip_bend_indices(path, count=4), [0, 4, 6, 8])


def test_bend_measures_a_vertex_past_the_far_end_from_that_end():
    # Vertex 1 is 3 beside the near end. Vertex 2 is only 1 past the far end.
    path = np.array([[0, 0, 0], [0, 3, 0], [5, 0, 0], [4, 0, 0]])
    np.testing.assert_array_equal(ji.strip_bend_indices(path, count=3), [0, 1, 3])


def test_bend_split_next_to_an_end_leaves_no_empty_interval():
    path = np.array([[0, 0, 0], [0, 5, 0], [1, 0, 0], [2, 0, 0], [3, 0, 0]])
    np.testing.assert_array_equal(ji.strip_bend_indices(path, count=4), [0, 1, 2, 4])


def test_bend_keeps_the_midpoint_of_a_straight_line_with_fractional_steps():
    path = np.arange(23)[:, None] * np.array([0.1, 0, 0])
    np.testing.assert_array_equal(ji.strip_bend_indices(path, count=3), [0, 11, 22])


def test_bend_rejects_boolean_coordinates():
    with pytest.raises(ValueError, match="real strip coordinates"):
        ji.strip_bend_indices(np.zeros((3, 3), bool), count=2)


def test_spacing_invalidates_a_bend_even_when_it_restores_support():
    # Greedy spacing retains 0, 2, 3. The true corner at 1 is too close
    # to the first point, even though the two chords would follow the L.
    path = np.array([[0, 0, 0], [30, 0, 0], [30, 30, 0], [30, 70, 0]])
    edges = path[[[0, 1], [1, 3]]]
    owners = np.array([1, 1])
    bend = ji.strip_bend_indices(path, count=3)
    np.testing.assert_array_equal(bend, [0, 1, 3])
    assert ji.strip_chord_support(path[bend], edges, owners, radius=4)[0] == {1}
    assert ji.strip_chord_support(path[[0, 2, 3]], edges, owners, radius=4) == (
        set(),
        set(),
    )
    allowed = ji.strip_spacing_edges(path, first=40, second=16)
    assert not allowed[0, 1]
    assert ji.strip_placement_count(allowed, count=3) == 1
    allowed[0, 2] = False
    assert ji.strip_placement_count(allowed, count=3) == 0


def test_spacing_forces_only_the_second_pass_end_and_includes_equality():
    path = np.array([[0, 0, 0], [0, 3, 4], [0, 3, 4], [0, 3, 5]])
    allowed = ji.strip_spacing_edges(path, first=1, second=5)
    assert allowed[0, 1] and allowed[0, 2]
    assert not allowed[1, 2]
    assert allowed[2, 3]
    assert ji.strip_placement_count(allowed, count=3) == 2
    assert not ji.strip_spacing_edges(path, first=2, second=5)[2, 3]
    assert ji.strip_spacing_edges(path, first=0, second=0)[1, 2]


def test_spacing_counts_match_exhaustive_subsets():
    from itertools import combinations

    rng = np.random.default_rng(2711)
    for n in range(2, 11):
        for _ in range(10):
            allowed = np.triu(rng.random((n, n)) < 0.6, k=1)
            for count in range(2, n + 1):
                paths = (
                    (0, *inner, n - 1)
                    for inner in combinations(range(1, n - 1), count - 2)
                )
                expected = sum(
                    all(allowed[i, j] for i, j in zip(path, path[1:], strict=False))
                    for path in paths
                )
                assert ji.strip_placement_count(allowed, count=count) == expected


def test_spacing_count_is_exact_past_int64():
    from math import comb

    allowed = np.triu(np.ones((70, 70), dtype=bool), k=1)
    assert ji.strip_placement_count(allowed, count=np.int64(36)) == comb(68, 34)


def test_spacing_requires_forward_boolean_edges_and_feasible_count():
    for allowed in [
        np.eye(3, dtype=bool),
        np.zeros((2, 3), bool),
        np.zeros((2, 2)),
        np.ma.zeros((2, 2), bool),
    ]:
        with pytest.raises(ValueError, match="forward steps"):
            ji.strip_placement_count(allowed, count=2)
    for count in [1, 4, 2.5]:
        with pytest.raises(ValueError, match="integer count"):
            ji.strip_placement_count(np.zeros((3, 3), bool), count=count)


def test_spacing_rejects_invalid_inputs():
    for path in [
        np.zeros((1, 3)),
        np.zeros((2, 2)),
        np.full((2, 3), np.nan),
        np.ma.zeros((2, 3)),
        np.zeros((2, 3), complex),
    ]:
        with pytest.raises(ValueError, match="strip points"):
            ji.strip_spacing_edges(path, first=0, second=0)
    for a, b in [(0, -1), (np.inf, 0), (0, np.nan)]:
        with pytest.raises(ValueError, match="spacings"):
            ji.strip_spacing_edges(np.zeros((2, 3)), first=a, second=b)


def test_spacing_overflow_cannot_make_a_short_step_eligible():
    path = np.array([[0, 0, 0], [1e20, 0, 0]])
    with pytest.raises(ValueError, match="float32"):
        ji.strip_spacing_edges(path, first=2e20, second=16)


# --- review of #1300: Boolean strip points are refused ---


def test_spacing_rejects_boolean_points():
    with pytest.raises(ValueError, match="strip points"):
        ji.strip_spacing_edges(np.zeros((2, 3), bool), first=0, second=0)


def test_traversal_can_lose_chord_support_with_unchanged_point_support():
    points = np.array([[0, 0, 0], [40, 0, 0], [40, 30, 0]])
    edges = points[[[0, 1], [1, 2]]]
    owners = np.array([8, 8])
    assert ji.strip_trace_support(points[[0, 2]], edges, owners, radius=4) == (2, {8})
    assert ji.strip_chord_support(points[[0, 2]], edges, owners, radius=4) == (
        set(),
        set(),
    )
    forward, reverse = ji.strip_traversal_indices(points, first=40, second=16)
    np.testing.assert_array_equal(forward, [0, 1])
    np.testing.assert_array_equal(reverse, [0, 2])
    assert ji.strip_trace_support(points[forward], edges, owners, radius=4) == (2, {8})
    assert ji.strip_chord_support(points[forward], edges, owners, radius=4) == (
        {8},
        set(),
    )


def test_traversal_forces_only_the_last_first_pass_survivor():
    path = np.array([[x, 0, 0] for x in [0, 4, 8, 12, 13]])
    a, b = ji.strip_traversal_indices(path, first=4, second=7)
    np.testing.assert_array_equal(a, [0, 2, 3])
    np.testing.assert_array_equal(b, [0, 1, 4])


def test_traversal_reports_a_strip_missing_in_only_one_direction():
    path = np.array([[0, 0, 0], [10, 0, 0], [5, 0, 0]])
    a, b = ji.strip_traversal_indices(path, first=10, second=0)
    np.testing.assert_array_equal(a, [0, 1])
    assert b.size == 0
    reverse, forward = ji.strip_traversal_indices(path[::-1], first=10, second=0)
    assert reverse.size == 0
    np.testing.assert_array_equal(forward, [1, 2])


def test_traversal_zero_spacing_preserves_duplicate_indices():
    path = np.zeros((6, 3), np.float32)
    for idx in ji.strip_traversal_indices(path, first=0, second=0):
        np.testing.assert_array_equal(idx, np.arange(6))


def test_traversal_rejects_invalid_inputs():
    for path in [
        np.ma.zeros((2, 3)),
        np.zeros((2, 3), bool),
        np.zeros((1, 3)),
        np.full((2, 3), np.nan),
        np.full((2, 3), 1e100),
    ]:
        with pytest.raises(ValueError):
            ji.strip_traversal_indices(path, first=0, second=0)
    with pytest.raises(ValueError, match="spacings"):
        ji.strip_traversal_indices(np.zeros((2, 3)), first=0, second=-1)


def test_traversal_disabled_pass_skips_the_distance_calculation():
    # Finite float32 points can have an overflowing float32 squared norm.
    path = np.array([[0, 0, 0], [1e20, 0, 0], [2e20, 0, 0]], dtype=np.float32)
    assert ji.strip_spacing_edges(path, first=0, second=0)[0, 1]
    for idx in ji.strip_traversal_indices(path, first=0, second=0):
        np.testing.assert_array_equal(idx, [0, 1, 2])
    with pytest.raises(ValueError, match="distance"):
        ji.strip_traversal_indices(path, first=0, second=1)


# --- review of #1303: the second pass, empty results and float32 overflow ---


def test_traversal_second_pass_measures_from_the_last_retained_point():
    # Going forward, the point at 20 is only 4 from the kept 16 but 20 from the start.
    path = np.array([[x, 0, 0] for x in [0, 8, 16, 20, 24]])
    for idx in ji.strip_traversal_indices(path, first=1, second=7):
        np.testing.assert_array_equal(idx, [0, 1, 2, 4])


def test_traversal_marks_a_dropped_line_with_empty_indices():
    path = np.array([[0, 0, 0], [10, 0, 0], [5, 0, 0]])
    _, reverse = ji.strip_traversal_indices(path, first=10, second=0)
    assert reverse.dtype == np.intp
    assert path[reverse].shape == (0, 3)


def test_traversal_refuses_float32_overflow_without_a_warning():
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="coordinates exceed float32 range"):
            ji.strip_traversal_indices(np.full((2, 3), 1e100), first=0, second=0)
