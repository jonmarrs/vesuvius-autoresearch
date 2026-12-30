"""Promote a kept loop candidate by hand, as the loop's own promotion does, when every gate but the F1 margin passes.

The loop promotes a cycle when train.py's promotion_decision passes: complete validation, the incumbent's protocol and
validation inputs, the prize gates when enforced, AP prevalence lift above 1 + LIFT_MARGIN, and val_f1 above the
incumbent's by F1_NOISE_TOLERANCE (0.01). A promotion then goes: train.py replaces best_model.pt with the cycle's
checkpoint and appends a row to results.tsv and to prize_readiness.tsv; the loop makes the cycle's config config.json,
adds 1 to the tweak family's weight in autoresearch_history.json, and commits config.json, best_model.pt and
autoresearch_history.json, those paths only (`git commit --only`).

This does the same for a candidate the owner promotes in place of the 0.01 margin; --reason says why. The candidate must
pass every other part of the gate and beat the incumbent, and its config must be config.json with the one tweak. With
--apply the loop must be stopped: .loop_paused present (so the watchdog leaves it), no lock holder, no training run in
the checkout, no held incumbent. It holds the checkout lock while applying and refuses if the checked incumbent or
config changed. It installs the captured checkpoint bytes that passed validation. Before changing anything it
refuses staged changes to the three commit paths, validates both log headers and the history weights, then
copies the five files it changes to
local_data/loop_promotions/<stamp>/. Without --apply it checks and changes nothing. Run it from the loop's checkout:

    cd <loop checkout> && python3 <repo>/scripts/promote_loop_candidate.py --candidate <checkpoint> \
        --tweak aug_mode=batchgeneratorsv2 --family features --reason "<why>" [--apply]
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import ExitStack
from dataclasses import asdict
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import loop_control  # noqa: E402
from scripts.training.config import ExperimentConfig  # noqa: E402
from scripts.training.promotion import (  # noqa: E402
    F1_NOISE_TOLERANCE,
    HISTORY_COLUMNS,
    LIFT_MARGIN,
    PRIZE_READINESS_COLUMNS,
    RESULTS_COLUMNS,
    VALIDATION_SAMPLE_PATCHES,
    validation_inputs_fingerprint,
    validation_protocol,
)
from scripts.training.tsv_logs import (  # noqa: E402
    format_row,
    log_opener,
    validate_log,
)
from vesuvius_autoresearch.core.file_modes import replacement_mode  # noqa: E402
from vesuvius_autoresearch.core.prediction_artifacts import (
    validate_output_file,  # noqa: E402
)

# run_autoresearch_loop.PROMOTION_FILES: what a promotion commits
PROMOTION_FILES = ("config.json", "best_model.pt", "autoresearch_history.json")
CHANGED = (*PROMOTION_FILES, "results.tsv", "prize_readiness.tsv")
INCUMBENT, HELD, PAUSED = "best_model.pt", ".best_model.pt.held", ".loop_paused"


def checkpoint(raw: bytes) -> dict:
    """A loop checkpoint read without running pickled code: tensors, plain values and the NumPy scalars it saves."""
    try:
        from numpy._core.multiarray import scalar
    except ImportError:
        from numpy.core.multiarray import scalar  # type: ignore[no-redef]  # NumPy 1.x
    allowed = [scalar, np.dtype, type(np.dtype("float64")), type(np.dtype("float32"))]
    from vesuvius_autoresearch.core.checkpoint_tools import load_checkpoint

    with torch.serialization.safe_globals(allowed):
        return load_checkpoint(io.BytesIO(raw), map_location="cpu", weights_only=True)


def comparison_checks(candidate: dict, incumbent: dict, config: dict, inputs: str) -> list[tuple[str, bool, str]]:  # fmt: skip
    """Shared recorded-score gates for manual and replicate-rule promotion, without the F1 margin."""
    protocol = validation_protocol(config.get("depth_band"))
    diag, inc_diag = (
        candidate.get("validation_diag") or {},
        incumbent.get("validation_diag") or {},
    )
    f1, inc_f1, lift = (
        candidate.get("val_f1"),
        incumbent.get("val_f1"),
        candidate.get("ap_prevalence_lift"),
    )
    finite = all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in (f1, inc_f1))  # fmt: skip
    gates = (
        not config.get("enforce_prize_gates", True)
        or candidate.get("submittable") is True
    )
    requested, scored = diag.get("requested_patches"), diag.get("scored_patches")
    complete = (
        diag.get("complete") is True
        and diag.get("batch_errors") == 0
        and isinstance(requested, int)
        and not isinstance(requested, bool)
        and 0 < requested <= VALIDATION_SAMPLE_PATCHES
        and isinstance(scored, int)
        and not isinstance(scored, bool)
        and scored == requested == inc_diag.get("requested_patches")
    )
    return [
        (
            "protocol",
            candidate.get("val_protocol") == incumbent.get("val_protocol") == protocol
            and diag.get("protocol") == inc_diag.get("protocol") == protocol,
            f"{candidate.get('val_protocol')} (incumbent {incumbent.get('val_protocol')}, loop {protocol})",
        ),
        (
            "validation complete",
            complete,
            f"{diag.get('scored_patches')} of {diag.get('requested_patches')} patches, {diag.get('batch_errors')} batch errors",
        ),
        (
            "validation inputs",
            diag.get("inputs_sha256") == inc_diag.get("inputs_sha256") == inputs,
            f"{str(diag.get('inputs_sha256'))[:16]} (incumbent {str(inc_diag.get('inputs_sha256'))[:16]}, now {inputs[:16]})",
        ),
        ("prize gates", gates, f"submittable {candidate.get('submittable')}"),
        (
            "AP lift",
            isinstance(lift, (int, float))
            and not isinstance(lift, bool)
            and math.isfinite(lift)
            and lift > 1 + LIFT_MARGIN,
            f"{lift} (above {1 + LIFT_MARGIN})",
        ),
        (
            "beats the incumbent",
            finite and f1 > inc_f1,
            f"{f1} against {inc_f1}: {f1 - inc_f1:+.6f}, the loop's margin {F1_NOISE_TOLERANCE}"
            if finite
            else "not finite",
        ),
    ]


def checks(candidate: dict, incumbent: dict, config: dict, attr: str, value, inputs: str) -> list[tuple[str, bool, str]]:  # fmt: skip
    """Shared comparison gates, plus the manual command's one-tweak and architecture requirements."""
    want = {**config, attr: value}
    differ = sorted(
        k
        for k in set(want) | set(candidate["config"])
        if want.get(k) != candidate["config"].get(k)
    )
    a, b = candidate["model_state_dict"], incumbent["model_state_dict"]
    same_model = a.keys() == b.keys() and all(a[k].shape == b[k].shape for k in a)
    return [
        ("tweak", config.get(attr) != value, f"config.json has {attr}={config.get(attr)!r}; the candidate {value!r}"),
        ("config", not differ, "config.json with the tweak" if not differ else f"differs in {differ}"),
        *comparison_checks(candidate, incumbent, config, inputs),
        ("architecture", same_model, f"{len(a)} tensors" + ("" if same_model else ", unlike the incumbent's")),
    ]  # fmt: skip


