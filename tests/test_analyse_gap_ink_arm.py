"""Tests for the six-fit gap-expander ink arm.

Written with the script, before gap133s2 and gap133s3 had been rendered, so the
rule could not be shaped by the two numbers it exists to judge.

The tests that matter most are the ones asserting the script says the
uncomfortable things: that a null is reported with the size it could have
detected rather than as "no effect", and that the quality gate is per arm, since
pooling it would test finding 12 instead of fit quality and would scrape through
by 0.0002 if it did.
"""

import json
import math
import os
import sys

import pytest

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_REPO, "scripts"))

import analyse_gap_ink_arm as mod  # noqa: E402


def test_the_registered_arms_are_constants():
    assert mod.BASE_ARMS == ("baseline01", "seed02", "seed03", "seed04")
    assert mod.GAP_ARMS == ("gap133", "gap133s2", "gap133s3")


def test_a_clear_reduction_is_detected():
    base = [1_789_206, 1_732_741, 1_620_364, 1_682_825]
    gap = [1_500_000, 1_480_000, 1_510_000]
    w = mod.welch(base, gap)
    assert w["rel_diff"] < 0
    assert w["p"] < mod.ALPHA


def test_two_samples_from_one_population_are_not_called_a_difference():
    base = [1_789_206, 1_732_741, 1_620_364, 1_682_825]
    gap = [1_700_000, 1_750_000, 1_660_000]
    assert mod.welch(base, gap)["p"] >= mod.ALPHA


def test_the_test_is_two_sided_so_an_increase_is_detectable_too():
    base = [1_600_000, 1_610_000, 1_620_000, 1_615_000]
    gap = [1_900_000, 1_890_000, 1_910_000]
    w = mod.welch(base, gap)
    assert w["rel_diff"] > 0 and w["p"] < mod.ALPHA


def test_the_confidence_interval_brackets_the_point_estimate():
    base = [1_789_206, 1_732_741, 1_620_364, 1_682_825]
    gap = [1_591_857, 1_620_000, 1_570_000]
    w = mod.welch(base, gap)
    assert w["ci"][0] < w["rel_diff"] < w["ci"][1]


def test_complete_separation_is_recognised_in_both_directions():
    base = [10.0, 11.0, 12.0, 13.0]
    assert "all GAP below" in mod.separation(base, [7.0, 8.0, 9.0])
    assert "all GAP above" in mod.separation(base, [14.0, 15.0, 16.0])
    assert mod.separation(base, [9.0, 11.5, 20.0]) == "none"
    # A fit tied with the other arm's extreme does not separate them.
    assert mod.separation(base, [8.0, 9.0, 10.0]) == "none"
    assert mod.separation(base, [13.0, 14.0, 15.0]) == "none"


@pytest.mark.parametrize(
    "n_base, n_gap, p",
    [
        # this study, as registered: 1/C(7,3)
        (4, 3, "2.86%"),
        # patch bootstrap, strip match, anchor ablation, same winding current
        (3, 3, "5%"),
        # same winding: 3 ablated against 6 baselines
        (6, 3, "1.19%"),
        # the second look, as registered: 1/C(12,6)
        (6, 6, "0.108%"),
    ],
)
def test_separation_states_the_probability_for_its_own_arm_sizes(n_base, n_gap, p):
    """Every study that imports separation() printed 1/C(7,3), this study's figure."""
    base = [10.0 + i for i in range(n_base)]
    assert mod.separation(base, [1.0 + i for i in range(n_gap)]) == (
        f"COMPLETE, all GAP below all BASE (p={p} one direction)"
    )


def test_the_detectable_effect_matches_the_registered_figure():
    """The pre-registration commits to ~9.0% at n=4 vs 3 and CV 0.0421. If this
    drifts, the null sentence the script prints becomes a false reassurance."""
    assert mod.detectable_effect(4, 3) == pytest.approx(0.090, abs=0.002)


def test_the_detectable_effect_shrinks_with_more_fits():
    assert mod.detectable_effect(6, 6) < mod.detectable_effect(4, 3)


