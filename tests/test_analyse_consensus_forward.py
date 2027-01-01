"""Tests for the consensus forward test, written before the arms exist.

Two rules carry the weight, and they are deliberately separate:

* the VALIDITY GATE decides whether the comparison means anything;
* the DECISION RULE decides what the number says, given that it does.

`reports/the_sanity_check_caught_a_false_positive.md` records a decision rule
reporting a significant artefact three times over, which is why a gate failure
must produce VOID and never a null.
"""

import inspect
import json
import math
import os
import sys

import numpy as np
import pytest

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_REPO, "scripts"))

import analyse_consensus_forward as mod  # noqa: E402
import compare_ink_in_volume as vol  # noqa: E402


def test_the_registered_numbers_are_constants():
    assert mod.PREDICTED == 0.884
    assert mod.BAND == (0.884, 0.904)
    assert mod.CONFIRM == (0.86, 0.92)
    assert mod.REFUTE_BELOW == 0.80
    assert mod.TRIPLET_A == ("curbase_s1", "curbase_s2", "curbase_s3")
    assert mod.TRIPLET_B == ("curbase_s4", "curbase_s5", "curbase_s6")


def test_the_two_triplets_share_no_arm():
    """What makes this a forward test rather than a re-analysis."""
    assert not set(mod.TRIPLET_A) & set(mod.TRIPLET_B)


@pytest.mark.parametrize(
    "r,expected",
    [
        (0.95, "BETTER THAN PREDICTED"),
        (0.90, "CONFIRMED"),
        (0.884, "CONFIRMED"),
        (0.86, "CONFIRMED"),
        (0.83, "PARTIAL"),
        (0.80, "PARTIAL"),
        (0.79, "REFUTED"),
        (0.5, "REFUTED"),
        (-0.9, "REFUTED"),
        (0.8551, "PARTIAL"),
        (-1.0 - 1e-12, "REFUTED"),
        (1.0 + 1e-12, "BETTER THAN PREDICTED"),
    ],
)
def test_the_decision_rule_matches_the_registration(r, expected):
    assert mod.verdict(r)[0] == expected


@pytest.mark.parametrize("r", [1.0 + 1e-12, -1.0 - 1e-12])
def test_float_noise_outside_the_unit_interval_is_not_clamped(r):
    """A clamp to [-1, 1] would still verdict these, but the recorded
    correlation must be the measured value."""
    assert mod._finite_correlation("consensus correlation", r) == r


def test_a_full_precision_correlation_passes_through_unchanged():
    """round(result, 12) leaves +/- (1.0 + 1e-12) unchanged, so the recorded
    value must keep digits past the twelfth decimal."""
    r = 0.8834567890123456
    assert r != round(r, 12)
    assert mod._finite_correlation("consensus correlation", r) == r


def test_a_refutation_says_withdraw_not_qualify():
    why = mod.verdict(0.5)[1]
    assert "WITHDRAWN" in why and "not qualified" in why


@pytest.mark.parametrize("r", [float("nan"), float("inf"), float("-inf"), True])
def test_a_non_finite_correlation_is_not_verdicted(r):
    """NaN fails every band comparison and used to fall through to REFUTED.
    +inf used to read as BETTER THAN PREDICTED. Neither is a measurement."""
    with pytest.raises(ValueError, match="finite"):
        mod.verdict(r)


def _largest_finite_int():
    """Largest int float() accepts as finite; the next integer raises OverflowError."""
    lo, hi = 0, 1 << 1024
    while lo < hi:
        mid = (lo + hi + 1) // 2
        try:
            finite = math.isfinite(mid)
        except OverflowError:
            finite = False
        if finite:
            lo = mid
        else:
            hi = mid - 1
    return lo


HUGE = 10**400


@pytest.mark.parametrize("r", [HUGE, -HUGE])
def test_a_huge_integer_correlation_is_refused_by_name_not_a_crash(r):
    """float() raises OverflowError on a 400-digit integer. That used to
    escape the named refusal and crash the decision rule."""
    with pytest.raises(ValueError, match="finite"):
        mod.verdict(r)
    with pytest.raises(ValueError, match="finite"):
        mod._finite_correlation("consensus correlation", r)


def test_the_float_conversion_boundary_is_the_finite_cutoff():
    last = _largest_finite_int()
    first = last + 1
    assert mod._finite_correlation("consensus correlation", last) == float(last)
    assert mod._finite_correlation("consensus correlation", -last) == float(-last)
    with pytest.raises(ValueError, match="finite"):
        mod._finite_correlation("consensus correlation", first)
    with pytest.raises(ValueError, match="finite"):
        mod._finite_correlation("consensus correlation", -first)
    with pytest.raises(OverflowError):
        float(first)


def test_corr_is_undefined_when_too_few_bins_are_occupied():
    empty = np.zeros(10)
    assert not np.isfinite(vol.corr(empty, empty))


def _gate_maps(monkeypatch, correlations):
    histogram = np.full(16, 2_900_000 / 16)
    monkeypatch.setattr(
        mod, "volume_map", lambda path, axis: (histogram.copy(), (0.0, 0.0))
    )
    results = iter(correlations)
    monkeypatch.setattr(mod, "corr", lambda a, b: next(results))


