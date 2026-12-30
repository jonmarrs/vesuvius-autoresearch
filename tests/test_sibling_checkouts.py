"""Sibling repos (../scrollgt, ../inkdelta, ../inkagree) resolve beside the main checkout.

A linked worktree lives inside the main checkout, at .claude/worktrees/<branch>, so a
path built from the worktree's own parent finds nothing: in a worktree, 38 tests that
check this repo against ScrollGT, inkdelta, inkagree and villa-spiral skipped instead
of running.
"""

import os
import re
import subprocess
from pathlib import Path

import pytest

from scripts.sibling_checkouts import main_checkout

REPO = Path(__file__).resolve().parents[1]
SIBLINGS = ("scrollgt", "inkdelta", "inkagree", "villa-spiral")


def _git(cwd, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True)


@pytest.fixture
def repo_with_worktree(tmp_path):
    main = tmp_path / "projects" / "repo"
    main.mkdir(parents=True)
    _git(main, "init", "-q")
    _git(
        main,
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@t",
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "init",
    )
    worktree = main / ".claude" / "worktrees" / "branch"
    _git(main, "worktree", "add", "-q", "-b", "branch", str(worktree))
    return main, worktree


def test_the_fixture_ignores_a_hook_s_git_environment(tmp_path, monkeypatch):
    # Git exports GIT_DIR (and GIT_INDEX_FILE) to hooks; a fixture that inherited
    # them would init and commit in the repository running the hook.
    decoy = tmp_path / "decoy"
    decoy.mkdir()
    _git(decoy, "init", "-q")
    monkeypatch.setenv("GIT_DIR", str(decoy / ".git"))
    target = tmp_path / "target"
    target.mkdir()
    _git(target, "init", "-q")
    assert (target / ".git").is_dir()


def test_the_main_checkout_is_its_own_main_checkout(repo_with_worktree):
    main, _ = repo_with_worktree
    assert main_checkout(main) == main


def test_a_linked_worktree_resolves_to_the_main_checkout(repo_with_worktree):
    main, worktree = repo_with_worktree
    assert main_checkout(worktree) == main


def test_this_checkout_resolves_to_a_main_checkout():
    assert (main_checkout(REPO) / ".git").is_dir()


def _checkout_with_git_file(tmp_path, contents):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".git").write_text(contents)
    return repo


@pytest.mark.parametrize(
    "contents", ["garbage\n", "gitdir: \n", "gitdir: ../main/.git\nextra\n"]
)
def test_an_unreadable_git_file_is_refused(tmp_path, contents):
    # Split on "gitdir:" and index [1] raised IndexError on the first, and an
    # empty target resolved to the checkout itself, silently.
    with pytest.raises(ValueError, match=r"\.git|gitdir"):
        main_checkout(_checkout_with_git_file(tmp_path, contents))


def test_a_gitdir_that_is_not_there_is_refused(tmp_path):
    repo = _checkout_with_git_file(
        tmp_path, f"gitdir: {tmp_path}/gone/.git/worktrees/wt\n"
    )
    with pytest.raises(ValueError, match="not a directory"):
        main_checkout(repo)


def _worktree(tmp_path, commondir):
    gitdir = tmp_path / "main" / ".git" / "worktrees" / "wt"
    gitdir.mkdir(parents=True)
    if commondir is not None:
        (gitdir / "commondir").write_text(commondir)
    return _checkout_with_git_file(tmp_path, f"gitdir: {gitdir}\n")


def test_a_gitdir_without_a_commondir_is_a_submodule(tmp_path):
    repo = _worktree(tmp_path, None)
    assert main_checkout(repo) == repo


@pytest.mark.parametrize("commondir", ["\n", "../../nowhere/.git\n"])
def test_an_empty_or_dangling_commondir_is_refused(tmp_path, commondir):
    # An empty commondir resolved to <main>/.git/worktrees and a dangling one
    # to a path that does not exist; siblings built from either root find
    # nothing and their checks skip instead of running.
    with pytest.raises(ValueError, match="commondir"):
        main_checkout(_worktree(tmp_path, commondir))


def _code_lines(path):
    for line in path.read_text().splitlines():
        code = line.split("#")[0]
        if code.strip():
            yield code


# Building a sibling's path from the checkout itself: `REPO.parent / "scrollgt"`,
# `os.path.dirname(_REPO), "scrollgt"`, `REPO_ROOT, "..", "scrollgt"`,
# `parents[2] / "scrollgt"`.
_FROM_CHECKOUT = re.compile(
    r"(\.parent\b|dirname\(|\"\.\.\"|parents\[\d\])[^#]*\"("
    + "|".join(SIBLINGS)
    + r")\""
)


@pytest.mark.parametrize("folder", ["scripts", "tests"])
def test_no_sibling_path_is_built_from_the_checkout_itself(folder):
    offenders = [
        f"{path.relative_to(REPO)}: {code.strip()}"
        for path in sorted((REPO / folder).rglob("*.py"))
        for code in _code_lines(path)
        if _FROM_CHECKOUT.search(code) and "main_checkout()" not in code
    ]
    assert not offenders, "resolve siblings with main_checkout():\n" + "\n".join(
        offenders
    )
