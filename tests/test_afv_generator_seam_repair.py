"""Finding 140's runner: which blocks meet, the registered verdict lines, and the summary's arithmetic."""

import importlib.util
import json
import sys
import types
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
    for arm in ("main", "trim"):
        changed = json.loads(json.dumps(recorded))
        changed["rows"][arm]["written"] += 1
        path.write_text(json.dumps(changed))
        assert sr.gate_problems(tmp_path, f140) == [
            f"gate: {arm} does not reproduce finding 140's row"
        ]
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


def test_read_boxes_that_only_touch_do_not_meet():
    # Read boxes are half-open, so two that share a face share no voxel.
    touching = [
        (np.array([0, 0, 0]), np.array([10, 10, 10])),
        (np.array([10, 0, 0]), np.array([20, 10, 10])),
    ]
    assert sr.meeting([(*b, None, None, None, None) for b in touching]) == [[], []]


@pytest.mark.parametrize(
    "s3,expected",
    [
        (
            {"up_tol4": 7, "median_gain_tol4": 0.06, "lost": 190},
            "REPAIR_KEEPS_THE_GAIN",
        ),
        ({"up_tol4": 7, "median_gain_tol4": 0.0599, "lost": 190}, "REPAIR_PARTLY"),
        ({"up_tol4": 7, "median_gain_tol4": 0.06, "lost": 191}, "REPAIR_PARTLY"),
        ({"up_tol4": 6, "median_gain_tol4": 0.03, "lost": 0}, "REPAIR_PARTLY"),
        (
            {"up_tol4": 6, "median_gain_tol4": 0.0299, "lost": 0},
            "REPAIR_LOSES_THE_GAIN",
        ),
    ],
)
def test_the_verdict_lines_include_their_registered_bounds(s3, expected):
    # "at least +6%", "at most 190" and "under +3%", each at the line itself.
    s3 = {**s3, "lost_crossings": {"repaired": s3.pop("lost")}}
    assert sr.verdict(s3) == expected


GENERATOR = "vesuvius.afv_spline_generator"


def _generator_modules(monkeypatch, splines, events):
    """Stand-ins for the generator modules the runner imports, recording what they are handed."""

    def extract_splines(field, threshold):
        field = f"field{field.flat[0]}"
        events.append(("fit", field, threshold))
        return splines[field]

    class Stitcher:
        def __init__(self, scratch):
            self.traces = []

        def add_block(self, name, low, size, traces, core):
            events.append(
                ("add", name, low, size, _plain(traces), [c.tolist() for c in core])
            )
            self.traces += traces

        def stitched(self):
            return self.traces

        def close(self):
            events.append(("close",))

    def clean(traces, max_join_angle, min_length, black, black_distance):
        events.append(("clean", max_join_angle, min_length, black, black_distance))
        return ["cleaned", *traces]

    target = types.SimpleNamespace(load_fiber_target=lambda path: ("truth", None, None))
    modules = {
        "vesuvius": types.ModuleType("vesuvius"),
        GENERATOR: types.SimpleNamespace(cli="the cli"),
        f"{GENERATOR}.cli": "the cli",
        f"{GENERATOR}.cleanup": types.SimpleNamespace(
            clean=clean, ExteriorBlack=_Black
        ),
        f"{GENERATOR}.splines": types.SimpleNamespace(
            extract_splines=extract_splines, threshold_to_u8=lambda t: ("u8", t)
        ),
        f"{GENERATOR}.extend": types.ModuleType(f"{GENERATOR}.extend"),
        f"{GENERATOR}.extend.stitch": types.SimpleNamespace(Stitcher=Stitcher),
        f"{GENERATOR}.extend.catalog": types.SimpleNamespace(Catalog="the catalogue"),
        "scrollgt": types.ModuleType("scrollgt"),
        "scrollgt.fibers": types.ModuleType("scrollgt.fibers"),
        "scrollgt.fibers.target": target,
    }
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)


class _Black:
    def __init__(self, low=None, high=None):
        self.added = []
        self.low = np.zeros(3, int) if low is None else np.asarray(low)
        self.any_zero = np.array([[[True, False]]])
        self.all_zero = np.array([[[False, False]]])

    def add(self, block, low):
        self.added.append((block, low.tolist()))


def _plain(traces):
    return [(family, np.asarray(points).tolist()) for family, points in traces]


def test_the_repaired_stitch_trims_each_block_against_its_neighbours_untrimmed_splines(
    monkeypatch,
):
    # Blocks 0 and 1 read overlapping boxes, given in XYZ; block 2 reads a box neither meets.
    lows = [np.array([0, 1, 2]), np.array([6, 1, 2]), np.array([40, 1, 2])]
    ct = [np.full((10, 10, 10), i, np.uint8) for i in range(3)]
    blocks = [(low, low + 10, low + 1, np.array([8, 8, 8]), ct[i],
               lambda i=i: np.full((10, 10, 10, 3), i, np.uint8))
              for i, low in enumerate(lows)]  # fmt: skip
    splines = {  # block-local ZYX points, as the generator fits them
        "field0": [
            ("H", np.array([[0.0, 0.0, 1.0], [0.0, 0.0, 2.0], [0.0, 0.0, 3.0]]))
        ],
        "field1": [
            ("V", np.array([[1.0, 1.0, 1.0], [2.0, 2.0, 2.0], [3.0, 3.0, 3.0]]))
        ],
        "field2": [
            ("H", np.array([[5.0, 5.0, 5.0], [6.0, 6.0, 6.0], [7.0, 7.0, 7.0]]))
        ],
    }
    events = []
    _generator_modules(monkeypatch, splines, events)

    def trim(traces, low, high, reach_low, reach_high, neighbours):
        events.append(("trim", _plain(traces), list(low), list(high), list(reach_low), list(reach_high),
                       [(f, p.tolist(), list(lo), list(hi)) for f, p, lo, hi in neighbours]))  # fmt: skip
        return [(family, points[:-1]) for family, points in traces]

    black = _Black()
    reach_low, reach_high = np.array([0, 1, 2]), np.array([50, 11, 12])
    out = sr.stitch_repaired(blocks, trim, reach_low, reach_high, black)

    def zyx(v):
        return list(v[::-1])

    neighbour = {j: (f, (p + lows[j][::-1]).tolist(), zyx(lows[j]), zyx(lows[j] + 10))
                 for j in range(3) for f, p in splines[f"field{j}"]}  # fmt: skip
    fitted = [("fit", f"field{i}", ("u8", sr.bs.THRESHOLD)) for i in range(3)]
    trims = [("trim", _plain(splines[f"field{i}"]), zyx(lows[i]), zyx(lows[i] + 10), [2, 1, 0], [12, 11, 50],
              [neighbour[j] for j in ((1,), (0,), ())[i]]) for i in range(3)]  # fmt: skip
    trimmed = [_plain([(f, p[:-1]) for f, p in splines[f"field{i}"]]) for i in range(3)]
    adds = [("add", f"block-{i}", lows[i].tolist(), [10, 10, 10], trimmed[i],
             [(lows[i] + 1).tolist(), (lows[i] + 9).tolist()]) for i in range(3)]  # fmt: skip
    clean = (
        "clean",
        sr.bs.MAX_JOIN_ANGLE,
        sr.bs.MIN_LENGTH,
        black,
        sr.bs.BLACK_DISTANCE,
    )
    # Every block is fitted before any is trimmed, so each sees its neighbours' splines untrimmed.
    assert events[:3] == fitted
    assert events[3::2][:3] == trims
    assert events[4::2][:3] == adds
    assert events[9:] == [("close",), clean]
    assert [low for _, low in black.added] == [low.tolist() for low in lows]
    assert all(block is ct[i] for i, (block, _) in enumerate(black.added))
    assert out[0] == "cleaned" and _plain(out[1:]) == [t for ts in trimmed for t in ts]


def _arm_row(value):
    return {"tol4": {"erl_merge_penalized": value, "merges": 0}, "written": 1, "duplicated_share": 0.0,
            "crossings": {"whole": 0, "broken": 0, "lost": 0}}  # fmt: skip


def _arms(monkeypatch, trims):
    """Each arm's stitch writes one fiber whose second point names the trim it was given."""
    code = {sr.sc.untrimmed: 1.0, **trims}

    def stitch_blocks(blocks, trim, reach_low, reach_high, black, catalogue):
        assert catalogue == "the catalogue" and isinstance(black, _Black)
        for *_, field in blocks:
            field()
        return [{"points": [[0.0, 0.0, 0.0], [code[trim], 0.0, 0.0]], "family": 1}]

    def stitch_repaired(blocks, trim, reach_low, reach_high, black):
        for *_, field in blocks:
            field()
        return [{"points": [[0.0, 0.0, 0.0], [code[trim], 0.0, 0.0]], "family": 1}]

    monkeypatch.setattr(sr.xd, "stitch_blocks", stitch_blocks)
    monkeypatch.setattr(sr, "stitch_repaired", stitch_repaired)
    monkeypatch.setattr(sr.bs, "load", lambda *paths: None)
    monkeypatch.setattr(sr.sc, "scrollgt_on_path", lambda: None)


def _files(tmp_path, names):
    paths = {}
    for name in names:
        paths[name] = tmp_path / f"{name}.py"
        paths[name].write_text(f"# {name}\n")
    return paths


def _early_cube_inputs(tmp_path, monkeypatch, cube, expected):
    ct = np.zeros((8, 8, 8), np.uint8)
    monkeypatch.setattr(sr.sc, "cube_image", lambda c: ct)
    monkeypatch.setattr(sr.sc, "ground_truth", lambda c: "truth")
    monkeypatch.setattr(sr.sc, "size_of", lambda c: 8)
    monkeypatch.setattr(sr.ci, "reference_count", lambda group, c: expected)
    origins = [(x, y, z) for z in (0, 4) for y in (0, 4) for x in (0, 4)]
    monkeypatch.setattr(
        sys.modules[GENERATOR],
        "cli",
        types.SimpleNamespace(
            BLOCK_MARGIN=0, zone_blocks=lambda *a: [(o, [4] * 3) for o in origins]
        ),
    )

    def score(fibers, families, skel, reference, n):
        assert skel == "truth" and n == 8 and reference[1] == [1]
        return _arm_row(float(fibers[0][1][0]))

    monkeypatch.setattr(sr, "score", score)
    fields = tmp_path / "fields" / cube
    fields.mkdir(parents=True, exist_ok=True)
    np.savez(fields / "one_main_fibers.npz", points=np.zeros((2, 3)), offsets=np.array([0, 2]), family=np.array([1]))  # fmt: skip
    for i in range(8):
        np.save(fields / f"prob_real_{i}.npy", np.full((4, 4, 4, 3), i, np.uint8))
    return fields


def _confirm_run(tmp_path, monkeypatch, recorded_rows, cube=None, expected=1):
    cube = cube or sr.sc.CUBES[0]
    _generator_modules(monkeypatch, {}, [])
    trims = {name: types.SimpleNamespace(trim_cut_ends=lambda *a, name=name: name) for name in ("first", "zone", "repaired")}  # fmt: skip
    _arms(monkeypatch, {trims["first"].trim_cut_ends: 3.0, trims["zone"].trim_cut_ends: 2.0,
                        trims["repaired"].trim_cut_ends: 4.0})  # fmt: skip
    files = _files(tmp_path, ("first", "zone", "repaired"))
    monkeypatch.setattr(sr, "module", lambda path, name: trims[path.stem])
    fields = _early_cube_inputs(tmp_path, monkeypatch, cube, expected)
    (fields / "result.json").write_text(json.dumps({"rows": recorded_rows}))
    args = types.SimpleNamespace(set="confirm", cube=cube, fields=tmp_path / "fields", out=tmp_path / "out",
                                 pr=tmp_path, old_first=files["first"], old_zone=files["zone"],
                                 repaired=files["repaired"])  # fmt: skip
    sr.run(args)
    return (
        json.loads((args.out / "confirm" / cube / "result.json").read_text()),
        files,
        args,
    )


