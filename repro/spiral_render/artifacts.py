"""Completion contracts shared by the spiral shell drivers (stdlib only).

A metrics filename or a count of arbitrary meshes is not proof that a stage
completed. Keep these checks beside the drivers so frozen snapshots include them.
"""

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

# The upstream fitter registration uses the first nine characters.
UPSTREAM_FIT_SHA = "75c79ac5f506d4b9a89bcfbef8e8c0f2f0c3acb3"


def is_upstream_fit_tree(revision):
    """Check every supplied digit, allowing the registered abbreviation."""
    return (
        isinstance(revision, str)
        and len(revision) >= 9
        and UPSTREAM_FIT_SHA.startswith(revision)
    )


def record_fit_tree(source, destination):
    """Write the validated bytes once, without replacing an existing record."""
    if not source.is_file():
        raise ValueError(f"missing fitter revision file: {source}")
    data = source.read_bytes()
    if not is_upstream_fit_tree(data.decode("ascii").strip()):
        raise ValueError(f"expected upstream fit {UPSTREAM_FIT_SHA} in {source}")
    # A short write could leave a valid-looking abbreviation. Publish only
    # after close, using a hard link so a concurrent record is never replaced.
    with tempfile.TemporaryDirectory(dir=destination.parent) as staging:
        staged = Path(staging) / "FIT_TREE"
        staged.write_bytes(data)
        os.link(staged, destination)


def _reject_constant(value):
    raise ValueError(f"non-finite JSON number: {value}")


def _counts(row, foreground_key):
    if not isinstance(row, dict):
        raise ValueError("pixel counts must be in a JSON object")
    total, foreground = row.get("total_pixels"), row.get(foreground_key)
    if type(total) is not int or total <= 0:
        raise ValueError("total_pixels must be a positive integer")
    if type(foreground) is not int or not 0 <= foreground <= total:
        raise ValueError(
            f"{foreground_key} must be an integer between 0 and total_pixels"
        )
    return total, foreground


def validate_metrics(path):
    """Reject incomplete/invalid scorer output; a genuine zero-ink result is valid."""
    read_ink_count(path)


def read_ink_summary(summary):
    """Check a saved foreground count and its pixel total when present."""
    if isinstance(summary, dict) and "total_pixels" not in summary:
        foreground = summary.get("total_fg_pixels")
        if type(foreground) is not int or foreground < 0:
            raise ValueError("total_fg_pixels must be a non-negative integer")
        return foreground
    return _counts(summary, "total_fg_pixels")[1]


def read_ink_count(path, *, allow_summary_only=False):
    """Read the foreground count, checking all supplied totals and scored strips."""
    with Path(path).open() as f:
        metrics = json.load(f, parse_constant=_reject_constant)
    if not isinstance(metrics, dict):
        raise ValueError("metrics must be a JSON object")
    summary = metrics.get("summary")
    if allow_summary_only and "strips" not in metrics:
        return read_ink_summary(summary)

    total, foreground = _counts(summary, "total_fg_pixels")
    strips = metrics.get("strips")
    if not isinstance(strips, list) or not strips:
        raise ValueError("metrics must contain at least one scored strip")
    counts = [_counts(strip, "fg_pixels") for strip in strips]
    if sum(n for n, _ in counts) != total or sum(fg for _, fg in counts) != foreground:
        raise ValueError("summary pixel counts do not match scored strips")
    return foreground


def _mesh_paths(directory, first, last, *, exact):
    """Require one mesh directory per requested winding, optionally no extras."""
    if first < 0 or last < first:
        raise ValueError("windings must be ordered non-negative integers")
    root = Path(directory)
    if not directory or not root.is_dir():
        raise ValueError(f"no such mesh directory: {directory}")
    expected = {f"{w:03d}" for w in range(first, last + 1)}
    found = {}
    for path in root.iterdir():
        match = re.fullmatch(r"w([0-9]+)_spliced_.+", path.name)
        if match and path.is_dir():
            winding = match[1]
            found.setdefault(winding, []).append(path)
    invalid = sorted(w for w in expected if len(found.get(w, [])) != 1)
    if invalid:
        raise ValueError(
            f"expected exactly one mesh for winding(s): {', '.join(invalid)}"
        )
    if exact and set(found) != expected:
        raise ValueError(
            f"unexpected winding(s): {', '.join(sorted(set(found) - expected))}"
        )
    return {w: found[w][0] for w in sorted(expected)}


