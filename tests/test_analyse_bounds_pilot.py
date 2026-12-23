"""Guards on the strip-extent pilot's analysis.

Written before either arm produced a number, so the decision rule could not be
tuned to the data. The rule's thresholds come from
`docs/preregistration/2026-09-19_strip_extent_pilot.md`, which fixed them against a
measured seed-noise floor rather than a guess.
"""

import importlib.util
import json
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "abp", Path(__file__).resolve().parents[1] / "scripts" / "analyse_bounds_pilot.py"
)
assert SPEC and SPEC.loader
abp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(abp)


def _arm(root: Path, tag: str, area: float) -> None:
    d = root / f"outer_{tag}" / "ink_metric"
    d.mkdir(parents=True)
    (d / "metrics.json").write_text(json.dumps({"summary": {"total_pixels": area}}))


def test_thresholds_match_the_registration():
    assert (abp.GO, abp.MARGINAL) == (0.15, 0.06)


def test_the_floor_is_the_measured_seed_cv_not_a_guess():
    """0.0199 comes from reports/outer_winding_noise_floor.md."""
    assert abp.SEED_AREA_CV == 0.0199


def test_the_two_radii_bracket_the_default_symmetrically():
    lo, hi = abp.RADIUS["bounds_lo"], abp.RADIUS["bounds_hi"]
    assert lo == 2720 and hi == 3680
    assert abs((3200 - lo) - (hi - 3200)) < 1, (
        "the arms are not symmetric about the default"
    )


@pytest.mark.parametrize(
    "delta,expected",
    [
        (0.30, "GO"),
        (0.15, "GO"),
        (0.149, "MARGINAL"),
        (0.06, "MARGINAL"),
        (0.059, "NO GO"),
        (0.0, "NO GO"),
    ],
)
def test_the_rule_is_applied_at_its_stated_boundaries(delta, expected):
    assert abp.verdict(delta)[0] == expected


def test_a_partial_sample_is_refused_not_reported(tmp_path, monkeypatch):
    """One arm scored must not yield half a verdict."""
    _arm(tmp_path, "bounds_lo", 4.0e8)
    monkeypatch.setattr("sys.argv", ["x", "--spiral-out", str(tmp_path)])
    with pytest.raises(SystemExit) as e:
        abp.main()
    assert "bounds_hi" in str(e.value) and "refused" in str(e.value)


def test_both_arms_scored_gives_a_verdict(tmp_path, monkeypatch, capsys):
    _arm(tmp_path, "bounds_lo", 4.0e8)
    _arm(tmp_path, "bounds_hi", 4.8e8)  # +20% -> GO
    monkeypatch.setattr("sys.argv", ["x", "--spiral-out", str(tmp_path)])
    assert abp.main() == 0
    out = capsys.readouterr().out
    assert "VERDICT: GO" in out
    assert "NOTHING about ink" in out, "the scope disclaimer must survive"


@pytest.mark.parametrize(
    "bad", [0, 0.0, -1, -4.0e8, float("nan"), float("inf"), True, "480000000"]
)
def test_an_invalid_area_is_refused_not_a_verdict(tmp_path, monkeypatch, bad):
    """Zero/negative/bool area gave delta >= 2 -> GO; nan/inf gave NO GO.

    A broken render must refuse by name, whichever arm carries it.
    """
    _arm(tmp_path, "bounds_lo", 4.0e8)
    _arm(tmp_path, "bounds_hi", bad)
    monkeypatch.setattr("sys.argv", ["x", "--spiral-out", str(tmp_path)])
    with pytest.raises(SystemExit) as e:
        abp.main()
    assert "bounds_hi" in str(e.value) and "total_pixels" in str(e.value)


def test_a_corrupt_metrics_file_is_refused_by_name(tmp_path, monkeypatch):
    """Present-but-unreadable is not missing: no traceback, no silent drop."""
    _arm(tmp_path, "bounds_lo", 4.0e8)
    d = tmp_path / "outer_bounds_hi" / "ink_metric"
    d.mkdir(parents=True)
    (d / "metrics.json").write_text(json.dumps({"summary": {}}))
    monkeypatch.setattr("sys.argv", ["x", "--spiral-out", str(tmp_path)])
    with pytest.raises(SystemExit) as e:
        abp.main()
    assert "bounds_hi" in str(e.value)


def test_an_invalid_reference_area_is_refused_not_dropped(tmp_path, monkeypatch):
    """Reference arms are optional when missing, not when corrupt: a nan
    reference area previously crashed inside statistics with a traceback
    instead of refusing by name."""
    _arm(tmp_path, "bounds_lo", 4.0e8)
    _arm(tmp_path, "bounds_hi", 4.8e8)
    for i in range(1, 4):
        _arm(tmp_path, f"curbase_s{i}", float("nan") if i == 2 else 4.0e8)
    monkeypatch.setattr("sys.argv", ["x", "--spiral-out", str(tmp_path)])
    with pytest.raises(SystemExit) as e:
        abp.main()
    assert "curbase_s2" in str(e.value)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.01, True])
def test_verdict_refuses_an_invalid_delta(bad):
    with pytest.raises(SystemExit):
        abp.verdict(bad)


def test_extreme_magnitudes_do_not_collapse_to_no_go(tmp_path, monkeypatch, capsys):
    """Finite areas near 1e308 overflowed (hi+lo)/2 to inf, so a real
    ~54% delta quotiented to 0 and read NO GO."""
    _arm(tmp_path, "bounds_lo", 1.0e308)
    _arm(tmp_path, "bounds_hi", 1.7e308)
    monkeypatch.setattr("sys.argv", ["x", "--spiral-out", str(tmp_path)])
    assert abp.main() == 0
    assert "VERDICT: GO" in capsys.readouterr().out
    assert abp.relative_delta(1.0e308, 1.7e308) == pytest.approx(0.7 / 1.35)


def test_a_huge_integer_area_is_refused_not_a_crash(tmp_path, monkeypatch):
    """JSON parses a 400-digit integer literal; math.isfinite raises
    OverflowError on it unguarded."""
    _arm(tmp_path, "bounds_lo", 4.0e8)
    d = tmp_path / "outer_bounds_hi" / "ink_metric"
    d.mkdir(parents=True)
    (d / "metrics.json").write_text('{"summary": {"total_pixels": 1' + "0" * 400 + "}}")
    monkeypatch.setattr("sys.argv", ["x", "--spiral-out", str(tmp_path)])
    with pytest.raises(SystemExit) as e:
        abp.main()
    assert "bounds_hi" in str(e.value)


@pytest.mark.parametrize(
    "lo,hi,expected",
    [
        (388_000_000, 412_000_000, "MARGINAL"),  # delta exactly 0.06
        (370_000_000, 430_000_000, "GO"),  # delta exactly 0.15
    ],
)
def test_registered_boundaries_hold_through_relative_delta(lo, hi, expected):
    """Areas landing exactly on a registered boundary must take that
    boundary's verdict: a rescaled-float delta landed 1 ulp below 0.06
    for 388M/412M and flipped MARGINAL to NO GO."""
    assert abp.verdict(abp.relative_delta(lo, hi))[0] == expected