@pytest.mark.parametrize(
    "recorded,problems",
    [
        ({"real/main": _arm_row(1.0), "real/trim": _arm_row(2.0)}, []),
        (
            {"real/main": _arm_row(1.0), "real/trim": _arm_row(1.0)},
            ["trim does not reproduce the recorded real/trim row"],
        ),
        (
            {"real/main": _arm_row(2.0), "real/trim": _arm_row(2.0)},
            ["main does not reproduce the recorded real/main row"],
        ),
    ],
)
def test_a_run_reproduces_main_and_the_old_trim_before_its_repaired_row_counts(
    tmp_path, monkeypatch, recorded, problems
):
    # On Scrolls 1 and 5 the old trim is the zone form; main trims nothing.
    out, files, _ = _confirm_run(tmp_path, monkeypatch, recorded)
    assert {arm: row["tol4"]["erl_merge_penalized"] for arm, row in out["rows"].items()} == {
        "main": 1.0, "trim": 2.0, "repaired": 4.0}  # fmt: skip
    assert out["problems"] == problems and out["reproduced"] is (not problems)
    assert out["sha256"] == {"old_first": sr.sha(files["first"]), "old_zone": sr.sha(files["zone"]),
                             "repaired_stitch": sr.sha(files["repaired"])}  # fmt: skip


def test_each_cube_runs_once_and_only_in_its_set(tmp_path, monkeypatch):
    rows = {"real/main": _arm_row(1.0), "real/trim": _arm_row(2.0)}
    out, _, args = _confirm_run(tmp_path, monkeypatch, rows)
    result = args.out / "confirm" / args.cube / "result.json"
    before = result.read_bytes()
    with pytest.raises(SystemExit, match="each cube runs once"):
        sr.run(args)
    assert result.read_bytes() == before
    with pytest.raises(SystemExit, match="is not in set confirm"):
        sr.run(types.SimpleNamespace(**{**vars(args), "cube": sr.bs.HELD_OUT[0]}))


def _zone_row(value):
    return {"zone": {"written": 1, "duplicated_share": 0.0},
            "cube": {"duplicated_share": 0.0, "tol2": {"erl_merge_penalized": value, "merges": 0},
                     "tol4": {"erl_merge_penalized": value, "merges": 0}}}  # fmt: skip


def _early_zone_inputs(
    tmp_path, monkeypatch, context, *, rows=None, missing=(), identity=()
):
    import afv_generator_default_zone as dz

    monkeypatch.setattr(dz, "read_box", lambda shape: (np.zeros(3, int), shape))
    monkeypatch.setattr(
        dz,
        "block_crops",
        lambda cli, shape: [(np.zeros(3, int), shape, np.zeros(3, int), shape)] * 8,
    )
    monkeypatch.setattr(
        sr,
        "zone_row",
        lambda fibers, families, skel, mod: _zone_row(float(fibers[0][1][0])),
    )
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    np.save(work / "context.npy", np.zeros((4, 4, 4), np.uint8))
    for i in range(8):
        if i not in missing:
            np.save(work / f"prob_block_{i}.npy", np.full((4, 4, 4, 3), i, np.uint8))
    result = {
        "identity_problems": list(identity),
        "rows": rows,
        "context_sha256": context or dz.file_sha256(work / "context.npy"),
    }
    (work / "result.json").write_text(json.dumps(result))
    reference = tmp_path / "finding107.json"
    reference.write_text(json.dumps({"result": result}))
    monkeypatch.setattr(sr.xd, "RECORD_107", reference)
    return work


def _zone(tmp_path, monkeypatch, recorded_rows, trim_pinned=True, context=None):
    import afv_generator_default_zone as dz

    _generator_modules(monkeypatch, {}, [])
    trims = {name: types.SimpleNamespace(trim_cut_ends=lambda *a, name=name: name) for name in ("zone", "repaired")}  # fmt: skip
    _arms(
        monkeypatch,
        {trims["zone"].trim_cut_ends: 2.0, trims["repaired"].trim_cut_ends: 4.0},
    )
    files = _files(tmp_path, ("zone", "repaired"))
    monkeypatch.setattr(sr, "module", lambda path, name: trims[path.stem])
    if trim_pinned:
        monkeypatch.setattr(dz, "PATCHED_STITCH_SHA256", sr.sha(files["zone"]))
    work = _early_zone_inputs(tmp_path, monkeypatch, context, rows=recorded_rows)
    args = types.SimpleNamespace(out=tmp_path / "out", work=work, pr=tmp_path, old_zone=files["zone"],
                                 repaired=files["repaired"])  # fmt: skip
    sr.zone(args)
    return json.loads((args.out / "zone" / "result.json").read_text()), args


@pytest.mark.parametrize(
    "recorded,problems",
    [
        ({"main": _zone_row(1.0), "patched": _zone_row(2.0)}, []),
        (
            {"main": _zone_row(1.0), "patched": _zone_row(1.0)},
            ["patched does not reproduce finding 107's row"],
        ),
        (
            {"main": _zone_row(2.0), "patched": _zone_row(2.0)},
            ["main does not reproduce finding 107's row"],
        ),
    ],
)
def test_the_zone_reproduces_finding_107s_main_and_trim_rows(
    tmp_path, monkeypatch, recorded, problems
):
    out, args = _zone(tmp_path, monkeypatch, recorded)
    rows = {
        v: row["cube"]["tol2"]["erl_merge_penalized"] for v, row in out["rows"].items()
    }
    assert rows == {"main": 1.0, "patched": 2.0, "repaired": 4.0}
    assert out["problems"] == problems and out["reproduced"] is (not problems)
    result = args.out / "zone" / "result.json"
    before = result.read_bytes()
    with pytest.raises(SystemExit, match="the zone runs once"):
        sr.zone(args)
    assert result.read_bytes() == before


@pytest.mark.parametrize(
    "gate,message",
    [
        ({"trim_pinned": False}, "gate failed: zone trim"),
        ({"context": "0" * 64}, "the scan is not finding 107's"),
    ],
)
def test_the_zone_runs_only_on_finding_107s_trim_and_scan(
    tmp_path, monkeypatch, gate, message
):
    rows = {"main": _zone_row(1.0), "patched": _zone_row(2.0)}
    with pytest.raises(SystemExit, match=message):
        _zone(tmp_path, monkeypatch, rows, **gate)
    assert not (tmp_path / "out" / "zone" / "result.json").exists()


