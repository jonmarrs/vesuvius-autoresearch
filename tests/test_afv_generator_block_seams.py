"""scripts/afv_generator_block_seams.py: its measures on hand-made fibers, its identity gate on hand-made sources, and the
registered decision rule."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import afv_generator_block_seams as bs  # noqa: E402


def along_x(x0, x1, y=48.0, z=48.0):
    x = np.arange(x0, x1 + 0.25, 0.5)
    return np.stack([x, np.full_like(x, y), np.full_like(x, z)], axis=1)


def test_duplicated_share_counts_length_beside_another_fiber_of_the_same_family():
    a, b = along_x(0, 100), along_x(50, 150, y=49.0)
    # x 50..100 of each lies 1 voxel from the other, and 1.5 voxels reach sqrt(1.5**2 - 1) = 1.12 voxels past it
    assert bs.duplicated_share([a, b], [0, 0]) == pytest.approx(
        (50 + 1.12) / 100, abs=0.005
    )
    assert bs.duplicated_share([a, b], [0, 1]) == 0.0  # other family
    assert (
        bs.duplicated_share([a, along_x(50, 150, y=51.0)], [0, 0]) == 0.0
    )  # 3 voxels apart


def test_share_uses_full_fiber_offsets_even_if_queries_are_clipped():
    # The first fiber has no queries but is exactly at the inclusive radius
    # from the second. The last is isolated and must not count itself.
    fibers = [along_x(0, 8, y=y) for y in (-1.5, 0, 5)]
    bounds = np.array([2, 0, 47]), np.array([6, 6, 49])
    assert bs.duplicated_share(fibers, [0] * 3, bounds=bounds) == 0.5
    assert bs.duplicated_share(fibers[::-1], [0] * 3, bounds=bounds) == 0.5
    assert bs.duplicated_share(fibers, [0] * 3, bounds=(bounds[0], bounds[0])) == 0
    assert bs.duplicated_share([], []) == 0


@pytest.mark.parametrize("clip", [False, True])
def test_duplicate_share_matches_direct_distances_for_interleaved_families(clip):
    rng = np.random.default_rng(2711)
    fibers = [rng.normal(size=(i + 2, 3)) * 3 for i in range(7)]
    fibers.append(fibers[0].copy())
    families = [0, 1, 2, 0, 1, 0, 1, 0]
    points = [bs.dense(fiber)[0] for fiber in fibers]
    lo, hi = np.full(3, -2.0), np.full(3, 2.0)
    hits = count = 0
    for i, p in enumerate(points):
        if clip:
            p = p[np.all((lo <= p) & (p < hi), axis=1)]
        matched = np.zeros(len(p), bool)
        for j, q in enumerate(points):
            if i != j and families[i] == families[j]:
                distances = np.linalg.norm(p[:, None, :] - q, axis=2)
                matched |= np.any(distances <= bs.DUPLICATE, axis=1)
        hits += int(matched.sum())
        count += len(p)
    bounds = (lo, hi) if clip else None
    assert 0 < hits < count
    assert bs.duplicated_share(fibers, families, bounds=bounds) == hits / count


def test_a_crossing_is_whole_broken_or_lost():
    ref = [along_x(20, 236)]
    xs = bs.crossings(ref, [0], 256)
    assert len(xs) == 1  # the mid plane x = 128 only; y and z stay at 48
    assert bs.crossing_kinds(xs, ref, [0]) == {"whole": 1, "broken": 0, "lost": 0}
    halves = [along_x(20, 140), along_x(110, 236, y=48.5)]
    assert bs.crossing_kinds(xs, halves, [0, 0]) == {"whole": 0, "broken": 1, "lost": 0}
    assert bs.crossing_kinds(xs, [along_x(20, 100)], [0]) == {
        "whole": 0,
        "broken": 0,
        "lost": 1,
    }
    assert bs.crossing_kinds(xs, ref, [1]) == {"whole": 0, "broken": 0, "lost": 1}
    assert (
        bs.crossings([along_x(100, 150)], [0], 256) == []
    )  # under 40 voxels on one side


MAIN = """import numpy as np

FAMILIES = {"V": 0, "H": 1}


def _length(points):
    return 0.


class _Frozen:
    pass
