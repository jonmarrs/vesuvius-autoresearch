"""Guards on the render-provenance reconstructor.

The reconstruction intersects an arm's `[render]` timestamp with the `origin/main`
reflog. That is only meaningful for arms built WITHOUT an explicit `VILLA_REF`: a
pinned arm never consulted `origin/main`, so the reflog says nothing about it.

Validating the method against a pinned arm reported a MISMATCH that was an artefact
of the check rather than a fault in the method -- which is how the distinction got
found. These tests keep the two kinds of arm apart, and keep the tool honest when
nothing validates it.
"""

import importlib.util
import os
import subprocess
import sys
from datetime import UTC, datetime, timezone
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1] / "scripts" / "reconstruct_render_provenance.py"
)
SPEC = importlib.util.spec_from_file_location("rrp", SCRIPT)
assert SPEC and SPEC.loader
rrp = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rrp)

UTC = UTC
MOVES = [
    (datetime(2026, 9, 7, 10, 9, tzinfo=UTC), "d8c5f488a"),
    (datetime(2026, 9, 8, 8, 39, tzinfo=UTC), "5bcc4dd0f"),
    (datetime(2026, 9, 11, 5, 11, tzinfo=UTC), "be09a8503"),
]


def test_resolve_picks_the_sha_held_at_that_moment():
    sha, _ = rrp.resolve(MOVES, datetime(2026, 9, 7, 21, 26, tzinfo=UTC))
    assert sha == "d8c5f488a"


def test_resolve_is_exclusive_at_the_boundary():
    """One minute after a move belongs to the NEW sha, not the old one."""
    sha, _ = rrp.resolve(MOVES, datetime(2026, 9, 8, 8, 40, tzinfo=UTC))
    assert sha == "5bcc4dd0f"


def test_resolve_reports_the_margin_to_the_next_move():
    """A tight margin is the difference between evidence and a guess."""
    _, note = rrp.resolve(MOVES, datetime(2026, 9, 8, 8, 19, tzinfo=UTC))
    assert "next move in 20 min" in note


def test_resolve_refuses_to_guess_before_the_reflog_starts():
    sha, note = rrp.resolve(MOVES, datetime(2026, 5, 1, tzinfo=UTC))
    assert sha == "?" and "no reflog" in note


def test_logged_separates_a_pinned_arm_from_an_unpinned_one(tmp_path):
    """The regression: a pinned arm must not be scored against the reflog."""
    for arm, line in (
        ("pinnedarm", "[setup_workdir] villa be09a8503 -> be09a85035059fd8"),
        ("floatarm", "[setup_workdir] villa origin/main -> bfef6abe073510ee"),
    ):
        (tmp_path / f"x_{arm}_render.log").write_text(line + "\n")
    sha, ref = rrp.logged(str(tmp_path), "pinnedarm")
    assert sha == "be09a8503" and ref == "be09a8503"
    sha, ref = rrp.logged(str(tmp_path), "floatarm")
    assert sha == "bfef6abe0" and ref == "origin/main"


def test_logged_returns_nothing_for_an_arm_with_no_record(tmp_path):
    assert rrp.logged(str(tmp_path), "ghost") == (None, None)


def test_exit_code_2_when_nothing_validated_the_method(tmp_path, capsys, monkeypatch):
    """No logged arm means no validation, and that is not a pass."""
    monkeypatch.setattr(rrp, "reflog", lambda villa: MOVES)
    (tmp_path / "sequence_a1.log").write_text("[render] a1 2026-09-07T21:26:04+00:00\n")
    monkeypatch.setattr(
        "sys.argv",
        ["x", "a1", "--spiral-out", str(tmp_path), "--villa", str(tmp_path)],
    )
    assert rrp.main() == 2
    assert "nothing validated the method" in capsys.readouterr().out


_GIT_ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_DATE": "2026-09-07T10:09:00+00:00",
    "GIT_COMMITTER_DATE": "2026-09-07T10:09:00+00:00",
}


def _git(repo, *args):
    return subprocess.check_output(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=Tester",
            "-c",
            "user.email=t@example.com",
            *args,
        ],
        env=_GIT_ENV,
        text=True,
    ).strip()


def _repo(path):
    path.mkdir(exist_ok=True)
    _git(path, "init", "-q")
    _git(path, "commit", "--allow-empty", "-qm", path.name)
    _git(path, "update-ref", "--create-reflog", "refs/remotes/origin/main", "HEAD")
    return _git(path, "rev-parse", "HEAD")