def history_row(loop: Path, candidate: dict) -> list[str]:
    """The candidate run's history.tsv row (train.py logs every run there in results.tsv's format)."""
    lines = (loop / "history.tsv").read_text().splitlines()
    if tuple(lines[0].split("\t")) != HISTORY_COLUMNS:
        raise SystemExit("history.tsv's header is not train.py's")
    want = [
        f"{candidate[k]:.6f}"
        for k in ("val_bpb", "avg_skel_dist", "avg_centerline_dice")
    ]
    want.append(f"{candidate['avg_cc_diff']:.3f}")
    cfg = json.dumps(candidate["config"])
    found = [r for r in (ln.split("\t") for ln in lines[1:]) if len(r) == len(HISTORY_COLUMNS) and r[-1] == cfg and r[1:5] == want]  # fmt: skip
    if len(found) != 1:
        raise SystemExit(
            f"history.tsv has {len(found)} rows for the candidate's run, not 1"
        )
    return found[0]


def rows(row: list[str], candidate: dict, stamp: str) -> dict[str, list]:
    return {
        "results.tsv": [stamp, *row[1:6], *row[7:]],
        "prize_readiness.tsv": [
            stamp, candidate["submittable"], candidate["window_ok"], f"{candidate['window_mm']:.4f}",
            candidate["villa_metrics_ok"], candidate["config"]["patch_size"], *row[1:6], row[11],
        ],
    }  # fmt: skip


