"""Tests for the tier-aware noise-floor measurement.

The instrument being replaced is a hardcoded `OUTER_CV = 0.0421` carrying df=3.
Two things must hold for the replacement to be trustworthy, and both are pinned
here rather than left to the report:

1. it reproduces the published figure from the published fits (a positive
   control -- an instrument that cannot recover a known answer measures nothing);
2. it cannot pool the two code tiers, which are different instruments.
"""

import json
import os
import statistics as st
import sys

import pytest

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_REPO, "scripts"))

import measure_noise_floor as mod  # noqa: E402


def test_pooled_cv_recovers_a_known_spread():
    """Positive control: one group whose CV is known by construction."""
    v = [100.0, 110.0, 90.0]
    cv, df = mod.pooled_cv({"g": v})
    assert df == 2
    assert cv == pytest.approx(st.stdev(v) / st.mean(v), rel=1e-9)


def test_pooling_uses_RELATIVE_deviations_so_tiers_at_different_means_are_comparable():
    """The current tier sits ~68% above the pinned one. Absolute pooling would
    let the higher-mean group dominate purely through scale."""
    lo = [100.0, 110.0, 90.0]
    hi = [x * 10 for x in lo]  # same CV, ten times the mean
    cv_lo, _ = mod.pooled_cv({"a": lo})
    cv_both, _ = mod.pooled_cv({"a": lo, "b": hi})
    assert cv_both == pytest.approx(cv_lo, rel=1e-9)


def test_degrees_of_freedom_add_across_groups_not_fits():
    cv, df = mod.pooled_cv({"a": [1.0, 2.0], "b": [3.0, 4.0, 5.0]})
    assert df == 1 + 2  # five fits, three df


def test_a_singleton_group_contributes_nothing():
    cv_a, df_a = mod.pooled_cv({"a": [100.0, 110.0, 90.0]})
    cv_b, df_b = mod.pooled_cv({"a": [100.0, 110.0, 90.0], "solo": [5000.0]})
    assert (cv_a, df_a) == (cv_b, df_b)


def test_no_groups_with_replication_is_an_error_not_a_zero():
    with pytest.raises(ValueError):
        mod.pooled_cv({"solo": [1.0]})


def test_the_two_tiers_are_disjoint_and_there_is_no_pooled_tier():
    pinned = {t for ts in mod.PINNED_GROUPS.values() for t in ts}
    current = {t for ts in mod.CURRENT_GROUPS.values() for t in ts}
    assert not (pinned & current)
    assert set(mod.TIERS) == {"pinned", "current"}


def test_cv_ci_brackets_the_estimate_and_widens_as_df_shrinks():
    lo3, hi3 = mod.cv_ci(0.05, 3)
    lo18, hi18 = mod.cv_ci(0.05, 18)
    assert lo3 < 0.05 < hi3 and lo18 < 0.05 < hi18
    assert (hi3 / lo3) > (hi18 / lo18), "a df=3 CV must be the less certain one"


def test_mde_matches_the_formula_the_registrations_used():
    assert mod.mde(0.0421, 3, 3) == pytest.approx(0.096, abs=0.004)


@pytest.mark.skipif(
    not os.path.isdir("/home/jon/openclaw-workspace/Neo-VM/spiral_out"),
    reason="fit corpus not present",
)
def test_positive_control_reproduces_the_published_0421_from_its_own_four_fits():
    """`outer_winding_noise_floor.md` reports 0.0421 from baseline01 and seeds
    02-04. If this instrument cannot recover that, it is not measuring the same
    thing and no other number it prints can be trusted."""
    D = mod.load("/home/jon/openclaw-workspace/Neo-VM/spiral_out")
    four = [D[t] for t in ("baseline01", "seed02", "seed03", "seed04")]
    assert st.stdev(four) / st.mean(four) == pytest.approx(
        mod.PUBLISHED_PINNED_CV, abs=5e-4
    )


