"""Tests for the corpus-level correlation.

The point of this analysis is the INTERVAL, not the point estimate, so the tests
that matter are the ones pinning that a CI is reported and that it is refused
when n is too small to mean anything. A bare r of -0.12 read without its interval
would overclaim in the direction we already believe.
"""

import json
import math
import os
import sys

import pytest

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_REPO, "scripts"))

import correlate_geometry_ink as mod  # noqa: E402


def test_pearson_matches_a_known_value():
    assert mod.pearson([1, 2, 3, 4], [2, 4, 6, 8]) == pytest.approx(1.0)
    assert mod.pearson([1, 2, 3, 4], [8, 6, 4, 2]) == pytest.approx(-1.0)


def test_pearson_is_undefined_for_a_constant_input():
    assert math.isnan(mod.pearson([1, 2, 3, 4], [1, 1, 1, 1]))


def test_a_ci_is_refused_below_n_equals_four():
    """n=3 gives a meaningless interval; the script must print 'too small'
    rather than a number a reader would quote."""
    assert mod.fisher_ci(0.5, 3) is None
    assert mod.fisher_ci(0.5, 2) is None
    assert mod.fisher_ci(0.5, 10) is not None


def test_the_ci_widens_as_n_shrinks():
    wide = mod.fisher_ci(0.3, 6)
    narrow = mod.fisher_ci(0.3, 60)
    assert (wide[1] - wide[0]) > (narrow[1] - narrow[0])


def test_the_ci_brackets_the_point_estimate():
    for n in (6, 12, 24, 100):
        lo, hi = mod.fisher_ci(-0.121, n)
        assert lo < -0.121 < hi


def test_a_perfect_correlation_has_no_finite_interval():
    """r = ±1 makes the Fisher transform infinite; refuse rather than emit inf."""
    assert mod.fisher_ci(1.0, 24) is None
    assert mod.fisher_ci(-1.0, 24) is None


def test_subgroups_are_disjoint_and_named():
    rows = [
        {"tag": t, "satisfied_area": 0.8, "total_fg_pixels": 1}
        for t in ("baseline01", "boot090s1", "nosame_s1", "seed02")
    ]
    g = mod.subgroups(rows)
    assert set(g) == {
        "all fits in tier",
        "seed-only baselines",
        "patch-selection arms",
        "constraint-ablation arms",
    }
    assert len(g["all fits in tier"]) == 4
    tags = [r["tag"] for r in g["seed-only baselines"]]
    assert tags == ["baseline01", "seed02"]
    # the three named subgroups must not overlap
    named = [set(r["tag"] for r in g[k]) for k in g if k != "all fits in tier"]
    for i in range(len(named)):
        for j in range(i + 1, len(named)):
            assert not named[i] & named[j]


# --- the two tiers must never be pooled ---------------------------------------
#
# Current villa recovers 67.6% more ink than the pinned tree through a
# byte-identical scorer. Before tiering, this script silently absorbed the
# current-code arms and reported 27 fits at "100% spread" with r = -0.090 -- a
# number that is the code change, not a relationship, and that would have been
# quotable. The published figure is the PINNED tier's r = -0.121 over 24 fits.


def test_tier_assignment_covers_both_families():
    assert mod.tier_of("curbase_s1") == "current"
    assert mod.tier_of("nosamecur_s2") == "current"
    for t in (
        "baseline01",
        "seed04",
        "boot090s1",
        "rand090s3",
        "strip090s2",
        "nosame_s1",
    ):
        assert mod.tier_of(t) == "pinned", t


def test_the_old_ablation_arms_are_not_mistaken_for_current_ones():
    """`nosame_s1` (pinned) and `nosamecur_s1` (current) differ by three
    characters; a prefix that caught both would silently pool them."""
    assert mod.tier_of("nosame_s1") == "pinned"
    assert mod.tier_of("nosamecur_s1") == "current"


def test_subgroups_never_return_a_cross_tier_group():
    rows = [
        {"tag": "baseline01", "satisfied_area": 0.84, "total_fg_pixels": 1_700_000},
        {"tag": "curbase_s1", "satisfied_area": 0.85, "total_fg_pixels": 2_900_000},
    ]
    pinned = [r for r in rows if mod.tier_of(r["tag"]) == "pinned"]
    current = [r for r in rows if mod.tier_of(r["tag"]) == "current"]
    assert len(pinned) == 1 and len(current) == 1
    # subgroups is documented as operating WITHIN a tier; feeding it one tier
    # must never surface the other's tag.
    tags = {r["tag"] for g in mod.subgroups(pinned).values() for r in g}
    assert "curbase_s1" not in tags


def test_the_pooled_correlation_is_not_reported(capsys):
    """A pooled number that exists will get quoted, so it must not be printed."""
    import subprocess
    import sys as _s

    proc = subprocess.run(
        [_s.executable, os.path.join(_REPO, "scripts", "correlate_geometry_ink.py")],
        capture_output=True,
        text=True,
    )
    # the script reads the scored fits under spiral_out; without them it says so
    # and prints no table, which is not the pooled number this test is about
    if "no scored fits with satisfaction found" in proc.stderr:
        pytest.skip("spiral_out's scored fits are not on this machine")
    out = proc.stdout
    assert "NON-COMPARABLE TIERS" in out
    assert "pinned tree:" in out
    # the old pooled framing must be gone
    assert "ALL fits" not in out