def stopped(loop: Path, *, check_lock: bool = True) -> None:
    if not (loop / PAUSED).exists():
        raise SystemExit(f"{PAUSED} is missing, so the watchdog would restart the loop: stop it with scripts/loop_control.py stop")  # fmt: skip
    pid = loop_control.running_pid(loop) if check_lock else None
    if pid:
        raise SystemExit(f"the loop's lock is held by PID {pid}: stop it first")
    runs = loop_control.unsupervised_runs(loop)
    if runs:
        raise SystemExit(f"training runs are going in this checkout: {runs}")
    # Restart leaves even a dangling hold for the operator to inspect.
    try:
        (loop / HELD).lstat()
    except FileNotFoundError:
        pass
    except OSError as exc:
        raise SystemExit(f"cannot inspect {HELD}: {exc}") from exc
    else:
        raise SystemExit(
            f"{HELD} exists: a run's held incumbent needs the operator's call first"
        )


def _replace(path: Path, write, *, before_replace=None, original=None) -> None:
    """Stage privately, checking the live destination just before rename."""
    with tempfile.TemporaryDirectory(
        dir=path.parent, prefix=".promote-", suffix=".tmp"
    ) as directory:
        tmp = Path(directory) / path.name
        write(tmp)
        with tmp.open("rb") as f:
            os.fchmod(f.fileno(), replacement_mode(path))
            os.fsync(f.fileno())
        if original is not None and not original.matches(path):
            return
        if before_replace is not None:
            before_replace(path, tmp)
        os.replace(tmp, path)


def _log_opener(name, flags):
    try:
        return log_opener(name, flags)
    except FileNotFoundError:
        raise
    except OSError as exc:
        raise SystemExit(f"cannot open promotion log {name}: {exc}") from exc


def _prepare_log(path, stream, columns):
    try:
        info = validate_log(path, stream)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

    header = "\t".join(columns).encode("utf-8")
    start = os.pread(stream.fileno(), len(header) + 1, 0)
    if start not in (header + b"\n", header + b"\r"):
        raise SystemExit(f"{path.name}'s header is not train.py's")
    return info


def _open_log(files, path, columns, missing_ok):
    """Pin the validated log and capture its rollback bytes at preflight."""
    try:
        stream = files.enter_context(open(path, "rb", opener=_log_opener))
    except FileNotFoundError:
        if not missing_ok:
            raise
        return None, None
    before = _prepare_log(path, stream, columns)
    snapshot = _rollback_snapshot(stream, files, path.parent, None)
    return _PromotionLog(stream, snapshot), before


def _unchanged(path, before):
    try:
        entry = path.lstat()
    except FileNotFoundError:
        return before is None
    return (
        before is not None
        and entry.st_nlink == 1
        and entry.st_size == before.st_size
        and os.path.samestat(entry, before)
        # Catch rewrites of an earlier block while we read the rest.
        and entry.st_mtime_ns == before.st_mtime_ns
        and entry.st_ctime_ns == before.st_ctime_ns
    )


class _PromotionFile:
    """Hold the original file open so its inode cannot be reused during promotion."""

    def __init__(self, stream, snapshot=None):
        self.stream = stream
        self.snapshot = snapshot
        self.appended = b""

    def matches(self, path):
        # Compare against the private rollback snapshot without loading another
        # full copy or disturbing the position of the open file.
        fd = self.stream.fileno()
        before = os.fstat(fd)
        offset = 0
        if self.snapshot is not None:
            self.snapshot.seek(0)
            while block := self.snapshot.read(1024 * 1024):
                if os.pread(fd, len(block), offset) != block:
                    return False
                offset += len(block)
        if os.pread(fd, len(self.appended) + 1, offset) != self.appended:
            return False

        return before.st_size == offset + len(self.appended) and _unchanged(
            path, before
        )


class _PromotionLog(_PromotionFile):
    def write(self, path, stream, data):
        if not self.matches(path):
            raise SystemExit(f"{path} changed during promotion")
        # Both streams are unbuffered. A short write owns only the written prefix.
        written = stream.write(data) or 0
        self.appended = data[:written]
        if written != len(data):
            raise OSError(f"short write to {path}")
        os.fsync(stream.fileno())