def _cube_metadata(group, cube):
    n = sr.sc.size_of(cube)
    return {"set": group, "cube": cube, "size": n, "block": n // 2}


def _verdict(tmp_path, monkeypatch, confirm, problem=None):
    """The verdict command over every Scroll-3 cube and CONFIRM's cubes, one of them with PROBLEM."""
    out = tmp_path / "out"
    for s, cubes in (("scroll3", sr.SETS["scroll3"][0]), ("confirm", confirm)):
        for cube, result in zip(
            cubes, _results([0.1] * len(cubes)).values(), strict=True
        ):
            result.update(_cube_metadata(s, cube), reproduced=True)
            result["problems"] = [problem] if problem and cube == confirm[0] else []
            (out / s / cube).mkdir(parents=True)
            (out / s / cube / "result.json").write_text(json.dumps(result))
    record = tmp_path / "record.json"
    argv = ["afv_generator_seam_repair.py", "verdict", "--out", str(out), "--record", str(record)]  # fmt: skip
    monkeypatch.setattr(sys, "argv", argv)
    sr.main()
    return json.loads(record.read_text())


def test_the_verdict_needs_every_cube_reproduced(tmp_path, monkeypatch):
    every = sr.SETS["confirm"][0]
    record = _verdict(tmp_path / "all", monkeypatch, every)
    assert record["verdict"] == "REPAIR_KEEPS_THE_GAIN"
    assert record["problems"] == record["missing"] == []
    record = _verdict(tmp_path / "missing", monkeypatch, every[:-1])
    assert record["verdict"] == "DOES_NOT_RUN" and record["missing"] == [
        f"confirm/{every[-1]}"
    ]
    record = _verdict(
        tmp_path / "problem", monkeypatch, every, "trim does not reproduce"
    )
    assert record["verdict"] == "DOES_NOT_RUN"
    assert record["problems"] == [f"confirm/{every[0]}: trim does not reproduce"]


def test_the_verdict_record_is_written_once(tmp_path, monkeypatch):
    _verdict(tmp_path, monkeypatch, sr.SETS["confirm"][0])
    before = (tmp_path / "record.json").read_bytes()
    with pytest.raises(SystemExit, match="the record is written once"):
        sr.main()
    assert (tmp_path / "record.json").read_bytes() == before


def _stitcher_2434(monkeypatch, chains, events):
    """A stand-in Stitcher that records what the join check hands it and yields CHAINS chains."""

    class Stitcher:
        def __init__(self, scratch):
            events.append(("open", Path(scratch).is_dir()))

        def add_block(self, name, low, size, traces, core):
            events.append(("add", name, list(low), list(size), _plain(traces), [np.asarray(c).tolist() for c in core]))  # fmt: skip

        def chains(self):
            if isinstance(chains, Exception):
                raise chains
            return iter([["chain"]] * chains)

        def close(self):
            events.append(("close",))

    _generator_modules(monkeypatch, {}, [])
    monkeypatch.setitem(sys.modules, f"{GENERATOR}.extend.stitch", types.SimpleNamespace(Stitcher=Stitcher))  # fmt: skip


def test_the_join_check_hands_the_stitcher_two_splines_that_share_an_end_point(
    monkeypatch,
):
    events = []
    _stitcher_2434(monkeypatch, 1, events)
    assert sr.joins_a_shared_end() is True
    (_open, add, _close) = events
    assert _open == ("open", True) and _close == ("close",)
    _, name, low, size, traces, core = add
    assert (name, low, size, core) == ("block-0", [0, 0, 0], [320, 96, 96], [[0, 0, 0], [320, 96, 96]])  # fmt: skip
    (f1, first), (f2, second) = traces
    assert f1 == f2 == "V"  # one family, so the two may chain
    assert first[-1] == second[0] == [48.0, 48.0, 60.0]  # the shared end point
    assert first[0] == [48.0, 48.0, 10.0] and second[-1] == [48.0, 48.0, 130.0]
    assert all(b[2] - a[2] == 0.5 for line in (first, second) for a, b in zip(line, line[1:], strict=False))  # fmt: skip


@pytest.mark.parametrize("chains", [0, 2])
def test_the_join_check_needs_exactly_one_chain(monkeypatch, chains):
    events = []
    _stitcher_2434(monkeypatch, chains, events)
    assert sr.joins_a_shared_end() is False
    assert events[-1] == ("close",)


def test_the_join_check_closes_the_stitcher_when_chaining_fails(monkeypatch):
    events = []
    _stitcher_2434(monkeypatch, RuntimeError("chaining failed"), events)
    with pytest.raises(RuntimeError, match="chaining failed"):
        sr.joins_a_shared_end()
    assert events[-1] == ("close",)


def _f140_2434():
    """A finding-140 record with every cube of both sets: main at 10, repaired at 12."""
    return {"cubes": {s: {c: {**_cube_metadata(s, c), "reproduced": True, "rows": {"main": _row(10.0), "trim": _row(11.0), "repaired": _row(12.0)}, "sha256": {"repaired_stitch": "f140"}}
                          for c in cubes} for s, (cubes, _k) in sr.SETS.items()}}  # fmt: skip


def _gate_2434(gate_dir, f140, problems=()):
    """The gate cube rerun as finding 140 ran it, with PROBLEMS of its own."""
    recorded = f140["cubes"]["scroll3"][sr.GATE_CUBE]
    path = gate_dir / "scroll3" / sr.GATE_CUBE / "result.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({**recorded, "problems": list(problems)}))
    return path


def test_the_reproduction_gate_reports_the_gate_runs_own_problems(tmp_path):
    f140 = _f140_2434()
    _gate_2434(tmp_path, f140, ["main does not reproduce the recorded real/main row"])
    assert sr.gate_problems(tmp_path, f140) == [
        "gate: main does not reproduce the recorded real/main row"
    ]


def _load_2434_args(tmp_path, monkeypatch, events, joins=True):
    """Arguments whose gate cube, packages and repaired stitch.py all pass; the loaders record their calls."""
    f140 = _f140_2434()
    (tmp_path / "f140.json").write_text(json.dumps(f140))
    _gate_2434(tmp_path / "gate", f140)
    old = {"cli.py": "cli", "cleanup.py": "c0", "extend/catalog.py": "k0", "extend/expander.py": "e0",
           "extend/stitch.py": "s0"}  # fmt: skip
    new = {**old, "cleanup.py": "c1", "extend/catalog.py": "k1", "extend/expander.py": "e1", "extend/stitch.py": "s1"}  # fmt: skip
    a, b = _package(tmp_path / "pr1934", old), _package(tmp_path / "pr2434", new)
    digests = {n: sr.sha(b / "vesuvius/afv_spline_generator" / n) for n in sr.PACKAGE_2434_SHA256}  # fmt: skip
    monkeypatch.setattr(sr, "PACKAGE_2434_SHA256", digests)
    repaired = tmp_path / "stitch.py"
    repaired.write_text("# 8a7f76803's stitch.py\n")
    monkeypatch.setattr(sr, "REPAIRED_HEAD_SHA256", sr.sha(repaired))
    monkeypatch.setattr(sr.bs, "load", lambda *paths: events.append(("load", *paths)))
    monkeypatch.setattr(sr.sc, "scrollgt_on_path", lambda: events.append(("path",)))
    monkeypatch.setattr(sr, "joins_a_shared_end", lambda: events.append(("joins",)) or joins)  # fmt: skip
    return types.SimpleNamespace(f140=tmp_path / "f140.json", gate=tmp_path / "gate", pr1934=a, pr=b,
                                 repaired=repaired)  # fmt: skip


def test_the_2434_load_puts_the_2434_package_on_the_path_and_then_checks_the_join(
    tmp_path, monkeypatch
):
    events = []
    args = _load_2434_args(tmp_path, monkeypatch, events)
    sr.load_2434(args)
    assert events == [("load", args.pr, args.repaired), ("path",), ("joins",)]


def _break_gate(args):
    (args.gate / "scroll3" / sr.GATE_CUBE / "result.json").unlink()


def _break_package(args):
    _package(args.pr, {"extra.py": "x"})


def _break_repaired(args):
    args.repaired.write_text("# another stitch.py\n")


@pytest.mark.parametrize(
    "fault,message",
    [
        (_break_gate, "missing: the gate cube has not run"),
        (_break_package, "extra.py is not in #1934's package"),
        (_break_repaired, "repaired stitch.py sha256 [0-9a-f]{16}, not 8a7f76803's"),
    ],
)
def test_the_2434_load_loads_nothing_unless_every_gate_passes(
    tmp_path, monkeypatch, fault, message
):
    events = []
    args = _load_2434_args(tmp_path, monkeypatch, events)
    fault(args)
    with pytest.raises(SystemExit, match=f"^gate failed: .*{message}"):
        sr.load_2434(args)
    assert events == []


def test_the_2434_load_stops_when_the_loaded_stitcher_does_not_join(
    tmp_path, monkeypatch
):
    events = []
    args = _load_2434_args(tmp_path, monkeypatch, events, joins=False)
    with pytest.raises(SystemExit, match="does not join at a shared end point"):
        sr.load_2434(args)
    assert events == [("load", args.pr, args.repaired), ("path",), ("joins",)]


def _after_2434(tmp_path, monkeypatch, events, cube=None, expected=1):
    """Addendum 2 on one Scroll 1 or 5 cube, the gate recorded and each arm's stitch a stand-in."""
    cube = cube or sr.SETS["confirm"][0][0]
    _generator_modules(monkeypatch, {}, [])
    repaired = types.SimpleNamespace(trim_cut_ends=lambda *a: "repaired")
    _arms(monkeypatch, {repaired.trim_cut_ends: 4.0})
    files = _files(tmp_path, ("repaired",))
    monkeypatch.setattr(sr, "module", lambda path, name: repaired)
    monkeypatch.setattr(sr, "load_2434", lambda args: events.append(("gate", args)))
    _early_cube_inputs(tmp_path, monkeypatch, cube, expected)
    args = types.SimpleNamespace(set="confirm", cube=cube, fields=tmp_path / "fields", out=tmp_path / "out",
                                 pr=tmp_path / "pr2434", pr1934=tmp_path / "pr1934", repaired=files["repaired"],
                                 gate=tmp_path / "gate", f140=tmp_path / "f140.json")  # fmt: skip
    sr.after2434(args)
    return json.loads((args.out / "confirm" / cube / "result.json").read_text()), args


def test_addendum_2_scores_main_untrimmed_and_the_repaired_trim_after_its_gate(
    tmp_path, monkeypatch
):
    events = []
    out, args = _after_2434(tmp_path, monkeypatch, events)
    assert events == [("gate", args)]
    assert {arm: row["tol4"]["erl_merge_penalized"] for arm, row in out["rows"].items()} == {
        "main": 1.0, "repaired": 4.0}  # fmt: skip
    assert (out["finding"], out["addendum"], out["set"], out["cube"], out["size"], out["block"]) == (
        140, 2, "confirm", args.cube, 8, 4)  # fmt: skip
    assert out["sha256"] == {
        "repaired_stitch": sr.sha(args.repaired),
        **sr.PACKAGE_2434_SHA256,
    }


def test_addendum_2_runs_each_cube_once_and_only_in_its_set(tmp_path, monkeypatch):
    events = []
    _, args = _after_2434(tmp_path, monkeypatch, events)
    result = args.out / "confirm" / args.cube / "result.json"
    before = result.read_bytes()
    with pytest.raises(SystemExit, match="each cube runs once"):
        sr.after2434(args)
    assert result.read_bytes() == before and len(events) == 1
    with pytest.raises(SystemExit, match="is not in set confirm"):
        sr.after2434(
            types.SimpleNamespace(**{**vars(args), "cube": sr.SETS["scroll3"][0][0]})
        )
    assert (
        len(events) == 1
        and not (args.out / "confirm" / sr.SETS["scroll3"][0][0]).exists()
    )


def _zone_2434(tmp_path, monkeypatch, events, missing=(), identity=(), context=None):
    """Addendum 2 on finding 107's zone, the gate recorded and each arm's stitch a stand-in."""
    _generator_modules(monkeypatch, {}, [])
    repaired = types.SimpleNamespace(trim_cut_ends=lambda *a: "repaired")
    _arms(monkeypatch, {repaired.trim_cut_ends: 4.0})
    files = _files(tmp_path, ("repaired",))
    monkeypatch.setattr(sr, "module", lambda path, name: repaired)
    monkeypatch.setattr(sr, "load_2434", lambda args: events.append(("gate", args)))
    work = _early_zone_inputs(
        tmp_path, monkeypatch, context, missing=missing, identity=identity
    )
    args = types.SimpleNamespace(out=tmp_path / "out", work=work, pr=tmp_path / "pr2434", pr1934=tmp_path / "pr1934",
                                 repaired=files["repaired"], gate=tmp_path / "gate", f140=tmp_path / "f140.json")  # fmt: skip
    sr.zone2434(args)
    return json.loads((args.out / "zone" / "result.json").read_text()), args


def test_addendum_2_on_the_zone_scores_main_untrimmed_and_the_repaired_trim_once(
    tmp_path, monkeypatch
):
    import afv_generator_default_zone as dz

    events = []
    out, args = _zone_2434(tmp_path, monkeypatch, events)
    assert events == [("gate", args)]
    rows = {v: row["cube"]["tol2"]["erl_merge_penalized"] for v, row in out["rows"].items()}  # fmt: skip
    assert rows == {"main": 1.0, "repaired": 4.0}
    assert (out["finding"], out["addendum"], out["cube"], out["zone"], out["block"]) == (
        140, 2, dz.CUBE, dz.ZONE, dz.BLOCK)  # fmt: skip
    assert out["sha256"] == {"repaired_stitch": sr.sha(args.repaired),
                             "context": dz.file_sha256(args.work / "context.npy"), **sr.PACKAGE_2434_SHA256}  # fmt: skip
    result = args.out / "zone" / "result.json"
    before = result.read_bytes()
    with pytest.raises(SystemExit, match="the zone runs once"):
        sr.zone2434(args)
    assert result.read_bytes() == before and len(events) == 1


@pytest.mark.parametrize(
    "gate,message",
    [
        ({"missing": (3,)}, r"gate failed: fields missing \[3\]"),
        (
            {"identity": ("a different scan",)},
            r"fields missing \[\], identity \['a different scan'\]",
        ),
        ({"context": "0" * 64}, "the scan is not finding 107's"),
    ],
)
def test_addendum_2_on_the_zone_runs_only_on_finding_107s_fields_and_scan(
    tmp_path, monkeypatch, gate, message
):
    with pytest.raises(SystemExit, match=message):
        _zone_2434(tmp_path, monkeypatch, [], **gate)
    assert not (tmp_path / "out" / "zone" / "result.json").exists()


def _early_control(runner):
    if runner is _confirm_run:
        return {"real/main": _arm_row(1.0), "real/trim": _arm_row(2.0)}
    if runner is _zone:
        return {"main": _zone_row(1.0), "patched": _zone_row(2.0)}
    return []  # Addendum 2 records gate calls here.


@pytest.mark.parametrize(
    "runner,arm,last",
    [
        (_confirm_run, "real", 3),
        (_after_2434, "real", 2),
        (_zone, "block", 3),
        (_zone_2434, "block", 2),
    ],
)
@pytest.mark.parametrize("change", [True, False])
def test_early_seam_repeats_the_same_fields(
    tmp_path, monkeypatch, runner, arm, last, change
):
    load = np.load
    reads = 0

    def read(path, *args, **kwargs):
        nonlocal reads
        data = load(path, *args, **kwargs)
        if Path(path).name == f"prob_{arm}_7.npy":
            reads += 1
            if change and reads == last:
                data.flat[0] += 1
        return data

    monkeypatch.setattr(np, "load", read)
    control = _early_control(runner)
    if change:
        with pytest.raises(SystemExit, match="changed prediction field"):
            runner(tmp_path, monkeypatch, control)
        assert not list((tmp_path / "out").rglob("result.json"))
    else:
        result = runner(tmp_path, monkeypatch, control)[0]
        assert result.get("reproduced", True)
        if arm == "real":
            assert sr.zi.valid_field_hashes(result["cube_fields_sha256"], arm)
        else:
            assert sr.zi.valid_zone_fields(result["zone_fields"])
    assert reads == last


@pytest.mark.parametrize("runner", [_zone, _zone_2434])
def test_early_seam_rejects_smoke(tmp_path, monkeypatch, runner):
    (tmp_path / "work").mkdir()
    (tmp_path / "work" / "zone-smoke.txt").touch()
    with pytest.raises(SystemExit, match="smoke predictions"):
        runner(tmp_path, monkeypatch, _early_control(runner))


@pytest.mark.parametrize("runner", [_confirm_run, _after_2434])
def test_early_seam_rejects_missing_reference_fiber(tmp_path, monkeypatch, runner):
    control = _early_control(runner)
    with pytest.raises(SystemExit, match="invalid single-block reference"):
        runner(tmp_path, monkeypatch, control, expected=2)


@pytest.mark.parametrize(
    "change",
    [
        None,
        "bad cube",
        "original cube in rerun",
        "wrong package",
        "altered archive",
        "original zone in rerun",
        "failed control",
        "failed gate",
        "changed gate fields",
        "bad zone",
        "new hashes",
    ],
)
def test_early_seam_records(tmp_path, monkeypatch, change):
    """Replay the published cube records and optional zone with unchanged scores."""
    base = ROOT / "reports/afv_generator_seam_repair.json"
    original = json.loads(base.read_text())
    followup = json.loads(
        base.with_name("afv_generator_seam_repair_after_2434.json").read_text()
    )
    gate = original["cubes"]["scroll3"][sr.GATE_CUBE]
    rerun = followup["cubes"]["scroll3"][sr.GATE_CUBE]
    zone = {"rows": followup["zone"]}
    if change == "altered archive":
        zone["rows"]["main"]["zone"]["written"] += 1
    if change == "original cube in rerun":
        followup["cubes"]["scroll3"][sr.GATE_CUBE] = gate
    if change == "wrong package":
        rerun["sha256"]["cleanup.py"] = "0" * 64
    if change == "original zone in rerun":
        zone = json.loads(
            base.with_name("afv_generator_seam_repair_zone.json").read_text()
        )
    if change == "bad cube":
        gate["block"] += 1
    if change == "failed control":
        gate["reproduced"] = False
    if change in ("new hashes", "changed gate fields"):
        gate["cube_fields_sha256"] = {f"prob_real_{i}.npy": "a" * 64 for i in range(8)}
        rerun["cube_fields_sha256"] = gate["cube_fields_sha256"].copy()
        if change == "changed gate fields":
            rerun["cube_fields_sha256"]["prob_real_4.npy"] = "b" * 64
    if change in ("bad zone", "new hashes"):
        prior = json.loads(
            base.with_name("afv_generator_seam_repair_zone.json").read_text()
        )
        zone.update(_metadata_2434())
        zone.update({k: prior[k] for k in ("cube", "block", "zone")})
        zone["sha256"]["context"] = prior["sha256"]["context"]
        zone["zone_fields"] = {
            "manifest_sha256": None,
            "sha256": {f"prob_block_{i}.npy": "c" * 64 for i in range(8)},
        }
        if change == "bad zone":
            del zone["zone_fields"]["sha256"]["prob_block_0.npy"]

    def write(directory, record):
        for group, cubes in record["cubes"].items():
            for cube, row in cubes.items():
                path = directory / group / cube / "result.json"
                path.parent.mkdir(parents=True)
                path.write_text(json.dumps(row))

    before, after = tmp_path / "before", tmp_path / "after"
    write(before, original)
    write(after, followup)
    (after / "zone").mkdir()
    (after / "zone" / "result.json").write_text(json.dumps(zone))
    record = tmp_path / "original.json"
    monkeypatch.setattr(
        sys, "argv", ["seam", "verdict", "--out", str(before), "--record", str(record)]
    )
    sr.main()
    saved = json.loads(record.read_text())
    if change in ("bad cube", "failed control"):
        assert saved["verdict"] == "DOES_NOT_RUN" and saved["problems"]
        return
    assert saved == original
    if change == "failed gate":
        gate["reproduced"] = False
        (before / "scroll3" / sr.GATE_CUBE / "result.json").write_text(json.dumps(gate))
    target = tmp_path / "after.json"
    sr.record2434(
        types.SimpleNamespace(gate=before, f140=base, out=after, record=target)
    )
    saved = json.loads(target.read_text())
    if change == "new hashes":
        followup["zone_fields"] = zone["zone_fields"]
    if change in (None, "new hashes"):
        assert saved == followup
    else:
        assert saved["verdict"] == "DOES_NOT_RUN" and saved["problems"]


def test_the_addendum_2_summary_counts_gains_above_zero_and_main_against_finding_140():
    f140 = {c: {"rows": {"main": _row(8.0)}} for c in (f"c{i}" for i in range(8))}
    s = sr.summary2434(_results_2434([0.1] * 7 + [0.0]), f140)
    assert s["up_tol4"] == 7  # an unchanged cube is not up
    assert (
        s["main_change_from_2434_tol4_median"] == 0.25
    )  # main at 10 with #2434, against 8 in finding 140


@pytest.mark.parametrize(
    "up,median,lost,expected",
    [
        (7, 0.06, (40, 58), "GAIN_HOLDS_AFTER_2434"),
        (7, 0.0599, (40, 58), "GAIN_PARTLY_AFTER_2434"),
        (7, 0.06, (40, 59), "GAIN_PARTLY_AFTER_2434"),
        (6, 0.03, (0, 0), "GAIN_PARTLY_AFTER_2434"),
        (6, 0.0299, (0, 0), "GAIN_LOST_AFTER_2434"),
        (5, 0.1, (0, 0), "GAIN_LOST_AFTER_2434"),
    ],
)
def test_the_addendum_2_verdict_lines_include_their_registered_bounds(
    up, median, lost, expected
):
    # "at least 7 of 8", "at least +6%", "at most main's plus 18", "under +3%" and "5 or fewer", each at the line.
    s3 = {"up_tol4": up, "median_gain_tol4": median, "lost_crossings": dict(zip(("main", "repaired"), lost, strict=True))}  # fmt: skip
    assert sr.verdict2434(s3) == expected


def _metadata_2434():
    return {
        "finding": 140,
        "addendum": 2,
        "sha256": {
            "repaired_stitch": sr.REPAIRED_HEAD_SHA256,
            **sr.PACKAGE_2434_SHA256,
        },
    }


def _record_2434(tmp_path, monkeypatch, drop=(), gate=True, zone=True):
    """record2434 from the command line over every cube but DROP, each repaired 10% over main."""
    f140 = _f140_2434()
    (tmp_path / "f140.json").write_text(json.dumps(f140))
    if gate:
        _gate_2434(tmp_path / "gate", f140)
    out = tmp_path / "out"
    for s, (cubes, _k) in sr.SETS.items():
        for c in cubes:
            if c not in drop:
                (out / s / c).mkdir(parents=True)
                (out / s / c / "result.json").write_text(json.dumps(
                    {**_metadata_2434(), **_cube_metadata(s, c), "rows": {"main": _row(10.0, lost=5), "repaired": _row(11.0, cov=0.48, lost=6)}}))  # fmt: skip
    if zone:
        (out / "zone").mkdir(parents=True, exist_ok=True)
        import afv_generator_default_zone as dz

        run = _metadata_2434()
        run["sha256"]["context"] = json.loads(sr.xd.RECORD_107.read_text())["result"][
            "context_sha256"
        ]
        run.update(
            cube=dz.CUBE,
            zone=dz.ZONE,
            block=dz.BLOCK,
            rows={"main": _zone_row(1.0), "repaired": _zone_row(2.0)},
        )
        (out / "zone" / "result.json").write_text(json.dumps(run))
    record = tmp_path / "record.json"
    argv = ["afv_generator_seam_repair.py", "record2434", "--out", str(out), "--gate", str(tmp_path / "gate"),
            "--f140", str(tmp_path / "f140.json"), "--record", str(record)]  # fmt: skip
    monkeypatch.setattr(sys, "argv", argv)
    sr.main()
    results = {s: {p.parent.name: json.loads(p.read_text()) for p in sorted((out / s).glob("*/result.json"))} for s in sr.SETS}  # fmt: skip
    return json.loads(record.read_text()), f140, results


def test_the_addendum_2_record_holds_the_verdict_both_summaries_the_zone_and_every_cube(
    tmp_path, monkeypatch
):
    record, f140, results = _record_2434(tmp_path, monkeypatch)
    assert (record["finding"], record["addendum"]) == (140, 2)
    assert record["problems"] == record["missing"] == []
    assert record["scroll3"] == sr.summary2434(
        results["scroll3"], f140["cubes"]["scroll3"]
    )
    assert (
        record["verdict"]
        == sr.verdict2434(record["scroll3"])
        == "GAIN_HOLDS_AFTER_2434"
    )
    assert record["confirm"] == sr.summary2434(
        results["confirm"], f140["cubes"]["confirm"]
    )
    assert record["confirm"]["cubes"] == len(sr.SETS["confirm"][0])
    assert record["zone"] == {"main": _zone_row(1.0), "repaired": _zone_row(2.0)}
    assert record["lines"] == {
        "up": 7,
        "keep_median": 0.06,
        "lose_median": 0.03,
        "lost_margin": 18,
    }
    assert record["sha256"] == {"patch_2434": sr.PATCH_2434_SHA256, "repaired_stitch": sr.REPAIRED_HEAD_SHA256,
                                **sr.PACKAGE_2434_SHA256}  # fmt: skip
    assert record["cubes"] == results
    before = (tmp_path / "record.json").read_bytes()
    with pytest.raises(SystemExit, match="the record is written once"):
        sr.main()
    assert (tmp_path / "record.json").read_bytes() == before


def test_the_addendum_2_record_does_not_run_without_its_gate_cube(
    tmp_path, monkeypatch
):
    record, _, _ = _record_2434(tmp_path, monkeypatch, gate=False, zone=False)
    gate = tmp_path / "gate" / "scroll3" / sr.GATE_CUBE / "result.json"
    assert record["problems"] == [f"{gate} missing: the gate cube has not run"]
    assert record["verdict"] == "DOES_NOT_RUN" and record["missing"] == []
    assert record["scroll3"] is not None and record["zone"] is None


@pytest.mark.parametrize("s", ["scroll3", "confirm"])
def test_the_addendum_2_record_does_not_run_with_a_cube_missing(
    tmp_path, monkeypatch, s
):
    cube = sr.SETS[s][0][-1]
    record, _, _ = _record_2434(tmp_path, monkeypatch, drop=(cube,))
    assert record["verdict"] == "DOES_NOT_RUN" and record["missing"] == [f"{s}/{cube}"]
    assert record["problems"] == []
    # Scroll 3's summary needs all eight cubes; Scrolls 1 and 5 are summarised over the cubes that ran.
    if s == "scroll3":
        assert record["scroll3"] is None and record["confirm"]["cubes"] == len(
            sr.SETS["confirm"][0]
        )
    else:
        assert (
            record["scroll3"]["cubes"] == 8
            and record["confirm"]["cubes"] == len(sr.SETS["confirm"][0]) - 1
        )


@pytest.mark.parametrize(
    "cmd,own",
    [
        ("after2434", ["confirm", "a-cube", "--fields", "f"]),
        ("zone2434", ["--work", "w"]),
    ],
)
def test_the_addendum_2_commands_take_the_gated_arguments(monkeypatch, cmd, own):
    called = []
    monkeypatch.setattr(sr, "after2434", lambda a: called.append(("after2434", a)))
    monkeypatch.setattr(sr, "zone2434", lambda a: called.append(("zone2434", a)))
    gated = [
        "--out",
        "o",
        "--pr",
        "p",
        "--pr1934",
        "q",
        "--repaired",
        "r",
        "--gate",
        "g",
        "--f140",
        "x",
    ]
    monkeypatch.setattr(
        sys, "argv", ["afv_generator_seam_repair.py", cmd, *own, *gated]
    )
    sr.main()
    ((name, a),) = called
    assert name == cmd
    assert (a.out, a.pr, a.pr1934, a.repaired, a.gate, a.f140) == tuple(
        Path(p) for p in "opqrgx"
    )


@pytest.mark.parametrize(
    "runner", ["stitch_repaired", "stitch_checked", "stitch_joins"]
)
def test_reject_normalized_field_before_fit_or_black_update(monkeypatch, runner):
    events = []
    _generator_modules(monkeypatch, {}, events)
    low, high = np.zeros(3, int), np.array([4, 3, 2])
    ct = np.zeros((2, 3, 4), np.uint8)
    field = np.ones((*ct.shape, 3), np.float32)
    black = _Black()
    stitcher = sys.modules[f"{GENERATOR}.extend.stitch"].Stitcher
    module = types.SimpleNamespace(Stitcher=stitcher, _uncovered=None)
    blocks = [(low, high, low, high, ct, lambda: field)]
    with pytest.raises(
        ValueError, match="block 0: prediction dtype float32, expected uint8"
    ):
        getattr(sr, runner)(blocks, module, low, high, black)
    assert not black.added
    assert not any(e[0] == "fit" for e in events)


# --- review of #643: the outcome-checked trim's distances, digest, lines and record ---
def test_the_farthest_distance_is_the_worst_point_over_every_segment_and_chunk():
    bend = np.array([[0.0, 0.0, 0.0], [50.0, 0.0, 0.0], [50.0, 50.0, 0.0]])
    along_first = sr.sampled(np.array([[0.0, 1.0, 0.0], [49.0, 1.0, 0.0]]), 0.25)
    along_second = sr.sampled(np.array([[51.0, 10.0, 0.0], [51.0, 40.0, 0.0]]), 0.25)
    assert sr.farthest(along_first, bend) == pytest.approx(1.0)
    assert sr.farthest(along_second, bend) == pytest.approx(1.0)
    straight = np.array([[-10.0, 0.0, 0.0], [210.0, 0.0, 0.0]])
    line = sr.sampled(np.array([[0.0, 1.0, 0.0], [200.0, 1.0, 0.0]]), 0.25)
    assert len(line) // 256 == 3  # three chunks
    for i in (0, len(line) // 2, -1):
        moved = line.copy()
        moved[i, 1] = 2.5
        assert sr.farthest(moved, straight) == pytest.approx(2.5)


def test_a_fiber_exactly_at_the_radius_is_covered_and_one_eight_voxels_off_bins_under_ten():
    main = [_line(0, 100)]
    assert sr.uncovered_main(main, [_line(-5, 105, y=3.0)])["uncovered"] == 0
    off = sr.uncovered_main(main, [_line(-5, 105, y=8.0)])
    assert off["uncovered"] == 1
    assert off["off"] == {"<=4": 0, "<=6": 0, "<=10": 1, ">10": 0, "none": 0}


def test_the_digest_tells_families_order_and_float64_points_apart():
    a = {"family": 0, "points": np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])}
    b = {"family": 1, "points": np.array([[0.0, 2.0, 0.0], [1.0, 2.0, 0.0]])}
    base = sr.digest([a, b])
    assert base == sr.digest([dict(a), dict(b)])
    assert sr.digest([b, a]) != base
    assert sr.digest([{**a, "family": 1}, b]) != base
    nudged = a["points"].copy()
    nudged[1, 0] = 1.0 + 1e-12  # the same float32
    assert sr.digest([{**a, "points": nudged}, b]) != base