def test_main_still_confirms_a_finite_in_band_correlation(
    tmp_path, monkeypatch, capsys
):
    report = tmp_path / "verdict.json"
    _gate_maps(monkeypatch, [0.70] * 9 + [0.88])
    monkeypatch.setattr(
        sys, "argv", ["x", "--spiral-out", str(tmp_path), "--json", str(report)]
    )
    assert mod.main() == 0
    assert json.loads(report.read_text())["verdict"] == "CONFIRMED"
    assert "VERDICT: CONFIRMED" in capsys.readouterr().out


@pytest.mark.parametrize(
    "r,expected",
    [
        (1.0 + 1e-12, "BETTER THAN PREDICTED"),
        (-1.0 - 1e-12, "REFUTED"),
    ],
)
def test_main_records_the_unclamped_consensus_correlation(
    tmp_path, monkeypatch, r, expected
):
    report = tmp_path / "verdict.json"
    _gate_maps(monkeypatch, [0.70] * 9 + [r])
    monkeypatch.setattr(
        sys, "argv", ["x", "--spiral-out", str(tmp_path), "--json", str(report)]
    )
    assert mod.main() == 0
    recorded = json.loads(report.read_text())
    assert recorded["verdict"] == expected
    assert recorded["r_consensus"] == r
    assert recorded["r_consensus"] != max(-1.0, min(1.0, r))


def test_main_records_a_full_precision_consensus_correlation(tmp_path, monkeypatch):
    r = 0.8834567890123456
    report = tmp_path / "verdict.json"
    _gate_maps(monkeypatch, [0.70] * 9 + [r])
    monkeypatch.setattr(
        sys, "argv", ["x", "--spiral-out", str(tmp_path), "--json", str(report)]
    )
    assert mod.main() == 0
    recorded = json.loads(report.read_text())
    assert recorded["verdict"] == "CONFIRMED"
    assert recorded["r_consensus"] == r
    assert recorded["r_consensus"] != round(r, 12)


@pytest.mark.parametrize(
    "correlations,needle",
    [
        ([0.70] * 9 + [float("nan")], "consensus vs consensus"),
        ([0.70] * 9 + [float("inf")], "consensus vs consensus"),
        ([0.70] * 9 + [HUGE], "consensus vs consensus"),
        ([0.70] * 9 + [-HUGE], "consensus vs consensus"),
        ([HUGE] + [0.70] * 8 + [0.88], "curbase_s1 vs curbase_s4"),
        ([float("nan")] + [0.70] * 8 + [0.88], "curbase_s1 vs curbase_s4"),
    ],
)
def test_main_refuses_an_undefined_correlation_and_keeps_the_prior_report(
    tmp_path, monkeypatch, capsys, correlations, needle
):
    report = tmp_path / "verdict.json"
    report.write_text("prior\n")
    _gate_maps(monkeypatch, correlations)
    monkeypatch.setattr(
        sys, "argv", ["x", "--spiral-out", str(tmp_path), "--json", str(report)]
    )
    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert "refused" in str(exc.value)
    assert needle in str(exc.value)
    output = capsys.readouterr()
    assert "VERDICT" not in output.out
    assert "REFUTED" not in output.out
    assert "BETTER THAN PREDICTED" not in output.out
    assert report.read_text() == "prior\n"


def test_the_gate_is_not_an_input_to_the_decision_rule():
    """verdict() must not see gate state; a gate failure overrides it entirely
    at the call site, rather than being blended into the verdict."""
    assert set(inspect.signature(mod.verdict).parameters) == {"r"}


def test_a_partial_sample_is_refused(tmp_path):
    sys.argv = ["x", "--spiral-out", str(tmp_path)]
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert "refused" in str(e.value)


def test_gate_thresholds_bracket_what_has_already_been_measured():
    """Cross-triplet singles should sit where within-triplet singles did
    (0.650-0.730). A gate that excluded the known range would void every run."""
    lo, hi = mod.GATE_SINGLE
    assert lo <= 0.650 and hi >= 0.730
    ink_lo, ink_hi = mod.GATE_INK
    for measured in (2_841_071, 2_904_520, 2_722_693, 2_951_176):
        assert ink_lo <= measured <= ink_hi


def test_load_xyz_returns_None_for_a_missing_arm_instead_of_raising():
    """The generator bug: load_xyz returned a generator, so its try/except never
    fired and a missing arm crashed the caller instead of being reported."""
    assert vol.load_xyz("/nonexistent/arm") is None
    src = inspect.getsource(vol.load_xyz)
    assert "tuple(" in src, "must be eager, or the try/except cannot catch"


@pytest.mark.skipif(
    not os.path.isfile(os.path.join(_REPO, "reports/consensus_forward_verdict.json")),
    reason="study still running",
)
def test_the_published_verdict_records_the_gate_outcome():
    d = json.load(open(os.path.join(_REPO, "reports/consensus_forward_verdict.json")))
    assert "gate_failures" in d
    if d["gate_failures"]:
        assert d["verdict"] == "VOID"
