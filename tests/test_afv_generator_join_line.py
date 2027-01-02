"""Finding 140's addendum 10: the join line's reproduction gate, its registered verdict, its pinned file, and the
pair sweep's scan and placements."""

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"scripts/{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


line = _load("afv_generator_join_line")
pairs = _load("afv_generator_join_line_pairs")
REG = " ".join(
    (ROOT / "docs/preregistration/2026-11-27_afv_generator_seam_repair.md")
    .read_text()
    .split()
)
GEN = Path("/home/jon/openclaw-workspace/Neo-VM/spiral_out/afv_gen")


def test_the_registered_line_and_commit_are_the_scripts():
    assert "## Addendum 10 (2026-12-06" in REG
    assert f"`{line.LINE_COMMIT}`" in REG and line.LINE_STITCH_SHA256[:8] in REG
    assert line.JOIN_MEDIAN == 0.8 and "`JOIN_MEDIAN` from 1 voxel to 0.8" in REG
    assert (
        pairs.LINE_COMMIT == line.LINE_COMMIT
        and pairs.LINE_STITCH_SHA256 == line.LINE_STITCH_SHA256
    )
    assert (
        pairs.PAIR_LINE == 1.0 and pairs.WINDOW == 24.0 and pairs.MEDIANS == (0.8, 1.0)
    )


def test_the_line_keeps_the_gain_on_seven_of_eight_within_half_a_point_of_the_gate():
    s3 = {"up_tol4": 7, "median_gain_tol4": 0.036, "gate_median_gain_tol4": 0.0401,
          "lost_crossings": {"main": 172, "gate": 155, "line": 190}}  # fmt: skip
    assert line.verdict(s3, 0) == "LINE_KEEPS_THE_GAIN"
    assert line.verdict(dict(s3, median_gain_tol4=0.0350), 0) == "LINE_COSTS_THE_GAIN"
    assert line.verdict(dict(s3, up_tol4=6), 0) == "LINE_COSTS_THE_GAIN"
    assert (
        line.verdict(
            dict(s3, lost_crossings={"main": 172, "gate": 155, "line": 191}), 0
        )
        == "LINE_COSTS_THE_GAIN"
    )
    assert line.verdict(s3, 1) == "LINE_CHECK_DOES_NOT_HOLD"


def test_main_must_reproduce_addendum_9s_row_switches_and_all():
    rows = {
        "main": {"written": 1, "switches": 3},
        "line": {"written": 2, "switches": 3},
    }
    ok = {"line": {"main_identical": True}}
    assert line.gated_problems(rows, ok, {"written": 1, "switches": 3}) == []
    assert line.gated_problems(rows, ok, {"written": 1, "switches": 4}) == [
        "main does not reproduce addendum 9's row"
    ]
    assert line.gated_problems(
        rows, {"line": {"main_identical": False}}, {"written": 1, "switches": 3}
    ) == ["the line arm's own main stitch differs from main"]


def _row(tol4, lost, merges=1, switches=0, extra=0):
    return {"tol4": {"erl_merge_penalized": tol4}, "tol2": {"erl_merge_penalized": tol4, "merges": merges},
            "crossings": {"lost": lost}, "switches": switches, "extra": extra}  # fmt: skip


def test_the_summary_compares_the_line_with_addendum_9s_gate_rows():
    results = {
        "c1": {"rows": {"main": _row(100, 10), "line": _row(104, 9)}, "kept": {"line": {"lost": 0, "absorbed": 0, "copies": 2}},
               "checks": {"line": {"restored_by_stitch": [2, 0]}}, "seconds": {"main": 10, "line": 16}},
        "c2": {"rows": {"main": _row(100, 10), "line": _row(102, 10, switches=1)},
               "kept": {"line": {"lost": 0, "absorbed": 0, "copies": 1}},
               "checks": {"line": {"restored_by_stitch": [0]}}, "seconds": {"main": 10, "line": 20}},
    }  # fmt: skip
    a9 = {
        "c1": {"rows": {"gate": _row(104, 9, switches=5)}},
        "c2": {"rows": {"gate": _row(103, 10)}},
    }
    s = line.summary(results, a9)
    assert s["up_tol4"] == 2
    assert s["same_as_gate"] == 0 and s["same_as_gate_cubes"] == []
    # Only the switch count differs on c1. Matching it restores exact equality.
    a9["c1"]["rows"]["gate"]["switches"] = 0
    matched = line.summary(results, a9)
    assert matched["same_as_gate"] == 1 and matched["same_as_gate_cubes"] == ["c1"]
    assert s["median_gain_tol4"] == pytest.approx(0.03) and s[
        "gate_median_gain_tol4"
    ] == pytest.approx(0.035)
    assert s["lost_crossings"] == {"main": 20, "gate": 19, "line": 19}
    assert s["switches"] == {"main": 0, "gate": 5, "line": 1}
    assert (
        s["restored"] == 2
        and s["cubes_with_restored"] == 1
        and s["line_over_main_seconds_median"] == 1.8
    )


@pytest.mark.skipif(
    not (GEN / "join_identity_pins/stitch_b8b66c13d.py").exists(),
    reason="the local pinned files",
)
def test_the_patch_turns_the_gate_file_into_the_line(tmp_path):
    import subprocess

    target = tmp_path / "vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py"
    target.parent.mkdir(parents=True)
    target.write_bytes((GEN / "join_identity_pins/stitch_b8b66c13d.py").read_bytes())
    gate = _load("afv_generator_join_identity_gate")
    assert line.sr.sha(target) == gate.GATE_STITCH_SHA256
    text = (
        ROOT / f"repro/fibers/villa_fiber_generator_join_line_{line.LINE_COMMIT}.patch"
    ).read_text()
    (section,) = [s for s in text.split("diff --git ")
                  if s.startswith("a/vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py")]  # fmt: skip
    (tmp_path / "stitch.patch").write_text("diff --git " + section)
    subprocess.run(
        ["patch", "-p1", "-s", "-i", str(tmp_path / "stitch.patch")],
        cwd=tmp_path,
        check=True,
    )
    assert line.sr.sha(target) == line.LINE_STITCH_SHA256
    code = [
        s
        for s in section.splitlines()
        if s[:1] in "+-" and not s.startswith(("+++", "---", "+#", "-#"))
    ]
    assert code == ["-JOIN_MEDIAN = 1.", "+JOIN_MEDIAN = .8"]


def _skeleton(fibers):
    """A ScrollGT-style skeleton of polylines (ZYX node arrays), one fiber each."""
    coords: list[np.ndarray] = []
    edges: list[np.ndarray] = []
    fo, eo = [0], [0]
    for nodes in fibers:
        base = sum(len(c) for c in coords)
        coords.append(nodes)
        edges.append(np.c_[np.arange(len(nodes) - 1), np.arange(1, len(nodes))] + base)
        fo.append(fo[-1] + len(nodes))
        eo.append(eo[-1] + len(nodes) - 1)
    return {"coords": np.concatenate(coords), "edges": np.concatenate(edges), "fiber_offsets": np.array(fo),
            "edge_offsets": np.array(eo), "fiber_ids": np.arange(10, 10 + len(fibers))}  # fmt: skip


def _straight(y, x0=0.0, x1=200.0, z=100.0):
    xs = np.arange(x0, x1 + 1, 4.0)
    return np.stack([np.full_like(xs, z), np.full_like(xs, y), xs], axis=1)


def test_the_scan_finds_the_closest_24_voxel_stretch_of_each_pair():
    near = _straight(50.0) + np.where(
        np.arange(51)[:, None] < 25, [0, 0.6, 0], [0, 3.0, 0]
    )
    found = {
        tuple(p["pair"]): p
        for p in pairs.scan(_skeleton([_straight(50.0), near, _straight(80.0)]))
    }
    assert set(found) == {(10, 11)}
    assert found[(10, 11)]["closest"] == pytest.approx(0.6, abs=0.05)
    assert all(len(r) > 48 for r in found[(10, 11)]["runs"])


