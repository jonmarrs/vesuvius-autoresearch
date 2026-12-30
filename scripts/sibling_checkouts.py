"""Where this repo's sibling checkouts (../scrollgt, ../inkdelta, ../inkagree) live.

They sit beside the main checkout. A linked worktree lives inside it, at
.claude/worktrees/<branch>, so a path built from the worktree's own parent finds
nothing. Build sibling paths from main_checkout() instead.
"""

from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]


def main_checkout(repo: Path = _REPO) -> Path:
    """The main working tree of ``repo``: itself, unless it is a linked worktree.

    A linked worktree's .git is a file, "gitdir: <main>/.git/worktrees/<name>", and
    that directory's commondir names the main checkout's .git.

    A .git file that does not parse, a gitdir that is not there, or a commondir
    that is empty or names no directory is refused rather than resolved to a
    plausible-looking wrong checkout: siblings built from a wrong root find
    nothing, and the checks against them skip instead of running. Only a
    gitdir without a commondir file (a submodule's) resolves to ``repo``.
    """
    repo = Path(repo)
    dot_git = repo / ".git"
    if not dot_git.is_file():
        return repo
    lines = dot_git.read_text().strip().splitlines()
    if len(lines) != 1 or not lines[0].startswith("gitdir:"):
        raise ValueError(f"unreadable .git file in {repo}: {dot_git}")
    target = lines[0].removeprefix("gitdir:").strip()
    if not target:
        raise ValueError(f"empty gitdir in {dot_git}")
    gitdir = (repo / target).resolve()
    if not gitdir.is_dir():
        raise ValueError(f"gitdir named by {dot_git} is not a directory: {gitdir}")
    commondir = gitdir / "commondir"
    if not commondir.is_file():
        return repo  # a submodule's .git file, not a worktree's
    common = commondir.read_text().strip()
    if not common:
        raise ValueError(f"empty commondir in {gitdir}")
    common = (gitdir / common).resolve()
    if not common.is_dir():
        raise ValueError(f"commondir in {gitdir} is not a directory: {common}")
    return common.parent