@pytest.mark.skipif(
    not os.path.isfile(os.path.join(_REPO, "reports/noise_floor_by_tier.json")),
    reason="measurement not run",
)
def test_the_published_json_keeps_the_tiers_separate_and_records_df():
    r = json.load(open(os.path.join(_REPO, "reports/noise_floor_by_tier.json")))
    assert "pinned" in r and "current" in r
    assert r["pinned"]["df"] > r["current"]["df"], "pinned has far more replication"
    # The correction that goes against us: the hardcoded constant is optimistic.
    assert r["pinned"]["cv"] > mod.PUBLISHED_PINNED_CV


@pytest.mark.parametrize("name", ["run[1]", "outer_archive"])
def test_load_uses_arm_names_relative_to_the_requested_root(tmp_path, name):
    for root, ink in [(tmp_path / name, 100), (tmp_path / "run1", 999)]:
        folder = root / "outer_seed02" / "ink_metric"
        folder.mkdir(parents=True)
        (folder / "metrics.json").write_text(json.dumps({"summary": {mod.INK: ink}}))

    assert mod.load(str(tmp_path / name)) == {"seed02": 100}


def _write_metrics(root, tag, ink):
    folder = root / f"outer_{tag}" / "ink_metric"
    folder.mkdir(parents=True)
    path = folder / "metrics.json"
    path.write_text(json.dumps({"summary": {mod.INK: ink}}))
    return path


@pytest.mark.parametrize(
    "ink", [-1, True, False, 1.5, "12", None, float("nan"), float("inf")]
)
def test_load_refuses_invalid_pixel_counts(tmp_path, ink):
    _write_metrics(tmp_path, "seed02", ink)
    with pytest.raises(ValueError, match="seed02.*total_fg_pixels"):
        mod.load(str(tmp_path))


def test_load_retains_zero_and_checks_supplied_strip_counts(tmp_path):
    _write_metrics(tmp_path, "baseline01", 0)
    path = _write_metrics(tmp_path, "seed02", 12)
    data = {
        "summary": {mod.INK: 12, "total_pixels": 20},
        "strips": [{"fg_pixels": 6, "total_pixels": 10}] * 2,
    }
    path.write_text(json.dumps(data))
    assert mod.load(str(tmp_path)) == {"baseline01": 0, "seed02": 12}

    data["summary"][mod.INK] = 11
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="seed02.*scored strips"):
        mod.load(str(tmp_path))


@pytest.mark.parametrize(
    "document",
    [
        '{"summary": {"total_fg_pixels": -1}}',
        '{"summary": {"total_fg_pixels": 4, "total_pixels": 3}}',
        '{"summary": {}}',
        "{",
    ],
)
def test_bad_ink_stops_before_printing_or_replacing_report(
    tmp_path, monkeypatch, capsys, document
):
    _write_metrics(tmp_path, "baseline01", 100)
    _write_metrics(tmp_path, "seed02", 120)
    _write_metrics(tmp_path, "curbase_s1", 150).write_text(document)
    report = tmp_path / "floor.json"
    report.write_text("previous")
    monkeypatch.setattr(
        sys, "argv", ["noise", "--spiral-out", str(tmp_path), "--json", str(report)]
    )
    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert "curbase_s1" in output.err and "total_fg_pixels" in output.err
    assert not output.out
    assert report.read_text() == "previous"


def test_zero_ink_is_valid_but_zero_group_mean_has_no_relative_spread(
    tmp_path, monkeypatch, capsys
):
    _write_metrics(tmp_path, "baseline01", 0)
    _write_metrics(tmp_path, "seed02", 120)
    _write_metrics(tmp_path, "curbase_s1", 0)
    path = _write_metrics(tmp_path, "curbase_s2", 100)
    report = tmp_path / "floor.json"
    monkeypatch.setattr(
        sys, "argv", ["noise", "--spiral-out", str(tmp_path), "--json", str(report)]
    )
    assert mod.main() == 0
    prior = report.read_bytes()
    assert json.loads(prior)["pinned"]["cv"] == pytest.approx(2**0.5)
    capsys.readouterr()

    path.write_text(json.dumps({"summary": {mod.INK: 0}}))
    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert "curbase_d8c5f488a" in output.err and "zero mean" in output.err
    assert not output.out
    assert report.read_bytes() == prior


