"""Compare fit and render copies with the two Villa trees in reports/control_sensitivity.md.

Reads public commit metadata through gh. Only changed paths under spiral-fitting/,
lasagna/ and vesuvius/src/ contribute to the counts.
"""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

WORKSPACE = Path("/home/jon/openclaw-workspace/Neo-VM")
OLD, NEW = "d8c5f488a", "be09a8503"
ARM_PREFIXES = ("outer_curbase", "outer_nosamecur", "outer_anchor10")


def gh(path):
    result = subprocess.run(
        ["gh", "api", f"repos/ScrollPrize/villa/{path}"],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    return json.loads(result.stdout)


def blob_sha(metadata, name):
    sha = metadata.get("sha")
    if not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError(f"missing or invalid Villa blob SHA for {name}")
    return sha


def changes():
    comparison = gh(f"compare/{OLD}...{NEW}")
    files = comparison["files"]
    if len(files) >= 300:
        raise ValueError("Villa comparison may be truncated at GitHub's 300-file limit")
    rows = []
    for file in files:
        name = file["filename"]
        if not name.startswith(("spiral-fitting/", "lasagna/", "vesuvius/src/")):
            continue
        status = file["status"]
        if status not in ("added", "modified", "removed") or ".." in Path(name).parts:
            raise ValueError(f"unsupported Villa change {status} for {name}")
        old = (
            None
            if status == "added"
            else blob_sha(gh(f"contents/{quote(name)}?ref={OLD}"), name)
        )
        new = None if status == "removed" else blob_sha(file, name)
        rows.append((name, old, new))
    if not rows:
        raise ValueError("no relevant Villa changes found")
    return f"{OLD}..{NEW}: {comparison['ahead_by']} commits, {len(files)} files", rows


def blob(path: Path):
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return None
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def classify(root, rows):
    counts: dict[str, int] = {}
    details = []
    for name, old, new in rows:
        digest = blob(root / name)
        tag = "OLD" if digest == old else "NEW" if digest == new else "NEITHER"
        counts[tag] = counts.get(tag, 0) + 1
        details.append(f"{tag:8} {name}")
    return counts, details


def report(copy: Path, spiral_out: Path):
    arms = sorted(
        d
        for d in spiral_out.iterdir()
        if d.name.startswith(ARM_PREFIXES) and d.is_dir()
    )
    if not arms:
        raise ValueError(f"no matching render arms under {spiral_out}")
    # Both revisions contain these two source trees with changed files.
    for root in [copy, *arms]:
        for directory in ("lasagna", "vesuvius/src"):
            if not any((root / directory).iterdir()):
                raise ValueError(f"empty source directory {root / directory}")

    header, rows = changes()
    counts, details = classify(copy, rows)
    lines = [header, *details, str(counts)]
    for arm in arms:
        counts, _ = classify(arm, rows)
        marker = arm / "VILLA_SHA"
        sha = marker.read_text().strip() if marker.is_file() else "-"
        lines.append(f"{arm.name:28} {counts}  VILLA_SHA={sha}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--copy", type=Path, default=WORKSPACE / "villa-spiral-current", help="fit tree"
    )
    parser.add_argument(
        "--spiral-out",
        type=Path,
        default=WORKSPACE / "spiral_out",
        help="parent directory of render trees",
    )
    args = parser.parse_args()
    try:
        print(report(args.copy, args.spiral_out))
    except (OSError, subprocess.SubprocessError, KeyError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
