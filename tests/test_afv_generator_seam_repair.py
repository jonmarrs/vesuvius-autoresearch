"""Finding 140's runner: which blocks meet, the registered verdict lines, and the summary's arithmetic."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "afv_generator_seam_repair", ROOT / "scripts/afv_generator_seam_repair.py"
)
assert _spec and _spec.loader
sr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sr)
REG = " ".join(
    (ROOT / "docs/preregistration/2026-11-27_afv_generator_seam_repair.md")
    .read_text()
    .split()
)


def test_blocks_meet_only_their_neighbours():
    # A 2 x 1 x 2 grid of 256-blocks with the CLI's 32-voxel margin, x fastest.
    boxes = []
    for z in (0, 256):
        for x in (0, 256):
            lo = np.maximum(np.array([x, 0, z]) - 32, 0)
            boxes.append(
                (
                    lo,
                    np.minimum(np.array([x, 256, z]) + 256 + 32, 512),
                    None,
                    None,
                    None,
                    None,
                )
            )
    assert sr.meeting(boxes) == [[1, 2, 3], [0, 2, 3], [0, 1, 3], [0, 1, 2]]
    far = [
        (np.array([0, 0, 0]), np.array([100, 100, 100])),
        (np.array([200, 0, 0]), np.array([300, 100, 100])),
    ]
    assert sr.meeting([(*b, None, None, None, None) for b in far]) == [[], []]


def _row(erl4, erl2=1.0, merges=10, cov=0.5, dup=0.1, lost=5):
    return {
        "tol4": {"erl_merge_penalized": erl4, "coverage": cov, "merges": merges},
        "tol2": {"erl_merge_penalized": erl2, "coverage": cov, "merges": merges},
        "duplicated_share": dup,
        "crossings": {"whole": 1, "broken": 1, "lost": lost},
    }


def _results(gains, lost_repaired=20):
    out = {}
    for i, g in enumerate(gains):
        out[f"c{i}"] = {
            "rows": {
                "main": _row(10.0),
                "trim": _row(11.0, cov=0.45),
                "repaired": _row(
                    10.0 * (1 + g), cov=0.48, lost=lost_repaired // len(gains)
                ),
            }
        }
    return out


def test_the_verdict_lines_are_the_registrations():
    assert (sr.UP_LINE, sr.KEEP_MEDIAN, sr.LOSE_MEDIAN, sr.LOST_LINE) == (
        7,
        0.06,
        0.03,
        190,
    )
    assert (
        "ERL at tolerance 4 up over main on at least 7 of 8, median gain at least +6%, and lost crossings at most 190"
        in REG
    )
    assert "median gain under +3%, or up on 5 or fewer" in REG
    keeps = sr.summary(_results([0.1] * 7 + [-0.01]))
    assert (
        keeps["up_tol4"] == 7
        and keeps["median_gain_tol4"] == 0.1
        and sr.verdict(keeps) == "REPAIR_KEEPS_THE_GAIN"
    )
    too_many_lost = sr.summary(_results([0.1] * 8, lost_repaired=8 * 25))
    assert (
        too_many_lost["lost_crossings"]["repaired"] == 200
        and sr.verdict(too_many_lost) == "REPAIR_PARTLY"
    )
    assert sr.verdict(sr.summary(_results([0.02] * 8))) == "REPAIR_LOSES_THE_GAIN"
    assert (
        sr.verdict(sr.summary(_results([0.1] * 5 + [-0.1] * 3)))
        == "REPAIR_LOSES_THE_GAIN"
    )


def test_the_zone_addendum_gates_on_finding_107s_own_trim():
    import afv_generator_default_zone as dz

    assert (
        "Addendum 1 (2026-11-27, after the eighteen cubes, before the 1024³ zone runs)"
        in REG
    )
    assert "must equal finding 107's recorded rows" in REG
    # finding 107's zone trim is the zone form finding 109 and this finding's Scrolls 1 and 5 used
    assert dz.PATCHED_STITCH_SHA256.startswith("362b78b12b2abf1b")
    assert (dz.ZONE, dz.BLOCK, dz.MARGIN) == (1024, 512, 32)


def test_the_summary_compares_each_arm_with_main():
    s = sr.summary(_results([0.1] * 8))
    assert s["lost_crossings"] == {"main": 40, "trim": 40, "repaired": 16}
    assert s["coverage_tol4_median_change"] == {"trim": -0.1, "repaired": -0.04}
    assert s["merges_tol2"] == {"main": 80, "trim": 80, "repaired": 80}


GEN = Path("/home/jon/openclaw-workspace/Neo-VM/spiral_out/afv_gen")


def test_addendum_2_is_registered_with_its_files_and_lines():
    assert "Addendum 2 (2026-11-28, before any run with villa #2434)" in REG
    patch = ROOT / "repro/fibers/villa_2434_on_pr1934_afv_spline_generator.patch"
    assert (
        sr.sha(patch) == sr.PATCH_2434_SHA256
        and f"`{sr.PATCH_2434_SHA256[:8]}…`" in REG
    )
    for name, digest in sr.PACKAGE_2434_SHA256.items():
        assert f"`{digest[:8]}…` (`{name.split('/')[-1]}`)" in REG
        assert f"src/vesuvius/afv_spline_generator/{name}" in patch.read_text()
    assert f"`{sr.REPAIRED_HEAD_SHA256[:8]}…`" in REG and f"(`{sr.GATE_CUBE}`)" in REG
    assert sorted(sr.SETS["scroll3"][0])[0] == sr.GATE_CUBE
    assert (sr.UP_LINE, sr.KEEP_MEDIAN, sr.LOSE_MEDIAN, sr.LOST_MARGIN) == (
        7,
        0.06,
        0.03,
        18,
    )
    assert (
        sr.LOST_LINE == 172 + sr.LOST_MARGIN
    )  # finding 140's line, main's 172 plus the margin
    assert ("ERL at tolerance 4 up over main on at least 7 of 8, median gain at least +6%, and lost crossings at "
            "most main's plus 18") in REG  # fmt: skip


def _results_2434(gains, lost_main=5, lost_repaired=5):
    out = {}
    for i, g in enumerate(gains):
        out[f"c{i}"] = {"rows": {"main": _row(10.0, lost=lost_main),
                                 "repaired": _row(10.0 * (1 + g), cov=0.48, lost=lost_repaired)}}  # fmt: skip
    return out


def test_the_addendum_2_verdict_takes_the_lost_line_from_main():
    f140 = {c: {"rows": {"main": _row(10.0)}} for c in (f"c{i}" for i in range(8))}
    holds = sr.summary2434(
        _results_2434([0.1] * 7 + [-0.01], lost_main=30, lost_repaired=32), f140
    )
    assert (
        holds["lost_crossings"] == {"main": 240, "repaired": 256}
        and holds["up_tol4"] == 7
    )
    assert holds["main_change_from_2434_tol4_median"] == 0.0
    assert sr.verdict2434(holds) == "GAIN_HOLDS_AFTER_2434"  # 256 <= 240 + 18
    over = sr.summary2434(
        _results_2434([0.1] * 8, lost_main=30, lost_repaired=33), f140
    )
    assert sr.verdict2434(over) == "GAIN_PARTLY_AFTER_2434"  # 264 > 258
    assert (
        sr.verdict2434(sr.summary2434(_results_2434([0.02] * 8), f140))
        == "GAIN_LOST_AFTER_2434"
    )
    assert (
        sr.verdict2434(sr.summary2434(_results_2434([0.1] * 5 + [-0.1] * 3), f140))
        == "GAIN_LOST_AFTER_2434"
    )


def _package(root, files):
    pkg = root / "vesuvius" / "afv_spline_generator"
    for name, text in files.items():
        (pkg / name).parent.mkdir(parents=True, exist_ok=True)
        (pkg / name).write_text(text)
    return root


def test_the_2434_package_gate_names_every_file_that_is_not_1934s_or_2434s(
    tmp_path, monkeypatch
):
    old = {"cli.py": "cli", "cleanup.py": "c0", "extend/catalog.py": "k0", "extend/expander.py": "e0",
           "extend/stitch.py": "s0", "extend/overlap.py": "o"}  # fmt: skip
    new = {
        **old,
        "cleanup.py": "c1",
        "extend/catalog.py": "k1",
        "extend/expander.py": "e1",
        "extend/stitch.py": "s1",
    }
    a, b = _package(tmp_path / "old", old), _package(tmp_path / "new", new)
    digests = {
        n: sr.sha(b / "vesuvius/afv_spline_generator" / n)
        for n in sr.PACKAGE_2434_SHA256
    }
    monkeypatch.setattr(sr, "PACKAGE_2434_SHA256", digests)
    assert sr.package_problems(a, b) == []
    _package(b, {"extend/overlap.py": "changed", "extra.py": "x"})
    (b / "vesuvius/afv_spline_generator/cli.py").unlink()
    problems = sr.package_problems(a, b)
    assert any(p.startswith("extend/overlap.py sha256") for p in problems)
    assert (
        "extra.py is not in #1934's package" in problems
        and "cli.py missing from the #2434 package" in problems
    )
    _package(b, {"extend/catalog.py": "k0"})  # #1934's catalogue, without #2434
    assert any(
        p.startswith("extend/catalog.py sha256") for p in sr.package_problems(a, b)
    )


def test_the_reproduction_gate_needs_finding_140s_own_rows_and_files(tmp_path):
    import json

    f140 = json.loads((ROOT / "reports/afv_generator_seam_repair.json").read_text())
    assert sr.gate_problems(tmp_path, f140) == [f"{tmp_path}/scroll3/{sr.GATE_CUBE}/result.json missing: the gate cube has not run"]  # fmt: skip
    recorded = f140["cubes"]["scroll3"][sr.GATE_CUBE]
    path = tmp_path / "scroll3" / sr.GATE_CUBE / "result.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(recorded))
    assert sr.gate_problems(tmp_path, f140) == []
    changed = json.loads(json.dumps(recorded))
    changed["rows"]["repaired"]["written"] += 1
    changed["sha256"]["repaired_stitch"] = sr.REPAIRED_HEAD_SHA256
    path.write_text(json.dumps(changed))
    assert sr.gate_problems(tmp_path, f140) == ["gate: repaired does not reproduce finding 140's row",
                                                "gate: not the files finding 140 ran"]  # fmt: skip


@pytest.mark.skipif(
    not (GEN / "pr1934_2434").exists(), reason="the generator's local package copies"
)
def test_the_local_2434_package_passes_its_gate():
    assert (
        sr.package_problems(
            GEN / "pr1934/vesuvius/src", GEN / "pr1934_2434/vesuvius/src"
        )
        == []
    )


def _line(x0, x1, y=0.0, family=0):
    return np.array([[float(x0), y, 0.0], [float(x1), y, 0.0]]), family


def test_the_cover_count_needs_one_fiber_of_the_family_within_the_radius():
    main = [_line(0, 100)]
    assert sr.uncovered_main(main, [_line(0, 100)])["identical"] == 1
    near = sr.uncovered_main(main, [_line(-5, 105, y=2.9)])
    assert near["uncovered"] == 0 and near["identical"] == 0
    off = sr.uncovered_main(main, [_line(-5, 105, y=3.1)])
    assert (
        off["uncovered"] == 1
        and off["off"]["<=4"] == 1
        and off["uncovered_length"] == 100.0
    )
    split = sr.uncovered_main(
        main, [_line(0, 50), _line(50, 100)]
    )  # two fibers cover it, no single one does
    assert split["uncovered"] == 1 and split["off"][">10"] == 1
    assert sr.uncovered_main(main, [_line(0, 100, family=1)])["off"]["none"] == 1
    short = sr.uncovered_main(main, [_line(0, 95)])  # 5 voxels shorter at one end
    assert short["uncovered"] == 1 and short["off"]["<=6"] == 1
    assert sr.uncovered_main(main, [])["off"]["none"] == 1


def test_the_farthest_distance_is_to_the_segments_not_their_vertices():
    line = sr.sampled(np.array([[0.0, 1.0, 0.0], [10.0, 1.0, 0.0]]), 0.25)
    assert len(line) == 41 and np.allclose(line[[0, -1]], [[0, 1, 0], [10, 1, 0]])
    two_vertices = np.array([[-50.0, 0.0, 0.0], [50.0, 0.0, 0.0]])
    assert sr.farthest(line, two_vertices) == pytest.approx(1.0)
    assert sr.farthest(line, np.array([[0.0, 0.0, 0.0]])) == pytest.approx(
        np.hypot(10, 1)
    )


def _results_checked(gains, lost_main=5, lost_checked=5, uncovered=0, kept=True):
    out = {}
    for i, g in enumerate(gains):
        out[f"c{i}"] = {
            "rows": {"main": _row(10.0, lost=lost_main), "repaired": _row(10.9, cov=0.48, dup=0.08, lost=6),
                     "checked": _row(10.0 * (1 + g), cov=0.49, dup=0.09, lost=lost_checked)},
            "uncovered": {"repaired": {"uncovered": 3}, "checked": {"uncovered": uncovered}},
            "check": {"kept": kept, "rounds": 2},
            "seconds": {"main": 100.0, "repaired": 100.0, "checked": 130.0},
        }  # fmt: skip
    return out


def test_the_addendum_3_verdict_lines_are_the_registrations():
    assert (
        "Addendum 3 (2026-11-29, before any run of the outcome-checked trim on data)"
        in REG
    )
    assert ("| `CHECK_DOES_NOT_HOLD` | with `checked`, any fiber main writes is uncovered, on any of the eighteen "
            "cubes or the zone |") in REG  # fmt: skip
    assert ("| `CHECKED_KEEPS_THE_GAIN` | ERL at tolerance 4 up over main on at least 7 of 8, median gain at least "
            "+6%, and lost crossings at most main's plus 18 |") in REG  # fmt: skip
    assert (
        "| `CHECKED_LOSES_THE_GAIN` | median gain under +3%, or up on 5 or fewer |"
        in REG
    )
    assert sr.COVER_RADIUS == 3.0 and "lies within 3 voxels of one written fiber" in REG
    keeps = sr.summary_checked(
        _results_checked([0.1] * 7 + [0.0], lost_main=30, lost_checked=32)
    )
    assert keeps["up_tol4"] == 7 and keeps["lost_crossings"] == {
        "main": 240,
        "repaired": 48,
        "checked": 256,
    }
    assert sr.verdict_checked(keeps, 0) == "CHECKED_KEEPS_THE_GAIN"
    assert sr.verdict_checked(keeps, 1) == "CHECK_DOES_NOT_HOLD"
    over = sr.summary_checked(
        _results_checked([0.1] * 8, lost_main=30, lost_checked=33)
    )
    assert sr.verdict_checked(over, 0) == "CHECKED_PARTLY"  # 264 > 240 + 18
    assert (
        sr.verdict_checked(sr.summary_checked(_results_checked([0.04] * 8)), 0)
        == "CHECKED_PARTLY"
    )
    assert (
        sr.verdict_checked(sr.summary_checked(_results_checked([0.02] * 8)), 0)
        == "CHECKED_LOSES_THE_GAIN"
    )
    assert sr.verdict_checked(sr.summary_checked(_results_checked([0.1] * 5 + [0.0] * 3, kept=False)),
                              0) == "CHECKED_LOSES_THE_GAIN"  # fmt: skip


def test_the_addendum_3_summary_sets_the_checked_trim_beside_the_repaired_one():
    s = sr.summary_checked(_results_checked([0.05] * 8, uncovered=0))
    assert s["repaired_median_gain_tol4"] == 0.09 and s["median_gain_tol4"] == 0.05
    assert s["uncovered_main_fibers"] == {"repaired": 24, "checked": 0}
    assert s["cubes_with_uncovered"] == {"repaired": 8, "checked": 0}
    assert s["duplicated_share_median"] == {
        "main": 0.1,
        "repaired": 0.08,
        "checked": 0.09,
    }
    assert s["coverage_tol4_median_change"] == {"repaired": -0.04, "checked": -0.02}
    assert (
        s["trims_kept_on"] == 8
        and s["rounds"] == [2] * 8
        and s["checked_over_main_seconds_median"] == 1.3
    )


def test_addendum_3_names_its_files():
    patch = ROOT / "repro/fibers/villa_fiber_generator_trim_zone_c8c642293.patch"
    text = patch.read_text()
    assert (
        f"`{sr.CHECKED_STITCH_SHA256[:8]}…`" in REG and f"`{sr.CHECKED_COMMIT}`" in REG
    )
    assert "repro/fibers/villa_fiber_generator_trim_zone_c8c642293.patch" in REG
    assert (
        "+def trim_zone(root, blocks, reach_xyz, writes, main, radius=MATCH_RADIUS, rounds=4):"
        in text
    )
    runner = (ROOT / "repro/fibers/run_afv_generator_seam_outcome_check.sh").read_text()
    assert "stitch_c8c642293.py" in runner and "stitch_8a7f76803.py" in runner
    assert "reports/afv_generator_seam_outcome_check.json" in runner


PINS = GEN / "seam_outcome_check_pins"


@pytest.mark.skipif(
    not (PINS / "stitch_8a7f76803.py").exists(),
    reason="the generator's local pinned files",
)
def test_the_patch_turns_2711s_head_file_into_the_checked_one(tmp_path):
    import subprocess

    target = tmp_path / "vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py"
    target.parent.mkdir(parents=True)
    target.write_bytes((PINS / "stitch_8a7f76803.py").read_bytes())
    assert sr.sha(target) == sr.REPAIRED_HEAD_SHA256
    text = (
        ROOT / "repro/fibers/villa_fiber_generator_trim_zone_c8c642293.patch"
    ).read_text()
    (section,) = [s for s in text.split("diff --git ") if s.startswith("a/vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py")]  # fmt: skip
    (tmp_path / "stitch.patch").write_text("diff --git " + section)
    subprocess.run(
        ["patch", "-p1", "-s", "-i", str(tmp_path / "stitch.patch")],
        cwd=tmp_path,
        check=True,
    )
    assert (
        sr.sha(target)
        == sr.CHECKED_STITCH_SHA256
        == sr.sha(PINS / "stitch_c8c642293.py")
    )


# Addendum 4: the joins-only trim.


def test_a_span_is_the_arc_length_of_the_nearest_points():
    line = sr.sampled(np.array([[20.0, 1.0, 0.0], [60.0, 1.0, 0.0]]), 0.25)
    worst, lo, hi = sr.span_on(
        line, np.array([[0.0, 0.0, 0.0], [50.0, 0.0, 0.0], [100.0, 0.0, 0.0]])
    )
    assert (worst, lo, hi) == (
        pytest.approx(1.0),
        pytest.approx(20.0),
        pytest.approx(60.0),
    )


def test_kept_main_counts_lost_and_absorbed_fibers_apart():
    a, b = _line(0, 243), _line(180, 460, y=0.3)
    assert sr.kept_main([a, b], [_line(0, 460)]) == {
        "fibers": 2,
        "lost": 0,
        "absorbed": 0,
        "not_kept": 0,
    }  # a join
    parallel = [
        _line(0, 107),
        _line(0, 107, y=2.83),
    ]  # two distinct traces, one written: absorbed
    assert sr.kept_main(parallel, [_line(0, 107, y=2.83)])["absorbed"] == 2
    assert (
        sr.kept_main(parallel, [_line(0, 107), _line(0, 107, y=2.83)])["not_kept"] == 0
    )  # each its closest cover
    inside = [_line(0, 460), _line(100, 200, y=0.5)]  # one inside the other's span
    assert sr.kept_main(inside, [_line(0, 460)])["absorbed"] == 2
    short = [
        _line(0, 460),
        _line(440, 470, y=0.5),
    ]  # reaches 10 voxels past it: under APART, absorbed
    assert sr.kept_main(short, [_line(0, 470)])["absorbed"] == 2
    assert sr.kept_main([a], []) == {
        "fibers": 1,
        "lost": 1,
        "absorbed": 0,
        "not_kept": 1,
    }
    assert sr.kept_main([a], [_line(0, 243, family=1)])["lost"] == 1


def _results_joins(gains, lost_main=5, lost_joins=5, absorbed=0):
    out = {}
    for i, g in enumerate(gains):
        out[f"c{i}"] = {
            "rows": {"main": _row(10.0, lost=lost_main), "checked": _row(10.6, cov=0.49, dup=0.09, lost=5),
                     "joins": _row(10.0 * (1 + g), cov=0.49, dup=0.1, lost=lost_joins)},
            "kept": {"checked": {"lost": 0, "absorbed": 2, "not_kept": 2},
                     "joins": {"lost": 0, "absorbed": absorbed, "not_kept": absorbed}},
            "check": {"joins": {"kept": True, "rounds": 2}, "checked": {"kept": True, "rounds": 2}},
            "seconds": {"main": 100.0, "checked": 130.0, "joins": 140.0},
        }  # fmt: skip
    return out


def test_the_addendum_4_verdict_lines_are_addendum_3s():
    keeps = sr.summary_joins(_results_joins([0.07] * 8))
    assert sr.verdict_joins(keeps, 0) == "JOINS_KEEPS_THE_GAIN"
    assert sr.verdict_joins(keeps, 1) == "JOINS_CHECK_DOES_NOT_HOLD"
    assert (
        sr.verdict_joins(sr.summary_joins(_results_joins([0.07] * 8, lost_joins=8)), 0)
        == "JOINS_PARTLY"
    )
    assert (
        sr.verdict_joins(sr.summary_joins(_results_joins([0.04] * 8)), 0)
        == "JOINS_PARTLY"
    )
    assert (
        sr.verdict_joins(sr.summary_joins(_results_joins([0.029] * 8)), 0)
        == "JOINS_LOSES_THE_GAIN"
    )
    assert (
        sr.verdict_joins(sr.summary_joins(_results_joins([0.07] * 5 + [-0.01] * 3)), 0)
        == "JOINS_LOSES_THE_GAIN"
    )
    s = sr.summary_joins(_results_joins([0.07] * 8))
    assert s["not_kept"] == {
        "checked": {"lost": 0, "absorbed": 16},
        "joins": {"lost": 0, "absorbed": 0},
    }
    assert s["cubes_with_absorbed"] == {"checked": 8, "joins": 0}
    assert s["checked_median_gain_tol4"] == pytest.approx(0.06)
    assert s["joins_over_main_seconds_median"] == 1.4
    assert "`JOINS_KEEPS_THE_GAIN`" in REG and "`JOINS_CHECK_DOES_NOT_HOLD`" in REG


def test_addendum_4_names_its_files():
    assert f"`{sr.JOINS_STITCH_SHA256[:8]}…`" in REG and f"`{sr.JOINS_COMMIT}`" in REG
    assert "repro/fibers/villa_fiber_generator_joins_a18fa07c1.patch" in REG
    text = (
        ROOT / "repro/fibers/villa_fiber_generator_joins_a18fa07c1.patch"
    ).read_text()
    assert "+def _uncovered(fibers, written, radius, apart=CUT_END):" in text
    runner = (ROOT / "repro/fibers/run_afv_generator_seam_joins.sh").read_text()
    assert "stitch_c8c642293.py" in runner and "stitch_a18fa07c1.py" in runner
    assert "reports/afv_generator_seam_joins.json" in runner and "--a3" in runner


JOINS_PINS = GEN / "seam_joins_pins"


@pytest.mark.skipif(
    not (JOINS_PINS / "stitch_c8c642293.py").exists(),
    reason="the generator's local pinned files",
)
def test_the_patch_turns_the_checked_file_into_the_joins_only_one(tmp_path):
    import subprocess

    target = tmp_path / "vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py"
    target.parent.mkdir(parents=True)
    target.write_bytes((JOINS_PINS / "stitch_c8c642293.py").read_bytes())
    assert sr.sha(target) == sr.CHECKED_STITCH_SHA256
    text = (
        ROOT / "repro/fibers/villa_fiber_generator_joins_a18fa07c1.patch"
    ).read_text()
    (section,) = [s for s in text.split("diff --git ") if s.startswith("a/vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py")]  # fmt: skip
    (tmp_path / "stitch.patch").write_text("diff --git " + section)
    subprocess.run(
        ["patch", "-p1", "-s", "-i", str(tmp_path / "stitch.patch")],
        cwd=tmp_path,
        check=True,
    )
    assert (
        sr.sha(target)
        == sr.JOINS_STITCH_SHA256
        == sr.sha(JOINS_PINS / "stitch_a18fa07c1.py")
    )


# Addendum 6: the fold-copies trim.


def test_kept_main_with_copies_folds_a_second_copy_and_still_counts_a_distinct_fiber():
    copy = [
        _line(0, 107),
        _line(0, 107, y=2.83),
    ]  # 2.83 voxels apart along their whole length
    assert sr.kept_main(copy, [_line(0, 107, y=1.0)], copies=True) == {
        "fibers": 2, "lost": 0, "absorbed": 0, "not_kept": 0, "copies": 1}  # fmt: skip
    assert (
        sr.kept_main(copy, [_line(0, 107, y=1.0)])["absorbed"] == 2
    )  # addendum 4's count is unchanged
    distinct = [
        _line(0, 107),
        _line(0, 107, y=5.0),
    ]  # 5 apart, both within 2.5 of a fiber written between them
    assert sr.kept_main(distinct, [_line(0, 107, y=2.5)], copies=True) == {
        "fibers": 2, "lost": 0, "absorbed": 2, "not_kept": 2, "copies": 0}  # fmt: skip
    inside = [
        _line(0, 460),
        _line(100, 200, y=0.5),
    ]  # a short copy inside the other's span
    assert sr.kept_main(inside, [_line(0, 460)], copies=True)["copies"] == 1
    join = [_line(0, 243), _line(180, 460, y=0.3)]  # a join stays a join
    assert sr.kept_main(join, [_line(0, 460)], copies=True) == {
        "fibers": 2, "lost": 0, "absorbed": 0, "not_kept": 0, "copies": 0}  # fmt: skip
    assert sr.kept_main([_line(0, 243)], [], copies=True)["lost"] == 1


def _results_copies(gains, joins=0.04, lost_main=5, lost_copies=5):
    out, a4 = {}, {}
    for i, g in enumerate(gains):
        out[f"c{i}"] = {
            "rows": {"main": _row(10.0, lost=lost_main), "joins": _row(10.0 * (1 + joins), lost=5),
                     "copies": _row(10.0 * (1 + g), cov=0.49, dup=0.09, lost=lost_copies)},
            "kept": {"joins": {"lost": 0, "absorbed": 0, "not_kept": 0, "copies": 0},
                     "copies": {"lost": 0, "absorbed": 0, "not_kept": 0, "copies": 3}},
            "check": {"joins": {"kept": True, "rounds": 2}, "copies": {"kept": True, "rounds": 2}},
            "seconds": {"main": 100.0, "joins": 140.0, "copies": 150.0},
        }  # fmt: skip
        a4[f"c{i}"] = {"rows": {"main": _row(10.0), "checked": _row(10.6)}}
    return out, a4


def test_the_addendum_6_verdict_lines_are_addendum_3s():
    keeps = sr.summary_copies(*_results_copies([0.07] * 8))
    assert sr.verdict_copies(keeps, 0) == "COPIES_KEEPS_THE_GAIN"
    assert sr.verdict_copies(keeps, 1) == "COPIES_CHECK_DOES_NOT_HOLD"
    assert (
        sr.verdict_copies(
            sr.summary_copies(*_results_copies([0.07] * 8, lost_copies=8)), 0
        )
        == "COPIES_PARTLY"
    )
    assert (
        sr.verdict_copies(sr.summary_copies(*_results_copies([0.05] * 8)), 0)
        == "COPIES_PARTLY"
    )
    assert (
        sr.verdict_copies(sr.summary_copies(*_results_copies([0.029] * 8)), 0)
        == "COPIES_LOSES_THE_GAIN"
    )
    assert (sr.verdict_copies(sr.summary_copies(*_results_copies([0.07] * 5 + [-0.01] * 3)), 0)
            == "COPIES_LOSES_THE_GAIN")  # fmt: skip
    s = sr.summary_copies(*_results_copies([0.05] * 8))
    # checked +6%, joins +4%, copies +5%: half the gap recovered on every cube
    assert s["recovered_median"] == pytest.approx(0.5) and s["recovered_range"] == [
        0.5,
        0.5,
    ]
    assert s["joins_median_gain_tol4"] == pytest.approx(0.04) and s[
        "checked_median_gain_tol4"
    ] == pytest.approx(0.06)
    assert (
        s["kept"]["copies"] == {"lost": 0, "absorbed": 0, "copies": 24}
        and s["cubes_with_copies"] == 8
    )
    assert s["copies_over_main_seconds_median"] == 1.5
    assert "`COPIES_KEEPS_THE_GAIN`" in REG and "`COPIES_CHECK_DOES_NOT_HOLD`" in REG


def test_addendum_6_names_its_files():
    assert f"`{sr.COPIES_STITCH_SHA256[:8]}…`" in REG and f"`{sr.COPIES_COMMIT}`" in REG
    assert "repro/fibers/villa_fiber_generator_copies_a82e0db02.patch" in REG
    text = (
        ROOT / "repro/fibers/villa_fiber_generator_copies_a82e0db02.patch"
    ).read_text()
    assert "+def _uncovered(fibers, written, radius, apart=CUT_END, copy=None):" in text
    runner = (ROOT / "repro/fibers/run_afv_generator_seam_copies.sh").read_text()
    assert "stitch_a18fa07c1.py" in runner and "stitch_a82e0db02.py" in runner
    assert "reports/afv_generator_seam_copies.json" in runner and "--a4" in runner


COPIES_PINS = GEN / "seam_copies_pins"


@pytest.mark.skipif(
    not (COPIES_PINS / "stitch_a18fa07c1.py").exists(),
    reason="the generator's local pinned files",
)
def test_the_patch_turns_the_joins_only_file_into_the_fold_copies_one(tmp_path):
    import subprocess

    target = tmp_path / "vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py"
    target.parent.mkdir(parents=True)
    target.write_bytes((COPIES_PINS / "stitch_a18fa07c1.py").read_bytes())
    assert sr.sha(target) == sr.JOINS_STITCH_SHA256
    text = (
        ROOT / "repro/fibers/villa_fiber_generator_copies_a82e0db02.patch"
    ).read_text()
    (section,) = [s for s in text.split("diff --git ") if s.startswith("a/vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py")]  # fmt: skip
    (tmp_path / "stitch.patch").write_text("diff --git " + section)
    subprocess.run(
        ["patch", "-p1", "-s", "-i", str(tmp_path / "stitch.patch")],
        cwd=tmp_path,
        check=True,
    )
    assert (
        sr.sha(target)
        == sr.COPIES_STITCH_SHA256
        == sr.sha(COPIES_PINS / "stitch_a82e0db02.py")
    )


# Addendum 8: the join-distance guard.


def _results_guard(gains, joins=0.04, lost_main=5, lost_guard=5, same=False):
    out, a6 = {}, {}
    for i, g in enumerate(gains):
        joins_row = _row(10.0 * (1 + joins), lost=5)
        out[f"c{i}"] = {
            "rows": {"main": _row(10.0, lost=lost_main), "guard": joins_row if same else _row(10.0 * (1 + g), lost=lost_guard)},
            "kept": {"guard": {"lost": 0, "absorbed": 0, "not_kept": 0, "copies": 0}},
            "check": {"kept": True, "rounds": 2, "restored_by_stitch": [1, 0, 0] if i % 2 else [0, 0]},
            "seconds": {"main": 100.0, "guard": 150.0},
        }  # fmt: skip
        a6[f"c{i}"] = {"rows": {"main": _row(10.0, lost=lost_main), "joins": joins_row}}
    return out, a6


def test_the_addendum_8_verdict_holds_the_guard_to_the_joins_only_trims_gain():
    keeps = sr.summary_guard(*_results_guard([0.036] * 8))
    assert (
        keeps["joins_median_gain_tol4"] == 0.04 and keeps["median_gain_tol4"] == 0.036
    )
    assert sr.verdict_guard(keeps, 0) == "GUARD_KEEPS_THE_GAIN"
    assert sr.verdict_guard(keeps, 1) == "GUARD_CHECK_DOES_NOT_HOLD"
    assert (
        sr.verdict_guard(sr.summary_guard(*_results_guard([0.034] * 8)), 0)
        == "GUARD_COSTS_THE_GAIN"
    )
    assert (
        sr.verdict_guard(sr.summary_guard(*_results_guard([0.04] * 6 + [-0.01] * 2)), 0)
        == "GUARD_COSTS_THE_GAIN"
    )
    assert (
        sr.verdict_guard(sr.summary_guard(*_results_guard([0.04] * 8, lost_guard=8)), 0)
        == "GUARD_COSTS_THE_GAIN"
    )
    assert (
        sr.GUARD_MARGIN == 0.005
        and "`GUARD_KEEPS_THE_GAIN`" in REG
        and "`GUARD_COSTS_THE_GAIN`" in REG
    )


def test_the_addendum_8_summary_counts_restores_and_rows_equal_to_the_joins_only_trims():
    s = sr.summary_guard(*_results_guard([0.04] * 8, same=True))
    assert (
        s["same_as_joins"] == 8 and s["restored"] == 4 and s["cubes_with_restored"] == 4
    )
    assert s["guard_over_main_seconds_median"] == 1.5 and s["kept"] == {
        "lost": 0,
        "absorbed": 0,
        "copies": 0,
    }
    assert s["lost_crossings"] == {"main": 40, "joins": 40, "guard": 40}
    assert sr.summary_guard(*_results_guard([0.05] * 8))["same_as_joins"] == 0


def test_addendum_8_names_its_files():
    assert f"`{sr.GUARD_STITCH_SHA256[:8]}…`" in REG and f"`{sr.GUARD_COMMIT}`" in REG
    assert "repro/fibers/villa_fiber_generator_guard_cfd5ae0cf.patch" in REG
    text = (
        ROOT / "repro/fibers/villa_fiber_generator_guard_cfd5ae0cf.patch"
    ).read_text()
    assert (
        "+def _distant_joins(catalog, names, changed):" in text
        and "+JOIN_MEDIAN = 1." in text
    )
    runner = (ROOT / "repro/fibers/run_afv_generator_join_guard.sh").read_text()
    assert (
        "stitch_cfd5ae0cf.py" in runner
        and "reports/afv_generator_join_guard.json" in runner
        and "--a6" in runner
    )


GUARD_PINS = GEN / "join_guard_pins"


@pytest.mark.skipif(
    not (GUARD_PINS / "stitch_a18fa07c1.py").exists(),
    reason="the generator's local pinned files",
)
def test_the_patch_turns_the_joins_only_file_into_the_guard(tmp_path):
    import subprocess

    target = tmp_path / "vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py"
    target.parent.mkdir(parents=True)
    target.write_bytes((GUARD_PINS / "stitch_a18fa07c1.py").read_bytes())
    assert sr.sha(target) == sr.JOINS_STITCH_SHA256
    text = (
        ROOT / "repro/fibers/villa_fiber_generator_guard_cfd5ae0cf.patch"
    ).read_text()
    (section,) = [s for s in text.split("diff --git ") if s.startswith("a/vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py")]  # fmt: skip
    (tmp_path / "stitch.patch").write_text("diff --git " + section)
    subprocess.run(
        ["patch", "-p1", "-s", "-i", str(tmp_path / "stitch.patch")],
        cwd=tmp_path,
        check=True,
    )
    assert (
        sr.sha(target)
        == sr.GUARD_STITCH_SHA256
        == sr.sha(GUARD_PINS / "stitch_cfd5ae0cf.py")
    )