def _s3(up, median, lost_checked, lost_main=172):
    return {"up_tol4": up, "median_gain_tol4": median, "lost_crossings": {"main": lost_main, "checked": lost_checked}}  # fmt: skip


def test_the_addendum_3_lines_hold_at_their_registered_bounds():
    # at least 7 of 8, at least +6%, at most main's plus 18; under +3% loses
    assert sr.verdict_checked(_s3(7, 0.06, 190), 0) == "CHECKED_KEEPS_THE_GAIN"
    assert sr.verdict_checked(_s3(7, 0.06, 191), 0) == "CHECKED_PARTLY"
    assert sr.verdict_checked(_s3(6, 0.03, 100), 0) == "CHECKED_PARTLY"
    assert sr.verdict_checked(_s3(6, 0.0299, 100), 0) == "CHECKED_LOSES_THE_GAIN"


def test_the_addendum_3_summary_keeps_tolerance_2_the_range_and_each_cube_apart():
    results = _results_checked([0.1, 0.2, 0.3])
    for i, r in enumerate(results.values()):
        r["rows"]["checked"]["tol2"]["erl_merge_penalized"] = 1.0 + 0.01 * (i + 1)
        r["rows"]["checked"]["tol2"]["merges"] = 20 + i
    s = sr.summary_checked(results)
    assert s["median_gain_tol2"] == 0.02 and s["median_gain_tol4"] == 0.2
    assert s["gain_tol4_range"] == [0.1, 0.3]
    assert s["merges_tol2"] == {"main": 30, "repaired": 30, "checked": 63}
    assert s["by_cube_gain_tol4"] == {"c0": 0.1, "c1": 0.2, "c2": 0.3}


