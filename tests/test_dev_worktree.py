"""scripts/dev_worktree.sh, run against a throwaway repo with a villa submodule."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "dev_worktree.sh"
# Hooks export GIT_DIR and friends; the throwaway repos must not inherit them.
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.com",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.com",
    # Nor the user's global or system config (a signing key, hooks, templates).
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_COUNT": "1",
    "GIT_CONFIG_KEY_0": "protocol.file.allow",
    "GIT_CONFIG_VALUE_0": "always",
}


def git(cwd, *args):
    return subprocess.run(
        ["git", *args], cwd=cwd, env=ENV, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def main_repo(tmp_path):
    villa = tmp_path / "villa-upstream"
    villa.mkdir()
    git(villa, "init", "-q", "-b", "main")
    (villa / "README").write_text("villa\n")
    git(villa, "add", "README")
    git(villa, "commit", "-q", "-m", "villa")
    main = tmp_path / "main"
    main.mkdir()
    git(main, "init", "-q", "-b", "main")
    git(main, "submodule", "add", "-q", str(villa), "villa")
    (main / "scripts").mkdir()
    shutil.copy(SCRIPT, main / "scripts" / "dev_worktree.sh")
    (main / ".gitignore").write_text(
        ".venv\n/local_data\n/checkpoints\n/models\n.claude/\n"
    )
    (main / "pyproject.toml").write_text('[project]\nname = "fixture-default"\n')
    git(main, "add", ".")
    git(main, "commit", "-q", "-m", "main")
    interpreter = main / ".venv" / "bin" / "python"
    interpreter.parent.mkdir(parents=True)
    interpreter.write_text('#!/bin/sh\n[ "$1" = "-I" ] && [ "$2" = "-" ] && [ -f "$3" ]\n')
    interpreter.chmod(0o755)
    (main / "local_data").mkdir()
    (main / "checkpoints").mkdir()
    (main / "models").mkdir()
    return main


def run(main, *args):
    return subprocess.run(
        ["bash", str(main / "scripts" / "dev_worktree.sh"), *args],
        env=ENV,
        check=True,
        capture_output=True,
        text=True,
    )


def test_add_links_the_environment_and_checks_out_villa_at_the_pin(main_repo):
    assert "stopped part-way" not in run(main_repo, "add", "feature", "main").stderr
    wt = main_repo / ".claude" / "worktrees" / "feature"
    assert (wt / ".venv").resolve() == (main_repo / ".venv").resolve()
    assert (wt / "local_data").resolve() == (main_repo / "local_data").resolve()
    assert (wt / "checkpoints").resolve() == (main_repo / "checkpoints").resolve()
    assert (wt / "models").resolve() == (main_repo / "models").resolve()
    pin = git(main_repo, "ls-tree", "HEAD", "villa").split()[2]
    assert git(wt / "villa", "rev-parse", "HEAD") == pin
    assert (wt / "villa" / "README").read_text() == "villa\n"
    assert git(wt, "status", "--porcelain") == ""
    assert git(wt, "branch", "--show-current") == "feature"


def test_add_skips_venv_when_shared_interpreter_is_missing(main_repo):
    (main_repo / ".venv" / "bin" / "python").unlink()
    result = run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    assert (wt / "pyproject.toml").is_file()
    assert not (wt / ".venv").exists() and not (wt / ".venv").is_symlink()
    assert "no executable shared interpreter" in result.stderr
    for link in ("local_data", "checkpoints", "models"):
        assert (wt / link).is_symlink()


def test_remove_leaves_main_and_its_villa_intact(main_repo):
    run(main_repo, "add", "feature", "main")
    run(main_repo, "remove", "feature")
    assert not (main_repo / ".claude" / "worktrees" / "feature").exists()
    for shared in (".venv", "local_data", "checkpoints", "models"):
        assert (main_repo / shared).is_dir()
    assert (main_repo / "villa" / "README").exists()
    assert "feature" not in git(main_repo, "worktree", "list")
    assert len(git(main_repo / "villa", "worktree", "list").splitlines()) == 1


def test_remove_refuses_a_villa_with_local_changes(main_repo):
    run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    (wt / "villa" / "README").write_text("edited\n")
    with pytest.raises(subprocess.CalledProcessError):
        run(main_repo, "remove", "feature")
    assert (wt / "villa" / "README").read_text() == "edited\n"


def enable_worktree_config(main):
    """villa as this checkout has it: extensions.worktreeConfig on, with the
    submodule's core.worktree in both the shared config and config.worktree."""
    git(main / "villa", "config", "extensions.worktreeConfig", "true")
    git(main / "villa", "config", "--worktree", "core.worktree", "../../../villa")


