"""Record the villa PR facts a monthly prize filing draft quotes, in the schema of reports/evidence/villa_open_prs_*.json.

    python3 -I scripts/record_villa_pr_facts.py OUT.json --since 2026-12-01 2880 2711 2933 2501 2465

Read-only `gh` calls: each PR's state, dates, head and labels; villa-review's comments (time, reviewed head, the
sentences that recommend merging); for a CLOSED PR the time-limit bot's closing comment; for a PR in COMMUNITY that
member's latest comment; our PRs merged since --since; and the time-limit workflow's schedule and cut-offs at its
latest commit. (Until 2026-12-18 the same code ran as a scratchpad one-off, record_villa_dec.py, with the PRs fixed.)
"""

import argparse
import datetime as dt
import json
import re
import subprocess

REPO = "ScrollPrize/villa"
AUTHOR = "jonmarrs"
REVIEWERS = ("villa-review", "villa-review[bot]")
COMMUNITY = {2501: "daskaersan"}  # a community member's test the draft cites
WORKFLOW = ".github/workflows/pr-time-limits.yml"
NEEDLES = ("- cron:", "timezone:", "14 days ago", "28 days ago", "keep-open")


def gh(*args: str):
    return json.loads(
        subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout
    )


def review_rows(comments: list) -> list:
    """villa-review's comments: when, the first 7-hex head it names, and its sentences recommending a merge."""
    rows = []
    for c in comments:
        if c["user"]["login"] not in REVIEWERS:
            continue
        head = re.search(r"\b([0-9a-f]{7})\b", c["body"])
        rec = [
            s.strip()
            for s in re.split(r"(?<=[.])\s+|\n", c["body"])
            if "I recommend merging" in s
        ]
        rows.append(
            {
                "at": c["created_at"],
                "reviewed_head": head.group(1) if head else None,
                "recommendation": rec,
            }
        )
    return rows


def pr_row(n: int) -> dict:
    p = gh(
        "pr",
        "view",
        str(n),
        "-R",
        REPO,
        "--json",
        "number,title,state,createdAt,updatedAt,mergedAt,closedAt,headRefOid,labels,mergedBy,mergeCommit",
    )
    comments = gh("api", f"repos/{REPO}/issues/{n}/comments", "--paginate")
    row = {
        k: p[k]
        for k in (
            "number",
            "title",
            "state",
            "createdAt",
            "updatedAt",
            "mergedAt",
            "closedAt",
            "headRefOid",
        )
    }
    row["labels"] = [lab["name"] for lab in p["labels"]]
    if p["state"] == "MERGED":
        row["mergedBy"] = p["mergedBy"]["login"]
        row["mergeCommit"] = p["mergeCommit"]["oid"]
    row["villa_review_comments"] = review_rows(comments)
    if n in COMMUNITY:
        mine = [c for c in comments if c["user"]["login"] == COMMUNITY[n]]
        row["community_test"] = {
            "author": COMMUNITY[n],
            "at": mine[-1]["created_at"],
            "body": mine[-1]["body"],
        }
    if p["state"] == "CLOSED":
        row["closing_comment"] = [
            c["body"].strip()
            for c in comments
            if c["user"]["login"] == "github-actions[bot]"
            and c["body"].startswith("Closed automatically")
        ]
    return row


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument(
        "--since", required=True, help="YYYY-MM-DD: list our PRs merged on or after it"
    )
    ap.add_argument("prs", nargs="+", type=int)
    a = ap.parse_args()
    dt.date.fromisoformat(a.since)
    checked = dt.datetime.now(dt.UTC).replace(microsecond=0)
    merged = gh(
        "pr",
        "list",
        "-R",
        REPO,
        "--author",
        AUTHOR,
        "--state",
        "merged",
        "--search",
        f"merged:>={a.since}",
        "--json",
        "number,title,mergedAt,url",
    )
    rows = [pr_row(n) for n in a.prs]
    commit = gh("api", f"repos/{REPO}/commits?path={WORKFLOW}&per_page=1")[0]["sha"]
    text = subprocess.run(
        [
            "gh",
            "api",
            f"repos/{REPO}/contents/{WORKFLOW}?ref={commit}",
            "-H",
            "Accept: application/vnd.github.raw",
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    record = {
        "checked_at_utc": checked.isoformat(),
        "command": "python3 -I scripts/record_villa_pr_facts.py OUT.json --since "
        + a.since
        + " "
        + " ".join(map(str, a.prs))
        + " (read-only gh: pr view, issues/N/comments, pr list --author "
        + AUTHOR
        + " --state merged, the time-limits workflow's latest commit and contents)",
        "repository": REPO,
        f"merged_since_{a.since.replace('-', '_')}": [
            {
                "number": m["number"],
                "title": m["title"],
                "mergedAt": m["mergedAt"],
                "url": m["url"],
            }
            for m in merged
        ],
        "prs": rows,
        "time_limits": {
            "path": WORKFLOW,
            "commit": commit,
            "lines": [
                ln.strip() for ln in text.splitlines() if any(k in ln for k in NEEDLES)
            ],
        },
    }
    with open(a.out, "w") as f:
        json.dump(record, f, indent=1, ensure_ascii=False)
        f.write("\n")


if __name__ == "__main__":
    main()