"""
PATCHED = MAIN.replace(
    'FAMILIES = {"V": 0, "H": 1}\n',
    'FAMILIES = {"V": 0, "H": 1}\n# why\nCUT_END = 12.\n',
).replace(
    "class _Frozen:",
    "def trim_cut_ends(traces, low, high, shape, distance=CUT_END):\n    return list(traces)\n\n\nclass _Frozen:",
)


@pytest.fixture
def sources(tmp_path):
    """A villa repo whose commit holds MAIN as stitch.py and the other modules; a PR-head tree equal to it."""
    villa = tmp_path / "villa"
    pkg = villa / "vesuvius/src/vesuvius/fiber_spline_generator"
    pr = tmp_path / "pr"
    head = pr / "vesuvius/afv_spline_generator"
    for rel in bs.IDENTICAL:
        for root in (pkg, head):
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(MAIN if rel.endswith("stitch.py") else f"# {rel}\n")
    subprocess.run(["git", "init", "-q", str(villa)], check=True)
    subprocess.run(["git", "-C", str(villa), "add", "."], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(villa),
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@t",
            "commit",
            "-qm",
            "m",
        ],
        check=True,
    )
    patched = tmp_path / "stitch_patched.py"
    patched.write_text(PATCHED)
    return pr, villa, patched


def test_identity_passes_when_only_the_fix_is_added(sources):
    pr, villa, patched = sources
    assert bs.identity(pr, villa, "HEAD", patched) == []


def test_identity_catches_a_changed_module_and_a_patch_that_changes_more(sources):
    pr, villa, patched = sources
    (pr / "vesuvius/afv_spline_generator/extend/catalog.py").write_text("# changed\n")
    assert bs.identity(pr, villa, "HEAD", patched) == [
        "extend/catalog.py differs from villa HEAD"
    ]
    (pr / "vesuvius/afv_spline_generator/extend/catalog.py").write_text(
        "# extend/catalog.py\n"
    )
    patched.write_text(PATCHED.replace("return 0.", "return 1."))
    assert bs.identity(pr, villa, "HEAD", patched) == [
        "the patched stitch.py changes more than CUT_END and trim_cut_ends"
    ]
    patched.write_text(MAIN)
    assert "no CUT_END or trim_cut_ends" in bs.identity(pr, villa, "HEAD", patched)[0]


def result(
    erl4_main,
    erl4_fix,
    erl2_main=10.0,
    erl2_fix=10.5,
    merges_main=10,
    merges_fix=10,
    problems=(),
):
    def row(e2, e4, m):
        return {
            "tol2": {"erl_merge_penalized": e2, "merges": m},
            "tol4": {"erl_merge_penalized": e4, "merges": m},
        }

    return {"identity_problems": list(problems),
            "rows": {"one/main": row(12.0, 40.0, 8), "real/main": row(erl2_main, erl4_main, merges_main),
                     "real/patched": row(erl2_fix, erl4_fix, merges_fix)}}  # fmt: skip


def test_the_decision_rule():
    up = {
        c: result(30.0, 34.0) for c in bs.HELD_OUT
    }  # +13% at tol 4 on every cube, +5% at tol 2
    v = bs.verdict(up)
    assert v["decision"] == "SUPPORTED" and v["P1_gain_tol4_cubes_up"] == [8, True]
    assert (
        v["P2_median_gain_tol4"][1]
        and v["P3_merges_tol2"] == [80, 80, True]
        and v["P4_median_gain_tol2"][1]
    )
    assert v["defect_real_vs_one_tol4"][bs.HELD_OUT[0]] == 0.75
    # merges up more than 5% decides first
    assert (
        bs.verdict({c: result(30.0, 34.0, merges_fix=11) for c in bs.HELD_OUT})[
            "decision"
        ]
        == "COSTS_MERGES"
    )
    # a median gain under 10% at tol 4
    assert (
        bs.verdict({c: result(30.0, 32.0) for c in bs.HELD_OUT})["decision"]
        == "NOT_SUPPORTED"
    )
    # up on only 5 of 8
    mixed = {
        c: result(30.0, 36.0 if i < 5 else 29.0) for i, c in enumerate(bs.HELD_OUT)
    }
    assert bs.verdict(mixed)["P1_gain_tol4_cubes_up"] == [5, False]
    assert bs.verdict(mixed)["decision"] == "NOT_SUPPORTED"
    # no verdict: a missing cube, or an identity problem anywhere
    assert bs.verdict({c: up[c] for c in bs.HELD_OUT[:-1]})["decision"] == "NO_VERDICT"
    bad = dict(up, **{bs.HELD_OUT[3]: result(30.0, 34.0, problems=["x"])})
    assert bs.verdict(bad)["decision"] == "NO_VERDICT"


def test_a_crossing_s_kind_at_the_documented_bounds():
    """Whole: one fiber within 2 voxels of 95% of the window; broken: 80% covered together; 40 voxels on both sides."""
    ref = [along_x(20, 236)]
    xs = bs.crossings(ref, [0], 256)  # the window is x 87.5..167.5

    def kind(fiber):
        return max(bs.crossing_kinds(xs, [fiber], [0]).items(), key=lambda kv: kv[1])[0]

    assert kind(along_x(20, 162)) == "whole"  # 95.7% of the window
    assert kind(along_x(20, 160)) == "broken"  # 93.2%
    assert kind(along_x(20, 150)) == "broken"  # 80.7%
    assert kind(along_x(20, 145)) == "lost"  # 74.5%
    assert kind(along_x(20, 236, y=49.9)) == "whole"  # 1.9 voxels off
    assert (
        bs.crossings([along_x(60, 150)], [0], 256) == []
    )  # 68 voxels before the plane, 22 after


def test_the_decision_rule_at_its_registered_bounds():
    def verdict(per_cube):
        return bs.verdict(dict(zip(bs.HELD_OUT, per_cube, strict=True)))

    # P1: positive on at least 6 of 8 cubes, and a gain of exactly zero is not positive
    six = verdict([result(30.0, 36.0 if i < 6 else 29.0) for i in range(8)])
    assert six["P1_gain_tol4_cubes_up"] == [6, True] and six["decision"] == "SUPPORTED"
    assert verdict([result(30.0, 36.0 if i < 5 else 30.0) for i in range(8)])[
        "P1_gain_tol4_cubes_up"
    ] == [5, False]
    # P2: a median gain of at least 0.10 at tol 4
    assert verdict([result(20.0, 22.1)] * 8)["decision"] == "SUPPORTED"  # 0.105
    assert verdict([result(20.0, 21.9)] * 8)["decision"] == "NOT_SUPPORTED"  # 0.095
    # P3: summed merges at tol 2 rise by at most 5%, whatever tol 4's do
    main = [12] * 4 + [13] * 4  # 100

    def merges(fix):
        return verdict(
            [
                result(30.0, 34.0, merges_main=m, merges_fix=f)
                for m, f in zip(main, fix, strict=True)
            ]
        )

    at5 = merges([13] * 7 + [14])
    assert at5["P3_merges_tol2"] == [100, 105, True] and at5["decision"] == "SUPPORTED"
    assert merges([13] * 6 + [14] * 2)["decision"] == "COSTS_MERGES"  # +6%
    tol4 = [result(30.0, 34.0) for _ in range(8)]
    for r in tol4:
        r["rows"]["real/patched"]["tol4"]["merges"] = 20
    assert verdict(tol4)["decision"] == "SUPPORTED"
    # P4 (0.05 at tol 2) is reported and does not decide
    p4 = verdict([result(30.0, 34.0, erl2_main=20.0, erl2_fix=20.9)] * 8)  # 0.045
    assert p4["P4_median_gain_tol2"][1] is False and p4["decision"] == "SUPPORTED"


def test_the_verdict_reads_only_the_held_out_cubes_and_is_written_once(
    tmp_path, monkeypatch
):
    work, out = tmp_path / "work", tmp_path / "record.json"
    for c in [
        *bs.HELD_OUT,
        "s1_00497_01497_03997_256",
    ]:  # the in-sample cube beside them is not read
        (work / c).mkdir(parents=True)
        (work / c / "result.json").write_text(json.dumps(result(30.0, 34.0)))
    argv = ["x", "verdict", "--work", str(work), "--out", str(out)]
    monkeypatch.setattr(sys, "argv", argv)
    bs.main()
    first = out.read_bytes()
    assert json.loads(first)["verdict"]["decision"] == "SUPPORTED"
    (work / bs.HELD_OUT[0] / "result.json").write_text(json.dumps(result(30.0, 29.0)))
    with pytest.raises(SystemExit, match="written once"):
        bs.main()
    assert out.read_bytes() == first


def test_aggregate_coverage_can_switch_neighbors():
    whole = along_x(0, 200)
    halves = [along_x(0, 100), along_x(100, 200)]
    assert bs.duplicated_share([whole, *halves], [0] * 3) == 1
    for half in halves:
        forward, reverse = bs.pair_overlap(whole, half)
        assert forward == {"samples": 401, "hits": 204, "longest_span": 101.5}
        assert reverse == {"samples": 201, "hits": 201, "longest_span": 100}


def test_pair_overlap_splits_runs_at_a_gap_and_includes_the_radius():
    line = along_x(0, 10)
    bent = np.array(
        [
            [0.0, 49.5, 48],
            [2, 49.5, 48],
            [2, 53.5, 48],
            [8, 53.5, 48],
            [8, 49.5, 48],
            [10, 49.5, 48],
        ]
    )
    a, b = bs.pair_overlap(line, bent)
    assert a == {"samples": 21, "hits": 10, "longest_span": 2}
    assert b == {"samples": 37, "hits": 10, "longest_span": 2}
    assert bs.pair_overlap(bent[::-1], line, radius=1.49)[1]["hits"] == 0


def test_single_contact_has_no_span():
    line = along_x(0, 5)
    other = along_x(6.5, 10)
    a, b = bs.pair_overlap(line, other)
    assert a["hits"] == b["hits"] == 1
    assert a["longest_span"] == b["longest_span"] == 0


@pytest.mark.parametrize("radius", [-1, np.nan, np.inf])
def test_pair_overlap_requires_a_finite_nonnegative_radius(radius):
    with pytest.raises(ValueError, match="radius"):
        bs.pair_overlap(along_x(0, 5), along_x(6, 10), radius=radius)


@pytest.mark.parametrize(
    "bad",
    [[], [[0, 0, 0]], np.zeros((2, 3)), np.ones((2, 2)), [[0, 0, 0], [0, np.nan, 1]]],
)
def test_pair_overlap_requires_ordered_geometry(bad):
    with pytest.raises(ValueError, match="polyline"):
        bs.pair_overlap(along_x(0, 5), bad)


def test_two_nearby_crossings_cannot_claim_the_same_output():
    windows = [(0, along_x(0, 100, y=y)) for y in (48, 51)]
    shared = along_x(0, 100, y=49.5)
    assert bs.crossing_kinds(windows, [shared], [0])["whole"] == 2
    result = bs.crossing_matches(windows, [shared], [0])
    assert result == {"candidates": [[0], [0]], "distinct": 1}


def test_crossing_matches_can_reassign_a_shared_candidate():
    windows = [(0, along_x(0, 100, y=y)) for y in (48, 51)]
    shared = along_x(0, 100, y=49.5)
    single = along_x(0, 100, y=46)
    # Only the first reference can use single. Taking shared first would strand the second.
    result = bs.crossing_matches(windows, [shared, single, single], [0, 0, 1])
    assert result == {"candidates": [[0, 1], [0]], "distinct": 2}
    assert bs.crossing_matches(windows[::-1], [single, shared], [0, 0])["distinct"] == 2


def test_crossing_matches_requires_one_path_to_cover_the_window():
    windows = [(0, along_x(0, 100))]
    assert bs.crossing_matches(windows, [along_x(0, 50), along_x(50, 100)], [0, 0]) == {
        "candidates": [[]],
        "distinct": 0,
    }
    assert bs.crossing_matches(windows, [], []) == {"candidates": [[]], "distinct": 0}
    assert bs.crossing_matches([], [along_x(0, 100)], [0]) == {
        "candidates": [],
        "distinct": 0,
    }
    with pytest.raises(ValueError, match="famil"):
        bs.crossing_matches(windows, [along_x(0, 100)], [])


def test_crossing_matches_observes_two_voxels_and_95_percent_inclusively():
    path = along_x(0, 20)
    window = path[:20].copy()
    window[:, 1] += 2.0
    window[-1, 1] += 0.01
    assert bs.crossing_matches([(0, window)], [path], [0])["distinct"] == 1
    window[-2, 1] += 0.01
    assert bs.crossing_matches([(0, window)], [path], [0])["distinct"] == 0
    with pytest.raises(ValueError, match="nonempty"):
        bs.crossing_matches([(0, window[:0])], [path], [0])


def test_reciprocal_matching_excludes_an_out_and_back_detour():
    a, b = along_x(0, 100, y=0), along_x(0, 100, y=10)
    detour = np.array(
        [[0, 0, 48], [50, 0, 48], [50, -10, 48], [50, 0, 48], [100, 0, 48]]
    )
    refs = [(0, a), (0, b)]
    assert bs.crossing_matches(refs, [detour, b], [0, 0])["distinct"] == 2
    assert bs.interior_neighbor_span(detour, a, b) == 0
    assert bs.crossing_matches(refs, [detour, b], [0, 0], reciprocal=True) == {
        "candidates": [[], [1]],
        "distinct": 1,
    }
    assert bs.crossing_matches(refs, [a, b], [0, 0], reciprocal=True)["distinct"] == 2


def test_reciprocal_matching_includes_exactly_95_percent_within_two_voxels():
    path = along_x(0, 9.5)
    # Nineteen of twenty path samples are at most two voxels from this reference.
    ref = along_x(0, 7)
    assert (
        bs.crossing_matches([(0, ref)], [path], [0], reciprocal=True)["distinct"] == 1
    )
    assert (
        bs.crossing_matches([(0, ref[:-1])], [path], [0], reciprocal=True)["distinct"]
        == 0
    )
    # A short path cannot pass on reverse coverage alone.
    assert (
        bs.crossing_matches([(0, path)], [ref[:-1]], [0], reciprocal=True)["distinct"]
        == 0
    )


def test_distinct_paths_and_correct_ends_can_hide_an_interior_excursion():
    a, b = along_x(0, 100, y=0), along_x(0, 100, y=2)
    path = np.array(
        [
            [0, 0, 48],
            [40, 0, 48],
            [40, 1.5, 48],
            [60, 1.5, 48],
            [60, 0, 48],
            [100, 0, 48],
        ]
    )
    windows = [(0, a), (0, b)]
    assert bs.crossing_matches(windows, [path, b], [0, 0])["distinct"] == 2
    np.testing.assert_array_equal(path[[0, -1]], a[[0, -1]])
    assert bs.interior_neighbor_span(path, a, b) == 20
    assert bs.interior_neighbor_span(path[::-1], a, b[::-1]) == 20
    assert bs.interior_neighbor_span(a, a, b) == 0


@pytest.mark.parametrize(
    ("y", "expected"),
    [(1, 0), (1.24, 0), (1.25, 10), (4, 10), (4.01, 0)],
)
def test_interior_neighbor_span_respects_margin_radius_and_end_windows(y, expected):
    a, b = along_x(0, 30, y=0), along_x(0, 30, y=2)
    assert bs.interior_neighbor_span(along_x(0, 30, y=y), a, b) == expected


def test_interior_neighbor_span_breaks_on_a_tie_and_marks_short_paths():
    a, b = along_x(0, 40, y=0), along_x(0, 40, y=2)
    split = np.array(
        [[0, 2, 48], [18, 2, 48], [18, 1, 48], [22, 1, 48], [22, 2, 48], [40, 2, 48]]
    )
    assert bs.interior_neighbor_span(split, a, b) == 8.5
    assert bs.interior_neighbor_span(b[:60], a, b) is None
    with pytest.raises(ValueError, match="polyline"):
        bs.interior_neighbor_span(a, b, np.zeros((2, 3)))


def test_ordered_match_rejects_backtracking_despite_full_reciprocal_coverage():
    ref = along_x(0, 100)
    other = along_x(0, 100, y=58)
    path = np.vstack([ref[:101], ref[80:100][::-1], ref[81:]])
    match = bs.crossing_matches([(0, ref)], [path], [0], reciprocal=True)
    assert match["distinct"] == 1
    assert bs.interior_neighbor_span(path, ref, other) == 0
    assert not bs.ordered_trace_match(ref, path)
    assert not bs.ordered_trace_match(ref, path[::-1])

    # The reference can wait halfway through a four-voxel reversal.
    for steps, expected in [(8, True), (9, False)]:
        turn = np.vstack([ref[:101], ref[100 - steps : 100][::-1], ref[101 - steps :]])
        assert bs.ordered_trace_match(ref, turn) is expected


def test_ordered_match_allows_either_direction_and_the_two_voxel_boundary():
    ref = along_x(0, 10)
    assert bs.ordered_trace_match(ref, ref[::-1])
    assert bs.ordered_trace_match(ref, along_x(0, 10, y=50))
    assert not bs.ordered_trace_match(ref, along_x(0, 10, y=50.001))
    # A coupling can advance along just one path, including at either end.
    assert bs.ordered_trace_match(ref, ref[4:-4])
    assert bs.ordered_trace_match(ref[4:-4], ref)
    assert not bs.ordered_trace_match(ref, ref[5:])


def test_ordered_match_requires_two_finite_nonconstant_paths():
    ref = along_x(0, 10)
    for bad in (ref[:1], ref[:, :2], np.zeros_like(ref), ref * np.nan):
        with pytest.raises(ValueError):
            bs.ordered_trace_match(ref, bad)
        with pytest.raises(ValueError):
            bs.ordered_trace_match(bad, ref)


def test_vertex_samples_expose_a_short_excursion_between_uniform_samples():
    ref = along_x(0, 10, y=0, z=0)
    path = np.array(
        [[0, 1.95, 0], [4.9, 1.95, 0], [5, 2.05, 0], [5.1, 1.95, 0], [10, 1.95, 0]]
    )
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    at = np.linspace(0, arc[-1], int(np.ceil(2 * arc[-1])) + 1)
    uniform = np.column_stack([np.interp(at, arc, c) for c in path.T])
    assert bs.ordered_trace_match(ref, uniform)
    assert not bs.ordered_trace_match(ref, bs.sample_trace_vertices(path))


def test_vertex_samples_preserve_corners_and_bound_the_step_in_either_direction():
    path = np.array([[0, 0, 0], [1.1, 0, 0], [1.1, 0, 0], [1.1, 0.1, 0], [1.1, 0.1, 1]])
    samples = bs.sample_trace_vertices(path)
    np.testing.assert_array_equal(samples[[0, 3, 4, 6]], path[[0, 1, 3, 4]])
    assert np.all(np.linalg.norm(np.diff(samples, axis=0), axis=1) <= 0.5)
    np.testing.assert_allclose(samples, bs.sample_trace_vertices(path[::-1])[::-1])


def test_vertex_samples_reject_invalid_or_excessive_paths():
    with pytest.raises(ValueError, match="nonconstant"):
        bs.sample_trace_vertices(np.zeros((2, 3)))
    with pytest.raises(ValueError, match="million"):
        bs.sample_trace_vertices(np.array([[0, 0, 0], [1e25, 0, 0]]))


@pytest.mark.parametrize("families", [[0], [0, 0, 0]])
def test_crossings_require_one_label_per_reference(families):
    with pytest.raises(ValueError):
        bs.crossings([along_x(20, 236, y=y) for y in (48, 60)], families, 256)


def test_crossing_transitions_detect_a_swap_hidden_by_equal_totals():
    left, right = [along_x(20, 236, y=y) for y in (48, 60)]
    windows = bs.crossings([left, right], [0, 0], 256)
    assert len(windows) == 2
    assert bs.crossing_kinds(windows, [left], [0]) == bs.crossing_kinds(
        windows, [right], [0]
    )
    swapped = bs.crossing_transitions(iter(windows), [left], [0], [right], [0])
    assert swapped["whole"]["lost"] == swapped["lost"]["whole"] == 1
    assert sum(sum(row.values()) for row in swapped.values()) == 2
    control = bs.crossing_transitions(windows, [left], [0], [left], [0])
    assert control["whole"]["whole"] == control["lost"]["lost"] == 1
    assert control["whole"]["lost"] == control["lost"]["whole"] == 0


def test_transition_margins_reproduce_registered_crossing_counts():
    refs = [along_x(20, 236, y=y) for y in (48, 60, 72)]
    windows = bs.crossings(refs, [0, 0, 0], 256)
    main = [refs[0], along_x(20, 160, y=60), refs[2]]
    line = [along_x(20, 126), along_x(130, 236), refs[1]]
    matrix = bs.crossing_transitions(windows, main, [0, 0, 1], line, [0, 0, 0])
    assert matrix["whole"]["broken"] == matrix["broken"]["whole"] == 1
    assert matrix["lost"]["lost"] == 1  # main's third path has the wrong family
    assert {k: sum(v.values()) for k, v in matrix.items()} == bs.crossing_kinds(
        windows, main, [0, 0, 1]
    )
    assert {
        k: sum(row[k] for row in matrix.values()) for k in matrix
    } == bs.crossing_kinds(windows, line, [0, 0, 0])


def test_trace_order_needs_two_separate_ten_voxel_runs():
    a, b = along_x(0, 20), along_x(20.5, 40.5)
    path = along_x(0, 40.5)
    # Exactly 21 samples in each run. Each inner endpoint is 0.5
    # closer to its own reference than to the opposite one.
    assert bs.interior_trace_order(path, a, b) == (True, False)
    assert bs.interior_trace_order(path[::-1], a, b) == (False, True)
    assert bs.interior_trace_order(path, b[::-1], a) == (False, True)
    assert bs.interior_trace_order(path[:-1], a, b) is None
    # A tie at x=20 shortens the first run by half a voxel.
    assert bs.interior_trace_order(path, a, along_x(20, 40.5)) == (False, False)


def test_trace_order_counts_both_directions_with_same_endpoints():
    a, b = along_x(0, 100), along_x(0, 100, y=52)
    path = np.array(
        [
            [0, 48, 48],
            [30, 48, 48],
            [30, 52, 48],
            [70, 52, 48],
            [70, 48, 48],
            [100, 48, 48],
        ]
    )
    assert bs.interior_trace_order(path, a, b) == (True, True)
    assert bs.interior_trace_order(a, a, b) == (False, False)
    assert bs.interior_trace_order(path, a, a) == (False, False)
    with pytest.raises(ValueError, match="polyline"):
        bs.interior_trace_order(a, b, np.zeros((2, 3)))


def test_path_can_stay_near_the_pair_but_leave_each_trace():
    a, b = along_x(0, 100), along_x(0, 100, y=51)
    path = np.array([a[0], a[100], b[100], b[-1]])
    assert bs.interior_trace_order(path, a, b) == (True, False)
    bounds = bs.seam_distance_bounds(path, a, b)
    assert bounds.union[0] <= 1.5 <= bounds.union[1] <= 2
    assert 2 < bounds.fixed[0] <= 3 <= bounds.fixed[1]
    assert bs.seam_distance_bounds(path[::-1], b, a[::-1]) == bounds


def test_distance_bounds_allow_extrema_between_samples():
    # Each path endpoint lies on a different trace. The midpoint lies
    # a quarter voxel from both and is absent from the path samples.
    path = np.array([[0, 0, 0], [0.5, 0, 0]])
    a = np.array([[0, 0, 0], [0, 1, 0]])
    b = a + [0.5, 0, 0]
    bounds = bs.seam_distance_bounds(path, a, b)
    assert bounds.union == (0, 0.25)
    assert bounds.fixed[0] <= 0.5 <= bounds.fixed[1]
    # The nearest reference point can also fall between samples.
    short = np.array([[0.25, 0, 0], [0.25, 0.1, 0]])
    bounds = bs.seam_distance_bounds(short, path, path)
    assert bounds.fixed == bounds.union
    assert bounds.union[0] <= 0.1 <= bounds.union[1]


def test_distance_bounds_include_short_turns_ends_and_repeated_vertices():
    a = along_x(0, 10)
    b = a + [0, 5, 0]
    turn = a[10] + [0, 0, 2.3]
    for path in (np.array([a[0], turn]), np.array([a[0], turn, turn, a[-1]])):
        bounds = bs.seam_distance_bounds(path, a, b)
        assert 2 < bounds.union[0] <= 2.3 <= bounds.union[1]
        assert bounds.fixed == bounds.union
    with pytest.raises(ValueError):
        bs.seam_distance_bounds(a, b, a[:1])
