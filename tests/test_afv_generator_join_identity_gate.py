"""Finding 140's addendum 9, stage 2: switching fibers, the reproduction gates, and the registered verdict."""

import importlib.util
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "afv_generator_join_identity_gate",
    ROOT / "scripts/afv_generator_join_identity_gate.py",
)
assert _spec and _spec.loader
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)
REG = " ".join(
    (ROOT / "docs/preregistration/2026-11-27_afv_generator_seam_repair.md")
    .read_text()
    .split()
)


def test_the_registered_switch_rule_is_the_scripts():
    assert "for runs of at least 15 voxels each" in REG
    assert gate.SWITCH_RUN == 15 and gate.ji.STEP == 1.0


def test_runs_count_consecutive_samples_on_one_fiber():
    owners = np.array([2, 2, 2, -1, 2, 2, 5, 5, 5, 5, -1, -1, 2])
    assert gate.longest_runs(owners) == {2: 3, 5: 4}
    assert gate.longest_runs(np.array([-1, -1])) == {}
    assert gate.longest_runs(np.array([7] * 20)) == {7: 20}


def _fiber_zyx(x0, x1, y, z=10.0):
    xs = np.arange(x0, x1 + 1, 1.0)
    return np.stack([np.full_like(xs, z), np.full_like(xs, y), xs], axis=1), np.c_[
        np.arange(len(xs) - 1), np.arange(1, len(xs))
    ]


def test_a_written_fiber_switches_where_it_follows_two_annotated_fibers_15_voxels_each():
    ann = gate.ji.Annotation([_fiber_zyx(0, 100, 10.0), _fiber_zyx(0, 100, 20.0)])

    def written(y_of):
        x = np.arange(0.0, 101.0, 1.0)
        return np.stack([x, y_of(x), np.full_like(x, 10.0)], axis=1)

    one = written(lambda x: np.full_like(x, 10.3))
    hop = written(lambda x: np.where(x < 50, 10.3, 20.3))  # 50 voxels on each
    brief = written(
        lambda x: np.where((x > 42) & (x < 50), 20.3, 10.3)
    )  # 7 voxels on the second, and the jumps
    assert gate.switches([one], ann) == 0
    assert gate.switches([hop], ann) == 1
    assert gate.switches([brief], ann) == 0
    assert gate.switches([one, hop, hop], ann) == 2


def _row(tol4, lost):
    return {"tol4": {"erl_merge_penalized": tol4}, "crossings": {"lost": lost}}


def test_the_gate_keeps_the_gain_on_seven_of_eight_within_half_a_point_of_the_guard():
    s3 = {"up_tol4": 7, "median_gain_tol4": 0.036, "guard_median_gain_tol4": 0.0401,
          "lost_crossings": {"main": 172, "guard": 155, "gate": 180}}  # fmt: skip
    assert gate.verdict(s3, 0) == "GATE_KEEPS_THE_GAIN"
    assert gate.verdict(dict(s3, median_gain_tol4=0.0340), 0) == "GATE_COSTS_THE_GAIN"
    assert gate.verdict(dict(s3, up_tol4=6), 0) == "GATE_COSTS_THE_GAIN"
    assert (
        gate.verdict(
            dict(s3, lost_crossings={"main": 172, "guard": 155, "gate": 191}), 0
        )
        == "GATE_COSTS_THE_GAIN"
    )
    assert gate.verdict(s3, 1) == "GATE_CHECK_DOES_NOT_HOLD"


def test_the_arms_must_reproduce_addenda_6_and_8():
    rows = {
        "main": {"written": 1, "switches": 3},
        "guard": {"written": 2, "switches": 4},
        "gate": {"written": 2},
    }
    checks = {"guard": {"main_identical": True}, "gate": {"main_identical": True}}
    assert gate.gated_problems(rows, checks, {"written": 1}, {"written": 2}) == []
    assert gate.gated_problems(rows, checks, {"written": 9}, {"written": 2}) == [
        "main does not reproduce addendum 6's row"
    ]
    assert gate.gated_problems(rows, checks, {"written": 1}, {"written": 9}) == [
        "the guard does not reproduce addendum 8's row"
    ]
    bad = {"guard": {"main_identical": True}, "gate": {"main_identical": False}}
    assert gate.gated_problems(rows, bad, {"written": 1}, {"written": 2}) == [
        "the gate arm's own main stitch differs from main"
    ]


GEN = Path("/home/jon/openclaw-workspace/Neo-VM/spiral_out/afv_gen")


@pytest.mark.skipif(
    not (GEN / "join_guard_pins/stitch_cfd5ae0cf.py").exists(),
    reason="the generator's local pinned files",
)
def test_the_patch_turns_the_guard_file_into_the_gate(tmp_path):
    import subprocess

    target = tmp_path / "vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py"
    target.parent.mkdir(parents=True)
    target.write_bytes((GEN / "join_guard_pins/stitch_cfd5ae0cf.py").read_bytes())
    assert gate.sr.sha(target) == gate.sr.GUARD_STITCH_SHA256
    text = (
        ROOT
        / f"repro/fibers/villa_fiber_generator_join_identity_{gate.GATE_COMMIT}.patch"
    ).read_text()
    (section,) = [s for s in text.split("diff --git ") if s.startswith("a/vesuvius/src/vesuvius/fiber_spline_generator/extend/stitch.py")]  # fmt: skip
    (tmp_path / "stitch.patch").write_text("diff --git " + section)
    subprocess.run(
        ["patch", "-p1", "-s", "-i", str(tmp_path / "stitch.patch")],
        cwd=tmp_path,
        check=True,
    )
    assert gate.sr.sha(target) == gate.GATE_STITCH_SHA256


def test_the_gate_reads_the_bound_stage_1_chose():
    record = ROOT / "reports/afv_generator_join_identity.json"
    import json

    chosen = json.loads(record.read_text())["gate"]
    assert (
        chosen["chosen"] == "crossing"
        and chosen["by_statistic"]["crossing"]["bound"] == 0.7
    )
    patch = (
        ROOT
        / f"repro/fibers/villa_fiber_generator_join_identity_{gate.GATE_COMMIT}.patch"
    ).read_text()
    assert "+JOIN_CROSSING = .7" in patch
