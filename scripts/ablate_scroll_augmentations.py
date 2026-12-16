#!/usr/bin/env python3
"""Phase 3 of ScrollPrize/villa #201 work: controlled short-train ablation
of the scroll-specific augmentations defined in scroll_augmentations.py.

Each (condition, seed) is a separate train.py subprocess that warm-starts
from the current best_model.pt. Configs differ only in which single scroll
augmentation is forced on (probability=1.0); all other scroll-aug
probabilities are forced off. Each run's val_f1 and AP lift (what the loop
selects on), its val_bpb and topology metrics, and how much of the model it
warm-started go into a CSV; the per-condition summary table is of val_bpb.

Six conditions:
    baseline, decohesion, warping, squeeze, z_dropout, intensity_drift

The harness:
  - runs each cell as an experiment run (checkpoint_out), so no run writes
    the loop's files (best_model.pt, last_model.pt, history.tsv,
    results.tsv, prize_readiness.tsv) and every run starts from the same
    incumbent. It used to promote into best_model.pt and copy a backup
    back, leaving its rows in the loop's logs and, at the end, putting back
    a backup over any promotion the loop had made meanwhile.
  - uses a fresh directory under reports/ablation_logs for each cell's
    temporary config and checkpoints. Periodic learning curves stay in
    that directory after cleanup.
  - checks the CSV, planned logs and run_result.json against other loop
    files and training inputs before launching cells. Repeated conditions
    get a _repeatN suffix in both their log names and CSV run IDs.
  - holds this checkout's lock (autoresearch.lock) for the whole ablation,
    as the noise probe does, so it refuses to start beside the loop and the
    watchdog cannot start the loop under it; both write and read
    run_result.json here. ./stop.sh stops it, and its cell, between runs or
    mid-run. A stop saves the rows recorded so far and leaves the CSV
    untouched if there are none. Nor does it start beside a training run
    no loop supervises (a killed loop's or ablation's, or one started by
    hand), which shares the GPU and can write run_result.json
  - clears run_result.json before each run and checks a fresh cell ID
    before reporting metrics, even for repeated conditions and seeds
  - runs each cell in its own process group, so a timeout or a stop ends
    the trainer itself, not just its `uv run` launcher
  - never modifies train.py: each cell runs scripts/train_with_new_augs.py,
    which seeds and calls train.train

Usage:
    # Quick smoke (one seed per condition, very short budget)
    uv run python scripts/ablate_scroll_augmentations.py --budget 60 --seeds 1

    # Real ablation (3 seeds, 5-minute budget per run; ~100 min total)
    uv run python scripts/ablate_scroll_augmentations.py --budget 300 --seeds 3

    # Custom output path
    uv run python scripts/ablate_scroll_augmentations.py --out reports/ablation_v1.csv

Prerequisites:
  - best_model.pt present in cwd
  - the loop stopped (./stop.sh); the harness refuses to start otherwise.
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import ExitStack, contextmanager
from copy import copy
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.loop_control import (  # noqa: E402
    acquire_lock,
    running_pid,
    unsupervised_runs_refusal,
)
from scripts.process_supervisor import (  # noqa: E402
    ProcessSupervisor,
    stops_interrupt,
)
from scripts.training.checkpoint_paths import (  # noqa: E402
    RUN_RESULT,
    read_run_result,
    validate_training_outputs,
)
from scripts.training.train import ExperimentConfig  # noqa: E402
from vesuvius_autoresearch.core.file_modes import current_umask  # noqa: E402
from vesuvius_autoresearch.core.new_artifacts import staged_file  # noqa: E402
from vesuvius_autoresearch.core.prediction_artifacts import (  # noqa: E402
    validate_output_file,
)

AUGS = [
    "decohesion",
    "warping",
    "squeeze",
    "z_dropout",
    "intensity_drift",
    "sheet_compression",
    "thick_slice",
    "rician_noise",
    "blank_rectangles",
]
CONDITIONS = ["baseline"] + AUGS


def _build_condition_config(
    base_config: ExperimentConfig, condition: str, budget: int, checkpoint_out: str
) -> ExperimentConfig:
    """Copy the validated config, force exactly one scroll aug on (or none for baseline).
    checkpoint_out makes the run an experiment run: it leaves the loop's
    files alone (train.save_cycle_checkpoints)."""
    cfg = copy(base_config)
    cfg.checkpoint_out = checkpoint_out
    for a in AUGS:
        setattr(cfg, f"aug_scroll_{a}_p", 0.0)
    if condition != "baseline":
        setattr(cfg, f"aug_scroll_{condition}_p", 1.0)
    cfg.time_budget = budget
    cfg.pinned = False
    cfg.enforce_prize_gates = False  # never block on prize gates during ablation
    return cfg


@contextmanager
def _cell_files(log_dir: Path, run_id: str):
    """Keep configs and checkpoints private, then expose only a retained curve."""
    cell = Path(tempfile.mkdtemp(dir=log_dir, prefix=f"{run_id}_"))
    checkpoint = cell / f"{run_id}.pt"
    # Keep the config_temp prefix for orphan detection in loop_control.
    cfg_path = cell / f"config_temp_ablation_{run_id}.json"
    try:
        yield cfg_path, checkpoint
    finally:
        try:
            cfg_path.unlink(missing_ok=True)
            checkpoint.unlink(missing_ok=True)
            for step in cell.glob(f"{checkpoint.name}.step*.pt"):
                step.unlink()
            remaining = list(cell.iterdir())
            if not remaining:
                cell.rmdir()
            elif remaining == [cell / f"{checkpoint.name}.curve.csv"]:
                cell.chmod(0o777 & ~current_umask())
        except OSError as exc:
            print(f"warning: incomplete cleanup in {cell}: {exc}", file=sys.stderr)


class _ReportOpenError(Exception):
    """The harness could not safely open a log, result or summary."""


@contextmanager
def _open_report(path, *, newline=None):
    """Check the opened file before truncating it, even after path preflight."""

    def opener(name, flags):
        # A late FIFO must not block waiting for a reader. O_NOFOLLOW
        # rejects a final symlink even if its target is an ordinary file.
        flags = (flags & ~os.O_TRUNC) | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY
        return os.open(name, flags, 0o666)

    with ExitStack() as stack:
        try:
            stream = stack.enter_context(
                open(path, "w", opener=opener, newline=newline)
            )
            validate_output_file(path, os.fstat(stream.fileno()), label="ablation")
            stream.truncate(0)
        except (OSError, ValueError) as exc:
            raise _ReportOpenError(
                f"cannot open ablation report {path}: {exc}"
            ) from exc
        yield stream


def _run_one(
    cfg_path: str,
    seed: int,
    budget: int,
    log_path: str,
    supervisor: ProcessSupervisor,
) -> dict:
    """Run one short-train subprocess. Returns its status and elapsed time,
    with run_result.json's metrics and warm-start record when it wrote one.

    The supervisor starts it in a new session and ends the whole group on a
    timeout or a stop: killing only `uv run` left the trainer running, on the
    GPU and writing run_result.json during later cells."""
    t0 = time.perf_counter()
    # A condition and seed can recur within a sweep or on a later launch.
    cell_id = uuid.uuid4().hex
    cmd = [
        "uv",
        "run",
        "python",
        "-u",
        "scripts/train_with_new_augs.py",
        "--config",
        cfg_path,
        "--seed",
        str(seed),
        "--cell-id",
        cell_id,
    ]
    timeout_s = budget + 240  # +4 min for imports / validation / IO
    with _open_report(log_path) as logf:
        try:
            supervisor.run(
                cmd,
                check=True,
                stdout=logf,
                stderr=subprocess.STDOUT,
                timeout=timeout_s,
            )
        except subprocess.TimeoutExpired:
            return {"status": "TIMEOUT", "elapsed_s": time.perf_counter() - t0}
        except subprocess.CalledProcessError as exc:
            return {
                "status": "FAILED",
                "elapsed_s": time.perf_counter() - t0,
                "rc": exc.returncode,
            }
    elapsed = time.perf_counter() - t0

    result_path = PROJECT_ROOT / RUN_RESULT
    try:
        validate_output_file(result_path, label="ablation result")
        res = read_run_result(result_path, label="ablation result")
    except FileNotFoundError:
        return {"status": "NO_RESULT", "elapsed_s": elapsed}
    except (OSError, ValueError) as exc:
        raise _ReportOpenError(f"unsafe ablation result: {exc}") from exc

    if not isinstance(res, dict) or res.get("ablation_cell_id") != cell_id:
        raise _ReportOpenError(
            f"{result_path} does not match the current ablation cell ({log_path})"
        )

    warm = res.get("warm_start")
    warm = warm if isinstance(warm, dict) else {}
    return {
        "status": "OK",
        "elapsed_s": elapsed,
        # The loop has selected on val_f1, gated by the AP lift, since
        # 2026-07-11 (train.promotion_decision). The threshold and ROC AUC
        # are reported beside them, and val_bpb and the topology metrics are
        # reported only. Written before then, this harness recorded none of
        # the first four.
        "val_f1": res.get("val_f1"),
        "val_f1_threshold": res.get("val_f1_threshold"),
        "ap_prevalence_lift": res.get("ap_prevalence_lift"),
        "roc_auc": res.get("roc_auc"),
        # Every cell is meant to fine-tune the same incumbent (train.warm_start).
        "warm_start_loaded": warm.get("loaded"),
        "warm_start_tensors": warm.get("model_tensors"),
        "warm_start_reason": warm.get("reason"),
        "val_bpb": res.get("val_bpb"),
        "train_loss": res.get("train_loss"),
        "avg_skel_dist": res.get("avg_skel_dist"),
        "avg_centerline_dice": res.get("avg_centerline_dice"),
        "avg_cc_diff": res.get("avg_cc_diff"),
        "is_success": res.get("is_success", False),
    }


def _fmt(value) -> str:
    """A metric for the per-cell line: n/a when the run recorded none."""
    if isinstance(value, float) and not math.isnan(value):
        return f"{value:.6f}"
    return "n/a"


def _cell_line(result: dict) -> str:
    """The line printed after each cell, with a warning when the cell did not
    start wholly from the incumbent, which the comparison across conditions
    assumes."""
    line = (
        f"  status={result['status']}  val_f1={_fmt(result.get('val_f1'))}  "
        f"val_bpb={_fmt(result.get('val_bpb'))}  elapsed={result['elapsed_s']:.0f}s"
    )
    loaded, tensors = result.get("warm_start_loaded"), result.get("warm_start_tensors")
    # type, not isinstance: a bool is an int.
    if type(loaded) is int and type(tensors) is int and loaded < tensors:
        line += (
            f"\n  warning: {loaded} of the model's {tensors} tensors from best_model.pt"
        )
        if result.get("warm_start_reason"):
            line += f" ({result['warm_start_reason']})"
    return line


def _summarize(rows: list[dict]) -> dict[str, dict]:
    """Aggregate per-condition: count, mean, stdev, min/max val_bpb."""
    by_condition: dict[str, list[float]] = {}
    for r in rows:
        if r["status"] != "OK" or r.get("val_bpb") is None:
            continue
        by_condition.setdefault(r["condition"], []).append(r["val_bpb"])

    out = {}
    for cond, vals in by_condition.items():
        out[cond] = {
            "n": len(vals),
            "mean": statistics.mean(vals),
            "stdev": statistics.stdev(vals) if len(vals) >= 2 else float("nan"),
            "min": min(vals),
            "max": max(vals),
        }
    return out


def _plan_cells(chosen, seeds, log_dir):
    repeats = {}
    for condition in chosen:
        count = repeats.get(condition, 0) + 1
        repeats[condition] = count
        suffix = "" if count == 1 else f"_repeat{count}"
        for seed in range(seeds):
            yield condition, seed, log_dir / f"{condition}_seed{seed}{suffix}.log"


def _outputs_safe(config, config_path, paths):
    try:
        validate_training_outputs(
            config,
            paths,
            config_path=config_path,
            label="ablation",
            include_run_result=True,
        )
    except (OSError, ValueError) as exc:
        print(f"error: unsafe ablation output: {exc}", file=sys.stderr)
        return False
    return True


def _run_cells(args, base_config, cells):
    supervisor = ProcessSupervisor()
    rows: list[dict] = []
    try:
        # SIGTERM (./stop.sh) and SIGHUP (a closed terminal) end the current
        # cell as Ctrl-C does; by default they ended the harness at once,
        # releasing the lock with its cell still training.
        with stops_interrupt():
            for cond, seed, log_path in cells:
                run_id = log_path.stem
                if not _outputs_safe(base_config, args.config, [log_path]):
                    return None
                print(f"\n--- {run_id} ---")

                # A run that writes no result must not read the previous one's.
                (PROJECT_ROOT / RUN_RESULT).unlink(missing_ok=True)

                with _cell_files(log_path.parent, run_id) as (cfg_path, checkpoint):
                    cfg = _build_condition_config(
                        base_config, cond, args.budget, str(checkpoint)
                    )
                    cfg.save(cfg_path)
                    result = _run_one(
                        str(cfg_path), seed, args.budget, str(log_path), supervisor
                    )
                result["condition"] = cond
                result["seed"] = seed
                result["run_id"] = run_id
                rows.append(result)

                print(_cell_line(result))
    except KeyboardInterrupt:
        print(f"\n# stopped after {len(rows)} of {len(cells)} runs", file=sys.stderr)
    finally:
        supervisor.stop()
    return rows


def _write_csv(out_path, rows):
    fieldnames = [
        "run_id",
        "condition",
        "seed",
        "status",
        "val_f1",
        "val_f1_threshold",
        "ap_prevalence_lift",
        "roc_auc",
        "warm_start_loaded",
        "warm_start_tensors",
        "warm_start_reason",
        "val_bpb",
        "train_loss",
        "avg_skel_dist",
        "avg_centerline_dice",
        "avg_cc_diff",
        "is_success",
        "elapsed_s",
    ]
    # Close and flush the complete summary before replacing the previous one.
    with staged_file(out_path) as temporary:
        with _open_report(temporary, newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

        # Recheck after serialization. Rename alone would replace links and
        # read-only reports when the parent directory is writable.
        try:
            info = os.lstat(out_path)
        except FileNotFoundError:
            pass
        else:
            validate_output_file(out_path, info, label="ablation")
            if not os.access(out_path, os.W_OK):
                raise PermissionError(f"read-only summary: {out_path}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "--budget",
        type=int,
        default=300,
        help="Per-run time budget in seconds (default 300).",
    )
    p.add_argument(
        "--seeds",
        type=int,
        default=3,
        help="Number of seeds per condition (default 3).",
    )
    p.add_argument(
        "--config",
        default="config.json",
        help="Base config to derive each ablation cell from.",
    )
    p.add_argument(
        "--out",
        default=None,
        help="Output CSV path (default reports/ablation_<timestamp>.csv).",
    )
    p.add_argument(
        "--conditions",
        nargs="*",
        default=None,
        help="Limit to these conditions (e.g. --conditions baseline decohesion).",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the plan and exit without running anything.",
    )
    args = p.parse_args()
    if args.seeds <= 0 or args.budget <= 0:
        p.error("--seeds and --budget must be positive")

    os.chdir(PROJECT_ROOT)  # so relative paths work the same as run_autoresearch_loop

    chosen = args.conditions if args.conditions else CONDITIONS
    invalid = [c for c in chosen if c not in CONDITIONS]
    if invalid:
        print(f"error: unknown conditions: {invalid}", file=sys.stderr)
        return 2

    if not Path("best_model.pt").exists():
        print("error: best_model.pt not found", file=sys.stderr)
        return 1
    try:
        pid = running_pid(PROJECT_ROOT)
        holder = f"PID {pid}" if pid else None
    except (OSError, RuntimeError) as exc:
        holder = f"unidentified: {exc}"
    if holder:
        print(
            f"error: autoresearch work ({holder}) runs in this checkout; "
            "stop it first (./stop.sh): the loop and these runs share "
            "run_result.json and best_model.pt",
            file=sys.stderr,
        )
        return 1

    out_path = args.out or f"reports/ablation_{time.strftime('%Y-%m-%d_%H-%M-%S')}.csv"
    log_dir = Path("reports/ablation_logs")

    total_runs = len(chosen) * args.seeds
    eta_s = total_runs * (args.budget + 60)
    print(f"# conditions: {chosen}")
    print(f"# seeds: {args.seeds}, budget: {args.budget}s")
    print(f"# total runs: {total_runs}, rough wall-clock ETA: {eta_s / 60:.0f} min")
    print(f"# csv:  {out_path}")
    print(f"# logs: {log_dir}/")

    if args.dry_run:
        print("# --dry-run: not executing")
        return 0

    base_config = ExperimentConfig.load(args.config)
    cells = list(_plan_cells(chosen, args.seeds, log_dir))
    outputs = [out_path, *(path for _, _, path in cells)]
    if not _outputs_safe(base_config, args.config, outputs):
        return 1

    # Held until the end: the watchdog restarts a loop that is down but not
    # paused, and start.sh refuses while the lock is held. loop_control knows
    # this script, so ./stop.sh can stop it (SIGTERM ends the current cell).
    try:
        lock = acquire_lock(str(PROJECT_ROOT / "autoresearch.lock"))
    except BlockingIOError:
        print(
            "error: autoresearch work took this checkout's lock; stop it first "
            "(./stop.sh)",
            file=sys.stderr,
        )
        return 1
    # A cell's result is read from run_result.json here, and its time budget
    # assumes the GPU to itself.
    refusal = unsupervised_runs_refusal(PROJECT_ROOT)
    if refusal:
        lock.close()
        print(f"error: not starting: {refusal}", file=sys.stderr)
        return 1
    with lock:
        t_start = time.perf_counter()
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        log_dir.mkdir(parents=True, exist_ok=True)
        try:
            rows = _run_cells(args, base_config, cells)
        except _ReportOpenError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1

        if rows is None:
            return 1
        if not rows:
            print("# no runs recorded, leaving CSV untouched", file=sys.stderr)
            return 0

        # A long run can outlive the initial snapshot of the output paths.
        if not _outputs_safe(base_config, args.config, outputs):
            return 1
        try:
            _write_csv(out_path, rows)
        except (OSError, ValueError, csv.Error, _ReportOpenError) as exc:
            print(
                f"error: cannot publish ablation summary {out_path}: {exc}",
                file=sys.stderr,
            )
            return 1

    total_elapsed = time.perf_counter() - t_start
    print(
        f"\n# wrote {out_path}  ({len(rows)} rows, {total_elapsed / 60:.1f} min total)"
    )

    # Per-condition summary
    summary = _summarize(rows)
    if summary:
        # Sort by mean val_bpb (lower = better)
        ranked = sorted(summary.items(), key=lambda kv: kv[1]["mean"])
        print(
            f"\n{'condition':<20s} {'n':>3s} {'mean':>10s} {'stdev':>10s} {'min':>10s} {'max':>10s}"
        )
        print("-" * 64)
        for cond, s in ranked:
            print(
                f"{cond:<20s} {s['n']:>3d} {s['mean']:>10.6f} {s['stdev']:>10.6f} {s['min']:>10.6f} {s['max']:>10.6f}"
            )

        baseline_mean = summary.get("baseline", {}).get("mean")
        if baseline_mean is not None:
            print(f"\nbaseline mean: {baseline_mean:.6f}")
            print("delta vs baseline (negative = augmentation helps):")
            for cond, s in ranked:
                if cond == "baseline":
                    continue
                delta = s["mean"] - baseline_mean
                print(f"  {cond:<20s} {delta:+.6f}")
    else:
        print("no successful runs to summarize")

    return 0


if __name__ == "__main__":
    sys.exit(main())
