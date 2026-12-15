"""ScrollGT scoring and publication shared by the PHerc1667 column baselines."""

import hashlib
import json
import os
import subprocess
import sys

from repro.sota_data.fragment import detector_input_paths


def file_sha256(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def render_hashes(root, fid):
    return [file_sha256(path) for path in detector_input_paths(root, fid)]


def score_columns(pred, card, *, scrollgt, target, origin):
    """Score a staged prediction into a fresh card in a private directory."""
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
    report = json.loads(card.read_text())
    if (
        not isinstance(report, dict)
        or not isinstance(report.get("metrics"), dict)
        or not report["metrics"]
    ):
        raise ValueError(f"missing or invalid metrics in {card.name}")
    if report.get("prediction", pred.name) != pred.name:
        raise ValueError(f"wrong prediction in {card.name}")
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