def test_villa_is_its_own_work_tree_when_worktree_config_is_on(main_repo):
    enable_worktree_config(main_repo)
    run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    # Without its own core.worktree, git takes villa's git directory for the
    # work tree: every file reads as deleted and the git internals as untracked.
    assert (
        Path(git(wt / "villa", "rev-parse", "--show-toplevel"))
        == (wt / "villa").resolve()
    )
    assert git(wt / "villa", "status", "--porcelain") == ""
    assert (
        Path(git(main_repo / "villa", "rev-parse", "--show-toplevel"))
        == (main_repo / "villa").resolve()
    )
    assert git(main_repo / "villa", "status", "--porcelain") == ""


def test_remove_works_when_worktree_config_is_on(main_repo):
    enable_worktree_config(main_repo)
    run(main_repo, "add", "feature", "main")
    run(main_repo, "remove", "feature")
    assert not (main_repo / ".claude" / "worktrees" / "feature").exists()
    assert (main_repo / "villa" / "README").exists()
    assert len(git(main_repo / "villa", "worktree", "list").splitlines()) == 1


def test_add_leaves_villas_shared_config_alone(main_repo):
    # Without extensions.worktreeConfig, `git config --worktree` writes the
    # shared config, which would point every villa checkout at this worktree.
    shared = main_repo / ".git" / "modules" / "villa" / "config"
    before = shared.read_text()
    run(main_repo, "add", "feature", "main")
    assert shared.read_text() == before
    assert (
        Path(git(main_repo / "villa", "rev-parse", "--show-toplevel"))
        == (main_repo / "villa").resolve()
    )


def test_remove_refuses_local_changes_when_worktree_config_is_on(main_repo):
    enable_worktree_config(main_repo)
    run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    (wt / "villa" / "README").write_text("edited\n")
    with pytest.raises(subprocess.CalledProcessError):
        run(main_repo, "remove", "feature")
    assert (wt / "villa" / "README").read_text() == "edited\n"


def refused(main, *args):
    with pytest.raises(subprocess.CalledProcessError) as error:
        run(main, *args)
    return error.value


def test_repair_fixes_a_worktree_added_without_its_villa_work_tree(main_repo):
    """A worktree added by the script before #119 lacks villa's core.worktree, and add
    cannot make it again: the branch exists."""
    enable_worktree_config(main_repo)
    run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    git(wt / "villa", "config", "--worktree", "--unset", "core.worktree")  # as before
    assert (
        Path(git(wt / "villa", "rev-parse", "--show-toplevel"))
        != (wt / "villa").resolve()
    )
    refused(main_repo, "add", "feature", "main")
    shared = main_repo / ".git" / "modules" / "villa" / "config"
    main_own = main_repo / ".git" / "modules" / "villa" / "config.worktree"
    before = shared.read_text(), main_own.read_text()
    assert "Repaired" in run(main_repo, "repair", "feature").stdout
    assert (
        Path(git(wt / "villa", "rev-parse", "--show-toplevel"))
        == (wt / "villa").resolve()
    )
    assert git(wt / "villa", "status", "--porcelain") == ""
    # In this worktree's own config.worktree, and nowhere villa's other checkouts read.
    origin = git(wt / "villa", "config", "--show-origin", "core.worktree")
    own = git(wt / "villa", "rev-parse", "--absolute-git-dir")
    assert "/modules/villa/worktrees/" in own
    assert origin.startswith(f"file:{own}/config.worktree\t")
    assert (shared.read_text(), main_own.read_text()) == before
    run(main_repo, "remove", "feature")
    assert not wt.exists()


def test_repair_is_a_no_op_without_the_extension(main_repo):
    """Without extensions.worktreeConfig git refuses --worktree once villa has a
    second worktree, so repair, like add, leaves the config alone."""
    shared = main_repo / ".git" / "modules" / "villa" / "config"
    run(main_repo, "add", "feature", "main")
    before = shared.read_text()
    assert "Nothing to repair" in run(main_repo, "repair", "feature").stdout
    assert shared.read_text() == before


def test_repair_refuses_a_missing_worktree(main_repo):
    error = refused(main_repo, "repair", "absent")
    assert error.returncode == 1 and "no villa worktree" in error.stderr


