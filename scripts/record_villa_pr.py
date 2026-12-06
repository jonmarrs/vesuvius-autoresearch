"""Record one villa PR's state, head, commits and comment times, read with `gh` (read-only GitHub API calls).
tests/test_villa_pr_2711_record.py binds the November draft's and the seam-trim draft's account of villa #2711 to
the record.

usage: python3 -I scripts/record_villa_pr.py NUMBER reports/evidence/villa_pr_NUMBER_YYYY-MM-DD.json
"""

import datetime as dt
import json
import subprocess
import sys

REPO = "ScrollPrize/villa"
FIELDS = "number,url,title,state,author,createdAt,mergedAt,closedAt,headRefOid,commits,comments"


def gh(*args: str) -> dict:
    return json.loads(
        subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout
    )


def main(number: str, out: str) -> None:
    checked = dt.datetime.now(dt.UTC).replace(microsecond=0)
    p = gh("pr", "view", str(int(number)), "-R", REPO, "--json", FIELDS)
    record = {
        "checked_at_utc": checked.isoformat().replace("+00:00", "Z"),
        "how": "scripts/record_villa_pr.py: gh pr view (read-only)",
        "repo": REPO,
        "number": p["number"],
        "url": p["url"],
        "title": p["title"],
        "state": p["state"],
        "author": p["author"]["login"],
        "created_at": p["createdAt"],
        "merged_at": p["mergedAt"],
        "closed_at": p["closedAt"],
        "head": p["headRefOid"],
        # Each commit on the branch, in gh's order, with the time it was committed.
        "commits": [
            {"oid": c["oid"], "committed_at": c["committedDate"]} for c in p["commits"]
        ],
        # Who commented and when; the bodies are not kept.
        "comments": [
            {"author": c["author"]["login"], "created_at": c["createdAt"]}
            for c in p["comments"]
        ],
    }
    with open(out, "w") as f:
        json.dump(record, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(json.dumps(record, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