def test_the_quality_gate_is_per_arm_not_pooled():
    """The whole point. Pooled, the seven real fits span 0.0098 against a 0.01
    band and squeak through by 0.0002 while testing the very effect that defines
    the arms."""
    base_sats = [0.8398, 0.8404, 0.8382, 0.8399]
    gap_sats = [0.8480, 0.8465, 0.8470]
    assert max(base_sats + gap_sats) - min(base_sats + gap_sats) < mod.QUALITY_BAND
    assert max(base_sats) - min(base_sats) < mod.QUALITY_BAND
    assert max(gap_sats) - min(gap_sats) < mod.QUALITY_BAND


def test_the_quality_gate_drops_an_outlier_within_an_arm(capsys):
    rows = [
        {"tag": t, "satisfied_area_fraction": s}
        for t, s in zip(mod.BASE_ARMS, [0.8398, 0.8404, 0.8382, 0.9500], strict=False)
    ]
    kept = mod.quality_gate(rows, "BASE")
    assert [r["tag"] for r in kept] == ["baseline01", "seed02", "seed03"]
    assert "seed04" in capsys.readouterr().out


def test_an_unregistered_arm_is_refused(tmp_path, monkeypatch):
    f = tmp_path / "m.json"
    f.write_text(json.dumps({"summary": {k: 1.0 for k in mod.METRICS}}))
    monkeypatch.setattr(
        sys, "argv", ["analyse_gap_ink_arm.py", f"baseline01={f}", f"margin0={f}"]
    )
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert "margin0" in str(e.value)


def test_one_fit_in_an_arm_is_refused(tmp_path, monkeypatch):
    f = tmp_path / "m.json"
    f.write_text(json.dumps({"summary": {k: 1.0 for k in mod.METRICS}}))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "analyse_gap_ink_arm.py",
            f"baseline01={f}",
            f"seed02={f}",
            f"gap133={f}",
        ],
    )
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert ">=2 fits per arm" in str(e.value)


def test_a_null_is_printed_with_the_size_it_could_have_seen(
    tmp_path, capsys, monkeypatch
):
    """A null must never read as 'no effect'."""
    vals = {
        "baseline01": 1_789_206,
        "seed02": 1_732_741,
        "seed03": 1_620_364,
        "seed04": 1_682_825,
        "gap133": 1_700_000,
        "gap133s2": 1_750_000,
        "gap133s3": 1_660_000,
    }
    args = []
    for tag, fg in vals.items():
        p = tmp_path / f"{tag}.json"
        p.write_text(
            json.dumps(
                {
                    "summary": {
                        "total_fg_pixels": fg,
                        "overall_fg_fraction": 0.005,
                        "overall_line_score": 0.35 + fg % 7 * 1e-4,
                        "overall_column_score": 0.20 + fg % 5 * 1e-3,
                    }
                }
            )
        )
        args.append(f"{tag}={p}")
    monkeypatch.setattr(sys, "argv", ["analyse_gap_ink_arm.py", *args])
    mod.main()
    out = capsys.readouterr().out
    assert "NULL READING" in out
    assert "design" in out and "9.0%" in out
    assert "no effect larger" not in out and "95% CI" in out


def test_end_to_end_writes_the_registered_fields(tmp_path, monkeypatch):
    vals = {
        "baseline01": 1_789_206,
        "seed02": 1_732_741,
        "seed03": 1_620_364,
        "seed04": 1_682_825,
        "gap133": 1_591_857,
        "gap133s2": 1_540_000,
        "gap133s3": 1_570_000,
    }
    args = []
    for tag, fg in vals.items():
        p = tmp_path / f"{tag}.json"
        p.write_text(
            json.dumps(
                {
                    "summary": {
                        "total_fg_pixels": fg,
                        "overall_fg_fraction": 0.0045,
                        "overall_line_score": 0.34 + fg % 7 * 1e-4,
                        "overall_column_score": 0.18 + fg % 5 * 1e-3,
                    }
                }
            )
        )
        args.append(f"{tag}={p}")
    out = tmp_path / "res.json"
    monkeypatch.setattr(
        sys, "argv", ["analyse_gap_ink_arm.py", *args, "--out", str(out)]
    )
    mod.main()
    got = json.loads(out.read_text(), parse_constant=pytest.fail)
    assert len(got["base"]) == 4 and len(got["gap"]) == 3
    assert set(got["results"]) == set(mod.METRICS)
    assert "ci" in got["results"][mod.PRIMARY]


