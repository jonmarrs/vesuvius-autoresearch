"""Tests for the same-winding ablation rule, written before any arm existed.

The load-bearing test is `test_geometry_is_not_an_input_to_the_verdict`. The two
previous studies made a geometry rise a FAILURE signal; here it must not enter
the decision at all, because the manipulation removes 5,413 of the inputs
satisfaction is computed against — a rise can mean "less left to satisfy". A
verdict function that read geometry would be measuring the manipulation rather
than its effect.
"""

import json
import math
import os
import sys

import pytest

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_REPO, "scripts"))

import analyse_same_winding as pinned  # noqa: E402
import analyse_same_winding_current as mod  # noqa: E402
from analyse_gap_ink_arm import welch  # noqa: E402


def _files(tmp_path, ink_by_tag, geom_by_tag=None):
    args = []
    for tag, fg in ink_by_tag.items():
        m = tmp_path / f"{tag}.json"
        m.write_text(
            json.dumps(
                {
                    "summary": {
                        "total_fg_pixels": fg,
                        "overall_fg_fraction": fg / 3.6e8,
                        "overall_line_score": 0.35,
                        "overall_column_score": 0.19,
                    }
                }
            )
        )
        spec = f"{tag}={m}"
        if geom_by_tag and tag in geom_by_tag:
            s = tmp_path / f"{tag}_sat.json"
            s.write_text(
                json.dumps({"summary": {"satisfied_area_fraction": geom_by_tag[tag]}})
            )
            spec += f",{s}"
        args.append(spec)
    return args


def test_the_registered_arms_are_constants():
    assert mod.ABLATED_ARMS == ("nosamecur_s1", "nosamecur_s2", "nosamecur_s3")
    assert mod.BASELINE_ARMS == ("curbase_s1", "curbase_s2", "curbase_s3")
    assert len(mod.BASELINE_ARMS) == 3
    assert mod.REQUIRED_ABLATED == 3 and mod.REQUIRED_BASELINE == 3


def test_geometry_is_not_an_input_to_the_verdict():
    """verdict() takes ink alone. If an edit adds geometry, this fails and forces
    the author to justify deciding on a metric the manipulation directly moves."""
    import inspect

    assert set(inspect.signature(mod.verdict).parameters) == {"ink"}


@pytest.mark.parametrize("study", [pinned, mod])
def test_both_registrations_require_p_strictly_below_alpha(study):
    assert study.ALPHA == 0.05
    ink = {"degenerate": False, "rel_diff": -0.1}
    assert study.verdict(dict(ink, p=0.05))[0] == "NULL"
    below = math.nextafter(0.05, 0.0)
    assert study.verdict(dict(ink, p=below))[0] == "CONSTRAINTS HELP READING"
    with pytest.raises(SystemExit, match="no finite Welch p-value"):
        study.verdict(dict(ink, p=math.nan))


def test_a_null_ink_result_is_NULL_whatever_geometry_did():
    ink = welch(
        [1.70e6, 1.72e6, 1.68e6, 1.71e6, 1.69e6, 1.70e6], [1.71e6, 1.69e6, 1.73e6]
    )
    tag, why = mod.verdict(ink)
    assert tag == "NULL"
    assert "nonzero effect remains possible" in why
    assert "geometry" not in why


def test_an_ink_drop_means_the_constraints_help_reading():
    ink = welch(
        [1.85e6, 1.87e6, 1.86e6, 1.85e6, 1.88e6, 1.86e6], [1.60e6, 1.62e6, 1.58e6]
    )
    tag, why = mod.verdict(ink)
    assert tag == "CONSTRAINTS HELP READING"
    assert "MISS against my registered prediction" in why


def test_an_ink_rise_is_flagged_as_needing_a_mechanism():
    ink = welch(
        [1.60e6, 1.62e6, 1.58e6, 1.61e6, 1.59e6, 1.60e6], [1.85e6, 1.87e6, 1.86e6]
    )
    tag, why = mod.verdict(ink)
    assert tag == "REMOVING THEM HELPS"
    assert "needs a mechanism" in why


def test_the_mde_reflects_three_versus_three():
    """3v3 here, not 3v6: the current-code control has three arms, so the MDE is
    back to ~9.6%."""
    assert mod.mde(3, 3) == pytest.approx(0.096, abs=0.004)


def test_a_partial_sample_is_refused(tmp_path, monkeypatch):
    ink = {t: 1.7e6 for t in mod.ABLATED_ARMS}
    ink.update({t: 1.7e6 for t in mod.BASELINE_ARMS[:2]})
    monkeypatch.setattr(sys, "argv", ["x", *_files(tmp_path, ink)])
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert "refused" in str(e.value)