def test_a_branched_fiber_gives_a_chain_per_branch():
    d = _skeleton([_straight(50.0, 0, 100)])
    d["coords"] = np.concatenate(
        [d["coords"], [[100.0, 60.0, 52.0], [100.0, 70.0, 52.0]]]
    )
    d["edges"] = np.concatenate([d["edges"], [[13, 26], [26, 27]]])
    d["fiber_offsets"], d["edge_offsets"] = np.array([0, 28]), np.array([0, 27])
    (cs,) = pairs.chains(d).values()
    assert sorted(len(c) for c in cs) == [3, 13, 14]


def test_each_placement_puts_the_seam_on_the_border_with_both_roles_and_bends():
    a = pairs.fitted(_straight(50.0, 0, 300))
    b = pairs.fitted(_straight(50.7, 0, 300))
    seen = list(pairs.placements(a, b))
    assert {(r, bend) for _s, r, bend, *_ in seen} == {
        ("a|b", 1.6),
        ("a|b", -1.6),
        ("b|a", 1.6),
        ("b|a", -1.6),
    }
    for _seam, _r, _b, ca, cb, (p0, p1) in seen:
        assert p0[:, 2].max() <= 543 and p1[:, 2].min() >= 480
        assert np.allclose(
            np.r_[ca[:, :2], cb[:, :2]].min(0) + np.r_[ca[:, :2], cb[:, :2]].max(0),
            [320, 160],
        )


def test_a_path_follows_the_chain_nearer_each_end():
    a, b = _straight(50.0, 0, 100), _straight(60.0, 0, 100)
    path = np.stack(
        [
            np.arange(0, 101.0),
            np.r_[np.full(50, 50.2), np.full(51, 59.8)],
            np.full(101, 100.0),
        ],
        axis=1,
    )
    assert pairs.follows(path, a, b) == ("a", "b")
    assert pairs.follows(path[:40], a, b) == ("a", "a")


VILLA = Path(
    "/home/jon/openclaw-workspace/Neo-VM/projects/villa-wt-join-identity/vesuvius"
)


@pytest.mark.skipif(
    not (VILLA / "src/vesuvius/fiber_spline_generator/extend/stitch.py").exists()
    or pairs.sha(VILLA / "src/vesuvius/fiber_spline_generator/extend/stitch.py")
    != pairs.LINE_STITCH_SHA256,
    reason="the owner's villa checkout at a3ada154c",
)
def test_the_sweep_stitches_every_placement_of_a_pair_in_villas_package(tmp_path):
    # In a subprocess: villa's package must not enter this session's modules.
    import subprocess
    import sys

    code = f"""
import importlib.util, json, sys
from pathlib import Path
import numpy as np
spec = importlib.util.spec_from_file_location("p", {str(ROOT / "scripts/afv_generator_join_line_pairs.py")!r})
p = importlib.util.module_from_spec(spec); spec.loader.exec_module(p)
held, ts, stitch = p.villa_modules(Path({str(VILLA)!r}))
xs = np.arange(0.0, 301.0, 4.0)
line = lambda y: np.stack([np.full_like(xs, 100.0), np.full_like(xs, y), xs], axis=1)
r = p.sweep(ts, stitch, p.fitted(line(50.0)), p.fitted(line(53.0)), Path({str(tmp_path)!r}))
print(json.dumps({{k: r[k] for k in ("placements", "main_joins", "spliced")}}))
"""
    out = subprocess.run(
        [sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True
    ).stdout
    r = json.loads(out.strip().splitlines()[-1])
    # Two parallel traces 3 voxels apart, past the catalogue's 1.5: never joined, by main or by the trim.
    assert (
        r["placements"] > 4
        and r["main_joins"] == 0
        and r["spliced"] == {"0.8": 0, "1.0": 0}
    )


def test_duplicate_bounds_count_each_path_origin():
    # Two copies and a distant path with a fractional unsampled tail.
    a = np.array([[0, 0, 0], [10.2, 0, 0]])
    fibers = [a, a.copy(), a + [0, 5, 0]]
    length = sum(line.bs.dense(f)[1][-1] for f in fibers)
    share = line.bs.duplicated_share(fibers, [0, 0, 0])
    row = {"written": 3, "length": float(length), "duplicated_share": round(share, 4)}
    assert line.duplicate_sample_bounds(row) == (63, 42, 42)


def test_duplicate_bounds_allow_rounding_ties_and_empty_exports():
    row = {"written": 2, "length": 9999, "duplicated_share": 0.5}
    assert line.duplicate_sample_bounds(row) == (20000, 9999, 10001)
    assert line.duplicate_sample_bounds(dict(row, duplicated_share=1)) == (
        20000,
        19999,
        20000,
    )
    empty = {"written": 0, "length": 0, "duplicated_share": 0}
    assert line.duplicate_sample_bounds(empty) == (0, 0, 0)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("written", True),
        ("written", 1),
        ("length", float("inf")),
        ("length", -1),
        ("duplicated_share", False),
        ("duplicated_share", None),
        ("duplicated_share", 0.33333),
        ("duplicated_share", 0.3333),
        ("duplicated_share", 0.1),  # One hit cannot be reciprocal.
    ],
)
def test_duplicate_bounds_reject_invalid_or_impossible_rows(key, value):
    row = {"written": 2, "length": 4, "duplicated_share": 0.5}
    with pytest.raises(ValueError):
        line.duplicate_sample_bounds({**row, key: value})


def test_erl_rounding_requires_one_shared_coverage():
    score = {
        "erl": 100.01,
        "erl_covered": 200,
        "erl_merge_penalized": 50,
        "erl_merge_penalized_covered": 100,
        "coverage": 0.5,
    }
    assert line._consistent_erl(score)
    # Each pair permits displayed coverage 0.5000, on opposite sides of 0.5.
    assert not line._consistent_erl(dict(score, erl_merge_penalized=49.99))


def test_erl_penalty_cannot_increase_either_score():
    score = {
        "erl": 0,
        "erl_covered": 100,
        "erl_merge_penalized": 0,
        "erl_merge_penalized_covered": 99,
        "coverage": 0,
    }
    # A tiny nonzero coverage may round to zero.
    assert line._consistent_erl(score)
    assert not line._consistent_erl(dict(score, erl_merge_penalized_covered=101))
    assert not line._consistent_erl(
        dict(score, coverage=1.0001, erl=100, erl_merge_penalized=99)
    )


@pytest.mark.parametrize("value", [True, None, -1, float("nan"), float("inf")])
def test_erl_rejects_invalid_components(value):
    score = {
        "erl": 0,
        "erl_covered": 0,
        "erl_merge_penalized": 0,
        "erl_merge_penalized_covered": 0,
        "coverage": 0,
    }
    assert line._consistent_erl(score)
    for field in score:
        assert not line._consistent_erl({**score, field: value})


def test_run_counts_respect_merge_penalty_and_distinct_hand_traces():
    score = {
        "splits": 2,
        "merges": 0,
        "merged_instances": 0,
        "n_gt_fibers": 3,
        "n_pred_instances": 1,
        "coverage": 1,
        "erl": 1,
        "erl_covered": 1,
        "erl_merge_penalized": 1,
        "erl_merge_penalized_covered": 1,
    }
    assert line._consistent_counts(score)
    assert not line._consistent_counts({**score, "erl_merge_penalized": 0})
    assert not line._consistent_counts({**score, "n_pred_instances": 0})
    # The only prediction spans all three traces. It contributes two
    # merges, and every run is excluded from the penalized score.
    score.update(merged_instances=1, merges=2)
    assert not line._consistent_counts(score)
    score.update(erl_merge_penalized=0, erl_merge_penalized_covered=0)
    assert line._consistent_counts(score)
    assert not line._consistent_counts({**score, "merges": 3})