def _reconstruct(root, villa, sha, **env):
    (root / "sequence_a1.log").write_text("[render] a1 2026-09-07T21:26:04+00:00\n")
    (root / "outer_a1_render.log").write_text(
        f"[setup_workdir] villa origin/main -> {sha}\n"
    )
    return subprocess.run(
        [
            sys.executable,
            "-I",
            SCRIPT,
            "a1",
            "--spiral-out",
            root,
            "--villa",
            villa,
        ],
        env=_GIT_ENV | env,
        text=True,
        capture_output=True,
    )


def test_empty_submodule_cannot_validate_against_parent_reflog(tmp_path):
    parent_sha = _repo(tmp_path)
    villa = tmp_path / "villa"
    villa.mkdir()
    result = _reconstruct(tmp_path, villa, parent_sha)
    assert result.returncode == 2
    assert "not a repository of its own" in result.stderr
    assert not result.stdout


def test_selected_reflog_ignores_inherited_git_dir(tmp_path):
    _repo(tmp_path)
    villa = tmp_path / "villa"
    sha = _repo(villa)
    result = _reconstruct(tmp_path, villa, sha, GIT_DIR=str(tmp_path / ".git"))
    assert result.returncode == 0, result.stderr
    assert "logged+checked" in result.stdout
    assert "method reproduces all 1" in result.stdout


def test_empty_reflog_stops_before_provenance_table(tmp_path):
    villa = tmp_path / "villa"
    sha = _repo(villa)
    _git(villa, "reflog", "expire", "--expire=all", "--all")
    result = _reconstruct(tmp_path, villa, sha)
    assert result.returncode == 2
    assert "origin/main" in result.stderr and "reflog" in result.stderr
    assert "Traceback" not in result.stderr
    assert not result.stdout


def test_short_git_abbreviation_cannot_validate_a_different_sha(tmp_path):
    villa = tmp_path / "villa"
    sha = _repo(villa)
    _git(villa, "config", "core.abbrev", "4")
    different = sha[:4] + ("0" if sha[4] != "0" else "1") + sha[5:]
    result = _reconstruct(tmp_path, villa, different)
    assert result.returncode == 1
    assert "MISMATCH" in result.stdout
    assert f"reconstructed {sha[:9]}" in result.stdout


def test_same_second_moves_follow_reflog_order_instead_of_sha_order(tmp_path):
    villa = tmp_path / "villa"
    first = _repo(villa)
    _git(villa, "commit", "--allow-empty", "-qm", "second")
    low, high = sorted([first, _git(villa, "rev-parse", "HEAD")])
    _git(villa, "update-ref", "refs/remotes/origin/main", high)
    _git(villa, "update-ref", "refs/remotes/origin/main", low)
    result = _reconstruct(tmp_path, villa, low)
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize(
    "arm, other_log",
    [
        ("seed02", "outer_seed020_render.log"),
        ("curbase_s1", "outer_curbase_s1rr_render.log"),
        ("s1", "outer_curbase_s1_render.log"),
        ("seed02", "sequence_seed02_extra.log"),
        ("seed02", "sequence_seed02_render.log"),
        ("run[1]", "outer_run1_render.log"),
    ],
)
def test_other_arm_cannot_supply_logged_revision(tmp_path, arm, other_log):
    (tmp_path / other_log).write_text(
        "[setup_workdir] villa origin/main -> 123456789abc\n"
    )
    assert rrp.logged(str(tmp_path), arm) == (None, None)


@pytest.mark.parametrize(
    "name", ["sequence_run[1].log", "outer_run[1]_render.log", "run[1].render.log"]
)
def test_literal_log_name_and_repeated_setup_records(tmp_path, name):
    (tmp_path / name).write_text(
        "[setup_workdir] villa origin/main -> 123456789abc\n" * 2
    )
    assert rrp.logged(str(tmp_path), "run[1]") == ("123456789", "origin/main")


def test_sibling_log_cannot_override_work_directory_sha(tmp_path):
    work = tmp_path / "work_seed02"
    work.mkdir()
    (work / "VILLA_SHA").write_text("abc123def456\n")
    (tmp_path / "outer_seed020_render.log").write_text(
        "[setup_workdir] villa origin/main -> 123456789abc\n"
    )
    assert rrp.logged(str(tmp_path), "seed02") == ("abc123def", None)


@pytest.mark.parametrize(
    "second", ["origin/main -> 123456789bbb", "pinned -> 123456789aaa"]
)
def test_conflicting_records_stop_before_any_table(
    tmp_path, monkeypatch, capsys, second
):
    monkeypatch.setattr(rrp, "reflog", lambda villa: MOVES)
    (tmp_path / "sequence_seed02.log").write_text(
        "[setup_workdir] villa origin/main -> 123456789aaa\n"
    )
    (tmp_path / "outer_seed02_render.log").write_text(
        f"[setup_workdir] villa {second}\n"
    )
    monkeypatch.setattr(
        "sys.argv", ["x", "seed01", "seed02", "--spiral-out", str(tmp_path)]
    )
    with pytest.raises(SystemExit) as exc:
        rrp.main()
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert "seed02" in output.err and "conflicting" in output.err
    assert not output.out