def _tier_report(tmp_path, monkeypatch, capsys, pinned, current):
    for tag, count in zip(
        ("baseline01", "seed02", "curbase_s1", "curbase_s2"),
        pinned + current,
        strict=True,
    ):
        _write_metrics(tmp_path, tag, count)
    report = tmp_path / "floor.json"
    monkeypatch.setattr(
        sys, "argv", ["noise", "--spiral-out", str(tmp_path), "--json", str(report)]
    )
    assert mod.main() == 0
    data = json.loads(report.read_text())
    json.dumps(data, allow_nan=False)
    return data, capsys.readouterr().out


@pytest.mark.parametrize(
    "pinned, current, constant",
    [
        ((10, 12), (20, 20), {"current"}),
        ((10, 10), (20, 24), {"pinned"}),
        ((10, 10), (20, 20), {"pinned", "current"}),
    ],
)
def test_zero_variance_withholds_inference_but_preserves_tiers(
    tmp_path, monkeypatch, capsys, pinned, current, constant
):
    data, stdout = _tier_report(tmp_path, monkeypatch, capsys, pinned, current)
    for tier in ("pinned", "current"):
        row = data[tier]
        assert row["n_fits"] == 2 and row["df"] == 1
        if tier in constant:
            assert row["cv"] == 0
            assert row["ci95"] is None and row["mde_3v3"] is None
        else:
            assert row["ci95"][0] < row["cv"] < row["ci95"][1]
            assert row["mde_3v3"] > 0
    assert "tier_comparison" not in data
    reason = data["tier_comparison_unavailable"]
    assert "zero variance" in reason and reason in stdout
    assert all(tier in reason for tier in constant)
    assert "CV ratio" not in stdout and "p=" not in stdout
    assert "95% CI [0.0000, 0.0000]" not in stdout
    if "pinned" in constant:
        assert "OPTIMISTIC" not in stdout


def test_equal_positive_cvs_give_a_valid_two_sided_probability(
    tmp_path, monkeypatch, capsys
):
    data, stdout = _tier_report(tmp_path, monkeypatch, capsys, (10, 12), (20, 24))
    comparison = data["tier_comparison"]
    assert comparison["ratio"] == comparison["F"] == 1
    assert 0 <= comparison["p"] <= 1
    assert comparison["p"] == pytest.approx(1)
    assert "tier_comparison_unavailable" not in data
    assert "CV ratio" in stdout