def _prior_report(out, number, zone):
    """Supply matching controls for the synthetic recorder tests."""
    report = {
        "finding": 140,
        "addendum": number,
        "cubes": {
            group: {
                path.parent.name: json.loads(path.read_text())
                for path in (out / group).glob("*/result.json")
            }
            for group in sr.SETS
        },
    }
    if zone:
        row = json.loads((out / "zone/result.json").read_text())
        report["zone"] = row["rows"] if number == 2 else row
    path = out.parent / f"a{number}.json"
    path.write_text(json.dumps(report))
    return str(path)


def _record_checked(
    tmp_path, monkeypatch, drop=(), zone=True, zone_problems=(), uncovered=None
):
    """recordchecked from the command line over every cube but DROP, each checked 10% over main; UNCOVERED maps a
    run (a cube or "zone") to its checked arm's uncovered count."""
    uncovered = uncovered or {}
    out = tmp_path / "out"
    for s, (cubes, _k) in sr.SETS.items():
        for c in cubes:
            if c in drop:
                continue
            (r,) = _results_checked([0.1], uncovered=uncovered.get(c, 0)).values()
            n = sr.sc.size_of(c)
            r.update(set=s, cube=c, size=n, block=n // 2, reproduced=True)
            (out / s / c).mkdir(parents=True)
            (out / s / c / "result.json").write_text(json.dumps({**r, "problems": []}))
    if zone:
        (z,) = _results_checked([0.1], uncovered=uncovered.get("zone", 0)).values()
        (out / "zone").mkdir(parents=True)
        (out / "zone" / "result.json").write_text(
            json.dumps({**z, "problems": list(zone_problems)})
        )
    record = tmp_path / "record.json"
    argv = ["afv_generator_seam_repair.py", "recordchecked", "--out", str(out), "--a2", _prior_report(out, 2, zone),
            "--record", str(record)]  # fmt: skip
    monkeypatch.setattr(sys, "argv", argv)
    sr.main()
    results = {s: {p.parent.name: json.loads(p.read_text()) for p in sorted((out / s).glob("*/result.json"))} for s in sr.SETS}  # fmt: skip
    return json.loads(record.read_text()), results


def test_the_addendum_3_record_holds_the_verdict_both_summaries_and_the_zone(
    tmp_path, monkeypatch
):
    record, results = _record_checked(tmp_path, monkeypatch)
    assert (record["finding"], record["addendum"]) == (140, 3)
    assert record["problems"] == record["missing"] == []
    assert record["uncovered_with_checked_anywhere"] == 0
    assert record["scroll3"] == sr.summary_checked(results["scroll3"])
    assert record["confirm"] == sr.summary_checked(results["confirm"])
    assert (
        record["verdict"]
        == sr.verdict_checked(record["scroll3"], 0)
        == "CHECKED_KEEPS_THE_GAIN"
    )
    assert set(record["zone"]) == {"rows", "uncovered", "check", "seconds"}
    assert record["cubes"] == results
    before = (tmp_path / "record.json").read_bytes()
    with pytest.raises(SystemExit, match="the record is written once"):
        sr.main()
    assert (tmp_path / "record.json").read_bytes() == before


@pytest.mark.parametrize(
    "run", ["zone", sr.SETS["confirm"][0][0], sr.SETS["scroll3"][0][-1]]
)
def test_an_uncovered_fiber_on_any_run_does_not_hold_the_check(
    tmp_path, monkeypatch, run
):
    record, _ = _record_checked(tmp_path, monkeypatch, uncovered={run: 1})
    assert record["uncovered_with_checked_anywhere"] == 1
    assert record["verdict"] == "CHECK_DOES_NOT_HOLD"


def test_the_addendum_3_record_does_not_run_without_the_zone_or_with_its_problems(
    tmp_path, monkeypatch
):
    record, _ = _record_checked(tmp_path / "absent", monkeypatch, zone=False)
    assert record["missing"] == ["zone"] and record["problems"] == []
    assert record["verdict"] == "DOES_NOT_RUN" and record["zone"] is None
    record, _ = _record_checked(
        tmp_path / "wrong", monkeypatch, zone_problems=["main differs"]
    )
    assert record["problems"] == ["zone: main differs"] and record["missing"] == []
    assert record["verdict"] == "DOES_NOT_RUN" and record["scroll3"] is not None


def test_the_addendum_3_record_does_not_run_with_a_confirmation_cube_missing(
    tmp_path, monkeypatch
):
    cube = sr.SETS["confirm"][0][-1]
    record, _ = _record_checked(tmp_path, monkeypatch, drop=(cube,))
    assert record["missing"] == [f"confirm/{cube}"] and record["problems"] == []
    assert record["verdict"] == "DOES_NOT_RUN" and record["scroll3"]["cubes"] == 8


def test_pending_joins_fit_once_and_restore_hook_on_failure(monkeypatch):
    events = []
    _generator_modules(monkeypatch, {"field0": []}, events)
    low, high = np.zeros(3, int), np.full(3, 2)
    blocks = [
        (
            low,
            high,
            low,
            high,
            np.zeros((2, 2, 2), np.uint8),
            lambda: np.zeros((2, 2, 2, 3), np.uint8),
        )
    ]

    def uncovered(*args):
        return [1, 2]

    def trim(root, held, reach, finish, main):
        events.append(("trim", len(held)))
        module._uncovered([], [], 2)
        return None

    module = types.SimpleNamespace(
        Stitcher=sys.modules[f"{GENERATOR}.extend.stitch"].Stitcher,
        _uncovered=uncovered,
        trim_zone=trim,
    )
    main, run = sr.prepare_joins(blocks, module, low, high, _Black())
    assert main == ["cleaned"]
    assert [event[0] for event in events] == ["fit", "add", "clean", "close"]
    assert module._uncovered is uncovered
    written, check = run()
    assert written is main
    assert check == {"kept": False, "rounds": 1, "failed_by_round": [2]}
    assert events[-1] == ("trim", 1)
    assert sum(e[0] == "fit" for e in events) == 1
    assert module._uncovered is uncovered

    def fail(*args):
        raise RuntimeError("trim failed")

    module.trim_zone = fail
    _, run = sr.prepare_joins(blocks, module, low, high, _Black())
    with pytest.raises(RuntimeError, match="trim failed"):
        run()
    assert module._uncovered is uncovered


def test_pending_joins_keep_separate_fits_without_retaining_input_blocks(monkeypatch):
    import weakref

    events = []
    splines = {f"field{i}": [("H", np.array([[0, 0, i], [1, 1, i]]))] for i in (0, 1)}
    _generator_modules(monkeypatch, splines, events)

    def trim(root, held, reach, finish, main):
        assert root.parent.is_dir()
        _, _, _, traces, (origin, _) = held[0]
        assert origin[0] == reach[0][0]
        assert traces is splines[f"field{origin[0]}"]
        return traces

    module = types.SimpleNamespace(
        Stitcher=sys.modules[f"{GENERATOR}.extend.stitch"].Stitcher,
        _uncovered=None,
        trim_zone=trim,
    )
    low = np.zeros(3, int)

    def prepare(i):
        low[0] = i
        field = np.full((2, 2, 2, 3), i, np.uint8)
        blocks = [
            (low, low + 2, low, [2] * 3, np.ones((2, 2, 2), np.uint8), lambda: field)
        ]
        return weakref.ref(field), sr.prepare_joins(
            blocks, module, low, low + 2, _Black()
        )

    first, second = prepare(0), prepare(1)
    low[0] = 99
    for i, (ref, (_, run)) in ((1, second), (0, first)):
        assert ref() is None
        written, check = run()
        assert written is splines[f"field{i}"]
        assert check == {"kept": True, "rounds": 0, "failed_by_round": []}
    assert sum(e[0] == "fit" for e in events) == 2


# --- review of #661: the joins-only trim's spans, edges, lines, record, cube and zone runs and commands ---


def test_a_span_clips_to_the_polyline_and_keeps_the_worst_point_and_far_end_of_every_chunk():
    polyline = np.array([[0.0, 0.0, 0.0], [100.0, 0.0, 0.0], [200.0, 0.0, 0.0]])
    # From past the far end back to the start: the worst point and the far end are in the first of three chunks.
    line = sr.sampled(np.array([[205.0, 3.0, 0.0], [0.0, 1.0, 0.0]]), 0.25)
    assert len(line) // 256 == 3
    worst, lo, hi = sr.span_on(line, polyline)
    assert worst == pytest.approx(np.hypot(5.0, 3.0))
    assert (lo, hi) == (pytest.approx(0.0), pytest.approx(200.0))
    assert sr.span_on(line, polyline[:1]) == (
        pytest.approx(np.hypot(205.0, 3.0)),
        0.0,
        0.0,
    )


def test_a_cover_exactly_at_the_radius_is_found_and_keeps_the_fiber():
    # The cover is exactly 3 voxels away, but its samples fall between main's, just over 3 voxels from them.
    main = [_line(0, 100)]
    assert sr.kept_main(main, [_line(-5.25, 105.25, y=3.0)])["lost"] == 0
    assert sr.kept_main(main, [_line(-5.25, 105.25, y=3.01)])["lost"] == 1


def test_each_main_fiber_belongs_to_its_closest_cover_not_to_one_that_covers_both():
    main = [_line(0, 100), _line(0, 100, y=1.0)]
    other = [_line(0, 100, y=-0.2), _line(0, 100, y=1.2), _line(0, 100, y=2.8)]
    assert sr.kept_main(main, other)["not_kept"] == 0


@pytest.mark.parametrize(
    "first,second,absorbed",
    [
        ((20, 400), (4, 100), 2),  # starts 16 before the other and ends inside it
        ((4, 100), (20, 400), 2),  # the same, listed the other way round
        ((0, 400), (300, 416), 2),  # ends 16 past the other
        ((300, 416), (0, 400), 2),
        ((0, 400), (300, 416.5), 0),  # ends more than 16 past: a join
        ((20, 400), (3.5, 100), 0),
    ],
)
def test_a_fiber_reaching_exactly_apart_past_the_other_is_absorbed_as_trim_zone_has_it(
    first, second, absorbed
):
    # On one 512-voxel cover, a point's arc-length position is its x exactly.
    (a0, a1), (b0, b1) = first, second
    main = [_line(a0, a1), _line(b0, b1, y=0.5)]
    assert sr.kept_main(main, [_line(0, 512)])["absorbed"] == absorbed


def test_the_addendum_4_summary_counts_a_cube_up_only_above_zero_and_the_joins_trims_kept():
    results = _results_joins([0.07] * 7 + [0.0])
    for i, r in enumerate(results.values()):
        r["check"]["joins"]["kept"] = i % 2 == 0
    s = sr.summary_joins(results)
    assert s["up_tol4"] == 7
    assert s["trims_kept_on"] == 4


def _s3_joins(up, median, lost_joins, lost_main=172):
    return {"up_tol4": up, "median_gain_tol4": median, "lost_crossings": {"main": lost_main, "checked": 0, "joins": lost_joins}}  # fmt: skip


def test_the_addendum_4_lines_hold_at_their_registered_bounds():
    # at least 7 of 8, at least +6%, at most main's plus 18; under +3% loses
    assert sr.verdict_joins(_s3_joins(7, 0.06, 190), 0) == "JOINS_KEEPS_THE_GAIN"
    assert sr.verdict_joins(_s3_joins(7, 0.06, 191), 0) == "JOINS_PARTLY"
    assert sr.verdict_joins(_s3_joins(6, 0.03, 100), 0) == "JOINS_PARTLY"
    assert sr.verdict_joins(_s3_joins(6, 0.0299, 100), 0) == "JOINS_LOSES_THE_GAIN"


def _record_joins(
    tmp_path, monkeypatch, drop=(), zone=True, zone_problems=(), absorbed=None
):
    """recordjoins from the command line over every cube but DROP, each joins-only run 7% over main; ABSORBED maps a
    run (a cube or "zone") to the main fibers its joins-only trim absorbed."""
    absorbed = absorbed or {}
    out = tmp_path / "out"
    for s, (cubes, _k) in sr.SETS.items():
        for c in cubes:
            if c in drop:
                continue
            (r,) = _results_joins([0.07], absorbed=absorbed.get(c, 0)).values()
            n = sr.sc.size_of(c)
            r.update(set=s, cube=c, size=n, block=n // 2, reproduced=True)
            (out / s / c).mkdir(parents=True)
            (out / s / c / "result.json").write_text(json.dumps({**r, "problems": []}))
    if zone:
        (z,) = _results_joins([0.07], absorbed=absorbed.get("zone", 0)).values()
        (out / "zone").mkdir(parents=True)
        (out / "zone" / "result.json").write_text(
            json.dumps({**z, "problems": list(zone_problems)})
        )
    record = tmp_path / "record.json"
    argv = [
        "afv_generator_seam_repair.py",
        "recordjoins",
        "--a3",
        _prior_report(out, 3, zone),
        "--out",
        str(out),
        "--record",
        str(record),
    ]
    monkeypatch.setattr(sys, "argv", argv)
    sr.main()
    results = {s: {p.parent.name: json.loads(p.read_text()) for p in sorted((out / s).glob("*/result.json"))} for s in sr.SETS}  # fmt: skip
    return json.loads(record.read_text()), results


def test_the_addendum_4_record_holds_the_verdict_both_summaries_the_zone_and_its_lines(
    tmp_path, monkeypatch
):
    record, results = _record_joins(tmp_path, monkeypatch)
    assert (record["finding"], record["addendum"]) == (140, 4)
    assert record["problems"] == record["missing"] == []
    assert record["not_kept_with_joins_anywhere"] == 0
    assert record["scroll3"] == sr.summary_joins(results["scroll3"])
    assert record["confirm"] == sr.summary_joins(results["confirm"])
    assert (
        record["verdict"]
        == sr.verdict_joins(record["scroll3"], 0)
        == "JOINS_KEEPS_THE_GAIN"
    )
    assert set(record["zone"]) == {"rows", "kept", "check", "seconds"}
    assert (record["lines"]["cover_radius"], record["lines"]["apart"]) == (3.0, 16.0)
    assert record["cubes"] == results
    before = (tmp_path / "record.json").read_bytes()
    with pytest.raises(SystemExit, match="the record is written once"):
        sr.main()
    assert (tmp_path / "record.json").read_bytes() == before


@pytest.mark.parametrize(
    "run", ["zone", sr.SETS["confirm"][0][0], sr.SETS["scroll3"][0][-1]]
)
def test_a_fiber_absorbed_by_the_joins_only_trim_on_any_run_does_not_hold_the_check(
    tmp_path, monkeypatch, run
):
    record, _ = _record_joins(tmp_path, monkeypatch, absorbed={run: 1})
    assert record["not_kept_with_joins_anywhere"] == 1
    assert record["verdict"] == "JOINS_CHECK_DOES_NOT_HOLD"


def test_the_addendum_4_record_does_not_run_without_the_zone_or_with_its_problems(
    tmp_path, monkeypatch
):
    record, _ = _record_joins(tmp_path / "absent", monkeypatch, zone=False)
    assert record["missing"] == ["zone"] and record["problems"] == []
    assert record["verdict"] == "DOES_NOT_RUN" and record["zone"] is None
    record, _ = _record_joins(
        tmp_path / "wrong", monkeypatch, zone_problems=["checked differs"]
    )
    assert record["problems"] == ["zone: checked differs"] and record["missing"] == []
    assert record["verdict"] == "DOES_NOT_RUN" and record["scroll3"] is not None


@pytest.mark.parametrize("s", ["scroll3", "confirm"])
def test_the_addendum_4_record_does_not_run_with_a_cube_missing(
    tmp_path, monkeypatch, s
):
    cube = sr.SETS[s][0][-1]
    record, _ = _record_joins(tmp_path, monkeypatch, drop=(cube,))
    assert record["missing"] == [f"{s}/{cube}"] and record["problems"] == []
    assert record["verdict"] == "DOES_NOT_RUN"
    confirm = len(sr.SETS["confirm"][0])
    if s == "scroll3":
        assert record["scroll3"] is None and record["confirm"]["cubes"] == confirm
    else:
        assert (
            record["scroll3"]["cubes"] == 8
            and record["confirm"]["cubes"] == confirm - 1
        )


def _stand_in_arms(monkeypatch, events, label, recorded, checked_row, identical, row):
    """The three arms of addendum 4 as a stand-in: each block's field is read, addendum 3's rows come back unless
    CHECKED_ROW replaces the checked one, and IDENTICAL says whether each trim's own main stitch matched main."""

    def joins_arms(blocks, checked, joins, reach_low, reach_high, row_of, name):
        assert (checked, joins, name) == ("checked module", "joins module", label)
        events.append(("fields", [int(field().flat[0]) for *_, field in blocks]))
        rows = {
            "main": recorded["main"],
            "checked": checked_row or recorded["checked"],
            "joins": row(3.0),
        }
        kept = {
            a: {"fibers": 1, "lost": 0, "absorbed": 0, "not_kept": 0}
            for a in ("checked", "joins")
        }
        checks = {a: {"kept": True, "main_identical": same} for a, same in zip(("checked", "joins"), identical, strict=True)}  # fmt: skip
        return rows, kept, checks, {"main": 1.0, "checked": 2.0, "joins": 3.0}

    monkeypatch.setattr(sr, "joins_arms", joins_arms)
    monkeypatch.setattr(sr, "load_joins", lambda args: events.append(("gate", args)) or ("checked module", "joins module"))  # fmt: skip


def _joins_cube(
    tmp_path, monkeypatch, events, checked_row=None, identical=(True, True)
):
    """Addendum 4 on a Scroll 1 or 5 cube of eight blocks, each with its own field."""
    cube = sr.SETS["confirm"][0][0]
    _generator_modules(monkeypatch, {}, [])
    recorded = {"main": _arm_row(1.0), "checked": _arm_row(2.0)}
    _stand_in_arms(
        monkeypatch, events, cube, recorded, checked_row, identical, _arm_row
    )
    ct = np.zeros((8, 8, 8), np.uint8)
    monkeypatch.setattr(sr.sc, "cube_image", lambda c: ct)
    monkeypatch.setattr(sr.sc, "ground_truth", lambda c: "truth")
    monkeypatch.setattr(sr.sc, "size_of", lambda c: 8)
    monkeypatch.setattr(sr.ci, "reference_count", lambda group, c: 1)
    origins = [(x, y, z) for x in (0, 4) for y in (0, 4) for z in (0, 4)]
    cli = types.SimpleNamespace(
        BLOCK_MARGIN=0, zone_blocks=lambda *a: [(o, [4] * 3) for o in origins]
    )
    monkeypatch.setattr(sys.modules[GENERATOR], "cli", cli)
    fields = tmp_path / "fields" / cube
    fields.mkdir(parents=True, exist_ok=True)
    for i in range(8):
        np.save(fields / f"prob_real_{i}.npy", np.full((4, 4, 4, 3), i, np.uint8))
    np.savez(fields / "one_main_fibers.npz", points=np.zeros((2, 3)), offsets=np.array([0, 2]), family=np.array([1]))  # fmt: skip
    a3 = tmp_path / "a3.json"
    a3.write_text(
        json.dumps(
            {
                "finding": 140,
                "addendum": 3,
                "cubes": {"confirm": {cube: {"rows": recorded}}},
            }
        )
    )
    files = _files(tmp_path, ("checked", "joins"))
    args = types.SimpleNamespace(set="confirm", cube=cube, fields=tmp_path / "fields", out=tmp_path / "out",
                                 pr=tmp_path / "pr2434", pr1934=tmp_path / "pr1934", checked=files["checked"],
                                 joins=files["joins"], a3=a3)  # fmt: skip
    sr.joins_cube(args)
    return json.loads((args.out / "confirm" / cube / "result.json").read_text()), args


def test_addendum_4_runs_a_cube_after_its_gate_with_each_block_reading_its_own_field(
    tmp_path, monkeypatch
):
    events = []
    out, args = _joins_cube(tmp_path, monkeypatch, events)
    assert events == [("gate", args), ("fields", list(range(8)))]
    assert (out["finding"], out["addendum"], out["set"], out["cube"], out["size"], out["block"]) == (
        140, 4, "confirm", args.cube, 8, 4)  # fmt: skip
    assert out["reproduced"] and out["problems"] == []
    assert out["sha256"] == {"checked_stitch": sr.sha(args.checked), "joins_stitch": sr.sha(args.joins),
                             **sr.PACKAGE_2434_SHA256}  # fmt: skip


@pytest.mark.parametrize(
    "checked_row,identical,problem",
    [
        (_arm_row(2.5), (True, True), "checked does not reproduce addendum 3's row"),
        (None, (False, True), "the checked arm's own main stitch differs from main"),
        (None, (True, False), "the joins arm's own main stitch differs from main"),
    ],
)
def test_addendum_4_reports_a_cube_whose_checked_row_or_own_main_differs(
    tmp_path, monkeypatch, checked_row, identical, problem
):
    out, _ = _joins_cube(tmp_path, monkeypatch, [], checked_row, identical)
    assert out["problems"] == [problem] and not out["reproduced"]


def test_addendum_4_runs_each_cube_once_and_only_in_its_set(tmp_path, monkeypatch):
    events = []
    _, args = _joins_cube(tmp_path, monkeypatch, events)
    result = args.out / "confirm" / args.cube / "result.json"
    before = result.read_bytes()
    with pytest.raises(SystemExit, match="each cube runs once"):
        sr.joins_cube(args)
    assert result.read_bytes() == before and len(events) == 2
    other = sr.SETS["scroll3"][0][0]
    with pytest.raises(SystemExit, match="is not in set confirm"):
        sr.joins_cube(types.SimpleNamespace(**{**vars(args), "cube": other}))
    assert len(events) == 2 and not (args.out / "confirm" / other).exists()


def _zone_joins(tmp_path, monkeypatch, events, missing=(), identity=(), context=None, checked_row=None,
                identical=(True, True)):  # fmt: skip
    """Addendum 4 on finding 107's zone, cut into eight blocks, each with its own field."""
    import afv_generator_default_zone as dz

    _generator_modules(monkeypatch, {}, [])
    recorded = {"main": _zone_row(1.0), "checked": _zone_row(2.0)}
    _stand_in_arms(
        monkeypatch, events, "zone", recorded, checked_row, identical, _zone_row
    )
    monkeypatch.setattr(dz, "read_box", lambda shape: (np.zeros(3, int), shape))
    origins = [np.array([x, y, z]) for x in (0, 2) for y in (0, 2) for z in (0, 2)]
    monkeypatch.setattr(
        dz,
        "block_crops",
        lambda cli, shape: [(o.tolist(), [2] * 3, o, o + 2) for o in origins],
    )
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    np.save(work / "context.npy", np.zeros((4, 4, 4), np.uint8))
    for i in range(8):
        if i not in missing:
            np.save(work / f"prob_block_{i}.npy", np.full((2, 2, 2, 3), i, np.uint8))
    archived = {
        "identity_problems": [],
        "context_sha256": context or dz.file_sha256(work / "context.npy"),
    }
    reference = tmp_path / "reference.json"
    reference.write_text(json.dumps({"result": archived}))
    monkeypatch.setattr(sr.xd, "RECORD_107", reference)
    (work / "result.json").write_text(
        json.dumps({**archived, "identity_problems": list(identity)})
    )
    a3 = tmp_path / "a3.json"
    a3.write_text(
        json.dumps({"finding": 140, "addendum": 3, "zone": {"rows": recorded}})
    )
    files = _files(tmp_path, ("checked", "joins"))
    args = types.SimpleNamespace(out=tmp_path / "out", work=work, pr=tmp_path / "pr2434", pr1934=tmp_path / "pr1934",
                                 checked=files["checked"], joins=files["joins"], a3=a3)  # fmt: skip
    sr.zone_joins(args)
    return json.loads((args.out / "zone" / "result.json").read_text()), args


def test_addendum_4_runs_the_zone_once_after_its_gate_with_each_block_reading_its_own_field(
    tmp_path, monkeypatch
):
    import afv_generator_default_zone as dz

    events = []
    out, args = _zone_joins(tmp_path, monkeypatch, events)
    assert events == [("gate", args), ("fields", list(range(8)))]
    assert (out["finding"], out["addendum"], out["cube"], out["zone"], out["block"]) == (
        140, 4, dz.CUBE, dz.ZONE, dz.BLOCK)  # fmt: skip
    assert out["reproduced"] and out["problems"] == []
    assert out["sha256"] == {"checked_stitch": sr.sha(args.checked), "joins_stitch": sr.sha(args.joins),
                             "context": dz.file_sha256(args.work / "context.npy"), **sr.PACKAGE_2434_SHA256}  # fmt: skip
    result = args.out / "zone" / "result.json"
    before = result.read_bytes()
    with pytest.raises(SystemExit, match="the zone runs once"):
        sr.zone_joins(args)
    assert result.read_bytes() == before and len(events) == 2


@pytest.mark.parametrize(
    "gate,message",
    [
        ({"missing": (7,)}, r"gate failed: fields missing \[7\]"),
        ({"identity": ("a different scan",)}, r"identity \['a different scan'\]"),
        ({"context": "0" * 64}, "the scan is not finding 107's"),
    ],
)
def test_addendum_4_on_the_zone_runs_only_on_finding_107s_fields_and_scan(
    tmp_path, monkeypatch, gate, message
):
    with pytest.raises(SystemExit, match=message):
        _zone_joins(tmp_path, monkeypatch, [], **gate)
    assert not (tmp_path / "out" / "zone" / "result.json").exists()


@pytest.mark.parametrize(
    "checked_row,identical,problem",
    [
        (
            _zone_row(2.5),
            (True, True),
            "checked does not reproduce addendum 3's zone row",
        ),
        (None, (True, False), "the joins arm's own main stitch differs from main"),
    ],
)
def test_addendum_4_reports_a_zone_whose_checked_row_or_own_main_differs(
    tmp_path, monkeypatch, checked_row, identical, problem
):
    out, _ = _zone_joins(
        tmp_path, monkeypatch, [], checked_row=checked_row, identical=identical
    )
    assert out["problems"] == [problem] and not out["reproduced"]


def test_the_addendum_4_arms_measure_each_trim_against_main_and_check_its_own_main_stitch(
    monkeypatch,
):
    _generator_modules(monkeypatch, {}, [])
    main = [{"points": [[0.0, 0.0, 0.0], [100.0, 0.0, 0.0]], "family": 0},
            {"points": [[0.0, 50.0, 0.0], [100.0, 50.0, 0.0]], "family": 1}]  # fmt: skip
    monkeypatch.setattr(
        sr.xd, "stitch_blocks", lambda blocks, trim, low, high, black, catalogue: main
    )

    def arm(written, inner):
        def stitch(blocks, mod, low, high, black):
            seconds = {"fit_stitch_and_write": 1.0, "trim_zone": 2.0, "total": 5.0}
            return (
                inner,
                written,
                {"kept": True, "rounds": 1, "failed_by_round": [0], "seconds": seconds},
            )

        return stitch

    # The checked trim drops main's second fiber; the joins-only trim keeps both, but its own main stitch differs.
    monkeypatch.setattr(sr, "stitch_checked", arm(main[:1], main))
    monkeypatch.setattr(sr, "stitch_joins", arm(main, main[::-1]))
    rows, kept, checks, seconds = sr.joins_arms(
        [],
        "checked",
        "joins",
        np.zeros(3, int),
        np.full(3, 8),
        lambda fibers, families: families,
        "cube",
    )
    assert rows == {"main": [0, 1], "checked": [0], "joins": [0, 1]}
    assert (kept["checked"]["lost"], kept["joins"]["lost"]) == (1, 0)
    assert (checks["checked"]["main_identical"], checks["joins"]["main_identical"]) == (
        True,
        False,
    )
    assert (seconds["checked"], seconds["joins"]) == (5.0, 5.0)


@pytest.mark.parametrize(
    "cmd,own",
    [("joins", ["confirm", "a-cube", "--fields", "f"]), ("zonejoins", ["--work", "w"])],
)
def test_the_addendum_4_commands_take_the_gated_arguments(monkeypatch, cmd, own):
    called = []
    monkeypatch.setattr(sr, "joins_cube", lambda a: called.append(("joins", a)))
    monkeypatch.setattr(sr, "zone_joins", lambda a: called.append(("zonejoins", a)))
    gated = [
        "--out",
        "o",
        "--pr",
        "p",
        "--pr1934",
        "q",
        "--checked",
        "c",
        "--joins",
        "j",
        "--a3",
        "x",
    ]
    monkeypatch.setattr(
        sys, "argv", ["afv_generator_seam_repair.py", cmd, *own, *gated]
    )
    sr.main()
    ((name, a),) = called
    assert name == cmd
    assert (a.out, a.pr, a.pr1934, a.checked, a.joins, a.a3) == tuple(
        Path(p) for p in "opqcjx"
    )


def test_ranked_joins_releases_decided_fits_before_the_next_job(monkeypatch):
    import itertools
    import weakref

    scores = {0: 0.2, 1: 0.1, 2: 0.7, 3: 0.2, 4: 0.7}
    ranked = sorted(scores, key=lambda job: (-scores[job], job))
    monkeypatch.setattr(
        sr.bs, "duplicated_share", lambda paths, families: scores[families[0]]
    )

    def check_order(order, count):
        live = weakref.WeakSet()
        prepared = []
        trimmed = []

        def prepare(job):
            seen = len(prepared)
            undecided = min(seen, len(order) - seen, count, len(order) - count)
            assert len(live) == undecided
            prepared.append(job)
            paths = [{"points": [[job, 0, 0]], "family": job}]

            def trim():
                trimmed.append(job)
                return paths if job == 2 else [], {"kept": job != 2}

            live.add(trim)
            return paths, trim

        outputs, measured = sr.ranked_joins(order, prepare, count=count)
        assert not live
        assert prepared == list(order)
        assert measured == scores
        assert sorted(trimmed) == sorted(ranked[:count])
        for job in order:
            before, after, check = outputs[job]
            assert before[0]["family"] == job
            if job in trimmed:
                assert check == {"kept": job != 2}
                assert after == (before if job == 2 else [])
            else:
                assert after is before and check is None

    for order in itertools.permutations(scores):
        for count in range(len(order) + 1):
            check_order(order, count)


@pytest.mark.parametrize("order,count", [([0, 0], 1), ([0], -1), ([0], 2), ([0], True)])
def test_ranked_joins_rejects_invalid_batch_before_fitting(order, count):
    with pytest.raises(ValueError):
        sr.ranked_joins(order, lambda _: pytest.fail("unexpected fit"), count=count)


def test_ranked_refits_follow_replay(monkeypatch):
    """All Scroll 3 arrival orders, using archived shares and synthetic paths."""
    import weakref
    from collections import Counter
    from itertools import permutations

    from repro.fibers import seam_cost

    cubes = seam_cost._ranked(dict(seam_cost._checked_groups())["3, 512³"])
    shares = [c["rows"]["main"]["duplicated_share"] for c in cubes]
    jobs = [c["cube"] for c in cubes]
    ranks = {job: i for i, job in enumerate(jobs)}
    monkeypatch.setattr(
        sr.bs, "duplicated_share", lambda paths, families: shares[int(paths[0][0, 0])]
    )
    live = weakref.WeakSet()
    peak = Counter()
    counts = {limit: Counter() for limit in (None, 2, 3)}

    def run(order, limit):
        prepared, trimmed = [], []
        cap = 4 if limit is None else limit

        def prepare(job):
            assert len(live) <= cap
            prepared.append(job)
            i = ranks[job]
            paths = [{"family": i % 2, "points": [[i, 0, 0], [i, 1, 0]]}]

            def trim():
                trimmed.append(job)
                return (paths if i == 3 else paths + paths), {"kept": i != 3}

            live.add(trim)
            assert len(live) <= cap + 1
            peak[cap] = max(peak[cap], len(live))
            return paths, trim

        kwargs = {} if limit is None else {"fit_slots": limit}
        result, scores = sr.ranked_joins(order, prepare, count=4, **kwargs)
        assert not live
        assert prepared[:8] == list(order)
        assert sorted(trimmed) == sorted(jobs[:4])
        refits = tuple(sorted(ranks[job] for job in prepared[8:]))
        if limit is None:
            assert not refits
        else:
            assert refits == seam_cost._refits(
                tuple(ranks[job] for job in order), limit
            )
        counts[limit][len(refits)] += 1
        return result, scores

    for order in permutations(jobs):
        control = run(order, None)
        for limit in (2, 3):
            assert run(order, limit) == control
    print("Peak live fits including active:", dict(peak))
    for limit, histogram in counts.items():
        print("Slots", limit, "orders by refits", dict(sorted(histogram.items())))
    assert peak == {4: 5, 2: 3, 3: 4}
    assert counts == {
        None: {0: 40320},
        2: {0: 30528, 1: 9216, 2: 576},
        3: {0: 39744, 1: 576},
    }


@pytest.mark.parametrize("change", ["family", "coordinate", "order", "count"])
def test_ranked_refit_refuses_changed_paths(monkeypatch, change):
    monkeypatch.setattr(sr.bs, "duplicated_share", lambda *args: 0.5)
    prepared = []

    def prepare(job):
        paths = [{"family": 0, "points": [[0, i, 0], [1, i, 0]]} for i in range(2)]
        if job in prepared:
            if change == "family":
                paths[0]["family"] = 1
            elif change == "coordinate":
                paths[0]["points"][0][0] = 0.001
            elif change == "order":
                paths.reverse()
            else:
                paths.pop()
        prepared.append(job)
        return paths, lambda: pytest.fail("changed fit reached trim")

    with pytest.raises(ValueError, match="changed untrimmed"):
        sr.ranked_joins(["a", "b"], prepare, count=1, fit_slots=0)
    assert prepared == ["a", "b", "a"]


@pytest.mark.parametrize("limit", [-1, True, 1.5])
def test_ranked_refit_invalid_limit(limit):
    with pytest.raises(ValueError, match="fit_slots"):
        sr.ranked_joins(
            [1], lambda _: pytest.fail("unexpected fit"), count=1, fit_slots=limit
        )


def test_ranked_refit_zero_slots_keeps_original_paths_on_rejection():
    prepared, trimmed = [], []
    originals = {}

    def prepare(job):
        prepared.append(job)
        paths = [
            {"family": 0, "points": np.array([[0, y, 0], [1, y, 0]])}
            for y in (0, 3 if job == "c" else 1)
        ]
        originals.setdefault(job, paths)

        def trim():
            trimmed.append(job)
            return (paths if job == "b" else paths[:1]), {"kept": job != "b"}

        return paths, trim

    outputs, scores = sr.ranked_joins("bac", prepare, count=2, fit_slots=0)
    assert scores == {"a": 1.0, "b": 1.0, "c": 0.0}
    assert prepared == ["b", "a", "c", "b"]
    assert trimmed == ["a", "b"]
    assert len(outputs["a"][1]) == 1
    assert outputs["b"][0] is outputs["b"][1] is originals["b"]
    assert outputs["b"][2] == {"kept": False}
    assert outputs["c"][2] is None


def test_ranked_refit_rejects_reused_buffer(monkeypatch):
    monkeypatch.setattr(sr.bs, "duplicated_share", lambda *args: 0.5)
    points = np.zeros((2, 3))
    points[1, 0] = 1

    def prepare(job):
        if job == "a":
            points[:, 1] += 1
        paths = [{"family": 0, "points": points if job == "a" else points.copy()}]
        return paths, lambda: pytest.fail("overwritten reference reached trim")

    with pytest.raises(ValueError, match="changed untrimmed"):
        sr.ranked_joins("ab", prepare, count=1, fit_slots=0)


@pytest.mark.parametrize(
    "change",
    [
        "none",
        "point",
        "family",
        "order",
        "core",
        "reach",
        "origin",
        "mask_origin",
        "any_zero",
        "all_zero",
        "mask_shape",
    ],
)
def test_ranked_refit_checks_hidden_fit(monkeypatch, change):
    # Cleanup removes both short traces. The trim still receives them.
    splines = {}
    events = []
    _generator_modules(monkeypatch, splines, events)
    monkeypatch.setattr(sys.modules[f"{GENERATOR}.cleanup"], "clean", lambda *a: [])
    trimmed = []

    def trim(root, held, reach, finish, main):
        trimmed.append(len(held[0][3]))
        return None

    module = types.SimpleNamespace(
        Stitcher=sys.modules[f"{GENERATOR}.extend.stitch"].Stitcher,
        _uncovered=None,
        trim_zone=trim,
    )
    calls = []

    def prepare(job):
        refit = job in calls
        calls.append(job)
        low = np.zeros(3, int)
        core, reach = low.copy(), low + 2
        points = np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]])
        traces = [("V", points), ("H", points + 0.25)]
        black = _Black()
        if refit:
            if change == "point":
                points[0, 0] += 0.001
            elif change == "family":
                traces[0] = ("H", points)
            elif change == "order":
                traces.reverse()
            elif change == "core":
                core[0] += 1
            elif change == "reach":
                reach[1] += 1
            elif change == "origin":
                low[2] += 1
            elif change == "mask_origin":
                black.low[2] += 4
            elif change == "any_zero":
                black.any_zero[0, 0, 1] = True
            elif change == "all_zero":
                black.all_zero[0, 0, 0] = True
            elif change == "mask_shape":
                black.any_zero = black.any_zero.reshape(1, 2, 1)
                black.all_zero = black.all_zero.reshape(1, 2, 1)
        splines["field0"] = traces
        ct = np.ones((2, 2, 2), np.uint8)
        block = (
            low,
            low + 2,
            core,
            [2] * 3,
            ct,
            lambda: np.zeros((2, 2, 2, 3), np.uint8),
        )
        return sr.prepare_joins([block], module, np.zeros(3, int), reach, black)

    if change == "none":
        outputs, scores = sr.ranked_joins("ab", prepare, count=1, fit_slots=0)
        assert scores == {"a": 0, "b": 0}
        assert outputs["a"][2]["kept"] is False
        assert trimmed == [2]
    else:
        with pytest.raises(ValueError, match="changed fitted"):
            sr.ranked_joins("ab", prepare, count=1, fit_slots=0)
        assert not trimmed
    assert calls == ["a", "b", "a"]


