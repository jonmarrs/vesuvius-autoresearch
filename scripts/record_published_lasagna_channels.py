"""Record which channels villa's published lasagna predictions carry, and villa's stated intent for `pred_dt` in a
config's snap stage. Read-only: anonymous HTTPS GETs of villa's open-data bucket (its S3 listing and each
`*.lasagna.json` manifest under `<scroll>/representations/predictions/lasagna/`) and one `gh` API read of a villa PR's
comments.

tests/test_december_prize_draft.py binds the December draft's account of villa #2880's snap stage to the record.

usage: python3 -I scripts/record_published_lasagna_channels.py OUT.json
"""

import datetime as dt
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request

BUCKET = "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com"
LASAGNA = "representations/predictions/lasagna/"
# villa #2418 zeroed pred_dt in offset_snap.json's snap stage; the maintainer closed it and said why.
INTENT_PR, INTENT_AUTHOR = 2418, "hendrikschilling"
INTENT = "We are intentionally keeping `pred_dt` active in the final `snap` stage."


def get(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as fh:
        return fh.read()


def listing(prefix: str) -> tuple[list[str], list[str]]:
    """Return (sub-prefixes, keys) directly under prefix."""
    prefixes: list[str] = []
    keys: list[str] = []
    token = None
    while True:
        query = {"list-type": "2", "prefix": prefix, "delimiter": "/"}
        if token:
            query["continuation-token"] = token
        xml = get(f"{BUCKET}/?{urllib.parse.urlencode(query)}").decode()
        prefixes += [
            p for p in re.findall(r"<Prefix>([^<]+)</Prefix>", xml) if p != prefix
        ]
        keys += re.findall(r"<Key>([^<]+)</Key>", xml)
        more = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", xml)
        if not more:
            return prefixes, keys
        token = more.group(1)


def manifests() -> tuple[int, dict[str, list[str]]]:
    scrolls, _ = listing("")
    found: dict[str, list[str]] = {}
    for scroll in scrolls:
        runs, _ = listing(scroll + LASAGNA)
        for run in runs:
            for key in listing(run)[1]:
                if key.endswith(".lasagna.json"):
                    manifest = json.loads(get(f"{BUCKET}/{urllib.parse.quote(key)}"))
                    groups = manifest.get("groups", {}).values()
                    found[key] = sorted(
                        {c for g in groups for c in g.get("channels", [])}
                    )
    return len(scrolls), found


def intent() -> dict:
    out = subprocess.run(
        [
            "gh",
            "pr",
            "view",
            str(INTENT_PR),
            "-R",
            "ScrollPrize/villa",
            "--json",
            "comments",
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    for c in json.loads(out)["comments"]:
        if c["author"]["login"] == INTENT_AUTHOR and INTENT in c["body"]:
            return {
                "pr": INTENT_PR,
                "author": INTENT_AUTHOR,
                "at": c["createdAt"],
                "sentence": INTENT,
            }
    raise SystemExit(
        f"villa #{INTENT_PR}: no comment by {INTENT_AUTHOR} with the sentence"
    )


def main(out: str) -> None:
    listed_at = dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat()
    n_prefixes, found = manifests()
    record = {
        "listed_at_utc": listed_at,
        "bucket": BUCKET,
        "top_level_prefixes": n_prefixes,
        "manifests": found,
        "manifests_with_pred_dt": sorted(
            k for k, ch in found.items() if "pred_dt" in ch
        ),
        "snap_stage_intent": intent(),
    }
    with open(out, "w") as fh:
        json.dump(record, fh, indent=1)
        fh.write("\n")
    print(
        f"{len(found)} manifests under {n_prefixes} prefixes; with pred_dt: {len(record['manifests_with_pred_dt'])}"
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
