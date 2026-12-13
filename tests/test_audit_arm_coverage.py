"""The coverage auditor exists because two corrections in one day shared a cause:
data on disk exceeding what the analysis used, with nothing failing.

These tests pin the behaviour that makes it worth reading -- especially that it
does NOT cry wolf. Its first version reported 18 phantoms, all false positives,
and a guard with that rate is one people learn to ignore.
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from audit_arm_coverage import (  # noqa: E402
    arm_tags_in_code,
    arms_on_disk,
    audit,
    tag_of,
)


def _scored(root: Path, name: str) -> None:
    d = root / name / "ink_metric"
    d.mkdir(parents=True)
    (d / "metrics.json").write_text(json.dumps({"summary": {"total_fg_pixels": 1}}))


def test_arms_on_disk_finds_only_scored_dirs(tmp_path):
    _scored(tmp_path, "outer_curbase_s1")
    (tmp_path / "outer_unscored_s1").mkdir()  # no ink_metric -> not an arm
    (tmp_path / "outer_seed02" / "ink_metric" / "metrics.json").mkdir(parents=True)
    assert arms_on_disk(str(tmp_path)) == ["outer_curbase_s1"]


def test_tag_of_strips_the_directory_convention():
    assert tag_of("outer_curbase_s1") == "curbase_s1"
    assert tag_of("dup_armREPEAT") == "dup_armREPEAT"


def test_an_unreferenced_arm_is_an_orphan(tmp_path):
    _scored(tmp_path, "outer_ghostarm_s1")
    r = audit(str(tmp_path))
    assert [o["tag"] for o in r["orphans"]] == ["ghostarm_s1"]
    assert "shared_tags" not in r


def test_real_one_offs_are_never_orphans(tmp_path):
    """These three exist and ARE discussed in reports, so they land in `used`.
    The property that matters either way is that none is called an orphan."""
    for n in ("dup_armREPEAT", "probe_innerprob", "outer_curbase_s1rr"):
        _scored(tmp_path, n)
    r = audit(str(tmp_path))
    assert r["orphans"] == [], "a documented one-off was reported as an orphan"
    assert {o["tag"] for o in r["used"]} == {
        "dup_armREPEAT",
        "probe_innerprob",
        "curbase_s1rr",
    }


def test_an_unreferenced_one_off_family_member_is_excused_not_orphaned(tmp_path):
    """The EXPECTED_ONE_OFF branch proper: a `dup_`/`probe_` arm that no report
    happens to mention is still excused by its family, with the reason attached."""
    _scored(tmp_path, "dup_armNEVERMENTIONED")
    r = audit(str(tmp_path))
    assert r["orphans"] == []
    assert len(r["expected_one_off"]) == 1
    assert r["expected_one_off"][0]["note"], "an excused arm must carry its reason"


# --- the false-positive regression, which is the point of the AST rewrite -----


def test_a_tag_mentioned_only_in_a_COMMENT_is_not_a_phantom():
    """`anchor10cov_s1` appears in the real tree only inside comments explaining
    why it deliberately does not exist. Grepping flagged it; parsing must not."""
    src = '# renaming it to "anchor10cov_s1" would mean passing a pilot path\nX = 1\n'
    assert arm_tags_in_code(src) == set()


def test_a_tag_mentioned_only_in_a_DOCSTRING_is_not_a_phantom():
    src = '"""We do not have curbase_s42 and never will."""\nY = 2\n'
    assert arm_tags_in_code(src) == set()


def test_group_labels_and_prefixes_are_not_arm_tags():
    """All of these were false positives in the grep version."""
    src = 'A = ("curbase_", "nosame_", "curbase_d8c5f488a", "baselines", "boot090")\n'
    assert arm_tags_in_code(src) == set()


def test_a_real_tag_in_a_tuple_IS_found():
    src = 'ARMS = ("curbase_s4", "anchor10cov_pilot", "nosame_s1")\n'
    assert arm_tags_in_code(src) == {"curbase_s4", "anchor10cov_pilot", "nosame_s1"}


def test_syntax_error_does_not_crash_the_audit():
    assert arm_tags_in_code("def broken(:\n") == set()


def _naming(monkeypatch, src: str) -> None:
    """The audit reads the repository's scripts; give it one that names arms."""
    import audit_arm_coverage as mod

    monkeypatch.setattr(
        mod, "searchable_files", lambda: {mod.REPO / "scripts" / "names_arms.py": src}
    )