@pytest.mark.parametrize("slots", [None, 0])
def test_ranked_refit_hashes_only_evictions_and_their_refits(monkeypatch, slots):
    # Equal scores with lower IDs first. Both winners arrive before the loser.
    # The first is guaranteed at arrival two and the second at arrival three.
    hashed, prepared, trimmed = [], [], []
    digest = sr._DeferredTrim.fit_digest

    def record(fit):
        hashed.append(fit.held[0][3][0][1][0, 0])
        return digest(fit)

    monkeypatch.setattr(sr._DeferredTrim, "fit_digest", record)

    def prepare(job):
        prepared.append(job)
        bounds = (np.zeros(3, int), np.ones(3, int))
        points = np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]])
        points[0, 0] = "abc".index(job) / 4
        block = ("block-0", [0] * 3, [1] * 3, [("V", points)], bounds)

        def trim():
            trimmed.append(job)
            return [], {"kept": False}

        return [], sr._DeferredTrim(trim, [block], bounds, _Black())

    sr.ranked_joins("abc", prepare, count=2, fit_slots=slots)
    assert trimmed == ["a", "b"]
    if slots is None:
        assert prepared == list("abc")
        assert not hashed
    else:
        assert prepared == list("abcab")
        assert hashed == [0, 0.25, 0, 0.25]