@pytest.mark.parametrize("name", ["../..", "/../..", "../../", ".", ".."])
def test_a_path_is_not_a_branch_name(main_repo, name):
    """`repair ../..` named the main checkout, whose villa it then rewrote."""
    enable_worktree_config(main_repo)
    own = main_repo / ".git" / "modules" / "villa" / "config.worktree"
    before = own.read_text()
    error = refused(main_repo, "repair", name)
    assert error.returncode == 2 and "not a branch name" in error.stderr
    assert own.read_text() == before


def test_an_extension_set_outside_villas_own_config_is_ignored(main_repo):
    """Git reads extensions.* from the repository's config only, and refuses
    --worktree without it: a global setting must not make add call it."""
    env = ENV | {
        "GIT_CONFIG_COUNT": "2",
        "GIT_CONFIG_KEY_1": "extensions.worktreeConfig",
        "GIT_CONFIG_VALUE_1": "true",
    }
    subprocess.run(
        [
            "bash",
            str(main_repo / "scripts" / "dev_worktree.sh"),
            "add",
            "feature",
            "main",
        ],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    wt = main_repo / ".claude" / "worktrees" / "feature"
    assert git(wt / "villa", "status", "--porcelain") == ""


LINKS = (".venv", "local_data", "checkpoints", "models")


def test_add_refuses_a_path_in_use_before_making_the_branch(main_repo):
    """Git creates the branch, then refuses the path, and a second add stops on the
    branch."""
    wt = main_repo / ".claude" / "worktrees" / "feature"
    wt.mkdir(parents=True)
    (wt / "left").write_text("x\n")
    error = refused(main_repo, "add", "feature", "main")
    assert error.returncode == 1 and "already exists" in error.stderr
    assert git(main_repo, "branch", "--list", "feature") == ""
    (wt / "left").unlink()  # an empty directory, which git accepts
    run(main_repo, "add", "feature", "main")
    assert git(wt, "branch", "--show-current") == "feature"


def test_an_add_that_stops_part_way_can_be_undone(main_repo):
    """villa's step fails once the outer worktree exists: here, a pin villa lacks.
    remove then stopped on the missing villa worktree, and add on the branch."""
    git(main_repo, "update-index", "--cacheinfo", f"160000,{'1' * 40},villa")
    git(main_repo, "commit", "-q", "-m", "a pin villa does not have")
    error = refused(main_repo, "add", "feature", "HEAD")
    assert "add stopped part-way" in error.stderr
    assert "remove feature\n" in error.stderr and "branch -D feature" in error.stderr
    run(main_repo, "remove", "feature")
    assert not (main_repo / ".claude" / "worktrees" / "feature").exists()
    assert len(git(main_repo, "worktree", "list").splitlines()) == 1
    git(main_repo, "branch", "-D", "feature")
    run(main_repo, "add", "feature", "HEAD~1")


def test_remove_refuses_before_changing_anything(main_repo):
    """git worktree remove refused an untracked file only after villa's worktree and
    the links were gone, and remove could not then run again."""
    run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    (wt / "notes.txt").write_text("x\n")
    error = refused(main_repo, "remove", "feature")
    assert error.returncode == 1 and "notes.txt" in error.stderr
    assert "/modules/villa/worktrees/" in git(
        wt / "villa", "rev-parse", "--absolute-git-dir"
    )
    assert all((wt / link).is_symlink() for link in LINKS)
    (wt / "notes.txt").unlink()
    run(main_repo, "remove", "feature")
    assert not wt.exists()


def test_a_stopped_remove_resumes(main_repo):
    """As if a remove was stopped after its first steps."""
    run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    git(main_repo / "villa", "worktree", "remove", str(wt / "villa"))
    (wt / "villa").mkdir()
    (wt / ".venv").unlink()
    run(main_repo, "remove", "feature")
    assert not wt.exists()
    assert len(git(main_repo / "villa", "worktree", "list").splitlines()) == 1
    assert all((main_repo / link).is_dir() for link in LINKS)


def test_remove_refuses_a_locked_worktree(main_repo):
    run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    git(main_repo, "worktree", "lock", str(wt))
    error = refused(main_repo, "remove", "feature")
    assert error.returncode == 1 and "locked" in error.stderr
    assert "/modules/villa/worktrees/" in git(
        wt / "villa", "rev-parse", "--absolute-git-dir"
    )
    assert all((wt / link).is_symlink() for link in LINKS)


def test_remove_refuses_what_is_not_a_worktree(main_repo):
    error = refused(main_repo, "remove", "absent")
    assert error.returncode == 1 and "no worktree" in error.stderr
    plain = main_repo / ".claude" / "worktrees" / "plain"
    plain.mkdir(parents=True)  # git answers for the main checkout here
    error = refused(main_repo, "remove", "plain")
    assert error.returncode == 1 and "no worktree" in error.stderr
    assert plain.is_dir()
    # A directory inside a worktree, where git answers for that worktree.
    run(main_repo, "add", "feature", "main")
    inner = main_repo / ".claude" / "worktrees" / "feature" / "sub"
    inner.mkdir()
    error = refused(main_repo, "remove", "feature/sub")
    assert error.returncode == 1 and "no worktree" in error.stderr
    assert list(inner.iterdir()) == []


def test_remove_refuses_a_villa_that_is_not_villas_worktree(main_repo):
    run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    git(main_repo / "villa", "worktree", "remove", str(wt / "villa"))
    (wt / "villa").mkdir()
    (wt / "villa" / "stray").write_text("x\n")
    error = refused(main_repo, "remove", "feature")
    assert error.returncode == 1 and "not one of villa's worktrees" in error.stderr
    assert (wt / "villa" / "stray").exists()
    assert all((wt / link).is_symlink() for link in LINKS)


def test_add_refuses_a_file_or_an_existing_branch_before_making_anything(main_repo):
    wt = main_repo / ".claude" / "worktrees" / "feature"
    wt.parent.mkdir(parents=True)
    wt.write_text("x\n")
    error = refused(main_repo, "add", "feature", "main")
    assert error.returncode == 1 and "already exists" in error.stderr
    assert git(main_repo, "branch", "--list", "feature") == ""
    wt.unlink()
    git(main_repo, "branch", "feature")
    error = refused(main_repo, "add", "feature", "main")
    assert error.returncode == 1 and "already exists" in error.stderr
    assert "stopped part-way" not in error.stderr and not wt.exists()
    # A base git rejects before it makes the branch: nothing to undo.
    error = refused(main_repo, "add", "other", "no-such-ref")
    assert "stopped part-way" not in error.stderr
    assert git(main_repo, "branch", "--list", "other") == ""


def test_an_add_stopped_by_a_signal_says_how_to_undo_it(main_repo, tmp_path):
    """Bash runs the EXIT trap on SIGTERM with $? reading 0."""
    shim = tmp_path / "shim"
    shim.mkdir()
    (shim / "ln").write_text("#!/bin/sh\nkill -TERM $PPID\nsleep 1\n")
    (shim / "ln").chmod(0o755)
    result = subprocess.run(
        ["bash", str(main_repo / "scripts" / "dev_worktree.sh"), "add", "feature"]
        + ["main"],
        env=ENV | {"PATH": f"{shim}{os.pathsep}{ENV['PATH']}"},
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "add stopped part-way" in result.stderr
    assert "remove feature\n" in result.stderr and "branch -D feature" in result.stderr


def test_remove_refuses_a_real_directory_at_a_links_name(main_repo):
    """It is ignored, so git worktree remove would delete it with the worktree; the
    old script's rm refused it."""
    run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    (wt / "checkpoints").unlink()
    (wt / "checkpoints").mkdir()
    (wt / "checkpoints" / "run1.pt").write_text("weights\n")
    error = refused(main_repo, "remove", "feature")
    assert error.returncode == 1 and "checkpoints is not the link" in error.stderr
    assert (wt / "checkpoints" / "run1.pt").exists()
    assert (wt / "villa" / ".git").exists()


def test_remove_refuses_a_staged_villa_pointer_but_not_an_unstaged_one(main_repo):
    """--ignore-submodules=all hides a staged gitlink, which git worktree remove
    refuses; villa merely checked out elsewhere, git and the old script accept."""
    run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    git(wt / "villa", "commit", "-q", "--allow-empty", "-m", "pin bump")
    git(wt, "add", "villa")
    error = refused(main_repo, "remove", "feature")
    assert error.returncode == 1 and "staged villa pointer" in error.stderr
    assert (wt / "villa" / ".git").exists()
    assert all((wt / link).is_symlink() for link in LINKS)
    git(wt, "reset", "-q", "villa")
    run(main_repo, "remove", "feature")
    assert not wt.exists()


def test_remove_refuses_a_worktree_with_its_own_submodule_repositories(main_repo):
    """git worktree remove refuses one, after the links and villa are gone."""
    run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    (Path(git(wt, "rev-parse", "--absolute-git-dir")) / "modules").mkdir()
    error = refused(main_repo, "remove", "feature")
    assert error.returncode == 1 and "submodule repositories" in error.stderr
    assert (wt / "villa" / ".git").exists()


def requiring(main, spec):
    """main's .venv holds this interpreter, and its branch requires `spec`."""
    (main / ".venv" / "bin").mkdir(parents=True, exist_ok=True)
    python = main / ".venv" / "bin" / "python"
    if not python.is_symlink():
        python.unlink(missing_ok=True)
        python.symlink_to(sys.executable)
    if spec is None:
        (main / "pyproject.toml").write_text('[project]\nname = "t"\n')
    else:
        (main / "pyproject.toml").write_text(
            f'[project]\nname = "t"\nrequires-python = "{spec}"\n'
        )
    git(main, "add", "pyproject.toml")
    git(main, "commit", "-q", "-m", f"requires-python {spec}")


MAJOR, MINOR, MICRO = sys.version_info[:3]


@pytest.mark.parametrize(
    "spec",
    [
        None,
        f">={MAJOR}.{MINOR}",
        f">={MAJOR}.{MINOR},<{MAJOR}.{MINOR + 1}",
        f"=={MAJOR}.{MINOR}.*",
        f"~={MAJOR}.{MINOR}.0",
        f"<={MAJOR}.{MINOR}.{MICRO}",
        f"=={MAJOR}.{MINOR}.{MICRO}",
    ],
)
def test_add_links_a_venv_whose_python_the_branch_accepts(main_repo, spec):
    requiring(main_repo, spec)
    result = run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    assert (wt / ".venv").resolve() == (main_repo / ".venv").resolve()
    assert "Not linking .venv" not in result.stderr


@pytest.mark.parametrize(
    "spec",
    [
        # A branch from before the move to the next minor version, and after it.
        f">={MAJOR}.{MINOR - 1},<{MAJOR}.{MINOR}",
        f">={MAJOR}.{MINOR + 1}",
        f">{MAJOR}.{MINOR}.{MICRO}",
        f"!={MAJOR}.{MINOR}.{MICRO}",
        f"!={MAJOR}.{MINOR}.*",
        f"~={MAJOR}.{MINOR - 1}.0",
        pytest.param(
            f"=={MAJOR}.{MINOR}",  # x.y.0 only: PEP 440 pads the release
            marks=pytest.mark.skipif(MICRO == 0, reason="this is x.y.0"),
        ),
    ],
)
def test_add_does_not_link_a_venv_whose_python_the_branch_excludes(main_repo, spec):
    """A syncing `uv run` replaces such a venv, and through the link it deleted the
    main checkout's: the loop's, with villa's vesuvius, which no lockfile declares."""
    requiring(main_repo, spec)
    result = run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    assert not (wt / ".venv").exists() and not (wt / ".venv").is_symlink()
    assert "Not linking .venv" in result.stderr and spec in result.stderr
    version = f"{MAJOR}.{MINOR}.{MICRO}"
    assert f"Python {version}" in result.stderr
    for link in ("local_data", "checkpoints", "models"):
        assert (wt / link).is_symlink()
    assert git(wt, "status", "--porcelain") == ""
    assert "stopped part-way" not in result.stderr
    run(main_repo, "remove", "feature")
    assert not wt.exists()
    assert (main_repo / ".venv" / "bin" / "python").is_symlink()


def test_add_does_not_link_a_venv_it_cannot_check(main_repo):
    requiring(main_repo, ">=3.x")
    result = run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    assert not (wt / ".venv").is_symlink()
    assert "Not linking .venv" in result.stderr and ">=3.x" in result.stderr


def test_remove_ignores_the_links_where_no_pattern_does(main_repo):
    """A worktree of a commit from before 2026-10-13, whose directory patterns
    (`checkpoints/`) do not match a link."""
    (main_repo / ".gitignore").write_text(
        ".venv/\nlocal_data/\n/checkpoints/\n/models/\n.claude/\n"
    )
    git(main_repo, "commit", "-q", "-am", "the old patterns")
    run(main_repo, "add", "feature", "main")
    wt = main_repo / ".claude" / "worktrees" / "feature"
    assert "?? checkpoints" in git(wt, "status", "--porcelain")
    run(main_repo, "remove", "feature")
    assert not wt.exists()