def test_end_to_end_prints_the_geometry_caveat(tmp_path, capsys, monkeypatch):
    ink = dict(zip(mod.ABLATED_ARMS, [1.71e6, 1.69e6, 1.73e6], strict=False))
    ink.update(
        dict(
            zip(
                mod.BASELINE_ARMS,
                [1.70e6, 1.72e6, 1.68e6, 1.71e6, 1.69e6, 1.70e6],
                strict=False,
            )
        )
    )
    geom = {t: 0.8480 for t in mod.ABLATED_ARMS}
    geom.update({t: 0.8390 for t in mod.BASELINE_ARMS})
    monkeypatch.setattr(sys, "argv", ["x", *_files(tmp_path, ink, geom)])
    mod.main()
    text = capsys.readouterr().out
    assert "VERDICT: NULL" in text
    assert "REPORT ONLY, NOT AN ENDPOINT" in text
    assert "less left to satisfy" in text
    assert "no effect larger than" not in text
    assert "unavailable" in text
    assert "nan" not in text.lower().split()


@pytest.mark.parametrize(
    ("base", "ablated", "reason"),
    [
        ([100] * 3, [100] * 3, "zero variance"),
        ([100] * 3, [90] * 3, "zero variance"),
        ([0] * 3, [1, 2, 3], "zero baseline"),
        ([90, 91, 92], [98, float("nan"), 100], "finite"),
    ],
)
def test_undefined_ink_cannot_score_prediction_or_replace_report(
    tmp_path, monkeypatch, capsys, base, ablated, reason
):
    tags = mod.BASELINE_ARMS + mod.ABLATED_ARMS
    ink = dict(zip(tags, base + ablated, strict=True))
    geom = {tag: 0.9 - i * 0.01 for i, tag in enumerate(tags)}
    out = tmp_path / "result.json"
    out.write_text("previous")
    monkeypatch.setattr(
        sys, "argv", ["x", *_files(tmp_path, ink, geom), "--out", str(out)]
    )
    with pytest.raises(SystemExit, match=reason):
        mod.main()
    text = capsys.readouterr().out
    assert "VERDICT" not in text and "registered prediction" not in text
    assert out.read_text() == "previous"


def test_null_reports_observed_interval_for_the_six_fits(tmp_path, monkeypatch, capsys):
    # Counts from reports/decoupling_does_not_cleanly_reproduce.md
    tags = mod.BASELINE_ARMS + mod.ABLATED_ARMS
    counts = [2904520, 2901177, 2841071, 2893440, 2925553, 2852335]
    ink = dict(zip(tags, counts, strict=True))
    out = tmp_path / "result.json"
    monkeypatch.setattr(sys, "argv", ["x", *_files(tmp_path, ink), "--out", str(out)])
    assert mod.main() == 0
    text = capsys.readouterr().out
    assert "design-stage" in text.lower() and "9.6%" in text
    assert "95% CI [-2.56%, +3.13%]" in text
    assert "no effect larger than" not in text
    data = json.loads(out.read_text(), parse_constant=pytest.fail)
    assert data["verdict"] == "NULL" and data["prediction_met"] is True
    assert data["ink"]["p"] == pytest.approx(0.79557, abs=1e-5)


def test_zero_patch_baseline_preserves_valid_ink(tmp_path, monkeypatch, capsys):
    tags = mod.BASELINE_ARMS + mod.ABLATED_ARMS
    ink = dict(zip(tags, [99, 100, 101, 0, 0, 0], strict=True))
    geom = dict(zip(tags, [0, 0, 0, 0.8, 0.81, 0.82], strict=True))
    out = tmp_path / "result.json"
    monkeypatch.setattr(
        sys, "argv", ["x", *_files(tmp_path, ink, geom), "--out", str(out)]
    )
    assert mod.main() == 0
    assert "unavailable" in capsys.readouterr().out
    data = json.loads(out.read_text(), parse_constant=pytest.fail)
    assert data["verdict"] == "CONSTRAINTS HELP READING"
    assert data["prediction_met"] is False


@pytest.mark.parametrize("metric", ["total_fg_pixels", "satisfied_area_fraction"])
def test_load_refuses_a_huge_integer_metric_by_name(tmp_path, metric):
    # A 400-digit JSON integer parses as a Python int beyond float range, so
    # math.isfinite() raises OverflowError on it instead of returning False.
    huge = "1" + "0" * 400
    ink = huge if metric == "total_fg_pixels" else "100"
    metrics = tmp_path / "metrics.json"
    metrics.write_text(
        '{"summary": {"total_fg_pixels": ' + ink + ", "
        '"overall_fg_fraction": 0.1, "overall_line_score": 0.3, '
        '"overall_column_score": 0.2}}'
    )
    spec = f"arm={metrics}"
    if metric == "satisfied_area_fraction":
        satisfaction = tmp_path / "satisfaction.json"
        satisfaction.write_text(
            '{"summary": {"satisfied_area_fraction": ' + huge + "}}"
        )
        spec += f",{satisfaction}"
    with pytest.raises(SystemExit, match=f"needs a finite nonnegative {metric}"):
        mod.load(spec)