@pytest.fixture
def saved_run(tmp_path):
    """Reconstruct the input directories in scratch space from the published rows."""
    from argparse import Namespace

    reports = ROOT / "reports"
    saved = json.loads((reports / "afv_generator_join_line.json").read_text())
    zone = json.loads((reports / "afv_generator_default_zone.json").read_text())[
        "result"
    ]
    for group, cubes in saved["cubes"].items():
        for name, row in cubes.items():
            folder = tmp_path / group / name
            folder.mkdir(parents=True)
            (folder / "result.json").write_text(json.dumps(row))
    (tmp_path / "zone").mkdir()
    row = {key: saved["zone"][key] for key in ("rows", "kept", "checks", "seconds")}
    row.update(
        finding=140,
        addendum=10,
        cube=zone["cube"],
        reproduced=True,
        problems=[],
        sha256={**saved["sha256"], "context": zone["context_sha256"]},
    )
    (tmp_path / "zone/result.json").write_text(json.dumps(row))
    return Namespace(
        out=tmp_path,
        record=tmp_path / "record.json",
        a9=reports / "afv_generator_join_identity_gate.json",
    )


def test_record_preserves_published_join_line_results(saved_run):
    line.record(saved_run)
    assert json.loads(saved_run.record.read_text()) == json.loads(
        (ROOT / "reports/afv_generator_join_line.json").read_text()
    )


@pytest.mark.parametrize(
    ("group", "keys", "value"),
    [
        ("scroll3", ("rows", "line", "crossings", "lost"), -1),
        ("scroll3", ("rows", "line", "crossings", "lost"), 9999),
        ("confirm", ("rows", "line", "crossings", "whole"), 9999),
        ("confirm", ("rows", "line", "crossings"), {}),
        ("confirm", ("rows", "line", "crossings"), None),
        ("scroll3", ("rows", "line", "switches"), -1),
        ("scroll3", ("rows", "line", "switches"), 1.5),
        ("confirm", ("rows", "line", "switches"), True),
        ("confirm", ("rows", "line", "switches"), None),
        ("zone", ("rows", "line", "switches"), 999999),
        ("scroll3", ("rows", "main", "switches"), -1),
        ("scroll3", ("rows", "line", "tol4", "splits"), -1),
        ("confirm", ("rows", "line", "tol2", "splits"), True),
        ("scroll3", ("rows", "line", "tol4", "merges"), 0),
        ("zone", ("rows", "line", "cube", "tol2", "merges"), 1.5),
        ("scroll3", ("rows", "line", "tol4", "merged_instances"), 999999),
        ("confirm", ("rows", "line", "tol4", "n_pred_instances"), 999999),
        ("zone", ("rows", "line", "cube", "tol4", "merged_instances"), None),
        ("scroll3", ("rows", "line", "tol4", "tolerance"), 2.0),
        ("confirm", ("rows", "line", "tol2", "n_gt_fibers"), 99999),
        ("zone", ("rows", "line", "cube", "tol4", "gt_length"), 1.0),
        ("zone", ("rows", "line", "cube", "tol2", "scoring_version"), 2),
        ("scroll3", ("rows", "line", "tol4"), None),
        ("confirm", ("rows", "line", "tol4", "erl_merge_penalized"), float("inf")),
        ("scroll3", ("rows", "line", "tol4", "erl_merge_penalized"), 999.0),
        ("confirm", ("rows", "line", "tol2", "coverage"), 0.0),
        ("zone", ("rows", "line", "cube", "tol4", "erl_covered"), 0.0),
        ("confirm", ("checks", "line", "main_identical"), False),
        ("zone", ("rows", "main", "zone", "duplicated_share"), 0.5),
        ("zone", ("rows", "line", "zone", "duplicated_share"), 1.01),
        ("scroll3", ("rows", "line", "length"), 10.25),
        ("confirm", ("rows", "line", "written"), 0),
        ("zone", ("seconds", "line"), 1.0),
        ("zone", ("checks", "line", "seconds", "trim_zone"), 468.6),
        ("zone", ("checks", "line", "seconds", "fit_stitch_and_write"), -1),
        ("scroll3", ("checks", "line", "seconds", "trim_zone"), float("nan")),
        ("confirm", ("checks", "line", "seconds", "trim_zone"), True),
        ("zone", ("checks", "line", "seconds", "trim_zone"), 468.69),
        ("zone", ("checks", "line", "seconds"), {}),
        ("zone", ("seconds",), None),
        ("zone", ("checks", "line", "failed_by_round"), [336, 1, 3]),
        ("zone", ("checks", "line", "failed_by_round"), [336, 0, 0]),
        ("zone", ("checks", "line", "restored_by_stitch"), [24, 0, 0]),
        ("zone", ("checks", "line", "restored_by_stitch"), [0, 0, 0, 24]),
        ("scroll3", ("checks", "line", "rounds"), 0),
        ("scroll3", ("checks", "line", "kept"), False),
        ("confirm", ("checks", "line", "restored_by_stitch"), [-1, 0, 0]),
        ("confirm", ("checks", "line", "restored_by_stitch"), [False, 0]),
        ("zone", ("checks", "line", "failed_by_round"), None),
        ("zone", ("checks", "line"), None),
        ("scroll3", ("sha256", "line_stitch"), "wrong"),
        ("confirm", ("cube",), "wrong"),
        ("zone", ("sha256", "context"), "wrong"),
        ("confirm", ("reproduced",), False),
        ("scroll3", ("seconds", "main"), 0.0),
        ("confirm", ("seconds", "line"), float("nan")),
        ("zone", ("kept", "line", "absorbed"), 1),
        ("confirm", ("kept", "line", "lost"), -1),
    ],
)
def test_record_rechecks_saved_inputs(saved_run, group, keys, value):
    path = next((saved_run.out / group).rglob("result.json"))
    row = json.loads(path.read_text())
    target = row
    for key in keys[:-1]:
        target = target[key]
    target[keys[-1]] = value
    path.write_text(json.dumps(row))
    line.record(saved_run)
    record = json.loads(saved_run.record.read_text())
    assert record["verdict"] == "DOES_NOT_RUN"
    assert any(group in error for error in record["problems"])
    assert all(record[key] is None for key in ("scroll3", "confirm", "zone"))


@pytest.mark.parametrize("arm", ["main", "gate"])
@pytest.mark.parametrize("change", ["float", "different_total", "negative", "extra"])
def test_record_checks_prior_crossings(saved_run, arm, change):
    prior = json.loads(saved_run.a9.read_text())
    counts = next(iter(prior["cubes"]["scroll3"].values()))["rows"][arm]["crossings"]
    if change == "float":
        counts["lost"] = float(counts["lost"])
    elif change == "different_total":
        counts["whole"] += 1
    elif change == "negative":
        counts["whole"] += counts["broken"] + 1
        counts["broken"] = -1
    else:
        counts["other"] = 0
    saved_run.a9 = saved_run.out / "prior.json"
    saved_run.a9.write_text(json.dumps(prior))
    line.record(saved_run)
    result = json.loads(saved_run.record.read_text())
    assert result["verdict"] == "DOES_NOT_RUN"
    assert any("crossing" in message for message in result["problems"])


@pytest.mark.parametrize("extra_switch", [0, 1])
def test_zone_equality_requires_the_same_switch_count(saved_run, extra_switch):
    prior = json.loads(saved_run.a9.read_text())
    zone = json.loads((saved_run.out / "zone/result.json").read_text())
    gate = zone["rows"]["line"]
    gate["switches"] += extra_switch
    prior["zone"]["rows"]["gate"] = gate
    saved_run.a9 = saved_run.out / "prior.json"
    saved_run.a9.write_text(json.dumps(prior))
    line.record(saved_run)
    record = json.loads(saved_run.record.read_text())
    assert record["zone"]["same_as_gate"] is (extra_switch == 0)
    assert record["verdict"] == "LINE_KEEPS_THE_GAIN"


@pytest.mark.parametrize("arm", ["gate", "main"])
def test_record_checks_prior_switch_counts(saved_run, arm):
    prior = json.loads(saved_run.a9.read_text())
    row = prior["zone"]["rows"][arm]
    # Plain dict equality accepts an equal-valued float for an integer.
    row["switches"] = float(row["switches"])
    saved_run.a9 = saved_run.out / "prior.json"
    saved_run.a9.write_text(json.dumps(prior))
    line.record(saved_run)
    result = json.loads(saved_run.record.read_text())
    assert result["verdict"] == "DOES_NOT_RUN"
    assert any("switch" in msg for msg in result["problems"])