def test_a_metric_with_no_spread_is_called_degenerate_not_significant():
    """Zero variance in both arms used to divide by zero in the Welch df, which
    would have crashed the analysis after seven hours of compute. It must report
    that no inference is possible, not invent a p-value."""
    w = mod.welch([1.0, 1.0, 1.0, 1.0], [2.0, 2.0, 2.0])
    assert w["degenerate"] is True
    assert math.isnan(w["p"])


def test_a_degenerate_primary_metric_stops_the_run(tmp_path, monkeypatch):
    """A constant objective is a broken measurement, not a null result."""
    args = []
    for tag in list(mod.BASE_ARMS) + list(mod.GAP_ARMS):
        p = tmp_path / f"{tag}.json"
        p.write_text(json.dumps({"summary": {k: 1.0 for k in mod.METRICS}}))
        args.append(f"{tag}={p}")
    monkeypatch.setattr(sys, "argv", ["analyse_gap_ink_arm.py", *args])
    with pytest.raises(SystemExit) as e:
        mod.main()
    assert "zero variance" in str(e.value)


def _arguments(tmp_path, monkeypatch, *, baseline=0.35, ink=None, gap_sats=()):
    # Published first-look counts. The negative difference misses significance.
    counts = (
        ink
        if ink is not None
        else [1789206, 1732741, 1620364, 1682825, 1591857, 1604683, 1448920]
    )
    tags = mod.BASE_ARMS + mod.GAP_ARMS
    sats = dict(zip(mod.GAP_ARMS, gap_sats, strict=False))
    args = []
    for tag, count in zip(tags, counts, strict=True):
        summary = {
            "total_fg_pixels": count,
            "overall_fg_fraction": count / 3.6e8,
            "overall_line_score": baseline if tag in mod.BASE_ARMS else 0.3,
            "overall_column_score": 0.2 + count % 5 / 100,
        }
        path = tmp_path / f"{tag}.json"
        path.write_text(json.dumps({"summary": summary}))
        spec = f"{tag}={path}"
        if tag in sats:
            sat = tmp_path / f"{tag}_sat.json"
            sat.write_text(
                json.dumps({"summary": {"satisfied_area_fraction": sats[tag]}})
            )
            spec += f",{sat}"
        args.append(spec)
    out = tmp_path / "out.json"
    out.write_text("previous")
    monkeypatch.setattr(sys, "argv", ["x", *args, "--out", str(out)])
    return out


@pytest.mark.parametrize("baseline", [0.0, 0.35])
def test_undefined_secondary_preserves_direction_prediction(
    tmp_path, monkeypatch, capsys, baseline
):
    out = _arguments(tmp_path, monkeypatch, baseline=baseline)
    mod.main()
    text = capsys.readouterr().out
    assert "-> MET" in text and "nan" not in text.lower()
    results = json.loads(out.read_text(), parse_constant=pytest.fail)["results"]
    primary = results[mod.PRIMARY]
    assert primary["p"] == pytest.approx(0.0637, abs=0.00005)
    assert primary["verdict"] == "not established"
    line = results["overall_line_score"]
    assert line["degenerate"] and line["verdict"] == "degenerate"
    assert line["mean_base"] == baseline and line["mean_gap"] == 0.3
    assert line["ci"] == [None, None]
    assert all(line[key] is None for key in ("t", "p", "df"))
    if baseline:
        assert line["rel_diff"] == pytest.approx((0.3 - baseline) / baseline)
    else:
        assert line["rel_diff"] is None
    assert results["overall_column_score"]["p"] is not None


