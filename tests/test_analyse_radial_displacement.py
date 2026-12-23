"""The radial study's decision rule, tested before any arm produced a number.

The gate is the part worth pinning: ZERO re-renders the source meshes displaced by
zero, so it must reproduce the source. At a 1.42% floor almost any real effect
looks significant, which is exactly when a broken rebuild path would be invisible.
"""

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "analyse_radial_displacement.py"
BASE = 1_000_000


def _arm(tmp_path: Path, name: str, value: float) -> str:
    p = tmp_path / f"{name}.json"
    p.write_text(json.dumps({"summary": {"total_fg_pixels": value}}))
    return f"{name}={p}"


def run(tmp_path, *, zero, inn=None, out=None, extra=()):
    args = [
        sys.executable,
        str(SCRIPT),
        _arm(tmp_path, "baseline", BASE),
        _arm(tmp_path, "zero", zero),
    ]
    if inn is not None:
        args.append(_arm(tmp_path, "in", inn))
    if out is not None:
        args.append(_arm(tmp_path, "out", out))
    args += list(extra)
    return subprocess.run(args, capture_output=True, text=True)


def test_drift_outside_the_floor_is_reported_but_does_not_void(tmp_path):
    """AMENDED 2026-09-19, before any arm scored. baseline was rendered on an
    older villa tree, so a mismatch can be render-code drift rather than a broken
    rebuild -- and this number cannot tell them apart. IN/OUT are measured against
    ZERO on one pinned tree, so they stay interpretable either way."""
    r = run(tmp_path, zero=BASE * 0.90, inn=BASE * 0.81, out=BASE * 0.90)
    assert r.returncode == 0
    assert "OUTSIDE the floor" in r.stdout
    assert "not separable" in r.stdout.lower()
    assert "SUFFICIENT" in r.stdout, "IN vs ZERO must still be evaluated"


def test_drift_within_the_floor_is_reported_as_clean(tmp_path):
    # int spelling: BASE * 1.005 is 1004999.999... in float, not a count.
    r = run(tmp_path, zero=1_005_000, inn=BASE * 0.90, out=BASE * 1.02)
    assert r.returncode == 0
    assert "within the floor" in r.stdout


def test_effects_are_measured_against_zero_not_baseline(tmp_path):
    """THE amendment. With baseline 1e6 and ZERO 0.9e6, an IN of 0.81e6 is -10%
    against ZERO and -19% against baseline. Only the former is the manipulation."""
    r = run(tmp_path, zero=BASE * 0.90, inn=BASE * 0.81, out=BASE * 0.90)
    assert "-10.00%" in r.stdout, r.stdout
    assert "-19" not in r.stdout


def test_in_inside_the_registered_band_is_sufficient(tmp_path):
    r = run(tmp_path, zero=BASE, inn=BASE * 0.90, out=BASE)
    assert "SUFFICIENT" in r.stdout


def test_in_below_the_floor_is_not_the_cause(tmp_path):
    r = run(tmp_path, zero=BASE, inn=BASE * 0.999, out=BASE)
    assert "NOT THE CAUSE" in r.stdout


def test_in_far_outside_the_band_is_a_different_effect(tmp_path):
    r = run(tmp_path, zero=BASE, inn=BASE * 0.50, out=BASE)
    assert "DIFFERENT EFFECT" in r.stdout


def test_partial_sample_is_refused(tmp_path):
    r = run(tmp_path, zero=BASE, inn=BASE * 0.9)  # no OUT
    assert r.returncode != 0
    assert "refused" in (r.stdout + r.stderr)


def test_allow_partial_reports_the_gate_only(tmp_path):
    r = run(tmp_path, zero=BASE, extra=("--allow-partial",))
    assert r.returncode == 0
    assert "Drift check only" in r.stdout
    assert "VERDICT: SUFFICIENT" not in r.stdout


def test_the_conservative_floor_is_used():
    """1.42% and 0.0016% were both measured; using the tighter one would
    overstate every result in the study."""
    src = SCRIPT.read_text()
    assert "PIPELINE_FLOOR = 0.0142" in src


def _raw_arm(tmp_path: Path, name: str, text: str) -> str:
    p = tmp_path / f"{name}.json"
    p.write_text(text)
    return f"{name}={p}"


def test_corrupt_ink_is_refused_not_a_verdict(tmp_path):
    """NaN comparisons are all False, so a NaN count used to fall through
    the floor/band checks to DIFFERENT EFFECT with exit 0; zero/string
    counts crashed with a traceback instead of a refusal."""
    for bad in (
        '{"summary": {"total_fg_pixels": NaN}}',
        '{"summary": {"total_fg_pixels": Infinity}}',
        '{"summary": {"total_fg_pixels": 0}}',
        '{"summary": {"total_fg_pixels": -900000}}',
        '{"summary": {"total_fg_pixels": true}}',
        '{"summary": {"total_fg_pixels": "900000"}}',
        '{"summary": {"total_fg_pixels": 900000.5}}',
        '{"summary": {}}',
        "not json",
    ):
        args = [
            sys.executable,
            str(SCRIPT),
            _arm(tmp_path, "baseline", BASE),
            _arm(tmp_path, "zero", BASE),
            _raw_arm(tmp_path, "in", bad),
            _arm(tmp_path, "out", BASE),
        ]
        r = subprocess.run(args, capture_output=True, text=True)
        assert r.returncode != 0, bad
        assert "VERDICT" not in r.stdout, bad
        assert "in: corrupt metrics" in r.stderr, bad


def test_exact_registered_boundaries(tmp_path):
    """Loss exactly at the 1.42% floor is not below it; exactly 5% and
    15% are inside the registered band."""
    r = run(tmp_path, zero=BASE, inn=BASE - 14_200, out=BASE)
    assert "DIFFERENT EFFECT" in r.stdout  # at floor, below the 5% band
    r = run(tmp_path, zero=BASE, inn=950_000, out=BASE)
    assert "SUFFICIENT" in r.stdout
    r = run(tmp_path, zero=BASE, inn=850_000, out=BASE)
    assert "SUFFICIENT" in r.stdout


def test_duplicate_and_unknown_arms_are_refused(tmp_path):
    """A repeated arm used to silently overwrite the first count."""
    base_args = [
        sys.executable,
        str(SCRIPT),
        _arm(tmp_path, "baseline", BASE),
        _arm(tmp_path, "zero", BASE),
        _arm(tmp_path, "in", BASE * 0.9),
        _arm(tmp_path, "out", BASE),
    ]
    r = subprocess.run(
        base_args + [_arm(tmp_path, "in", BASE * 0.5)],
        capture_output=True,
        text=True,
    )
    assert r.returncode != 0
    assert "duplicate" in r.stderr
    r = subprocess.run(
        base_args + [_arm(tmp_path, "bogus", BASE)],
        capture_output=True,
        text=True,
    )
    assert r.returncode != 0
    assert "unknown arm" in r.stderr