def _append(path: Path, columns: tuple, values: list, log: _PromotionLog) -> None:
    row = format_row(values).encode("utf-8")
    if log.snapshot is None:
        log.write(path, log.stream, format_row(columns).encode("utf-8") + row)
        return
    with open(path, "a+b", buffering=0, opener=_log_opener) as f:
        if not os.path.sameopenfile(f.fileno(), log.stream.fileno()):
            raise SystemExit(f"{path} changed during promotion")
        _prepare_log(path, f, columns)
        log.write(path, f, row)


def promote_files(
    loop: Path,
    candidate_raw: bytes,
    new_rows: dict,
    stamp: str,
    missing_ok: bool = False,
    *,
    incumbent_raw: bytes | None = None,
) -> Path:
    """Install the checked bytes and append their rows, keeping backups and restoring files on write failure.
    The caller holds the checkout lock. With missing_ok, missing logs start with their schema; malformed logs are refused.
    Pass the already validated incumbent_raw to reuse those bytes for rollback after checking the current file.
    """
    return _promotion(loop, candidate_raw, new_rows, stamp, missing_ok, incumbent_raw)


def _rollback_snapshot(source, files, directory, expected):
    """Keep rollback independent of changes to the operator's backup files."""
    if expected is None:
        snapshot = files.enter_context(
            tempfile.SpooledTemporaryFile(max_size=1024 * 1024, dir=directory)
        )
        shutil.copyfileobj(source, snapshot)
    else:
        # Reuse validated bytes without copying a full checkpoint.
        snapshot = files.enter_context(io.BytesIO(expected))
        while block := source.read(1024 * 1024):
            if snapshot.read(len(block)) != block:
                raise SystemExit(f"{Path(source.name).name} changed after validation")
        if snapshot.read(1):
            raise SystemExit(f"{Path(source.name).name} changed after validation")
    snapshot.seek(0)
    return snapshot


def _backups(loop, kept, files, missing_ok, expected, logs):
    """Save operator backups and return private rollback snapshots."""
    backups = {}
    tracked = {}
    for name in CHANGED:
        path = loop / name
        with ExitStack() as local:
            if name in logs:
                log, before = logs[name]
                if not _unchanged(path, before):
                    raise SystemExit(f"{path} changed after log preflight")
                if log is None:
                    continue
                source, snapshot = log.stream, log.snapshot
                tracked[name] = log
            else:
                try:
                    source = open(path, "rb", opener=log_opener)
                except FileNotFoundError:
                    if not missing_ok or name == INCUMBENT:
                        raise
                    continue
                (files if name in expected else local).enter_context(source)
                validate_output_file(path, os.fstat(source.fileno()), label="promotion")
                snapshot = _rollback_snapshot(source, files, kept, expected.get(name))
                if name in expected:
                    tracked[name] = _PromotionFile(source, snapshot)
            with (kept / name).open("xb") as backup:
                os.fchmod(backup.fileno(), 0o600)
                shutil.copyfileobj(snapshot, backup)
                backup.flush()
                shutil.copystat(source.fileno(), backup.fileno())
            backups[name] = snapshot
    return backups, tracked


