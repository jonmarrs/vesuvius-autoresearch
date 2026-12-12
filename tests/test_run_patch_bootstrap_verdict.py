"""Tests for the verdict runner's path resolution.

The runner decides nothing; the only thing it can get wrong is which files it
hands to the analysis. The dangerous case is an ambiguous fit directory, which
arises the moment a single arm is re-run, so that is pinned hardest.
"""

import json
import os
import sys

import pytest

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_REPO, "scripts"))

import run_patch_bootstrap_verdict as mod  # noqa: E402


def _arm(root, tag, *, dirs=1, metrics=True, sat=True):
    if metrics:
        d = root / f"outer_{tag}" / "ink_metric"
        d.mkdir(parents=True)
        (d / "metrics.json").write_text(json.dumps({"summary": {}}))
    for k in range(dirs):
        f = root / f"2026-09-0{k + 1}_s1_slice_x-patch_{tag}"
        f.mkdir()
        if sat:
            (f / "satisfaction_metrics_fitted.json").write_text(
                json.dumps({"summary": {}})
            )


def test_a_clean_arm_resolves(tmp_path):
    _arm(tmp_path, "boot090s1")
    m, s = mod.resolve(str(tmp_path), "boot090s1")
    assert m.endswith("metrics.json")
    assert s.endswith("satisfaction_metrics_fitted.json")


def test_two_fit_directories_is_refused_not_guessed(tmp_path):
    """A re-run arm leaves two directories. Picking either silently could pair
    fresh metrics with a stale satisfaction file."""
    _arm(tmp_path, "boot090s1", dirs=2)
    with pytest.raises(SystemExit) as e:
        mod.resolve(str(tmp_path), "boot090s1")
    assert "exactly one fit directory, found 2" in str(e.value)
    assert "Refusing to guess" in str(e.value)


def test_an_unscored_arm_is_named(tmp_path):
    _arm(tmp_path, "rand090s3", metrics=False)
    with pytest.raises(SystemExit) as e:
        mod.resolve(str(tmp_path), "rand090s3")
    assert "not scored yet" in str(e.value)


def test_a_missing_satisfaction_file_is_caught(tmp_path):
    _arm(tmp_path, "boot090s2", sat=False)
    with pytest.raises(SystemExit) as e:
        mod.resolve(str(tmp_path), "boot090s2")
    assert "satisfaction_metrics_fitted.json" in str(e.value)


def test_build_args_emits_one_spec_per_registered_arm(tmp_path):
    for t in mod.BOOT + mod.RAND:
        _arm(tmp_path, t)
    specs = mod.build_args(str(tmp_path))
    assert len(specs) == 6
    assert [s.split("=")[0] for s in specs] == list(mod.BOOT + mod.RAND)
    assert all("," in s for s in specs)


def test_the_registered_arm_names_match_the_analysis(tmp_path):
    import analyse_patch_bootstrap as an

    assert mod.BOOT == an.BOOTSTRAP_ARMS
    assert mod.RAND == an.RANDOM_ARMS


# --- two studies, one resolver ------------------------------------------------
#
# The STRIPMATCH follow-up reuses the BOOTSTRAP arms and compares them against a
# differently-built control. It shares this resolver rather than copying it, so
# the ambiguity guard cannot drift between two versions.


def test_the_registered_studies_are_declared():
    assert set(mod.STUDIES) == {
        "bootstrap",
        "stripmatch",
        "samewinding",
        "samewinding-current",
    }
    assert mod.STUDIES["bootstrap"][0] == mod.BOOT + mod.RAND
    assert mod.STUDIES["stripmatch"][0] == mod.BOOT + mod.STRIP
    assert mod.STUDIES["samewinding"][0] == mod.NOSAME + mod.BASE6


def test_the_samewinding_study_is_three_versus_six():
    """Unlike the other two, its control is the six existing full-input
    baselines rather than a purpose-built arm, so the comparison is 3v6."""
    tags = mod.STUDIES["samewinding"][0]
    assert len(mod.NOSAME) == 3
    assert len(mod.BASE6) == 6
    assert len(tags) == 9
    assert not set(mod.NOSAME) & set(mod.BASE6)


def test_each_study_names_its_own_analysis_script():
    scripts = {name: a for name, (_, a) in mod.STUDIES.items()}
    assert scripts["bootstrap"] == "analyse_patch_bootstrap.py"
    assert scripts["stripmatch"] == "analyse_stripmatch.py"
    assert scripts["samewinding"] == "analyse_same_winding.py"
    assert scripts["samewinding-current"] == "analyse_same_winding_current.py"
    # every study must have its OWN analysis: sharing one would let a rule
    # registered for one comparison silently decide another.
    assert len(set(scripts.values())) == len(mod.STUDIES)


def test_stripmatch_reuses_the_bootstrap_arms_and_adds_no_new_ones(tmp_path):
    """The follow-up must NOT refit BOOTSTRAP; reusing those arms is the design."""
    tags = mod.STUDIES["stripmatch"][0]
    assert set(mod.BOOT) < set(tags)
    assert not set(mod.RAND) & set(tags)
    for t in tags:
        _arm(tmp_path, t)
    specs = mod.build_args(str(tmp_path), tags)
    assert [s.split("=")[0] for s in specs] == list(tags)


def test_the_stripmatch_arm_names_match_its_analysis():
    import analyse_stripmatch as an

    assert mod.BOOT == an.BOOTSTRAP_ARMS
    assert mod.STRIP == an.STRIPMATCH_ARMS


def test_the_ambiguity_guard_applies_to_stripmatch_too(tmp_path):
    _arm(tmp_path, "strip090s1", dirs=2)
    with pytest.raises(SystemExit) as e:
        mod.resolve(str(tmp_path), "strip090s1")
    assert "Refusing to guess" in str(e.value)


def test_a_sibling_fit_cannot_supply_missing_satisfaction(tmp_path):
    root = tmp_path / "run[1]"
    _arm(root, "boot090s1", dirs=0)
    _arm(tmp_path / "run1", "boot090s1")
    with pytest.raises(SystemExit, match="exactly one fit directory, found 0"):
        mod.resolve(str(root), "boot090s1")


def test_resolver_keeps_literal_root_and_tag(tmp_path):
    root = tmp_path / "run[1]"
    _arm(root, "seed[2]")
    _arm(tmp_path / "run1", "seed2")
    metrics, sat = mod.resolve(str(root), "seed[2]")
    assert metrics == str(root / "outer_seed[2]/ink_metric/metrics.json")
    assert sat == str(
        root / "2026-09-01_s1_slice_x-patch_seed[2]/satisfaction_metrics_fitted.json"
    )


def test_regular_file_is_not_a_second_fit_directory(tmp_path):
    _arm(tmp_path, "boot090s1")
    (tmp_path / "note-patch_boot090s1").touch()
    _, sat = mod.resolve(tmp_path, "boot090s1")
    assert os.path.isfile(sat)