@pytest.mark.parametrize("slots", [0, 1])
def test_ranked_refit_rejects_delayed_overwrite(slots):
    # a and b score 1, c and d score 2/3. Preparing a changes b's
    # share to zero after eviction with zero slots, or before it with one.
    points = np.array([[0.0, 1.0, 0.0], [1.0, 1.0, 0.0]])
    prepared, trimmed = [], []

    def prepare(job):
        prepared.append(job)
        if job == "a":
            points[:, 1] = 4
        paths = [
            {"family": 0, "points": [[0, 0, 0], [1, 0, 0]]},
            {"family": 0, "points": points if job == "b" else [[0, 1, 0], [1, 1, 0]]},
        ]
        if job in "cd":
            paths.append({"family": 0, "points": [[0, 4, 0], [1, 4, 0]]})

        def trim():
            trimmed.append(job)
            return paths, {"kept": False}

        return paths, trim

    with pytest.raises(ValueError, match="changed untrimmed paths on refit of 'b'"):
        sr.ranked_joins("bacd", prepare, count=2, fit_slots=slots)
    assert prepared.count("b") == 1
    assert "b" not in trimmed


@pytest.mark.parametrize("slots", [None, 1, 2])
def test_ranked_sufficient_slots_need_no_path_hash(monkeypatch, slots):
    monkeypatch.setattr(sr, "digest", lambda _: pytest.fail("unexpected path hash"))
    monkeypatch.setattr(sr.bs, "duplicated_share", lambda *args: 0.5)
    outputs, _ = sr.ranked_joins(
        "bac", lambda _: ([], lambda: ([], {"kept": False})), count=2, fit_slots=slots
    )
    assert outputs["c"][2] is None