@pytest.mark.parametrize("arm", ["gate", "main"])
def test_record_checks_prior_split_types(saved_run, arm):
    prior = json.loads(saved_run.a9.read_text())
    score = prior["zone"]["rows"][arm]["cube"]["tol2"]
    score["splits"] = float(score["splits"])
    saved_run.a9 = saved_run.out / "prior.json"
    saved_run.a9.write_text(json.dumps(prior))
    line.record(saved_run)
    result = json.loads(saved_run.record.read_text())
    assert result["verdict"] == "DOES_NOT_RUN"
    assert any(f"{arm} tol2" in msg for msg in result["problems"])


def test_record_rejects_an_extra_cube(saved_run):
    from shutil import copytree

    group = saved_run.out / "confirm"
    copytree(next(group.iterdir()), group / "extra")
    line.record(saved_run)
    record = json.loads(saved_run.record.read_text())
    assert record["verdict"] == "DOES_NOT_RUN"
    assert "confirm/extra: unregistered cube" in record["problems"]


@pytest.mark.parametrize(
    "restored,failed,kept,valid",
    [
        ([], [], False, True),
        ([3, 1], [], False, True),
        ([0, 2], [1], False, True),
        ([2, 1, 0, 3, 0], [1, 0], True, True),
        ([0] * 4, [1] * 4, False, True),
        ([0] * 4 + [1], [1] * 4, False, False),
        ([0] * 5, [1] * 4 + [0], True, False),
        ([0], [False], True, False),
        ([0], [0], 1, False),
    ],
)
def test_trim_stopping_rules(restored, failed, kept, valid):
    check = {
        "rounds": len(failed),
        "kept": kept,
        "restored_by_stitch": restored,
        "failed_by_round": failed,
    }
    assert line._valid_trim_history(check) is valid


def test_discarded_trims_must_return_main(saved_run):
    path = saved_run.out / "zone" / "result.json"
    result = json.loads(path.read_text())
    result["checks"]["line"].update(kept=False, failed_by_round=[336, 1, 3])
    path.write_text(json.dumps(result))
    line.record(saved_run)
    record = json.loads(saved_run.record.read_text())
    assert record["verdict"] == "DOES_NOT_RUN"
    assert any("discarded trims" in problem for problem in record["problems"])


def test_record_requires_full_zone_overlap_for_prior_gate(saved_run):
    reference = json.loads(saved_run.a9.read_text())
    del reference["zone"]["rows"]["gate"]["zone"]["length"]
    saved_run.a9 = saved_run.out / "incomplete-gate.json"
    saved_run.a9.write_text(json.dumps(reference))
    line.record(saved_run)
    record = json.loads(saved_run.record.read_text())
    assert record["verdict"] == "DOES_NOT_RUN"
    assert any("invalid gate overlap" in problem for problem in record["problems"])
    assert record["zone"] is None


@pytest.mark.parametrize("field", ["n_gt_fibers", "erl_merge_penalized_covered"])
def test_record_requires_matched_gate_scores(saved_run, field):
    reference = json.loads(saved_run.a9.read_text())
    cube = next(iter(reference["cubes"]["scroll3"].values()))
    cube["rows"]["gate"]["tol4"][field] += 1
    saved_run.a9 = saved_run.out / "changed-gate.json"
    saved_run.a9.write_text(json.dumps(reference))
    line.record(saved_run)
    record = json.loads(saved_run.record.read_text())
    assert record["verdict"] == "DOES_NOT_RUN"
    assert any(
        "gate" in problem and "tol4" in problem for problem in record["problems"]
    )
    assert record["scroll3"] is None