@pytest.mark.parametrize(
    ("inputs", "reason"),
    [
        ({"ink": [0] * 4 + [1, 2, 3]}, "zero baseline"),
        ({"ink": [100] * 7}, "zero variance"),
        ({"ink": [float("nan")] + [100] * 6}, "finite"),
        ({"baseline": -1}, "nonnegative"),
        ({"gap_sats": [0.4, 0.6, 0.8]}, ">=2 fits per arm"),
    ],
)
def test_invalid_comparison_preserves_report(
    tmp_path, monkeypatch, capsys, inputs, reason
):
    out = _arguments(tmp_path, monkeypatch, **inputs)
    with pytest.raises(SystemExit, match=reason):
        mod.main()
    assert "registered prediction" not in capsys.readouterr().out
    assert out.read_text() == "previous"


def test_two_remaining_gap_fits_still_support_a_first_look(tmp_path, monkeypatch):
    out = _arguments(tmp_path, monkeypatch, gap_sats=[0.84, 0.841, 0.5])
    mod.main()
    data = json.loads(out.read_text(), parse_constant=pytest.fail)
    assert data["gap"] == ["gap133", "gap133s2"]
    assert data["mde"] == pytest.approx(mod.detectable_effect(4, 2))


def test_first_look_uses_its_own_threshold(tmp_path, monkeypatch):
    out = _arguments(tmp_path, monkeypatch, ink=[10, 11, 12, 13, 8, 9, 10])
    mod.main()
    ink = json.loads(out.read_text(), parse_constant=pytest.fail)["results"][
        mod.PRIMARY
    ]
    assert 0.0294 < ink["p"] < 0.05
    assert ink["verdict"] == "REDUCES"


def test_partial_satisfaction_refuses_instead_of_skipping_the_gate():
    """One missing satisfaction json used to disable the gate for the whole
    arm, pooling an outlier (0.50 against 0.84) the supplied jsons would
    have dropped. Some-but-not-all is a broken input set, not the
    registered no-satisfaction case."""
    rows = [
        {"tag": "baseline01", "satisfied_area_fraction": 0.84},
        {"tag": "seed02", "satisfied_area_fraction": 0.50},
        {"tag": "seed03"},
    ]
    with pytest.raises(SystemExit, match="seed03"):
        mod.quality_gate(rows, "BASE")


def test_no_satisfaction_at_all_still_skips_the_gate(capsys):
    rows = [{"tag": t} for t in mod.GAP_ARMS]
    assert mod.quality_gate(rows, "GAP") == rows
    assert "SKIPPED" in capsys.readouterr().out


@pytest.mark.parametrize(
    "metric,value",
    [
        ("overall_fg_fraction", 1.5),
        ("overall_line_score", 35.0),
        ("overall_column_score", 20.0),
        ("satisfied_area_fraction", 84.0),
    ],
)
def test_percent_scale_fractions_and_scores_are_refused(tmp_path, metric, value):
    """35.0 for a 0.35 line score passed as a finite nonnegative number;
    equal percent-scale satisfied areas pooled through the gate (spread 0),
    and a percent-scale score among fraction-scale siblings fabricates an
    arm difference."""
    summary = {
        "total_fg_pixels": 100,
        "overall_fg_fraction": 0.005,
        "overall_line_score": 0.35,
        "overall_column_score": 0.20,
    }
    sat = 0.84
    if metric == "satisfied_area_fraction":
        sat = value
    else:
        summary[metric] = value
    mp = tmp_path / "m.json"
    mp.write_text(json.dumps({"summary": summary}))
    sp = tmp_path / "s.json"
    sp.write_text(json.dumps({"summary": {"satisfied_area_fraction": sat}}))
    with pytest.raises(SystemExit, match="not a fraction"):
        mod.load(f"baseline01={mp},{sp}")


def test_a_huge_integer_metric_is_refused_by_name_not_a_crash(tmp_path):
    """math.isfinite() raises OverflowError on a 400-digit JSON integer;
    corrupt input must be refused, not crash the analysis."""
    mp = tmp_path / "m.json"
    mp.write_text(
        '{"summary": {"total_fg_pixels": 1'
        + "0" * 400
        + ', "overall_fg_fraction": 0.005, "overall_line_score": 0.35,'
        ' "overall_column_score": 0.2}}'
    )
    with pytest.raises(SystemExit, match="finite nonnegative total_fg_pixels"):
        mod.load(f"baseline01={mp}")