# --- review of #1305: slots that cover the trims need no path hash ---


@pytest.mark.parametrize("slots", [1, 2])
def test_ranked_slots_covering_fewer_trims_need_no_path_hash(monkeypatch, slots):
    # One trim among four jobs: one pending fit is enough, so nothing is refitted.
    monkeypatch.setattr(sr, "digest", lambda _: pytest.fail("unexpected path hash"))
    monkeypatch.setattr(sr.bs, "duplicated_share", lambda *args: 0.5)
    outputs, _ = sr.ranked_joins(
        "bacd", lambda _: ([], lambda: ([], {"kept": False})), count=1, fit_slots=slots
    )
    assert [job for job in "abcd" if outputs[job][2] is not None] == ["a"]


@pytest.mark.parametrize("victim,when", [("b", "c"), ("a", "c"), ("a", "d")])
def test_ranked_joins_rejects_changed_paths_without_a_refit(victim, when):
    # a wins at c. b is evicted at arrival and skipped. c wins at d.
    # Reusing the second path changes the victim's share between zero and one.
    shared = np.array([[0.0, 1.0, 0.0], [1.0, 1.0, 0.0]])
    if victim == "b":
        shared[:, 1] = 4
    trimmed = []

    def prepare(job):
        if job == when:
            shared[:, 1] = 1 if victim == "b" else 4
        y = 4 if job == "b" else 1
        paths = [
            {"family": 0, "points": [[0, 0, 0], [1, 0, 0]]},
            {
                "family": 0,
                "points": shared if job == victim else [[0, y, 0], [1, y, 0]],
            },
        ]
        if job in "cd":
            paths.append({"family": 0, "points": [[0, 4, 0], [1, 4, 0]]})

        def trim():
            trimmed.append(job)
            return paths, {"kept": False}

        return paths, trim

    with pytest.raises(ValueError, match=f"changed ranked paths for '{victim}'"):
        sr.ranked_joins("abcd", prepare, count=2, fit_slots=1)
    if victim == "a" and when == "c":
        assert not trimmed
    else:
        assert trimmed == ["a", "c"]
