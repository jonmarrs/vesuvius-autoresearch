"""Path checks for training artifacts and shared result reading."""

import hashlib
import json
import os
import re
from pathlib import Path

from scripts.training.data_split import local_volume_path
from scripts.training.input_paths import (
    VALIDATION_LABEL_FILES,
    training_pseudo_label_path,
)
from vesuvius_autoresearch.core.prediction_artifacts import (
    validate_output_file,
    validate_plan_paths,
)
from vesuvius_autoresearch.core.volume_paths import select_local_zarr_array

# A colon starts a URL as "://", "scheme:/", or a known scheme with no slash
# (s3:bucket/x.pt). urlsplit treats the text before any colon as a scheme, so a
# local name such as run-08:00.pt would otherwise be refused. A single letter
# is a Windows drive, never a known scheme, so C:\x.pt is a local name; C:/x.pt
# is local only where Path sees a drive.
_SCHEME = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*):")
_URL_SCHEMES = frozenset(
    {"s3", "s3a", "s3n", "gs", "gcs", "az", "abfs", "abfss", "hf", "http", "https"}
    | {"ftp", "sftp", "file", "data"}
)

RUN_RESULT = "run_result.json"
LOOP_STATE = (
    "best_model.pt",
    "last_model.pt",
    "config.json",
    RUN_RESULT,
    "results.tsv",
    "history.tsv",
    "prize_readiness.tsv",
    "autoresearch_history.json",
    "recent_configs.json",
    "autoresearch.lock",
    ".loop_paused",
    "cycles.jsonl",
    "config_temp.json",
    ".current_day_shift_log",
    ".best_model.pt.held",
    "autoresearch.out",
    "run.log",
    "run.log.old",
    "watchdog.log",
    "sprint_logs",
)


def _open_cycle_file(name, flags):
    # A FIFO must not block settlement while stops are deferred.
    return os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY)


def read_run_result(path, *, label):
    """Check the opened result file before reading metrics for a cycle or ablation."""
    with open(path, opener=_open_cycle_file) as stream:
        validate_output_file(path, os.fstat(stream.fileno()), label=label)
        return json.load(stream)


def verify_promoted_checkpoint(path, expected):
    """Compare the installed checkpoint with the trainer's staged bytes."""
    if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("missing or invalid promoted checkpoint digest")
    with open(path, "rb", opener=_open_cycle_file) as stream:
        info = os.fstat(stream.fileno())
        validate_output_file(path, info, label="promoted checkpoint")
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"{path} differs from the promoted checkpoint")
        # In-place changes leave the device and inode unchanged.
        after = os.lstat(path)
        if (
            not os.path.samestat(info, after)
            or info.st_size != after.st_size
            or info.st_mtime_ns != after.st_mtime_ns
            or info.st_ctime_ns != after.st_ctime_ns
        ):
            raise ValueError(f"{path} changed during promotion verification")


def _is_url(raw):
    """True for ``s3://...``, ``file:/...`` and ``s3:bucket``, not ``run-08:00.pt``."""
    raw = raw.lstrip()
    scheme = _SCHEME.match(raw)
    return "://" in raw or bool(
        scheme
        and (
            scheme[1].lower() in _URL_SCHEMES
            or (raw[scheme.end() :].startswith("/") and not Path(raw).drive)
        )
    )


def validate_checkpoint_writes(
    paths,
    *,
    inputs=(),
    base_dir=None,
    label="training checkpoint",
    include_run_result=False,
):
    """Protect loop state and supplied inputs before creating or replacing files.

    Ordinary existing checkpoint files may be replaced; links/special files may
    not. Checks are snapshots. Callers serialize writers and recheck before saves.
    """
    base = Path.cwd() if base_dir is None else Path(base_dir)
    # Clearing or publishing the shared result requires checking it against
    # inputs and other outputs. Other callers must leave it alone.
    if include_run_result:
        paths = [*paths, RUN_RESULT]
    writes = []
    for path in paths:
        raw = os.fspath(path)
        if not raw.strip() or _is_url(raw):
            raise ValueError(
                f"{label} outputs must be nonempty local filesystem paths, not URLs"
            )
        destination = base / raw
        try:
            info = destination.lstat()
        except FileNotFoundError:
            info = None
        if info is not None:
            validate_output_file(destination, info, label=label)
        writes.append((destination, label))
    protected = [
        (base / name, "loop state")
        for name in LOOP_STATE
        if not (include_run_result and name == RUN_RESULT)
    ]
    protected.extend((base / path, "training input") for path in inputs)
    validate_plan_paths(writes, protected)


def validate_training_checkpoint_writes(
    config, *, config_path=None, step=None, base_dir=None
):
    """Check the shared result, experiment output, curve CSV and step snapshot.

    Protect named local CT trees and their selected arrays, labels (including
    pseudo-labels), masks, catalogues, foundation weights and the active config.
    Remote inputs are not opened. Default loop promotion paths remain managed
    by the promotion code.
    """
    prefix = getattr(config, "checkpoint_out", None)
    paths = [prefix] if prefix else []
    if step is not None or getattr(config, "eval_every_steps", 0) > 0:
        prefix = prefix or "long_model.pt"
        paths.append(f"{prefix}.curve.csv")
        if step is not None:
            paths.append(f"{prefix}.step{step}.pt")
    # Every run writes metrics, even without a checkpoint_out or a curve.
    validate_training_outputs(
        config,
        paths,
        config_path=config_path,
        base_dir=base_dir,
        include_run_result=True,
    )


def validate_training_outputs(
    config,
    paths,
    *,
    config_path=None,
    base_dir=None,
    label="training checkpoint",
    include_run_result=False,
):
    """Protect the same local inputs for checkpoints and experiment reports."""
    base = Path.cwd() if base_dir is None else Path(base_dir).absolute()
    inputs = [config_path] if config_path is not None else []
    uris = list(getattr(config, "uris", None) or []) + [config.val_uri]
    if getattr(config, "use_uamt", False):
        uris += list(config.unlabeled_uris or [])
    for uri in uris:
        local = local_volume_path(uri, base_dir=base, resolve=False)
        if local is not None:
            inputs.extend((local, select_local_zarr_array(local)))
            inputs.extend(
                local.parent / name
                for name in (*VALIDATION_LABEL_FILES, "mask.png", "patches.json")
            )
        if getattr(config, "pseudo_label_dir", None):
            inputs.append(
                training_pseudo_label_path(uri, config.pseudo_label_dir, base_dir=base)
            )
    if getattr(config, "foundation_model_path", None):
        inputs.append(config.foundation_model_path)
    validate_checkpoint_writes(
        paths,
        inputs=inputs,
        base_dir=base,
        label=label,
        include_run_result=include_run_result,
    )