def test_shared_tags_keep_every_directory_and_warn_in_cli(
    tmp_path, monkeypatch, capsys
):
    import audit_arm_coverage as mod

    _naming(monkeypatch, 'ARMS = ("seed02",)\n')
    groups = {"used": "seed02", "orphans": "ghost", "expected_one_off": "dup_extra"}
    for tag in groups.values():
        _scored(tmp_path, tag)
        _scored(tmp_path, "outer_" + tag)
    report = tmp_path / "coverage.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "audit",
            "--spiral-out",
            str(tmp_path),
            "--json",
            str(report),
            "--fail-on-phantom",
        ],
    )
    assert mod.main() == 0
    data = json.loads(report.read_text())
    assert data["on_disk"] == sum(len(data[key]) for key in groups) == 6
    assert data["phantoms"] == []
    stdout = capsys.readouterr().out
    assert "6 scored directories on disk" in stdout
    assert "directories with a named tag : 2" in stdout
    for key, tag in groups.items():
        directories = sorted([tag, "outer_" + tag])
        assert [row["dir"] for row in data[key]] == directories
        assert data["shared_tags"][tag] == directories
        assert ", ".join(directories) in stdout


@pytest.mark.parametrize(
    "scope", ["", "class Study:", "def run():", "async def run():"]
)
def test_docstring_does_not_hide_a_matching_assignment(scope):
    doc = f'{scope}\n    "seed02"\n' if scope else '"seed02"\n'
    assert arm_tags_in_code(doc) == set()
    assert arm_tags_in_code(doc + 'tag = "seed02"\n') == {"seed02"}


def test_a_tag_with_only_a_fit_directory_is_not_a_phantom(tmp_path, monkeypatch):
    """upfit_s1-3 are fits (`*-patch_<tag>`) whose ink is scored under detfit_up1-3: on disk, not deleted."""
    _naming(monkeypatch, 'ARMS = ("upfit_s7",)\n')
    (tmp_path / "2026-09-24_s1_slice-13056-18432_38442-patch_upfit_s7").mkdir()
    assert audit(str(tmp_path))["phantoms"] == []


def test_a_file_named_like_a_fit_is_not_a_fit(tmp_path, monkeypatch):
    """Only a fit *directory* puts a tag on disk; a stray file with the name does not."""
    _naming(monkeypatch, 'ARMS = ("upfit_s7",)\n')
    (tmp_path / "2026-09-24_s1_slice-13056-18432_38442-patch_upfit_s7").write_text("")
    assert audit(str(tmp_path))["phantoms"] == ["upfit_s7"]


def test_a_tag_with_no_directory_at_all_is_a_phantom(tmp_path, monkeypatch):
    _naming(monkeypatch, 'ARMS = ("upfit_s7",)\n')
    (
        tmp_path / "2026-09-24_s1_slice-13056-18432_38442-patch_upfit_s8"
    ).mkdir()  # another fit's directory
    (tmp_path / "upfit_s7_notes.txt").write_text("not a directory")
    assert audit(str(tmp_path))["phantoms"] == ["upfit_s7"]


# --- against the real tree ----------------------------------------------------


def test_the_real_repo_has_no_phantoms_and_no_orphans():
    """Regression: reverting to a grep-based scan reproduces 18 phantoms, and
    dropping curbase_s4..s9 from a group would reintroduce orphans."""
    so = Path("/home/jon/openclaw-workspace/Neo-VM/spiral_out")
    if not so.exists():
        pytest.skip("spiral_out not present on this machine")
    r = audit(str(so))
    # NOT asserting a fixed arm count: a legitimate new fit would block commits,
    # and the properties below are what actually matter.
    assert r["phantoms"] == [], (
        f"a script names arms that are not on disk: {r['phantoms']} -- an "
        f"analysis is running on fewer fits than its author believes"
    )
    assert r["orphans"] == [], (
        f"scored but used by nothing: {[o['tag'] for o in r['orphans']]} -- "
        f"either wire them into an analysis or document them in EXPECTED_ONE_OFF"
    )
    assert r["on_disk"] >= 56, "arms disappeared from spiral_out"


def test_every_classified_family_is_an_arm_tag():
    """nosamecur_s4-s6 and the upstream fits must be visible to the phantom check."""
    src = 'ARMS = ("nosamecur_s5", "upfit_s2", "curbase_s9", "anchor10cov_s3")\n'
    assert arm_tags_in_code(src) == {
        "nosamecur_s5",
        "upfit_s2",
        "curbase_s9",
        "anchor10cov_s3",
    }


def test_scored_arm_search_uses_literal_root(tmp_path):
    _scored(tmp_path / "run[1]", "outer_curbase_s1")
    _scored(tmp_path / "run1", "other")
    assert arms_on_disk(str(tmp_path / "run[1]")) == ["outer_curbase_s1"]


def test_only_complete_arm_literals_count_in_formatted_strings():
    assert arm_tags_in_code('arm = f"seed02{suffix}"') == set()
    assert arm_tags_in_code('arm = f"{prefix}seed02"') == set()
    assert arm_tags_in_code('arm = f"seed02"') == {"seed02"}
    assert arm_tags_in_code("arm = f\"{lookup['seed02']}\"") == {"seed02"}


def test_a_tag_with_a_trailing_newline_is_not_an_exact_match():
    assert arm_tags_in_code(r'arm = "seed02\n"') == set()