@pytest.mark.parametrize(
    "main_cross,trim_cross",
    [(True, True), (True, False), (False, True), (False, False)],
)
def test_pair_sweep_scores_both_arms_even_at_equal_path_counts(
    tmp_path, monkeypatch, main_cross, trim_cross
):
    a, b = _straight(50), _straight(60)
    one = (100, "a|b", 1.6, a, b, (a, b))
    monkeypatch.setattr(pairs, "placements", lambda *_: [one])
    stitch = SimpleNamespace(JOIN_MEDIAN=0.9)

    def zone(folder, blocks, fit, shape, trim=True):
        if trim and stitch.JOIN_MEDIAN == 1.0:
            return [{"points": np.vstack((a[:25], b[25:]))[:, ::-1]}]
        cross = trim_cross if trim else main_cross
        path = a.copy()
        if cross:
            path[len(a) // 2 :] = b[len(a) // 2 :]
        return [{"points": path[:, ::-1]}, {"points": b[:, ::-1]}]

    fixture = SimpleNamespace(
        zone=zone,
        TALL_BLOCKS=[],
        hooked=lambda p, x, offset: p,
        spans=lambda paths: [[0, 200] for _ in paths],
    )
    result = pairs.sweep(fixture, stitch, a, b, tmp_path)
    assert result["main_joins"] == int(main_cross)
    assert stitch.JOIN_MEDIAN == 0.9
    assert result["rows"][0]["0.8"]["trim_joins"] is trim_cross
    assert result["rows"][0]["1.0"]["trim_joins"] is True
    assert result["trim_joins"] == {"0.8": int(trim_cross), "1.0": 1}
    assert result["spliced"] == {"0.8": 0, "1.0": 1}


CHECKED = SimpleNamespace(
    ARMS=("main", "repaired", "checked"),
    cube=line.sr.checked_cube,
    zone=line.sr.zone_checked,
)
JOINS = SimpleNamespace(
    ARMS=("main", "checked", "joins"), cube=line.sr.joins_cube, zone=line.sr.zone_joins
)
COPIES = SimpleNamespace(
    ARMS=("main", "joins", "copies"), cube=line.sr.copies_cube, zone=line.sr.zone_copies
)
JOIN_RUNNERS = [
    ("checked", CHECKED),
    ("joins", JOINS),
    ("copies", COPIES),
    ("distances", line.ji.tjd),
    ("guard", line.sr),
    ("identity", line.ji),
    ("gate", line.jg),
    ("line", line),
]
# These measurements read each prediction once without a crossing reference.
SINGLE_PASS = (line.ji.tjd, line.ji)


def prior_study(runner):
    if runner is line.jg:
        return 8, "guard"
    if runner is line:
        return 9, "gate"
    for number, study in ((2, CHECKED), (3, JOINS), (4, COPIES), (6, line.sr)):
        if runner is study:
            return number, f"addendum {number}"
    raise AssertionError("unknown study")


def comparison_runner(monkeypatch, runner, kind, arms, guard_arms, measure):
    """Keep the scores fixed while exercising each study's real input readers."""
    if runner is CHECKED:
        monkeypatch.setattr(line.sr, "load_checked", lambda args: (None, None))
        monkeypatch.setattr(line.sr, "three_arms", arms)
    elif runner is JOINS:
        monkeypatch.setattr(line.sr, "load_joins", lambda args: (None, None))
        monkeypatch.setattr(line.sr, "joins_arms", arms)
    elif runner is COPIES:
        monkeypatch.setattr(line.sr, "load_copies", lambda args: (None, None))
        monkeypatch.setattr(line.sr, "copies_arms", arms)
    elif runner is line.sr:
        monkeypatch.setattr(runner, "load_guard", lambda args: None)
        monkeypatch.setattr(runner, "guard_arms", guard_arms)
        return runner.zone_guard if kind == "zone" else runner.guard_cube
    elif runner in SINGLE_PASS:
        monkeypatch.setattr(runner, "measure", measure)
    else:
        monkeypatch.setattr(runner, "arms", arms)
    return runner.zone if kind == "zone" else runner.cube


# Synthetic controls for the zone comparison. Keep the archived and freshly
# recorded inputs valid, then change one input at a time. Neither a smoke run
# nor a substitution between the two arm reads may publish a comparison.
@pytest.mark.parametrize(
    "runner,change",
    [
        pytest.param(runner, change, id=f"{name}-{change}")
        for name, runner in JOIN_RUNNERS
        for change in (
            "archive",
            "fresh",
            "marker",
            "smoke",
            "scan",
            "manifest",
            "absent",
            "crop",
            "field",
            "between",
            "archive_between",
            "prior",
        )
        if (runner not in SINGLE_PASS or not change.endswith("between"))
        and (runner not in SINGLE_PASS or change != "prior")
    ],
)
def test_zone_inputs(tmp_path, monkeypatch, change, runner):
    import hashlib
    import sys

    import afv_generator_default_zone as dz

    work = tmp_path / "work"
    work.mkdir()
    scan = work / "context.npy"
    np.save(scan, np.zeros((2, 2, 2), np.uint8))
    archived = json.loads(line.xd.RECORD_107.read_text())["result"]
    archived["context_sha256"] = dz.file_sha256(scan)
    report = tmp_path / "reference.json"
    report.write_text(json.dumps({"result": archived}))
    monkeypatch.setattr(line.xd, "RECORD_107", report)
    crops = []
    digests = {}
    for i in range(8):
        lo = np.array([i % 2, i // 2 % 2, i // 4])
        crops.append((lo.tolist(), [1] * 3, lo, lo + 1))
        field = work / f"prob_block_{i}.npy"
        data = np.full((1, 1, 1, 3), i, np.uint8)
        np.save(field, data)
        digests[field.name] = hashlib.sha256(data).hexdigest()
    monkeypatch.setattr(dz, "block_crops", lambda cli, shape: crops)
    if not change.startswith("archive"):
        inputs = {
            k: archived["settings"][k]
            for k in ("device", "mirror", "model", "revision")
        }
        inputs.update(
            version=1,
            context_sha256=archived["context_sha256"],
            crops_xyz=[[lo.tolist(), hi.tolist()] for _, _, lo, hi in crops],
        )
        manifest = work / "zone-fields.json"
        manifest.write_text(
            json.dumps({"inputs": inputs, "sha256": digests}, indent=2) + "\n"
        )
        archived["zone_fields_sha256"] = dz.file_sha256(manifest)
    first = work / "prob_block_0.npy"
    if change == "marker":
        (work / "zone-smoke.txt").touch()
    elif change == "smoke":
        archived["smoke"] = True
    elif change == "scan":
        np.save(scan, np.ones((2, 2, 2), np.uint8))
        archived["context_sha256"] = dz.file_sha256(scan)
    elif change == "manifest":
        manifest.write_text("{}")
    elif change == "absent":
        manifest.unlink()
    elif change == "crop":
        crops.reverse()
    elif change == "field":
        np.save(first, data)
    (work / "result.json").write_text(json.dumps(archived))
    args = SimpleNamespace(
        work=work,
        out=tmp_path / "out",
        line=report,
        gate=report,
        guard=report,
        repaired=report,
        checked=report,
        a2=ROOT / "reports/afv_generator_seam_repair_after_2434.json",
        a3=ROOT / "reports/afv_generator_seam_outcome_check.json",
        a4=ROOT / "reports/afv_generator_seam_joins.json",
        a6=ROOT / "reports/afv_generator_seam_copies.json",
        joins=report,
        copies=report,
        a8=ROOT / "reports/afv_generator_join_guard.json",
        a9=ROOT / "reports/afv_generator_join_identity_gate.json",
    )
    if runner not in SINGLE_PASS and change in ("fresh", "prior"):
        number, _ = prior_study(runner)
        prior = json.loads(getattr(args, f"a{number}").read_text())
        hashes = dict(digests)
        if change == "prior":
            hashes[first.name] = "a" * 64
        source = prior if number == 2 else prior["zone"]
        source["zone_fields"] = {"manifest_sha256": None, "sha256": hashes}
        prior_path = tmp_path / "prior.json"
        prior_path.write_text(json.dumps(prior))
        setattr(args, f"a{number}", prior_path)
    monkeypatch.setattr(line, "load", lambda args: None)
    monkeypatch.setattr(line.jg, "load", lambda args: (None, None))
    monkeypatch.setattr(line.ji.tjd, "load", lambda args: None)
    monkeypatch.setattr(line.ji, "annotation_of", lambda *a: None)
    monkeypatch.setitem(
        sys.modules,
        "scrollgt.fibers.target",
        SimpleNamespace(load_fiber_target=lambda path: (None, None, None)),
    )
    monkeypatch.setitem(
        sys.modules, "vesuvius.afv_spline_generator", SimpleNamespace(cli=None)
    )

    def read_blocks(blocks):
        for *_, read in blocks:
            read()

    def measure(blocks, *a):
        read_blocks(blocks)
        study = "trim_join_distances" if runner is line.ji.tjd else "join_identity"
        record = ROOT / f"reports/afv_generator_{study}.json"
        return json.loads(record.read_text())["zone_run"]

    def guard_arms(blocks, *a):
        read_blocks(blocks)
        if change.endswith("between"):
            np.save(first, data)
        read_blocks(blocks)
        zone = json.loads(args.a8.read_text())["zone"]
        return zone["rows"], zone["kept"], {"main_identical": True}, {}

    def arms(blocks, *a):
        for arm in runner.ARMS:
            if arm == runner.ARMS[-1] and change.endswith("between"):
                np.save(first, data)
            read_blocks(blocks)
        if runner is CHECKED:
            zone = json.loads(args.a3.read_text())["zone"]
            return zone["rows"], zone["uncovered"], {"main_identical": True}, {}
        record = args.a9
        if runner is JOINS:
            record = args.a4
        elif runner is COPIES:
            record = args.a6
        zone = json.loads(record.read_text())["zone"]
        checks = {arm: {"main_identical": True} for arm in runner.ARMS[1:]}
        return zone["rows"], zone["kept"], checks, {}

    run = comparison_runner(monkeypatch, runner, "zone", arms, guard_arms, measure)
    out = args.out / "zone/result.json"
    if change == "prior":
        run(args)
        result = json.loads(out.read_text())
        assert not result["reproduced"]
        _, prior_name = prior_study(runner)
        assert result["problems"] == [
            f"zone fields do not reproduce the {prior_name} inputs"
        ]
    elif change in ("fresh", "archive"):
        run(args)
        result = json.loads(out.read_text())
        assert result["reproduced"]
        if runner is line.ji.tjd:
            assert result["context_sha256"] == archived["context_sha256"]
        assert result["zone_fields"] == {
            "sha256": digests,
            "manifest_sha256": archived.get("zone_fields_sha256"),
        }
    else:
        with pytest.raises(SystemExit, match="gate failed"):
            run(args)
        assert not out.exists()


@pytest.fixture
def restore(tmp_path):
    def restore_run(name):
        folder = tmp_path / name
        report = json.loads((ROOT / f"reports/afv_generator_{name}.json").read_text())
        for group, cubes in report["cubes"].items():
            for cube, row in cubes.items():
                path = folder / group / cube
                path.mkdir(parents=True)
                (path / "result.json").write_text(json.dumps(row))
        (folder / "zone").mkdir()
        (folder / "zone/result.json").write_text(
            json.dumps({**report["zone"], "problems": []})
        )
        return folder, report

    return restore_run


@pytest.mark.parametrize(
    "change",
    ["wrong_study", "failed", "missing_group", "missing_zone", "wrong_finding"],
)
def test_guard_rejects_unusable_prior(tmp_path, restore, change):
    # Addenda 4 and 6 have identical main controls and both include joins.
    folder, _ = restore("join_guard")
    prior = json.loads(line.sr.A6_RECORD.read_text())
    if change == "wrong_study":
        prior = json.loads(line.sr.A4_RECORD.read_text())
    elif change == "failed":
        prior["verdict"] = "DOES_NOT_RUN"
    elif change == "missing_group":
        del prior["cubes"]["confirm"]
    elif change == "missing_zone":
        del prior["zone"]
    elif change == "wrong_finding":
        prior["finding"] = 107
    path = tmp_path / "prior.json"
    path.write_text(json.dumps(prior))
    args = SimpleNamespace(out=folder, record=tmp_path / "record.json", a6=path)
    with pytest.raises(SystemExit, match="gate failed: .*addendum 6"):
        line.sr.record_guard(args)
    assert not args.record.exists()


@pytest.mark.parametrize(
    "number,prior_name,study,record",
    [
        (2, "seam_repair_after_2434", "seam_outcome_check", line.sr.record_checked),
        (3, "seam_outcome_check", "seam_joins", line.sr.record_joins),
        (4, "seam_joins", "seam_copies", line.sr.record_copies),
        (6, "seam_copies", "join_guard", line.sr.record_guard),
    ],
)
@pytest.mark.parametrize("kind", ["cube", "zone"])
@pytest.mark.parametrize("change", ["same", "different", "missing", "invalid", "score"])
def test_comparison_record_checks_prior(
    tmp_path, restore, number, prior_name, study, record, kind, change
):
    folder, original = restore(study)
    prior = json.loads((ROOT / f"reports/afv_generator_{prior_name}.json").read_text())
    if kind == "cube":
        path = next((folder / "confirm").glob("*/result.json"))
        source = prior["cubes"]["confirm"][path.parent.name]
        key = "cube_fields_sha256"
        hashes = {f"prob_real_{i}.npy": str(i) * 64 for i in range(8)}
        source[key] = hashes
    else:
        path = folder / "zone/result.json"
        source = prior if number == 2 else prior["zone"]
        key = "zone_fields"
        hashes = {f"prob_block_{i}.npy": str(i) * 64 for i in range(8)}
        source[key] = {"manifest_sha256": None, "sha256": hashes}
    current = json.loads(path.read_text())
    if change != "missing":
        current[key] = json.loads(json.dumps(source[key]))
        if kind == "zone":
            current[key]["manifest_sha256"] = "a" * 64
    if change == "different":
        hashes[next(iter(hashes))] = "f" * 64
    elif change == "invalid":
        hashes.pop(next(iter(hashes)))
    elif change == "score":
        current["rows"]["main"]["unexpected"] = True
    path.write_text(json.dumps(current))
    control = tmp_path / "prior.json"
    control.write_text(json.dumps(prior))
    args = SimpleNamespace(
        out=folder, record=tmp_path / "record.json", **{f"a{number}": control}
    )
    record(args)
    result = json.loads(args.record.read_text())
    if change == "same":
        assert result["verdict"] == original["verdict"]
        assert not result["problems"]
    else:
        assert result["verdict"] == "DOES_NOT_RUN"
        assert any(f"addendum {number}" in p for p in result["problems"])


@pytest.mark.parametrize(
    "change",
    [
        "legacy",
        "same",
        "bad_cube",
        "bad_zone",
        "wrong_cube",
        "failed",
        "wrong_context",
        "malformed_context",
        "wrong_zone",
        "missing_control",
        "failed_zone",
        "empty_zone",
        "extra",
    ],
)
@pytest.mark.parametrize(
    "study,record",
    [
        ("seam_outcome_check", line.sr.record_checked),
        ("seam_joins", line.sr.record_joins),
        ("seam_copies", line.sr.record_copies),
    ],
)
def test_record_rechecks_inputs(tmp_path, restore, change, study, record):
    folder, original = restore(study)
    cube_path = next((folder / "confirm").glob("*/result.json"))
    zone_path = folder / "zone/result.json"
    cube = json.loads(cube_path.read_text())
    zone = json.loads(zone_path.read_text())
    if change != "legacy":
        import afv_generator_default_zone as dz

        context = json.loads(line.xd.RECORD_107.read_text())["result"]["context_sha256"]
        zone.update(
            cube=dz.CUBE,
            zone=dz.ZONE,
            block=dz.BLOCK,
            sha256={"context": context},
            reproduced=True,
        )
        cube["cube_fields_sha256"] = {
            f"prob_real_{i}.npy": str(i) * 64 for i in range(8)
        }
        zone["zone_fields"] = {
            "manifest_sha256": None,
            "sha256": {f"prob_block_{i}.npy": str(i) * 64 for i in range(8)},
        }
    if change == "bad_cube":
        del cube["cube_fields_sha256"]["prob_real_0.npy"]
    elif change == "bad_zone":
        zone["zone_fields"]["sha256"]["prob_block_0.npy"] = "invalid"
    elif change == "wrong_cube":
        cube["cube"] = "other"
    elif change == "failed":
        cube["reproduced"] = False
    elif change == "wrong_context":
        zone["sha256"] = {"context": "a" * 64}
    elif change == "malformed_context":
        zone["sha256"] = None
    elif change == "wrong_zone":
        zone["cube"] = "other"
    elif change == "missing_control":
        del zone["reproduced"]
    elif change == "empty_zone":
        zone = {}
    elif change == "failed_zone":
        zone["reproduced"] = False
    elif change == "extra":
        extra = folder / "scroll3/extra/result.json"
        extra.parent.mkdir()
        extra.write_text(json.dumps(cube))
    cube_path.write_text(json.dumps(cube))
    zone_path.write_text(json.dumps(zone))
    args = SimpleNamespace(
        out=folder,
        record=tmp_path / "record.json",
        a2=ROOT / "reports/afv_generator_seam_repair_after_2434.json",
        a3=ROOT / "reports/afv_generator_seam_outcome_check.json",
        a4=ROOT / "reports/afv_generator_seam_joins.json",
    )
    if change == "extra":
        with pytest.raises(SystemExit, match="unregistered cube"):
            record(args)
        assert not args.record.exists()
        return
    record(args)
    saved = json.loads(args.record.read_text())
    if change == "empty_zone":
        assert saved["verdict"] == "DOES_NOT_RUN"
        assert saved["missing"] == ["zone"]
        assert saved["zone"] is None
    elif change == "legacy":
        assert saved == original
    elif change == "same":
        original["zone"]["zone_fields"] = zone["zone_fields"]
        original["cubes"]["confirm"][cube_path.parent.name] = cube
        assert saved == original
    else:
        assert saved["verdict"] == "DOES_NOT_RUN"
        assert saved["problems"]


@pytest.mark.parametrize(
    "change",
    [
        "legacy",
        "same",
        "cube",
        "zone",
        "missing_cube",
        "missing_zone",
        "bad_cube",
        "bad_zone",
        "no_guard_zone",
        "no_guard_scores",
        "no_guard_cube",
    ],
)
def test_guard_and_gate_resume_with_published_rows(tmp_path, change, restore):
    guard, old_guard = restore("join_guard")
    gate, old_gate = restore("join_identity_gate")
    if change != "legacy":
        for folder in (guard, gate):
            for kind, arm in (("zone", "block"), ("cube", "real")):
                path = (
                    folder
                    / (
                        "zone"
                        if kind == "zone"
                        else f"scroll3/{line.sr.SETS['scroll3'][0][0]}"
                    )
                    / "result.json"
                )
                row = json.loads(path.read_text())
                hashes = {f"prob_{arm}_{i}.npy": str(i) * 64 for i in range(8)}
                if folder == guard and change == f"bad_{kind}":
                    hashes.pop(f"prob_{arm}_0.npy")
                if folder == gate and change == kind:
                    hashes[f"prob_{arm}_0.npy"] = "a" * 64
                if folder == gate and change == f"missing_{kind}":
                    continue
                if kind == "zone":
                    row["zone_fields"] = {"sha256": hashes, "manifest_sha256": None}
                else:
                    row["cube_fields_sha256"] = hashes
                path.write_text(json.dumps(row))

    a8 = tmp_path / "guard.json"
    line.sr.record_guard(
        SimpleNamespace(
            out=guard, record=a8, a6=ROOT / "reports/afv_generator_seam_copies.json"
        )
    )
    saved_guard = json.loads(a8.read_text())
    if change.startswith("bad_"):
        assert saved_guard["verdict"] == "DOES_NOT_RUN"
        assert any("field" in p for p in saved_guard["problems"])
        return
    assert not saved_guard["problems"]
    a9 = tmp_path / "gate.json"
    args = SimpleNamespace(out=gate, record=a9, a8=a8)
    if change.startswith("no_guard_"):
        if change == "no_guard_zone":
            saved_guard["zone"] = None
        elif change == "no_guard_scores":
            saved_guard["zone"]["rows"]["guard"] = {}
        else:
            del saved_guard["cubes"]["scroll3"][line.sr.SETS["scroll3"][0][0]]
        a8.write_text(json.dumps(saved_guard))
        with pytest.raises(SystemExit, match="missing guard row"):
            line.jg.record(args)
        assert not a9.exists()
        return
    line.jg.record(args)
    saved_gate = json.loads(a9.read_text())
    if change == "legacy":
        assert saved_guard == old_guard
        assert saved_gate == old_gate
    elif change == "same":
        assert saved_guard["zone"]["zone_fields"] == saved_gate["zone"]["zone_fields"]
        assert saved_gate["verdict"] == old_gate["verdict"]
    else:
        assert saved_gate["verdict"] == "DOES_NOT_RUN"
        assert any("guard inputs" in p for p in saved_gate["problems"])


@pytest.mark.parametrize("runner", [line.ji, line.jg], ids=["identity", "gate"])
@pytest.mark.parametrize("case", ["legacy", "valid", "incomplete"])
def test_identity_zone_record(tmp_path, runner, case):
    args = SimpleNamespace(
        out=tmp_path,
        record=tmp_path / "record.json",
        a8=ROOT / "reports/afv_generator_join_guard.json",
    )
    zone = {
        "cube": "zone",
        "problems": [],
        "trim_overlaps": [],
        "main_overlaps": [],
        "kept": {"gate": {"not_kept": 0}},
        "rows": {},
        "checks": {},
        "seconds": {},
    }
    if case != "legacy":
        hashes = {f"prob_block_{i}.npy": "a" * 64 for i in range(8)}
        zone["zone_fields"] = {"manifest_sha256": None, "sha256": hashes}
        if case == "incomplete":
            hashes.pop("prob_block_7.npy")
    (tmp_path / "zone").mkdir()
    (tmp_path / "zone/result.json").write_text(json.dumps(zone))
    runner.record(args)
    record = json.loads(args.record.read_text())
    saved = record["zone_run" if runner is line.ji else "zone"]
    if case == "legacy":
        assert "zone_fields" not in saved
    else:
        assert saved["zone_fields"] == zone["zone_fields"]
    assert record["problems"] == (
        ["zone: invalid zone field hashes"] if case == "incomplete" else []
    )


@pytest.mark.parametrize("damage", [None, "missing", "malformed"])
def test_record_checks_and_keeps_zone_field_hashes(saved_run, damage):
    path = saved_run.out / "zone/result.json"
    result = json.loads(path.read_text())
    hashes = {f"prob_block_{i}.npy": str(i) * 64 for i in range(8)}
    result["zone_fields"] = {"manifest_sha256": None, "sha256": hashes}
    if damage == "missing":
        del hashes["prob_block_7.npy"]
    elif damage == "malformed":
        result["zone_fields"]["manifest_sha256"] = "unverified"
    path.write_text(json.dumps(result))
    line.record(saved_run)
    record = json.loads(saved_run.record.read_text())
    if damage:
        assert record["verdict"] == "DOES_NOT_RUN"
        assert any("field" in error for error in record["problems"])
    else:
        assert record["zone"]["zone_fields"] == result["zone_fields"]


@pytest.mark.parametrize("change", ["same", "different", "malformed", "absent"])
def test_record_compares_gate_and_line_zone_fields(saved_run, change):
    path = saved_run.out / "zone/result.json"
    result = json.loads(path.read_text())
    hashes = {f"prob_block_{i}.npy": str(i) * 64 for i in range(8)}
    if change != "absent":
        result["zone_fields"] = {"manifest_sha256": None, "sha256": hashes}
    path.write_text(json.dumps(result))

    prior = json.loads(saved_run.a9.read_text())
    prior["zone"]["zone_fields"] = {"manifest_sha256": "b" * 64, "sha256": hashes}
    if change == "different":
        hashes["prob_block_5.npy"] = "f" * 64
    elif change == "malformed":
        del hashes["prob_block_5.npy"]
    saved_run.a9 = saved_run.out / "prior.json"
    saved_run.a9.write_text(json.dumps(prior))
    line.record(saved_run)
    record = json.loads(saved_run.record.read_text())
    if change == "same":
        assert not record["problems"]
        assert record["zone"]["zone_fields"] == result["zone_fields"]
    else:
        assert record["verdict"] == "DOES_NOT_RUN"
        assert any("field" in error for error in record["problems"])
        assert record["zone"] is None


# Keep scores fixed while changing one input.
@pytest.mark.parametrize("group", ["scroll3", "confirm"])
@pytest.mark.parametrize(
    "runner,change",
    [
        pytest.param(runner, change, id=f"{name}-{change}")
        for name, runner in JOIN_RUNNERS
        for change in (
            "control",
            "short",
            "between",
            "offset",
            "missing_fiber",
            "prior",
        )
        if runner not in SINGLE_PASS or change in ("control", "short")
    ],
)
def test_cube_reads(tmp_path, monkeypatch, group, runner, change):
    import hashlib
    import sys

    cube = "test_4"
    source = tmp_path / "source.json"
    source.write_text(
        json.dumps({"cubes": {cube: {"rows": {"one/main": {"written": 3}}}}})
    )
    monkeypatch.setitem(line.ci.REFERENCE_RECORDS, group, source)
    monkeypatch.setitem(line.sr.SETS, group, ((cube,), "unused"))
    args = SimpleNamespace(
        set=group,
        cube=cube,
        fields=tmp_path,
        out=tmp_path / "out",
        a9=tmp_path / "a9.json",
        line=source,
        guard=source,
        gate=source,
    )
    rows = {
        arm: {"written": 1, "length": 2}
        for arm in ("main", "repaired", "checked", "joins", "guard")
    }
    check = {"failed_by_round": []}
    control = {"rows": rows, "check": {"joins": check}}
    report: dict[str, object] = {"cubes": {group: {cube: control}}}
    if runner not in SINGLE_PASS:
        report.update(finding=140, addendum=prior_study(runner)[0])
    args.a9.write_text(json.dumps(report))
    args.repaired = args.checked = args.joins = args.copies = source
    args.a2 = args.a3 = args.a4 = args.a6 = args.a8 = args.a9
    ct = np.zeros((4, 4, 4), np.uint8)
    if change == "short":
        ct = ct[:-1]
    monkeypatch.setattr(line, "load", lambda args: None)
    monkeypatch.setattr(line.jg, "load", lambda args: (None, None))
    monkeypatch.setattr(line.ji.tjd, "load", lambda args: None)
    monkeypatch.setattr(line.sc, "cube_image", lambda name: ct)
    monkeypatch.setattr(line.sc, "ground_truth", lambda name: None)
    monkeypatch.setattr(line.ji, "annotation_of", lambda *a: None)
    monkeypatch.setitem(sys.modules, "zarr", SimpleNamespace(open=lambda *a, **kw: ct))
    monkeypatch.setitem(
        sys.modules,
        "scrollgt.fibers.target",
        SimpleNamespace(load_fiber_target=lambda path: (None, None, None)),
    )
    origins = [(x, y, z) for z in (0, 2) for y in (0, 2) for x in (0, 2)]
    cli = SimpleNamespace(
        BLOCK_MARGIN=0, zone_blocks=lambda *a: [(o, [2] * 3) for o in origins]
    )
    monkeypatch.setitem(
        sys.modules, "vesuvius.afv_spline_generator", SimpleNamespace(cli=cli)
    )

    fields = tmp_path / cube
    fields.mkdir()
    hashes = {}
    for i in range(8):
        data = np.full((2, 2, 2, 3), i, np.uint8)
        path = fields / f"prob_real_{i}.npy"
        np.save(path, data)
        hashes[path.name] = hashlib.sha256(data).hexdigest()
    if change == "prior":
        control["cube_fields_sha256"] = {**hashes, "prob_real_1.npy": "f" * 64}
        args.a9.write_text(json.dumps(report))
    points = np.arange(18).reshape(6, 3) / 6
    offsets = [0, 2, 4, 5 if change == "offset" else 6]
    family = [0, 1, 0]
    if change == "missing_fiber":
        points, offsets, family = points[:4], offsets[:-1], family[:-1]
    np.savez(
        fields / "one_main_fibers.npz", points=points, offsets=offsets, family=family
    )
    reads = []
    get = np.lib.npyio.NpzFile.__getitem__

    def count(archive, key):
        reads.append(key)
        return get(archive, key)

    monkeypatch.setattr(np.lib.npyio.NpzFile, "__getitem__", count)

    def measure(blocks, *a):
        for *_, read in blocks:
            read()
        key = "trim_joins" if runner is line.ji.tjd else "trim_overlaps"
        return {"rows": rows, "check": check, key: [], "main_overlaps": []}

    def guard_arms(blocks, *a):
        measure(blocks)
        if change == "between":
            np.save(fields / "prob_real_0.npy", data)
        measure(blocks)
        return rows, {}, {"main_identical": True}, {}

    def arms(blocks, *a):
        for arm in runner.ARMS:
            if arm == runner.ARMS[-1] and change == "between":
                np.save(fields / "prob_real_0.npy", data)
            for *_, read in blocks:
                read()
        checks = {arm: {"main_identical": True} for arm in runner.ARMS[1:]}
        return rows, {}, checks["checked"] if runner is CHECKED else checks, {}

    run = comparison_runner(monkeypatch, runner, "cube", arms, guard_arms, measure)
    out = args.out / group / cube / "result.json"
    if change == "prior":
        run(args)
        result = json.loads(out.read_text())
        assert not result["reproduced"]
        _, prior_name = prior_study(runner)
        assert result["problems"] == [
            f"cube fields do not reproduce the {prior_name} inputs"
        ]
    elif change == "control":
        run(args)
        result = json.loads(out.read_text())
        assert result["reproduced"]
        assert reads.count("points") == (0 if runner in SINGLE_PASS else 1)
        assert result["cube_fields_sha256"] == hashes
    else:
        with pytest.raises(SystemExit, match="gate failed"):
            run(args)
        assert not out.exists()


@pytest.mark.parametrize(
    "key,value", [("size", 256), ("block", 128), ("cube_fields_sha256", {})]
)
def test_saved_cube_inputs(saved_run, key, value):
    path = next((saved_run.out / "scroll3").rglob("result.json"))
    row = json.loads(path.read_text())
    row[key] = value
    path.write_text(json.dumps(row))
    line.record(saved_run)
    assert json.loads(saved_run.record.read_text())["verdict"] == "DOES_NOT_RUN"


@pytest.mark.parametrize("change", ["same", "different", "malformed", "absent"])
def test_record_compares_gate_and_line_cube_fields(saved_run, change):
    path = next((saved_run.out / "scroll3").rglob("result.json"))
    hashes = {f"prob_real_{i}.npy": str(i) * 64 for i in range(8)}
    if change != "absent":
        row = json.loads(path.read_text())
        row["cube_fields_sha256"] = hashes
        path.write_text(json.dumps(row))

    prior = json.loads(saved_run.a9.read_text())
    gate = prior["cubes"]["scroll3"][path.parent.name]
    gate["cube_fields_sha256"] = hashes
    if change == "different":
        hashes["prob_real_5.npy"] = "f" * 64
    elif change == "malformed":
        del hashes["prob_real_5.npy"]
    saved_run.a9 = saved_run.out / "prior.json"
    saved_run.a9.write_text(json.dumps(prior))
    line.record(saved_run)
    record = json.loads(saved_run.record.read_text())
    if change == "same":
        assert not record["problems"]
    else:
        assert record["verdict"] == "DOES_NOT_RUN"
        assert any("field" in problem for problem in record["problems"])


@pytest.mark.parametrize("runner", [line.ji, line.jg], ids=["identity", "gate"])
@pytest.mark.parametrize(
    "change", ["legacy", "control", "hash", "size", "block", "cube"]
)
def test_record_identity_cube_inputs(tmp_path, runner, change):
    args = SimpleNamespace(
        out=tmp_path,
        record=tmp_path / "record.json",
        a8=ROOT / "reports/afv_generator_join_guard.json",
    )
    cube = line.sr.SETS["scroll3"][0][0]
    path = tmp_path / "scroll3" / cube / "result.json"
    path.parent.mkdir(parents=True)
    n = line.sc.size_of(cube)
    row = {
        "set": "scroll3",
        "cube": cube,
        "size": n,
        "block": n // 2,
        "problems": [],
        "kept": {"gate": {"not_kept": 0}},
        "trim_overlaps": [],
        "main_overlaps": [],
    }
    if change != "legacy":
        row["cube_fields_sha256"] = {
            f"prob_real_{i}.npy": str(i) * 64 for i in range(8)
        }
    elif runner is line.ji:
        del row["block"]
    if change == "hash":
        del row["cube_fields_sha256"]["prob_real_0.npy"]
    elif change == "size":
        row["size"] = n // 2
    elif change == "block":
        del row["block"]
    elif change == "cube":
        row["cube"] = "other"
    path.write_text(json.dumps(row))
    runner.record(args)
    result = json.loads(args.record.read_text())
    assert result["cubes"]["scroll3"][cube] == row
    assert bool(result["problems"]) == (change not in ("control", "legacy"))


def test_stage_one_cannot_drop_hashes_while_retaining_new_block_size():
    cube = line.sr.SETS["scroll3"][0][0]
    n = line.sc.size_of(cube)
    row = {"set": "scroll3", "cube": cube, "size": n, "block": n // 2}
    assert line.ci.saved_cube_problems(
        {"scroll3": {cube: row}}, allow_size_only=True
    ) == [f"scroll3/{cube}: missing cube field hashes"]


def test_gate_record_refuses_unregistered_cube(tmp_path):
    args = SimpleNamespace(
        out=tmp_path,
        record=tmp_path / "record.json",
        a8=ROOT / "reports/afv_generator_join_guard.json",
    )
    path = tmp_path / "scroll3/other/result.json"
    path.parent.mkdir(parents=True)
    path.write_text("{}")
    with pytest.raises(SystemExit, match="unregistered cube"):
        line.jg.record(args)
    assert not args.record.exists()


@pytest.mark.parametrize("group,total", [("scroll3", 4055), ("confirm", 2158)])
def test_registered_reference_counts(group, total):
    cubes, _ = line.sr.SETS[group]
    assert sum(line.ci.reference_count(group, cube) for cube in cubes) == total


def test_crossing_reference_preserves_order(tmp_path):
    points = np.arange(21).reshape(7, 3)
    path = tmp_path / "reference.npz"
    np.savez(path, points=points, offsets=[0, 2, 5, 7], family=[1, 0, 0])
    fibers, families = line.ci.crossing_reference(path, 3)
    assert families == [1, 0, 0]
    assert [len(fiber) for fiber in fibers] == [2, 3, 2]
    np.testing.assert_array_equal(np.concatenate(fibers), points)


@pytest.mark.parametrize("damage", ["backwards", "single", "family", "nan"])
def test_crossing_reference_invalid_arrays(tmp_path, damage):
    points = np.zeros((7, 3))
    offsets = np.array([0, 2, 5, 7], dtype=np.uint32)
    families = [1, 0, 0]
    if damage == "backwards":
        offsets[1:3] = [5, 2]
    elif damage == "single":
        offsets[1] = 1
    elif damage == "family":
        families[0] = 2
    else:
        points[0, 0] = np.nan
    path = tmp_path / "reference.npz"
    np.savez(path, points=points, offsets=offsets, family=families)
    with pytest.raises(SystemExit, match="invalid single-block reference"):
        line.ci.crossing_reference(path, 3)