def _compare_plane(staged, source):
    for path in (staged, source):
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"missing or empty coordinate plane: {path}")
    # Compare bounded chunks even when both files have the same size and mtime.
    with staged.open("rb") as left, source.open("rb") as right:
        while True:
            block = left.read(1024 * 1024)
            if block != right.read(1024 * 1024):
                raise ValueError(f"coordinate mismatch: {staged} differs from {source}")
            if not block:
                return


def validate_meshes(directory, first, last, *, exact=False, source=None):
    """Check the range and optionally compare staged meshes to the requested fit."""
    staged = _mesh_paths(directory, first, last, exact=exact)
    if source is None:
        return
    requested = _mesh_paths(source, first, last, exact=False)
    for winding, mesh in staged.items():
        original = requested[winding]
        if mesh.name != original.name:
            raise ValueError(f"expected {original.name}, found {mesh.name}")
        for plane in ("x.tif", "y.tif", "z.tif"):
            _compare_plane(mesh / plane, original / plane)


def fit_meshes(root, tag, first, last):
    """Resolve one run before checking its outputs, including unfinished reruns."""
    runs = [
        p for p in root.iterdir() if p.name.endswith(f"-patch_{tag}") and p.is_dir()
    ]
    if len(runs) != 1:
        raise ValueError(
            f"{tag}: expected one fit directory under {root}, found {len(runs)}"
        )
    meshes = runs[0] / "meshes" / f"fitted_{tag}"
    if first < 0 or last < first:
        raise ValueError("windings must be ordered non-negative integers")
    entries = list(meshes.iterdir())
    for winding in range(first, last + 1):
        # setup_workdir.sh copies *every* match, even one from another tag.
        prefix = f"w{winding:03d}_spliced_"
        expected = meshes / f"{prefix}{tag}"
        matches = [p for p in entries if p.name.startswith(prefix)]
        if matches != [expected] or not expected.is_dir():
            raise ValueError(f"expected only {expected} for winding {winding}")
    return meshes


def validate_arm(directory, first, last, *, source=None):
    """A resumable arm must have scores for the requested mesh range."""
    root = Path(directory)
    validate_metrics(root / "ink_metric/metrics.json")
    validate_meshes(root / "meshes", first, last, exact=True, source=source)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    tree = sub.add_parser("record-fit-tree")
    tree.add_argument("source", type=Path)
    tree.add_argument("destination", type=Path)
    metrics = sub.add_parser("metrics")
    metrics.add_argument("path")
    meshes = sub.add_parser("meshes")
    meshes.add_argument("directory")
    meshes.add_argument("first", type=int)
    meshes.add_argument("last", type=int)
    meshes.add_argument("--exact", action="store_true")
    fit = sub.add_parser("fit-meshes")
    fit.add_argument("root", type=Path)
    fit.add_argument("tag")
    fit.add_argument("first", type=int)
    fit.add_argument("last", type=int)
    arm = sub.add_parser("arm")
    arm.add_argument("directory")
    arm.add_argument("first", type=int)
    arm.add_argument("last", type=int)
    for command in (meshes, arm):
        command.add_argument(
            "--source", help="compare against this fitted mesh directory"
        )
    args = parser.parse_args(argv)
    try:
        if args.command == "record-fit-tree":
            record_fit_tree(args.source, args.destination)
        elif args.command == "metrics":
            validate_metrics(args.path)
        elif args.command == "fit-meshes":
            print(fit_meshes(args.root, args.tag, args.first, args.last))
        elif args.command == "arm":
            validate_arm(args.directory, args.first, args.last, source=args.source)
        else:
            validate_meshes(
                args.directory,
                args.first,
                args.last,
                exact=args.exact,
                source=args.source,
            )
    except (OSError, ValueError) as exc:
        print(f"[artifact] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
