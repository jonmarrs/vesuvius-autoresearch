"""Completion contracts shared by the spiral shell drivers (stdlib only).

A metrics filename or a count of arbitrary meshes is not proof that a stage
completed. Keep these checks beside the drivers so frozen snapshots include them.
"""

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

SCORE_RECORD_VERSION = 2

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
    """Check scorer output before the driver can finalize its score record."""
    _ink_count(Path(path).read_bytes(), allow_summary_only=False)


def read_ink_summary(summary):
    """Check a saved foreground count and its pixel total when present."""
    if isinstance(summary, dict) and "total_pixels" not in summary:
        foreground = summary.get("total_fg_pixels")
        if type(foreground) is not int or foreground < 0:
            raise ValueError("total_fg_pixels must be a non-negative integer")
        return foreground
    return _counts(summary, "total_fg_pixels")[1]


def read_ink_count(path, *, allow_summary_only=False):
    """Read an analysis input, verifying the arm's score record when present."""
    path = Path(path)
    raw = path.read_bytes()
    if path.parts[-2:] == ("ink_metric", "metrics.json"):
        root = path.parent.parent
        record = _read_record(root / "outer_score.json")
        if record is not None:
            meshes = _mesh_paths(root / "meshes", exact=True)
            return _verified_ink_count(root, record, _mesh_hashes(meshes), raw)
    return _ink_count(raw, allow_summary_only=allow_summary_only)


def _ink_count(raw, *, allow_summary_only):
    metrics = json.loads(raw, parse_constant=_reject_constant)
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


def _mesh_paths(directory, first=None, last=None, *, exact):
    """Require one mesh directory per requested winding, optionally no extras."""
    root = Path(directory)
    if not directory or not root.is_dir():
        raise ValueError(f"no such mesh directory: {directory}")
    found = {}
    for path in root.iterdir():
        match = re.fullmatch(r"w([0-9]+)_spliced_.+", path.name)
        if match and path.is_dir():
            winding = match[1]
            found.setdefault(winding, []).append(path)
    if first is None and last is None:
        # Analysis readers have no requested range. Check the entire local
        # set without following paths or allocating ranges from the record.
        if not found:
            raise ValueError(f"no winding meshes in {root}")
        first = min(map(int, found))
        last = first + len(found) - 1
    if first is None or last is None or first < 0 or last < first:
        raise ValueError("windings must be ordered non-negative integers")
    expected = {f"{w:03d}" for w in range(first, last + 1)}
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


def _sha256(path):
    if not path.is_file() or not path.stat().st_size:
        raise ValueError(f"missing or empty file: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_meshes(directory, first, last, *, exact=False, source=None):
    """When comparing against a fit, return the hashes of the verified copies."""
    staged = _mesh_paths(directory, first, last, exact=exact)
    if source is None:
        return
    requested = _mesh_paths(source, first, last, exact=False)
    return _mesh_hashes(staged, requested)


def _mesh_hashes(staged, requested=None):
    hashes = {}
    for winding, mesh in staged.items():
        original = mesh if requested is None else requested[winding]
        if mesh.name != original.name:
            raise ValueError(f"expected {original.name}, found {mesh.name}")
        for plane in ("x.tif", "y.tif", "z.tif"):
            digest = _sha256(mesh / plane)
            if mesh != original and digest != _sha256(original / plane):
                raise ValueError(
                    f"coordinate mismatch: {mesh / plane} differs from {original / plane}"
                )
            hashes[f"{mesh.name}/{plane}"] = digest
    return hashes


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


def _render_files(root):
    return (
        sorted(root.glob("meshes/concat/*_flat/ink/*.tif")),
        sorted(root.glob("meshes/ink/*.jpg")),
        sorted(root.glob("meshes/concat/*_flat/[xyz].tif")),
    )


def _write_record(path, record):
    # A crash must leave the previous (incomplete) stage visible to retries.
    with tempfile.TemporaryDirectory(dir=path.parent) as staging:
        staged = Path(staging) / path.name
        raw = (json.dumps(record, indent=2, sort_keys=True) + "\n").encode()
        staged.write_bytes(raw)
        if path.exists():
            staged.chmod(path.stat().st_mode & 0o777)
        staged.replace(path)
    return hashlib.sha256(raw).hexdigest()


def check_score_target(root, expected):
    """Only the driver's just-published scoring record permits in-place scoring."""
    path = root / "outer_score.json"
    if expected is None:
        # lstat also detects dangling links. Only an absent record is safe.
        try:
            path.lstat()
        except FileNotFoundError:
            return
        raise ValueError(f"refusing to overwrite a recorded arm: {path}")
    data = _read_record(path, expected_sha256=expected)
    if data is None or data.get("stage") != "scoring":
        raise ValueError(f"expected a pending scoring record: {path}")


def _read_record(path, *, expected_sha256=None):
    if path.is_symlink():
        raise ValueError(f"unexpected symlink: {path}")
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None
    if (
        expected_sha256 is not None
        and hashlib.sha256(raw).hexdigest() != expected_sha256
    ):
        raise ValueError(f"score record changed before scoring: {path}")
    data = json.loads(raw)
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("preexisting"), list)
        or not all(isinstance(p, str) for p in data["preexisting"])
    ):
        raise ValueError(f"invalid score record: {path}")
    if "version" in data and (
        type(data["version"]) is not int or data["version"] != SCORE_RECORD_VERSION
    ):
        raise ValueError(f"unsupported score record version: {path}")
    return data


