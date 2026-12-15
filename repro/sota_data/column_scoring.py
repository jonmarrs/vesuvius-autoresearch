"""ScrollGT scoring and publication shared by the PHerc1667 column baselines."""

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from repro.sota_data.fragment import detector_input_paths


def file_sha256(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def render_hashes(root, fid):
    return [file_sha256(path) for path in detector_input_paths(root, fid)]


def _target_snapshot(target):
    """Mirror ScrollGT's load_column_target, including its optional mask."""
    root = Path(target)
    metadata = (root / "meta.json").read_bytes()
    target_id = json.loads(metadata).get("target_id", root.name)
    try:
        mask_hash = file_sha256(root / "valid_mask.png")
    except FileNotFoundError:
        mask_hash = None
    return target_id, {
        "meta.json": hashlib.sha256(metadata).hexdigest(),
        "columns.json": file_sha256(root / "columns.json"),
        "valid_mask.png": mask_hash,
    }


def score_columns(pred, card, *, scrollgt, target, origin):
    """Score a staged prediction into a fresh card in a private directory."""
    target_id, hashes = _target_snapshot(target)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "scrollgt.cli",
            "score-columns",
            str(pred),
            target,
            "--origin",
            str(origin[0]),
            str(origin[1]),
            "--json-out",
            str(card),
        ],
        check=True,
        env={**os.environ, "PYTHONPATH": os.path.join(scrollgt, "src")},
    )
    if _target_snapshot(target) != (target_id, hashes):
        raise ValueError(f"target changed during scoring: {target}")
    report = json.loads(card.read_text())
    if (
        not isinstance(report, dict)
        or not isinstance(report.get("metrics"), dict)
        or not report["metrics"]
    ):
        raise ValueError(f"missing or invalid metrics in {card.name}")
    if report.get("prediction", pred.name) != pred.name:
        raise ValueError(f"wrong prediction in {card.name}")
    if report.get("target", target_id) != target_id:
        raise ValueError(f"wrong target in {card.name}")
    report["target_sha256"] = hashes
    return report


def publish_scorecard(report, card, out, artifacts):
    """Publish staged files before the scorecard that describes them."""
    from vesuvius_autoresearch.core.file_modes import replacement_mode

    card.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")

    outputs = [*artifacts, (card, out / card.name)]
    for staged, destination in outputs:
        if destination.is_symlink() or (
            destination.exists() and not destination.is_file()
        ):
            raise ValueError(f"unsafe output path: {destination}")
        staged.chmod(replacement_mode(destination))
    # A partial replacement must never carry the previous run's metrics.
    (out / card.name).unlink(missing_ok=True)
    for staged, destination in outputs:
        os.replace(staged, destination)
