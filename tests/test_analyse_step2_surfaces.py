"""Step-2 across-surfaces summary: tested before any step-2 arm rendered."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import analyse_step2_surfaces as step2  # noqa: E402
from analyse_step2_surfaces import PAIRS, effects  # noqa: E402


def _ink(mult):
    ink = {}
    for s, (a, b) in PAIRS.items():
        ink[a] = 3.0e6
        ink[b] = 3.0e6 * mult[s]
    return ink


def test_partial_sample_is_refused():
    ink = _ink({s: 1.05 for s in PAIRS})
    del ink["step2_s6"]
    with pytest.raises(ValueError, match="partial"):
        effects(ink)


def test_effects_are_ratios_and_summarised():
    r = effects(_ink({"up1": 1.0532, "s4": 1.03, "s5": 1.08, "s6": 1.05}))
    assert r["per_surface"]["up1"] == pytest.approx(0.0532)
    assert r["min"] == pytest.approx(0.03) and r["max"] == pytest.approx(0.08)
    assert r["all_positive"] and r["all_clear_floor"]


def test_a_null_surface_is_reported_not_hidden():
    r = effects(_ink({"up1": 1.05, "s4": 1.0, "s5": 1.04, "s6": 1.06}))
    assert not r["all_positive"] and not r["all_clear_floor"]


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf"), -1.0, True, "3000000"])
def test_a_corrupt_count_is_refused(bad):
    ink = _ink({s: 1.05 for s in PAIRS})
    ink["step2_s4"] = bad
    with pytest.raises(ValueError, match="step2_s4 ink count"):
        effects(ink)


def test_a_zero_default_count_is_refused():
    ink = _ink({s: 1.05 for s in PAIRS})
    ink["detfit_s4"] = 0
    with pytest.raises(ValueError, match="zero"):
        effects(ink)


def test_a_zero_step2_count_is_a_real_drop():
    ink = _ink({s: 1.05 for s in PAIRS})
    ink["step2_s4"] = 0
    r = effects(ink)
    assert r["per_surface"]["s4"] == pytest.approx(-1.0)
    assert not r["all_positive"]


def _write_arm(root: Path, name: str, count):
    path = root / name / "ink_metric" / "metrics.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"summary": {"total_fg_pixels": count}}))


def test_cli_refuses_nan_json_and_keeps_the_prior_report(tmp_path, monkeypatch):
    spiral = tmp_path / "spiral_out"
    for s, (a, b) in PAIRS.items():
        _write_arm(spiral, a, 3_000_000)
        _write_arm(spiral, b, 3_150_000)
    nan_path = spiral / "step2_s4" / "ink_metric" / "metrics.json"
    nan_path.write_text('{"summary": {"total_fg_pixels": NaN}}')
    out = tmp_path / "report.json"
    out.write_text("prior report")
    monkeypatch.setattr(step2, "SPIRAL_OUT", spiral)
    monkeypatch.setattr(sys, "argv", ["analyse_step2_surfaces.py", "--out", str(out)])
    with pytest.raises(ValueError, match="non-finite JSON number"):
        step2.main()
    assert out.read_text() == "prior report"


def test_cli_writes_finite_effects(tmp_path, monkeypatch):
    spiral = tmp_path / "spiral_out"
    for s, (a, b) in PAIRS.items():
        _write_arm(spiral, a, 3_000_000)
        _write_arm(spiral, b, 3_150_000)
    out = tmp_path / "report.json"
    monkeypatch.setattr(step2, "SPIRAL_OUT", spiral)
    monkeypatch.setattr(sys, "argv", ["analyse_step2_surfaces.py", "--out", str(out)])
    assert step2.main() == 0
    report = json.loads(out.read_text())
    assert report["all_positive"] and report["all_clear_floor"]
    assert report["per_surface"]["s4"] == pytest.approx(0.05)
    assert report["ink"]["step2_s4"] == 3_150_000.0
