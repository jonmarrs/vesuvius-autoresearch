"""Record how long one of villa's lasagna configs stopped at load: from the PR that made `cylinder_seed` fit.py's
default `--init-mode` (and added the stage-role check that rejects a seed config without one) to the PR that gave
the config its init mode, and which villa issues or PRs mention the error. Read-only: `gh` API reads and `git` reads
of a local villa clone that holds both merge commits.

tests/test_december_prize_draft.py binds the December draft's account of villa #2880 to the record.

usage: python3 -I scripts/record_villa_config_window.py VILLA_CLONE OUT.json
  (as recorded: lasagna/configs/init_snap.json, broken by villa #900, fixed by villa #2880)
"""

import datetime as dt
import json
import re
import subprocess
import sys

REPO = "ScrollPrize/villa"
CONFIG = "lasagna/configs/init_snap.json"
BROKE, FIXED = 900, 2880
ERROR = "missing required stage role"
DEFAULT = re.compile(r'"--init-mode", default="([^"]+)"')


def run(*args: str) -> str:
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def gh(*args: str) -> dict:
    return json.loads(run("gh", *args))


def pr(number: int) -> dict:
    p = gh(
        "pr",
        "view",
        str(number),
        "-R",
        REPO,
        "--json",
        "number,title,state,mergedAt,mergeCommit",
    )
    return {"number": p["number"], "title": p["title"], "state": p["state"], "mergedAt": p["mergedAt"],
            "mergeCommit": p["mergeCommit"]["oid"]}  # fmt: skip


def init_mode_default(villa: str, commit: str) -> str | None:
    found = DEFAULT.search(
        run("git", "-C", villa, "show", f"{commit}:lasagna/cli_model.py")
    )
    return found.group(1) if found else None


def config_args(villa: str, commit: str) -> dict:
    return json.loads(run("git", "-C", villa, "show", f"{commit}:{CONFIG}")).get(
        "args", {}
    )


def main(villa: str, out: str) -> None:
    checked = dt.datetime.now(dt.UTC).replace(microsecond=0)
    broke, fixed = pr(BROKE), pr(FIXED)
    b, f = broke["mergeCommit"], fixed["mergeCommit"]
    error_added = run(
        "git",
        "-C",
        villa,
        "log",
        "--format=%H",
        "--reverse",
        "-S",
        ERROR,
        f,
        "--",
        "lasagna",
    )
    search = gh("api", "-X", "GET", "search/issues", "-f", f'q=repo:{REPO} "{ERROR}"')
    record = {
        "checked_at_utc": checked.isoformat().replace("+00:00", "Z"),
        "how": "scripts/record_villa_config_window.py: gh pr view, gh api search/issues, git show/log (read-only)",
        "repo": REPO,
        "config": CONFIG,
        "broke": broke
        | {
            "init_mode_default_before": init_mode_default(villa, f"{b}^1"),
            "init_mode_default_after": init_mode_default(villa, b),
            "config_args_after": config_args(villa, b),
        },
        "fixed": fixed
        | {
            "config_args_before": config_args(villa, f"{f}^1"),
            "config_args_after": config_args(villa, f),
        },
        "error_text": ERROR,
        "first_commit_with_error_text": error_added.split()[0]
        if error_added.split()
        else None,
        "days_between_merges": (
            dt.datetime.fromisoformat(fixed["mergedAt"].replace("Z", "+00:00")).date()
            - dt.datetime.fromisoformat(broke["mergedAt"].replace("Z", "+00:00")).date()
        ).days,
        "configs_in_folder_at_fix": sorted(
            p.rsplit("/", 1)[1]
            for p in run(
                "git", "-C", villa, "ls-tree", "--name-only", f, "lasagna/configs/"
            ).split()
            if p.endswith(".json")
        ),
        "issues_and_prs_mentioning_error": {
            "query": f'repo:{REPO} "{ERROR}"',
            "total_count": search["total_count"],
            "numbers": sorted(item["number"] for item in search["items"]),
        },
    }
    with open(out, "w") as fh:
        json.dump(record, fh, indent=2)
        fh.write("\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