def test_an_upstream_fit_is_reported_in_its_own_tier(monkeypatch, capsys):
    """The table has three tiers; a two-key dict here raised KeyError on an upfit_ row."""
    rows = [
        {"tag": t, "satisfied_area": a, "total_fg_pixels": ink}
        for t, a, ink in (
            ("baseline01", 0.8, 1.8e6),
            ("curbase_s1", 0.85, 2.9e6),
            ("upfit_s1", 0.9, 3.0e6),
        )
    ]
    monkeypatch.setattr(mod, "collect", lambda spiral_out: rows)
    monkeypatch.setattr(sys, "argv", ["correlate_geometry_ink.py"])
    assert mod.main() == 0
    out = capsys.readouterr().out
    for tier in ("pinned", "current", "upstream"):
        assert f"=== {tier} tree: 1 fits" in out


def _scored_fit(root, tag, ink, area, prefix="a"):
    metrics = root / f"outer_{tag}" / "ink_metric"
    metrics.mkdir(parents=True, exist_ok=True)
    (metrics / "metrics.json").write_text(
        json.dumps({"summary": {"total_fg_pixels": ink}})
    )
    fit = root / f"{prefix}-patch_{tag}"
    fit.mkdir()
    (fit / "satisfaction_metrics_fitted.json").write_text(
        json.dumps({"summary": {"satisfied_area_fraction": area}})
    )


@pytest.mark.parametrize("name", ["run[1]", "outer_archive"])
def test_collect_uses_only_the_requested_study(tmp_path, name):
    root = tmp_path / name
    _scored_fit(root, "seed02", 100, 0.8)
    _scored_fit(tmp_path / "run1", "seed02", 999, 0.1)
    assert mod.collect(root) == [
        {"tag": "seed02", "satisfied_area": 0.8, "total_fg_pixels": 100}
    ]


def test_collect_treats_tag_as_a_literal_suffix(tmp_path):
    _scored_fit(tmp_path, "seed[2]", 100, 0.8)
    _scored_fit(tmp_path, "seed2", 999, 0.1)
    rows = {row["tag"]: row for row in mod.collect(tmp_path)}
    assert rows["seed[2]"]["satisfied_area"] == 0.8


@pytest.mark.parametrize("complete", [True, False])
def test_collect_refuses_to_guess_between_reruns(tmp_path, complete):
    _scored_fit(tmp_path, "seed02", 100, 0.8)
    _scored_fit(tmp_path, "seed02", 100, 0.1, prefix="b")
    if not complete:
        (tmp_path / "b-patch_seed02/satisfaction_metrics_fitted.json").unlink()
    with pytest.raises(ValueError, match="seed02.*found 2"):
        mod.collect(tmp_path)


def test_collect_skips_incomplete_arms_and_ignores_non_directory_matches(tmp_path):
    _scored_fit(tmp_path, "seed02", 100, 0.8)
    (tmp_path / "note-patch_seed02").touch()
    _scored_fit(tmp_path, "seed03", 900, 0.1)
    (tmp_path / "a-patch_seed03/satisfaction_metrics_fitted.json").unlink()
    assert [row["tag"] for row in mod.collect(tmp_path)] == ["seed02"]


@pytest.mark.parametrize("area", [0, 0.0, 1, 1.0])
def test_collect_includes_fraction_endpoints(tmp_path, area):
    _scored_fit(tmp_path, "baseline01", 100, area)
    assert mod.collect(tmp_path) == [
        {"tag": "baseline01", "satisfied_area": area, "total_fg_pixels": 100}
    ]


@pytest.mark.parametrize(
    "area",
    [
        1.5,
        -0.01,
        float("nan"),
        float("inf"),
        -float("inf"),
        True,
        False,
        "0.8",
        None,
        [],
        {},
    ],
)
def test_collect_refuses_invalid_fractions(tmp_path, area):
    _scored_fit(tmp_path, "baseline01", 100, area)
    with pytest.raises(ValueError, match="baseline01.*satisfied_area_fraction"):
        mod.collect(tmp_path)


def test_invalid_fraction_stops_the_whole_table(tmp_path, monkeypatch, capsys):
    _scored_fit(tmp_path, "baseline01", 100, 0.5)
    _scored_fit(tmp_path, "seed02", 120, 0.6)
    _scored_fit(tmp_path, "seed03", 110, 0.8)
    _scored_fit(tmp_path, "seed04", 180, 1.5)
    monkeypatch.setattr(sys, "argv", ["correlate", "--spiral-out", str(tmp_path)])
    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert not output.out
    assert "seed04" in output.err and "satisfied_area_fraction" in output.err