def test_missing_scipy_keeps_a_strict_json_report(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(mod, "stats", None)
    data, stdout = _tier_report(tmp_path, monkeypatch, capsys, (10, 12), (20, 24))
    for tier in ("pinned", "current"):
        assert data[tier]["ci95"] is None
        assert data[tier]["mde_3v3"] > 0
    assert "tier_comparison" not in data
    assert "SciPy" in data["tier_comparison_unavailable"]
    assert "SciPy" in stdout and "nan" not in stdout


def test_ratio_uses_pinned_as_numerator_even_below_published_cv(
    tmp_path, monkeypatch, capsys
):
    data, stdout = _tier_report(tmp_path, monkeypatch, capsys, (99, 101), (96, 104))
    comparison = data["tier_comparison"]
    assert comparison["ratio"] == pytest.approx(0.25)
    assert comparison["F"] == pytest.approx(0.25**2)
    assert 0 < comparison["p"] < 1
    assert "pinned/current" in stdout and "OPTIMISTIC" not in stdout


@pytest.mark.parametrize(
    "tags",
    [
        ("baseline01",),
        ("baseline01", "gap133", "curbase_s1"),
        ("unlisted_s1", "unlisted_s2"),
    ],
)
def test_no_replicated_group_stops_before_output(tmp_path, monkeypatch, capsys, tags):
    for tag in tags:
        _write_metrics(tmp_path, tag, 10)
    report = tmp_path / "floor.json"
    report.write_text("previous")
    monkeypatch.setattr(
        sys, "argv", ["noise", "--spiral-out", str(tmp_path), "--json", str(report)]
    )
    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert "two or more fits" in output.err and "group" in output.err
    assert not output.out
    assert report.read_text() == "previous"


def test_one_replicated_group_is_enough_for_its_tier(tmp_path, monkeypatch, capsys):
    for tag, count in [("baseline01", 10), ("curbase_s1", 20), ("curbase_s2", 24)]:
        _write_metrics(tmp_path, tag, count)
    report = tmp_path / "floor.json"
    monkeypatch.setattr(
        sys, "argv", ["noise", "--spiral-out", str(tmp_path), "--json", str(report)]
    )
    assert mod.main() == 0
    data = json.loads(report.read_text())
    assert set(data) == {"current"}
    assert data["current"]["n_fits"] == 2
    assert data["current"]["df"] == 1
    assert "pinned: no group with two or more fits" in capsys.readouterr().out


@pytest.mark.parametrize(
    "change",
    [
        "metrics",
        "summary_only",
        "mesh",
        "extra_winding",
        "slice",
        "strip",
        "pending",
        "malformed",
    ],
)
def test_noise_floor_checks_score_record_before_output(
    tmp_path, monkeypatch, capsys, change
):
    from repro.spiral_render.artifacts import validate_arm, validate_metrics

    _write_metrics(tmp_path, "baseline01", 100)  # Historical summary without a record.
    arm = tmp_path / "outer_seed02"
    meshes = arm / "meshes"
    for winding in ("009", "010"):
        mesh = meshes / f"w{winding}_spliced_seed02"
        mesh.mkdir(parents=True)
        for axis in "xyz":
            (mesh / f"{axis}.tif").write_bytes(axis.encode())
    validate_arm(arm, 9, 10, source=meshes, record="rendering")
    slice_path = meshes / "concat/w009-010_flat/ink/00.tif"
    strip = meshes / "ink/strip.jpg"
    for path in (slice_path, strip):
        path.parent.mkdir(parents=True)
        path.write_bytes(b"ink")
    validate_arm(arm, 9, 10, source=meshes, record="scoring")
    metrics = _write_metrics(tmp_path, "seed02", 120)
    data = {
        "summary": {mod.INK: 120, "total_pixels": 200},
        "strips": [{"fg_pixels": 120, "total_pixels": 200}],
    }
    metrics.write_text(json.dumps(data))
    # The scorer checks the file before finalizing the record.
    validate_metrics(metrics)
    record = arm / "outer_score.json"
    pending = record.read_bytes()
    validate_arm(arm, 9, 10, source=meshes, record="complete")

    report = tmp_path / "floor.json"
    monkeypatch.setattr(
        sys, "argv", ["noise", "--spiral-out", str(tmp_path), "--json", str(report)]
    )
    assert mod.main() == 0
    prior = report.read_bytes()
    capsys.readouterr()
    if change == "metrics":
        data["summary"][mod.INK] = data["strips"][0]["fg_pixels"] = 190
        metrics.write_text(json.dumps(data))
    elif change == "summary_only":
        metrics.write_text(json.dumps({"summary": data["summary"]}))
    elif change == "mesh":
        (meshes / "w010_spliced_seed02/z.tif").write_bytes(b"Z")
    elif change == "extra_winding":
        (meshes / "w011_spliced_seed02").mkdir()
    elif change == "slice":
        slice_path.write_bytes(b"new")
    elif change == "strip":
        strip.unlink()
    elif change == "pending":
        record.write_bytes(pending)
    else:
        record.write_text("{")

    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert "seed02" in output.err and not output.out
    assert report.read_bytes() == prior