def test_sibling_log_cannot_validate_reconstruction(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(rrp, "reflog", lambda villa: MOVES)
    (tmp_path / "sequence_seed02.log").write_text(
        "[render] seed02 2026-09-07T21:26:04+00:00\n"
    )
    (tmp_path / "outer_seed020_render.log").write_text(
        "[setup_workdir] villa origin/main -> d8c5f488a\n"
    )
    monkeypatch.setattr("sys.argv", ["x", "seed02", "--spiral-out", str(tmp_path)])
    assert rrp.main() == 2
    assert "nothing validated the method" in capsys.readouterr().out


@pytest.mark.parametrize("sha", ["d", "d8c5f488ag", ""])
@pytest.mark.parametrize("source", ["log", "work", "outer"])
def test_incomplete_or_invalid_revision_cannot_validate(
    tmp_path, monkeypatch, capsys, sha, source
):
    monkeypatch.setattr(rrp, "reflog", lambda villa: MOVES)
    record = "[render] seed02 2026-09-07T21:26:04+00:00\n"
    if source == "log":
        record += f"[setup_workdir] villa origin/main -> {sha}\n"
    else:
        work = tmp_path / f"{source}_seed02"
        work.mkdir()
        (work / "VILLA_SHA").write_text(sha + "\n")
    (tmp_path / "sequence_seed02.log").write_text(record)
    monkeypatch.setattr("sys.argv", ["x", "seed02", "--spiral-out", str(tmp_path)])
    with pytest.raises(SystemExit) as exc:
        rrp.main()
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert "seed02" in output.err and "SHA" in output.err
    assert not output.out


def _write_sha(root, folder, sha):
    path = root / folder
    path.mkdir()
    (path / "VILLA_SHA").write_text(sha + "\n")


@pytest.mark.parametrize("folder", ["outer_a1", "work_a1"])
@pytest.mark.parametrize("sha", ["d8c5f488a", "be09a8503"])
def test_file_without_ref_neither_validates_nor_disproves_reconstruction(
    tmp_path, monkeypatch, capsys, folder, sha
):
    monkeypatch.setattr(rrp, "reflog", lambda villa: MOVES)
    _write_sha(tmp_path, folder, sha + "1" * 31)
    (tmp_path / "sequence_a1.log").write_text("[render] a1 2026-09-07T21:26:04+00:00\n")
    monkeypatch.setattr("sys.argv", ["x", "a1", "--spiral-out", str(tmp_path)])
    assert rrp.main() == 2
    output = capsys.readouterr().out
    row = next(line for line in output.splitlines() if line.startswith("a1 "))
    assert sha in row and "ref unknown" in row and "2026-09-07" in row
    assert "logged+checked" not in row and "MISMATCH" not in row
    assert "nothing validated the method" in output


def test_file_without_render_time_still_reports_recorded_sha(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(rrp, "reflog", lambda villa: MOVES)
    _write_sha(tmp_path, "outer_a1", "be09a8503")
    monkeypatch.setattr("sys.argv", ["x", "a1", "--spiral-out", str(tmp_path)])
    assert rrp.main() == 2
    output = capsys.readouterr().out
    assert "be09a8503" in output and "no [render]" in output


@pytest.mark.parametrize("ref", ["origin/main", "be09a8503"])
def test_matching_directories_preserve_setup_ref(tmp_path, ref):
    sha = "be09a8503" + "1" * 31
    for folder in ("outer_a1", "work_a1"):
        _write_sha(tmp_path, folder, sha)
    (tmp_path / "sequence_a1.log").write_text(f"[setup_workdir] villa {ref} -> {sha}\n")
    assert rrp.logged(str(tmp_path), "a1") == (sha[:9], ref)


@pytest.mark.parametrize("other", ["setup", "work"])
def test_conflicting_file_evidence_stops_before_table(
    tmp_path, monkeypatch, capsys, other
):
    monkeypatch.setattr(rrp, "reflog", lambda villa: MOVES)
    _write_sha(tmp_path, "outer_a1", "be09a8503aaa")
    if other == "setup":
        (tmp_path / "sequence_a1.log").write_text(
            "[setup_workdir] villa origin/main -> be09a8503bbb\n"
        )
    else:
        _write_sha(tmp_path, "work_a1", "be09a8503bbb")
    monkeypatch.setattr("sys.argv", ["x", "a0", "a1", "--spiral-out", str(tmp_path)])
    with pytest.raises(SystemExit) as exc:
        rrp.main()
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert "a1" in output.err and "conflicting" in output.err and not output.out


@pytest.mark.parametrize("known_sha, expected", [("d8c5f488a", 0), ("be09a8503", 1)])
def test_only_known_floating_ref_counts_in_mixed_report(
    tmp_path, monkeypatch, capsys, known_sha, expected
):
    monkeypatch.setattr(rrp, "reflog", lambda villa: MOVES)
    for arm in ("known", "unknown"):
        (tmp_path / f"sequence_{arm}.log").write_text(
            f"[render] {arm} 2026-09-07T21:26:04+00:00\n"
        )
    (tmp_path / "outer_known_render.log").write_text(
        f"[setup_workdir] villa origin/main -> {known_sha}\n"
    )
    _write_sha(tmp_path, "outer_known", known_sha)
    _write_sha(tmp_path, "work_unknown", "be09a8503")
    monkeypatch.setattr(
        "sys.argv", ["x", "known", "unknown", "--spiral-out", str(tmp_path)]
    )
    assert rrp.main() == expected
    output = capsys.readouterr().out
    assert "ref unknown" in output
    assert ("1/1 arm" if expected else "method reproduces all 1") in output


_FIRST_ATTEMPT = (
    "[render] a1 2026-09-07T21:26:04+00:00\n"
    "[render] a1 rc=1 2026-09-07T21:28:04+00:00\n"
)
_RETRY = (
    "[render] a1 2026-09-08T21:26:04+00:00\n"
    "[render] a1 rc=0 2026-09-08T21:28:04+00:00\n"
)
_SETUP = "[setup_workdir] villa origin/main -> "


@pytest.mark.parametrize(
    "sequence, expected_start, expected_exit",
    [
        pytest.param(_FIRST_ATTEMPT + _RETRY, "2026-09-07", 2, id="legacy"),
        pytest.param(
            _SETUP + "d8c5f488a\n" + _FIRST_ATTEMPT + _RETRY,
            "2026-09-07",
            0,
            id="reused-workdir",
        ),
        pytest.param(
            _FIRST_ATTEMPT + _SETUP + "5bcc4dd0f\n" + _RETRY,
            "2026-09-08",
            0,
            id="fresh-setup",
        ),
        pytest.param(
            _FIRST_ATTEMPT + _SETUP + "d8c5f488a\n" + _RETRY,
            "2026-09-08",
            1,
            id="real-mismatch",
        ),
        pytest.param(
            (
                _SETUP + "d8c5f488a\n" + _FIRST_ATTEMPT + _SETUP + "d8c5f488a\n"
                "[render] a10 2026-09-08T21:26:04+00:00\n"
                "[render] a1 rc=1 2026-09-08T21:28:04+00:00\n"
            ),
            "-",
            2,
            id="no-start-after-repeated-setup",
        ),
    ],
)
def test_retries_use_first_render_after_latest_setup(
    tmp_path, monkeypatch, capsys, sequence, expected_start, expected_exit
):
    monkeypatch.setattr(rrp, "reflog", lambda villa: MOVES)
    (tmp_path / "sequence_a1.log").write_text(sequence)
    monkeypatch.setattr("sys.argv", ["x", "a1", "--spiral-out", str(tmp_path)])
    assert rrp.main() == expected_exit
    output = capsys.readouterr().out
    row = next(line for line in output.splitlines() if line.startswith("a1 "))
    assert row.split()[1] == expected_start
    if expected_start == "-":
        assert "d8c5f488a" in row and "no [render]" in row
    if expected_exit == 2:
        assert "nothing validated the method" in output


def test_setup_appended_after_sequence_read_cannot_validate_earlier_render(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(rrp, "reflog", lambda villa: MOVES)
    sequence = tmp_path / "sequence_a1.log"
    sequence.write_text(_FIRST_ATTEMPT)
    original = Path.read_text

    def append_setup(path, *args, **kwargs):
        text = original(path, *args, **kwargs)
        if path == sequence:
            with path.open("a") as log:
                log.write(_SETUP + "d8c5f488a\n")
        return text

    monkeypatch.setattr(Path, "read_text", append_setup)
    monkeypatch.setattr("sys.argv", ["x", "a1", "--spiral-out", str(tmp_path)])
    assert rrp.main() == 2
    assert "nothing validated the method" in capsys.readouterr().out


def test_fresh_setup_does_not_hide_conflicting_records(tmp_path):
    (tmp_path / "sequence_a1.log").write_text(
        _SETUP + "d8c5f488a\n" + _FIRST_ATTEMPT + _SETUP + "5bcc4dd0f\n" + _RETRY
    )
    assert rrp.render_start(str(tmp_path), "a1") == datetime(
        2026, 9, 8, 21, 26, 4, tzinfo=UTC
    )
    with pytest.raises(ValueError, match="conflicting"):
        rrp.logged(str(tmp_path), "a1")