def _promotion(
    loop,
    candidate_raw,
    new_rows,
    stamp,
    missing_ok=False,
    incumbent_raw=None,
    *,
    extra_writes=(),
    before_accept=None,
):
    logs = {
        "results.tsv": RESULTS_COLUMNS,
        "prize_readiness.tsv": PRIZE_READINESS_COLUMNS,
    }
    kept = (
        loop / "local_data/loop_promotions" / stamp.replace(" ", "_").replace(":", "-")
    )
    with ExitStack() as files:
        sources = {
            name: _open_log(files, loop / name, columns, missing_ok)
            for name, columns in logs.items()
        }
        kept.mkdir(parents=True)
        expected = {INCUMBENT: incumbent_raw}
        expected.update({name: raw for name, raw, _ in extra_writes})
        backups, tracked = _backups(loop, kept, files, missing_ok, expected, sources)
        # A same-size rewrite can leave both timestamps unchanged. Compare
        # live bytes with the preflight snapshot before publishing the model.
        for name, (log, before) in sources.items():
            path = loop / name
            if not _unchanged(path, before) or (
                log is not None and not log.matches(path)
            ):
                raise SystemExit(f"{path} changed during backup")
        # Keep all operator backups, but restore only attempted writes. Register
        # each before writing because a failed write may already have changed it.
        attempted = set()

        def check_replacement(path, tmp):
            # Pin the staged file before rename. After publication, rollback
            # must compare against our output rather than the original input.
            stream = files.enter_context(tmp.open("rb"))
            raw = candidate_raw if path.name == INCUMBENT else stream.read()
            staged = _PromotionFile(stream, io.BytesIO(raw))
            if path.name == INCUMBENT and not staged.matches(tmp):
                raise SystemExit(f"staged {path.name} changed during promotion")
            if not tracked[path.name].matches(path):
                raise SystemExit(f"{path} changed during promotion")
            tracked[path.name] = staged
            attempted.add(path.name)

        try:
            _replace(
                loop / INCUMBENT,
                lambda tmp: tmp.write_bytes(candidate_raw),
                before_replace=check_replacement,
            )
            for name, columns in logs.items():
                path = loop / name
                values = new_rows[name]
                if name in backups:
                    attempted.add(name)
                else:
                    # A file that appeared since backup belongs to another writer.
                    stream = files.enter_context(
                        open(path, "x+b", buffering=0, opener=_log_opener)
                    )
                    tracked[name] = _PromotionLog(stream)
                _append(path, columns, values, tracked[name])
            for name, _, write in extra_writes:
                _replace(loop / name, write, before_replace=check_replacement)
            # Scan the logs first, then the checkpoint, then the small JSON files.
            for name in (*logs, *expected):
                path = loop / name
                if not tracked[name].matches(path):
                    raise SystemExit(f"{path} changed during promotion")
            if before_accept is not None:
                before_accept()
            return kept
        except BaseException:
            _restore(loop, backups, attempted, tracked)
            raise


def _restore(loop, backups, attempted, tracked):
    """Restore attempted writes in backup order so model and config precede logs."""
    for name, backup in backups.items():
        if name not in attempted:
            continue
        path = loop / name
        if name in tracked and not tracked[name].matches(path):
            continue
        _replace(
            path,
            lambda tmp, f=backup: _copy_backup(f, tmp),
            original=tracked.get(name),
        )
    for name, file in tracked.items():
        path = loop / name
        if name not in backups and file.matches(path):
            path.unlink(missing_ok=True)


def _copy_backup(backup, tmp):
    backup.seek(0)
    with tmp.open("wb") as output:
        shutil.copyfileobj(backup, output)