def _render_hashes(root, *, legacy=False):
    slices, strips, coordinates = _render_files(root)
    if not slices or not strips:
        raise ValueError(f"missing rendered TIFF slices or JPEG strips in {root}")
    files = slices + strips
    if not legacy:
        files.extend(coordinates)
    return {str(p.relative_to(root)): _sha256(p) for p in files}


def _prediction_hashes(root):
    # Match the mask and overlay selectors used for placement and strip coverage.
    # Record even an empty set so later additions cannot change an analysis.
    predictions = root / "ink_metric/predictions"
    return {
        str(p.relative_to(root)): _sha256(p)
        for pattern in ("*mask*.png", "*_flat*.jpg")
        for p in predictions.glob(pattern)
    }


def _scored_metrics(raw):
    count = _ink_count(raw, allow_summary_only=False)
    return count, hashlib.sha256(raw).hexdigest()


def verify_score_record(root, mesh_hashes, raw_metrics, *, validate_legacy=False):
    """Check the exact mesh and metrics bytes used by a reader, if recorded."""
    path = root / "outer_score.json"
    previous = _read_record(path)
    if previous is None:
        # Historical reports can have summary-only metrics. Drivers still
        # require complete scored strips before skipping an existing arm.
        if validate_legacy:
            _ink_count(raw_metrics, allow_summary_only=False)
        return
    _verified_ink_count(root, previous, mesh_hashes, raw_metrics)


def _verified_ink_count(root, previous, mesh_hashes, raw_metrics):
    path = root / "outer_score.json"
    if not mesh_hashes or previous.get("stage") != "complete":
        raise ValueError(f"incomplete score record or missing mesh hashes: {path}")
    count, digest = _scored_metrics(raw_metrics)
    # Unversioned scores predate placement hashes. Never infer those hashes
    # from the files on disk when verifying a historical score.
    legacy = "version" not in previous
    expected = {
        "stage": "complete",
        "preexisting": previous["preexisting"],
        "mesh_sha256": mesh_hashes,
        "render_sha256": _render_hashes(root, legacy=legacy),
        "metrics_sha256": digest,
    }
    if not legacy:
        expected.update(
            version=SCORE_RECORD_VERSION, prediction_sha256=_prediction_hashes(root)
        )
    if previous != expected:
        raise ValueError(f"mismatched score record: {path}")
    return count


def validate_arm(directory, first, last, *, source=None, record=None):
    """Verify a scored arm or advance its record at a driver stage boundary."""
    root = Path(directory)
    path = root / "outer_score.json"
    metrics = root / "ink_metric/metrics.json"
    meshes = root / "meshes"
    if record not in (None, "rendering", "scoring", "complete"):
        raise ValueError(f"unknown score stage: {record}")
    if record is None:
        raw = metrics.read_bytes()
        if source is None and path.exists():
            source = meshes
        hashes = validate_meshes(meshes, first, last, exact=True, source=source)
        verify_score_record(root, hashes, raw, validate_legacy=True)
        return

    if not source:
        raise ValueError("recording an outer arm requires the source fit")
    previous = _read_record(path)
    hashes = validate_meshes(meshes, first, last, exact=True, source=source)
    if record == "rendering":
        if previous is not None and previous.get("stage") not in (
            "rendering",
            "scoring",
        ):
            raise ValueError(f"refusing to replace score record: {path}")
        slices, strips, coordinates = _render_files(root)
        _write_record(
            path,
            {
                "version": SCORE_RECORD_VERSION,
                "stage": "rendering",
                "mesh_sha256": hashes,
                "preexisting": [
                    str(p.relative_to(root)) for p in slices + strips + coordinates
                ],
            },
        )
        return

    if previous is None:
        raise ValueError(f"missing score record: {path}")
    expected = {
        "version": SCORE_RECORD_VERSION,
        "stage": "rendering",
        "mesh_sha256": hashes,
        "preexisting": previous["preexisting"],
    }
    if record == "scoring" and previous != expected:
        raise ValueError(f"meshes changed during rendering: {path}")
    expected.update(stage="scoring", render_sha256=_render_hashes(root))
    if record == "complete":
        if previous != expected:
            raise ValueError(f"inputs changed during scoring: {path}")
        _, digest = _scored_metrics(metrics.read_bytes())
        expected.update(
            stage="complete",
            metrics_sha256=digest,
            prediction_sha256=_prediction_hashes(root),
        )
    return _write_record(path, expected)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    tree = sub.add_parser("record-fit-tree")
    tree.add_argument("source", type=Path)
    tree.add_argument("destination", type=Path)
    target = sub.add_parser("score-target")
    target.add_argument("directory", type=Path)
    target.add_argument("--expected")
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
    arm.add_argument("--record", choices=("rendering", "scoring", "complete"))
    for command in (meshes, arm):
        command.add_argument(
            "--source", help="compare against this fitted mesh directory"
        )
    args = parser.parse_args(argv)
    try:
        if args.command == "record-fit-tree":
            record_fit_tree(args.source, args.destination)
        elif args.command == "score-target":
            check_score_target(args.directory, args.expected)
        elif args.command == "metrics":
            validate_metrics(args.path)
        elif args.command == "fit-meshes":
            print(fit_meshes(args.root, args.tag, args.first, args.last))
        elif args.command == "arm":
            digest = validate_arm(
                args.directory,
                args.first,
                args.last,
                source=args.source,
                record=args.record,
            )
            if args.record == "scoring":
                print(digest)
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