@pytest.mark.parametrize(
    "document", ["{", "[]", '{"summary": {}}', '{"summary": null}']
)
def test_present_but_unscored_geometry_identifies_the_fit(tmp_path, document):
    _scored_fit(tmp_path, "seed02", 100, 0.8)
    (tmp_path / "a-patch_seed02/satisfaction_metrics_fitted.json").write_text(document)
    with pytest.raises(ValueError, match="seed02.*satisfied_area_fraction"):
        mod.collect(tmp_path)


@pytest.mark.parametrize(
    "areas, inks, expected",
    [
        ([0.5] * 4, [1, 2, 3, 4], "n/a undefined correlation"),
        ([0, 0.25, 0.5, 0.75], [3] * 4, "n/a undefined correlation"),
        ([0, 0.25, 0.5, 0.75], [1, 2, 3, 4], "1.000 no finite Fisher CI"),
        ([0, 0.25, 0.5, 0.75], [4, 3, 2, 1], "-1.000 no finite Fisher CI"),
    ],
)
def test_unavailable_tier_interval_does_not_stop_later_tiers(
    tmp_path, monkeypatch, capsys, areas, inks, expected
):
    for i, (area, ink) in enumerate(zip(areas, inks, strict=True), 2):
        _scored_fit(tmp_path, f"seed0{i}", ink, area)
    current_fits = [(100, 0), (140, 0.2), (120, 0.75), (175, 1)]
    for i, (ink, area) in enumerate(current_fits, 1):
        _scored_fit(tmp_path, f"curbase_s{i}", ink, area)
    monkeypatch.setattr(sys, "argv", ["correlate", "--spiral-out", str(tmp_path)])
    assert mod.main() == 0
    pinned, current = capsys.readouterr().out.split("=== current tree")
    assert "all fits in tier 4 " + expected in " ".join(pinned.split())
    assert "n too small" not in pinned and "nan" not in pinned
    assert "no tier-level bound available" in pinned
    assert "tops out" not in pinned
    assert "0.720" in current and "[-0.78, +0.99]" in current
    assert "tops out at +0.99" in current


def test_unavailable_subgroup_interval_does_not_replace_tier_bound(
    tmp_path, monkeypatch, capsys
):
    for i in range(2, 6):
        _scored_fit(tmp_path, f"seed0{i}", i, 0.5)
    for i, area in enumerate([0.25, 0.5, 1], 1):
        _scored_fit(tmp_path, f"boot090s{i}", i, area)
    monkeypatch.setattr(sys, "argv", ["correlate", "--spiral-out", str(tmp_path)])
    assert mod.main() == 0
    table = " ".join(capsys.readouterr().out.split())
    assert "seed-only baselines 4 n/a undefined correlation" in table
    assert "n too small for a CI" in table
    assert "tops out at +0.86" in table


@pytest.mark.parametrize(
    "ink", [-1, True, False, 1.0, 0.5, "12", None, [], {}, float("inf"), float("nan")]
)
def test_bad_ink_count_stops_the_whole_table(tmp_path, monkeypatch, capsys, ink):
    _scored_fit(tmp_path, "baseline01", 120, 0.2)
    _scored_fit(tmp_path, "seed02", ink, 0.4)
    monkeypatch.setattr(sys, "argv", ["correlate", "--spiral-out", str(tmp_path)])
    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert not output.out
    assert "seed02" in output.err and "total_fg_pixels" in output.err


@pytest.mark.parametrize(
    "document",
    [
        "{",
        "[]",
        '{"summary": null}',
        '{"summary": {}}',
        '{"summary": {"total_fg_pixels": 2, "total_pixels": 1}}',
        '{"summary": {"total_fg_pixels": 0, "total_pixels": false}}',
        '{"summary": {"total_fg_pixels": 0, "total_pixels": 1}, "strips": null}',
        '{"summary": {"total_fg_pixels": 0, "total_pixels": 1}, "strips": []}',
        '{"summary": {"total_fg_pixels": 0, "total_pixels": 1}, "strips": [{"total_pixels": 1, "fg_pixels": 1}]}',
    ],
)
def test_invalid_ink_metrics_identify_the_fit(tmp_path, document):
    _scored_fit(tmp_path, "seed02", 100, 0.8)
    (tmp_path / "outer_seed02/ink_metric/metrics.json").write_text(document)
    with pytest.raises(ValueError, match="seed02.*total_fg_pixels"):
        mod.collect(tmp_path)


def test_accepts_zero_ink_and_checks_supplied_counts(tmp_path):
    _scored_fit(tmp_path, "baseline01", 0, 0.3)
    _scored_fit(tmp_path, "seed02", 2, 0.5)
    path = tmp_path / "outer_seed02/ink_metric/metrics.json"
    data = {"summary": {"total_fg_pixels": 2, "total_pixels": 2}}
    path.write_text(json.dumps(data))
    assert [row["total_fg_pixels"] for row in mod.collect(tmp_path)] == [0, 2]
    data["strips"] = [{"fg_pixels": 1, "total_pixels": 1}] * 2
    path.write_text(json.dumps(data))
    assert [row["total_fg_pixels"] for row in mod.collect(tmp_path)] == [0, 2]