def apply(
    loop: Path,
    candidate_raw: bytes,
    cfg: ExperimentConfig,
    family: str,
    new_rows: dict,
    stamp: str,
    message: str,
    *,
    incumbent_raw: bytes | None = None,
    config_raw: bytes | None = None,
) -> Path:
    git = ["git", "-C", str(loop)]

    def check_index():
        # --only protects unrelated paths, but add overwrites these index entries.
        result = subprocess.run(
            [
                *git,
                "diff",
                "--cached",
                "--name-only",
                "--no-renames",
                "--",
                *PROMOTION_FILES,
            ],
            stdout=subprocess.PIPE,
            text=True,
        )
        if result.returncode:
            raise SystemExit("cannot check the Git index for staged promotion files")
        if result.stdout:
            names = ", ".join(result.stdout.splitlines())
            raise SystemExit(f"refused: staged changes to {names}")

    check_index()
    if config_raw is None:
        config_raw = (loop / "config.json").read_bytes()
    history_raw = (loop / "autoresearch_history.json").read_bytes()
    counts = json.loads(history_raw)
    counts[family] = counts.get(family, 1) + 1
    if not isinstance(counts[family], (int, float)) or not math.isfinite(
        counts[family]
    ):
        raise SystemExit(f"history weight for {family!r} must be finite")
    kept = _promotion(
        loop,
        candidate_raw,
        new_rows,
        stamp,
        incumbent_raw=incumbent_raw,
        before_accept=check_index,
        extra_writes=(
            ("config.json", config_raw, cfg.save),
            (
                "autoresearch_history.json",
                history_raw,
                lambda tmp: tmp.write_text(json.dumps(counts, indent=4)),
            ),
        ),
    )
    done = subprocess.run([*git, "add", "--", *PROMOTION_FILES])
    if done.returncode == 0:
        done = subprocess.run(
            [*git, "commit", "--only", "-m", message, "--", *PROMOTION_FILES]
        )
        if done.returncode != 0:
            subprocess.run([*git, "reset", "-q", "--", *PROMOTION_FILES])
    if done.returncode != 0:
        raise SystemExit(
            f"promoted on disk but not committed; the old files are in {kept}"
        )
    return kept


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--candidate", required=True, type=Path)
    ap.add_argument(
        "--tweak",
        required=True,
        help="attr=value, the candidate's one change to config.json",
    )
    ap.add_argument(
        "--family", required=True, help="the tweak's family in the loop's templates"
    )
    ap.add_argument(
        "--reason",
        required=True,
        help="why it is promoted in place of the loop's margin",
    )
    ap.add_argument(
        "--trailer",
        action="append",
        default=[],
        help="a line to end the commit message with",
    )
    ap.add_argument("--stamp", default=None, help="the rows' timestamp (default now)")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)
    loop = Path.cwd()
    attr, sep, raw_value = args.tweak.partition("=")
    config_raw = (loop / "config.json").read_bytes()
    config = json.loads(config_raw)
    if not sep or attr not in config:
        raise SystemExit(f"--tweak names no config.json field: {args.tweak}")
    try:
        value = json.loads(raw_value)
    except ValueError:
        value = raw_value
    raw = args.candidate.read_bytes()
    incumbent_raw = (loop / INCUMBENT).read_bytes()
    candidate, incumbent = checkpoint(raw), checkpoint(incumbent_raw)
    inputs = validation_inputs_fingerprint(config["val_uri"], config.get("depth_band"))
    results = checks(candidate, incumbent, config, attr, value, inputs)
    for name, ok, detail in results:
        print(f"{'ok  ' if ok else 'FAIL'} {name}: {detail}")
    failed = [name for name, ok, _ in results if not ok]
    if failed:
        raise SystemExit(f"refused: {', '.join(failed)}")
    cfg = ExperimentConfig.load(str(loop / "config.json"))
    setattr(cfg, attr, value)
    if asdict(cfg) != candidate["config"]:
        raise SystemExit(
            "config.json, loaded and tweaked as the loop does, is not the candidate's config"
        )
    stamp = args.stamp or dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    new_rows = rows(history_row(loop, candidate), candidate, stamp)
    sha = hashlib.sha256(raw).hexdigest()
    message = (
        f"MANUAL PROMOTION: {attr}_{raw_value} improved model to val_f1 {candidate['val_f1']}\n\n"
        f"{args.reason}\n\nCandidate: {args.candidate} (sha256 {sha})."
        + ("\n\n" + "\n".join(args.trailer) if args.trailer else "")
    )
    print("all checks pass")
    print(f"would append to results.tsv: {new_rows['results.tsv'][:6]} ...")
    print(f"would commit {', '.join(PROMOTION_FILES)}:\n{message}")
    if not args.apply:
        print("dry run: nothing changed")
        return 0
    stopped(loop)
    try:
        lock = loop_control.acquire_lock(loop / "autoresearch.lock")
    except BlockingIOError:
        raise SystemExit(
            "the checkout lock was acquired by another process; retry after stopping it"
        ) from None
    with lock:
        # running_pid would name this process now, so only repeat the other
        # stopped-state checks.
        stopped(loop, check_lock=False)
        for name, expected in (("config.json", config_raw), (INCUMBENT, incumbent_raw)):
            if (loop / name).read_bytes() != expected:
                raise SystemExit(f"{name} changed after validation; retry the checks")
        if (
            validation_inputs_fingerprint(config["val_uri"], config.get("depth_band"))
            != inputs
        ):
            raise SystemExit(
                "validation inputs changed after validation; retry the checks"
            )
        kept = apply(
            loop,
            raw,
            cfg,
            args.family,
            new_rows,
            stamp,
            message,
            incumbent_raw=incumbent_raw,
            config_raw=config_raw,
        )
    print(f"promoted; the old files are in {kept}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
