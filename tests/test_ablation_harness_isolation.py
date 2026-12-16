"""scripts/ablate_scroll_augmentations.py runs its cells as experiment runs.

It used to train each cell as a loop cycle in the main checkout: a run could
promote into best_model.pt and append to the loop's logs, and the harness
copied a backup of best_model.pt back afterwards, over any promotion the loop
had made meanwhile. See docs/DESIGN_ARCHITECTURE_REVIEW_2026-10-15_OPERATOR_SCRIPTS.md.
"""

import ast
import csv
import inspect
import json
import os
import signal
import stat
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

import scripts.ablate_scroll_augmentations as ablation
from scripts.process_supervisor import ProcessSupervisor
from scripts.training import train
from scripts.training.config import ExperimentConfig

REPO = Path(__file__).resolve().parents[1]
ENV = {**os.environ, "PYTHONPATH": str(REPO)}


def _project(tmp_path, monkeypatch):
    # main() chdirs to PROJECT_ROOT; monkeypatch puts the cwd back afterwards.
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ablation, "PROJECT_ROOT", tmp_path)
    ExperimentConfig().save(tmp_path / "config.json")
    (tmp_path / "best_model.pt").write_bytes(b"incumbent")
    (tmp_path / "run_result.json").write_text(json.dumps({"val_bpb": 9.0}))
    argv = ["ablate", "--seeds", "1", "--conditions", "baseline", "squeeze"]
    argv += ["--out", str(tmp_path / "ablation.csv")]
    monkeypatch.setattr(sys, "argv", argv)


def _lock_is_free(repo):
    """What the loop's start does: take the checkout's lock (in another process;
    POSIX record locks do not exclude their own process)."""
    return (
        subprocess.run(
            [
                sys.executable,
                "-c",
                "from scripts.loop_control import acquire_lock; "
                "acquire_lock('autoresearch.lock')",
            ],
            cwd=repo,
            env=ENV,
            capture_output=True,
        ).returncode
        == 0
    )


def _alive(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().split()[2] not in "ZX"
    except FileNotFoundError:
        return False


def test_the_ablation_leaves_the_loops_files_alone(tmp_path, monkeypatch):
    _project(tmp_path, monkeypatch)
    seen = []

    def run(cfg_path, seed, budget, log_path, supervisor):
        cfg = ExperimentConfig.load(cfg_path)
        result = tmp_path / "run_result.json"
        seen.append((cfg.checkpoint_out, result.exists(), _lock_is_free(tmp_path)))
        # train.py's writes: its checkpoint (and step checkpoints with
        # eval_every_steps), and a result the next cell must not read.
        Path(cfg.checkpoint_out).write_bytes(b"candidate")
        Path(f"{cfg.checkpoint_out}.step100.pt").write_bytes(b"step")
        result.write_text(json.dumps({"val_bpb": 0.5}))
        return {"status": "OK", "elapsed_s": 1.0, "val_bpb": 0.5}

    monkeypatch.setattr(ablation, "_run_one", run)
    assert ablation.main() == 0
    assert len(seen) == 2
    # Each run is an experiment run, starts without the previous result, and
    # holds the checkout's lock, so the watchdog cannot start the loop.
    for out, stale, free in seen:
        assert out and out.endswith(".pt")
        assert not stale
        assert not free
    assert _lock_is_free(tmp_path)  # released at the end
    assert (tmp_path / "best_model.pt").read_bytes() == b"incumbent"
    assert not list(tmp_path.glob("best_model.pt.*"))  # no backup any more
    assert not list((tmp_path / "reports" / "ablation_logs").iterdir())
    assert not list(tmp_path.glob("config_temp_ablation_*"))


@pytest.mark.parametrize(
    "holder,message",
    [("run_autoresearch_loop.py", "(PID {pid}) runs"), ("other.py", "(unidentified:")],
)
def test_the_ablation_will_not_run_beside_other_work(
    tmp_path, monkeypatch, capsys, holder, message
):
    _project(tmp_path, monkeypatch)
    monkeypatch.setattr(
        ablation, "_run_one", lambda *a: (_ for _ in ()).throw(AssertionError("ran"))
    )
    (tmp_path / holder).write_text(
        "import time\n"
        "from scripts.loop_control import acquire_lock\n"
        "lock = acquire_lock('autoresearch.lock')\n"
        "print('ready', flush=True)\n"
        "while True: time.sleep(.1)\n"
    )
    work = subprocess.Popen(
        [sys.executable, "-u", holder],
        cwd=tmp_path,
        env=ENV,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert work.stdout is not None and work.stdout.readline() == "ready\n"
        assert ablation.main() == 1
    finally:
        work.kill()
        work.wait()
    err = capsys.readouterr().err
    assert message.format(pid=work.pid) in err
    assert "stop it first (./stop.sh)" in err


@pytest.mark.skipif(not Path("/proc/self/cwd").exists(), reason="reads /proc")
def test_the_ablation_will_not_run_beside_a_run_no_loop_supervises(
    tmp_path, monkeypatch, capsys, orphaned_run
):
    """A loop killed without its handler leaves its run training here. A cell
    beside it shared the GPU, so trained fewer steps in its budget, and its
    result was read from the run_result.json both write."""
    _project(tmp_path, monkeypatch)
    monkeypatch.setattr(
        ablation, "_run_one", lambda *a: (_ for _ in ()).throw(AssertionError("ran"))
    )
    run = orphaned_run(tmp_path)
    assert ablation.main() == 1
    err = capsys.readouterr().err
    assert "not starting: a training run no loop supervises" in err
    assert f"PID {run.pid} (started by a loop or ablation" in err
    assert "./stop.sh stops the runs a loop or ablation started" in err
    assert _lock_is_free(tmp_path)
    assert run.poll() is None  # named, not stopped
    assert json.loads((tmp_path / "run_result.json").read_text()) == {"val_bpb": 9.0}
    assert not (tmp_path / "ablation.csv").exists()


@pytest.mark.parametrize("existing", [False, True])
def test_stop_before_first_result_leaves_summary_untouched(
    tmp_path, monkeypatch, capsys, existing
):
    _project(tmp_path, monkeypatch)
    summary = tmp_path / "ablation.csv"
    if existing:
        summary.write_bytes(b"previous experiment")

    def stop(*args, **kwargs):
        signal.raise_signal(signal.SIGTERM)

    monkeypatch.setattr(ProcessSupervisor, "run", stop)
    assert ablation.main() == 0
    if existing:
        assert summary.read_bytes() == b"previous experiment"
    else:
        assert not summary.exists()
    captured = capsys.readouterr()
    assert "stopped after 0 of 2 runs" in captured.err
    assert "leaving CSV untouched" in captured.err
    assert "# wrote" not in captured.out
    assert _lock_is_free(tmp_path)


def test_a_stop_ends_the_ablation_between_its_cells(tmp_path, monkeypatch, capsys):
    """./stop.sh sends SIGTERM to the lock's PID: the cell in flight ends, the
    lock is released, and the runs so far are written."""
    _project(tmp_path, monkeypatch)
    calls = []

    def run(cfg_path, seed, budget, log_path, supervisor):
        calls.append(cfg_path)
        if len(calls) == 2:
            os.kill(os.getpid(), signal.SIGTERM)
        return {"status": "OK", "elapsed_s": 1.0, "val_bpb": 0.5}

    monkeypatch.setattr(ablation, "_run_one", run)
    before = signal.getsignal(signal.SIGTERM)
    assert ablation.main() == 0
    assert signal.getsignal(signal.SIGTERM) is before
    assert len(calls) == 2
    assert all(not Path(path).parent.exists() for path in calls)
    assert "stopped after 1 of 2 runs" in capsys.readouterr().err
    with open(tmp_path / "ablation.csv") as f:
        assert [row["run_id"] for row in csv.DictReader(f)] == ["baseline_seed0"]
    assert _lock_is_free(tmp_path)
    assert not list(tmp_path.glob("config_temp_ablation_*"))


def test_a_timed_out_cell_ends_its_trainer_too(tmp_path, monkeypatch):
    """subprocess.run's timeout killed only `uv run`; the trainer it launched
    kept the GPU and wrote run_result.json during later cells."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    trainer_pid = tmp_path / "trainer.pid"
    uv = bin_dir / "uv"
    uv.write_text(f"#!/bin/sh\nsleep 600 &\necho $! > {trainer_pid}\nwait\n")
    uv.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    log = tmp_path / "cell.log"
    # The harness allows budget + 240 s; a budget of -238 times out in 2 s.
    result = ablation._run_one("cfg.json", 0, -238, str(log), ProcessSupervisor())
    assert result["status"] == "TIMEOUT"
    pid = int(trainer_pid.read_text())
    deadline = time.monotonic() + 5
    while _alive(pid) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not _alive(pid)


def test_train_writes_the_loops_logs_only_outside_an_experiment_run():
    """history.tsv, results.tsv and prize_readiness.tsv are the loop's; an
    experiment run (checkpoint_out) writes none of them. Checked on train()'s
    source, as no test runs train() to its end."""
    tree = ast.parse(textwrap.dedent(inspect.getsource(train.train)))
    parents = {
        child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)
    }
    writes = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and getattr(node.func, "id", None) == "append_tsv_row"
    ]
    assert len(writes) == 3
    for write in writes:
        guards, node = [], write
        while node in parents:
            node = parents[node]
            if isinstance(node, ast.If):
                guards.append(ast.unparse(node.test))
        assert "not getattr(config, 'checkpoint_out', None)" in guards or (
            "promoted" in guards
        ), ast.unparse(write)[:60]
    (promoted,) = [
        ast.unparse(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and [ast.unparse(t) for t in node.targets] == ["promoted"]
    ]
    assert promoted == "is_improvement and (not ckpt_out)"


def _cell_result(cmd, metrics):
    return json.dumps({"ablation_cell_id": cmd[cmd.index("--cell-id") + 1], **metrics})


def test_a_cell_records_what_the_loop_selects_on(tmp_path, monkeypatch, capsys):
    """The harness predates selection on val_f1 (2026-07-11) and recorded only
    val_bpb and topology, which the loop reports but no longer decides on; nor
    whether the cell warm-started from the incumbent as each is meant to."""
    _project(tmp_path, monkeypatch)
    result = {
        "val_f1": 0.27,
        "val_f1_threshold": 0.4,
        "ap_prevalence_lift": 1.6,
        "roc_auc": 0.81,
        "val_bpb": 0.26,
        "warm_start": {"loaded": 280, "model_tensors": 288, "reason": None},
        "is_success": False,
    }

    class Supervisor:
        def run(self, cmd, **kwargs):
            (tmp_path / "run_result.json").write_text(_cell_result(cmd, result))

    got = ablation._run_one("cfg.json", 0, 60, str(tmp_path / "cell.log"), Supervisor())
    recorded = {
        "val_f1": 0.27,
        "val_f1_threshold": 0.4,
        "ap_prevalence_lift": 1.6,
        "roc_auc": 0.81,
        "warm_start_loaded": 280,
        "warm_start_tensors": 288,
        "warm_start_reason": None,
    }
    assert got["status"] == "OK"
    assert {k: got[k] for k in recorded} == recorded

    monkeypatch.setattr(ablation, "_run_one", lambda *a: dict(got))
    assert ablation.main() == 0
    with open(tmp_path / "ablation.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    assert [r["condition"] for r in rows] == ["baseline", "squeeze"]
    for row in rows:
        assert {k: row[k] for k in recorded} == {
            k: "" if v is None else str(v) for k, v in recorded.items()
        }
    out = capsys.readouterr().out
    assert out.count("val_f1=0.270000  val_bpb=0.260000") == 2
    assert out.count("warning: 280 of the model's 288 tensors from best_model.pt") == 2


@pytest.mark.parametrize(
    ("record", "warning"),
    [
        ({"loaded": 288, "model_tensors": 288, "reason": None}, None),
        (
            {"loaded": 0, "model_tensors": 288, "reason": "no best_model.pt"},
            "warning: 0 of the model's 288 tensors from best_model.pt "
            "(no best_model.pt)",
        ),
        ({"loaded": True, "model_tensors": 288, "reason": None}, None),
    ],
)
def test_a_cell_that_did_not_start_from_the_incumbent_is_flagged(record, warning):
    """Every cell is meant to fine-tune the incumbent; the comparison across
    conditions assumes it."""
    line = ablation._cell_line(
        {
            "status": "OK",
            "elapsed_s": 61.0,
            "val_f1": 0.27,
            "val_bpb": float("nan"),
            "warm_start_loaded": record["loaded"],
            "warm_start_tensors": record["model_tensors"],
            "warm_start_reason": record["reason"],
        }
    )
    first, *rest = line.split("\n")
    assert first == "  status=OK  val_f1=0.270000  val_bpb=n/a  elapsed=61s"
    assert rest == ([f"  {warning}"] if warning else [])


@pytest.mark.parametrize("payload", [{}, {"warm_start": "malformed"}])
def test_a_result_without_a_warm_start_record_is_still_read(
    tmp_path, monkeypatch, payload
):
    """A matching result can omit warm-start details or have a malformed record."""
    monkeypatch.setattr(ablation, "PROJECT_ROOT", tmp_path)

    class Supervisor:
        def run(self, cmd, **kwargs):
            (tmp_path / "run_result.json").write_text(
                _cell_result(cmd, {"val_f1": 0.27, **payload})
            )

    got = ablation._run_one("c.json", 0, 60, str(tmp_path / "c.log"), Supervisor())
    assert got["status"] == "OK" and got["val_f1"] == 0.27
    assert got["warm_start_loaded"] is None and got["warm_start_tensors"] is None
    assert got["warm_start_reason"] is None


def test_a_matching_result_with_only_legacy_metrics_is_still_read(
    tmp_path, monkeypatch
):
    """Accept the metric fields used before 2026-07-11 when the cell ID matches."""
    monkeypatch.setattr(ablation, "PROJECT_ROOT", tmp_path)

    class Supervisor:
        def run(self, cmd, **kwargs):
            (tmp_path / "run_result.json").write_text(
                _cell_result(cmd, {"val_bpb": 0.26})
            )

    got = ablation._run_one("c.json", 0, 60, str(tmp_path / "c.log"), Supervisor())
    assert got["status"] == "OK" and got["val_bpb"] == 0.26
    for key in ("val_f1", "val_f1_threshold", "ap_prevalence_lift", "roc_auc"):
        assert got[key] is None
    assert "val_f1=n/a  val_bpb=0.260000" in ablation._cell_line(got)


def test_dry_run_creates_no_output_directories(tmp_path, monkeypatch):
    _project(tmp_path, monkeypatch)
    monkeypatch.setattr(sys, "argv", ["ablate", "--dry-run", "--out", "new/out.csv"])
    before = set(tmp_path.iterdir())
    assert ablation.main() == 0
    assert set(tmp_path.iterdir()) == before


@pytest.mark.parametrize("option", ["--seeds", "--budget"])
def test_invalid_ablation_counts_leave_existing_csv_intact(
    tmp_path, monkeypatch, option
):
    _project(tmp_path, monkeypatch)
    output = tmp_path / "ablation.csv"
    output.write_text("previous experiment")
    monkeypatch.setattr(sys, "argv", [*sys.argv, option, "0"])
    monkeypatch.setattr(ablation, "_run_one", lambda *args: pytest.fail("ran"))
    with pytest.raises(SystemExit) as error:
        ablation.main()
    assert error.value.code == 2
    assert output.read_text() == "previous experiment"


def test_failed_cell_scratch_preserves_prior_files(tmp_path, monkeypatch):
    _project(tmp_path, monkeypatch)
    logs = tmp_path / "reports" / "ablation_logs"
    logs.mkdir(parents=True)
    checkpoint = logs / "baseline_seed0.pt"
    prior = [
        tmp_path / "config_temp_ablation_baseline_seed0.json",
        checkpoint,
        logs / "baseline_seed0.pt.step100.pt",
        logs / "baseline_seed0.pt.step_backup.pt",
    ]
    for path in prior:
        path.write_bytes(b"previous run")

    def fail(*args):
        raise RuntimeError("trainer did not start")

    monkeypatch.setattr(ablation, "_run_one", fail)
    with pytest.raises(RuntimeError, match="trainer did not start"):
        ablation.main()
    assert [path.name for path in prior if not path.exists()] == []
    assert all(path.read_bytes() == b"previous run" for path in prior)
    assert set(logs.iterdir()) == set(prior[1:])


def test_cell_scratch_cannot_overwrite_incumbent_via_config_link(tmp_path, monkeypatch):
    _project(tmp_path, monkeypatch)
    config = tmp_path / "config_temp_ablation_baseline_seed0.json"
    config.symlink_to(tmp_path / "best_model.pt")
    monkeypatch.setattr(
        ablation, "_run_one", lambda *args: {"status": "FAILED", "elapsed_s": 0}
    )
    assert ablation.main() == 0
    assert (tmp_path / "best_model.pt").read_bytes() == b"incumbent"
    assert config.is_symlink()


def test_cell_keeps_periodic_curves_separate_across_repeats(tmp_path, monkeypatch):
    _project(tmp_path, monkeypatch)
    monkeypatch.setattr(
        sys, "argv", ["ablate", "--seeds", "1", "--conditions", "baseline", "baseline"]
    )
    curves = []

    def run(cfg_path, *args):
        assert Path(cfg_path).name.startswith("config_temp")
        checkpoint = ExperimentConfig.load(cfg_path).checkpoint_out
        Path(checkpoint).write_bytes(b"candidate")
        Path(f"{checkpoint}.step10.pt").write_bytes(b"step")
        curve = Path(f"{checkpoint}.curve.csv")
        curve.write_text(f"curve {len(curves)}")
        curves.append(curve)
        return {"status": "OK", "elapsed_s": 1.0, "val_bpb": 0.5}

    monkeypatch.setattr(ablation, "_run_one", run)
    assert ablation.main() == 0
    assert [path.read_text() for path in curves] == ["curve 0", "curve 1"]
    for path in curves:
        assert list(path.parent.iterdir()) == [path]


def test_cleanup_error_does_not_hide_training_error(tmp_path, monkeypatch, capsys):
    _project(tmp_path, monkeypatch)

    def fail(cfg_path, *args):
        Path(ExperimentConfig.load(cfg_path).checkpoint_out).mkdir()
        raise RuntimeError("training failed")

    monkeypatch.setattr(ablation, "_run_one", fail)
    with pytest.raises(RuntimeError, match="training failed"):
        ablation.main()
    assert "incomplete cleanup" in capsys.readouterr().err


def test_only_curve_directory_gets_normal_permissions(tmp_path):
    previous = os.umask(0o027)
    try:
        with ablation._cell_files(tmp_path, "baseline") as (cfg, checkpoint):
            assert stat.S_IMODE(cfg.parent.stat().st_mode) == 0o700
            cfg.write_text("{}")
            curve = Path(f"{checkpoint}.curve.csv")
            curve.write_text("metrics")
        assert list(cfg.parent.iterdir()) == [curve]
        assert stat.S_IMODE(cfg.parent.stat().st_mode) == 0o750

        with ablation._cell_files(tmp_path, "baseline") as (cfg, checkpoint):
            Path(f"{checkpoint}.curve.csv").write_text("metrics")
            (cfg.parent / "unfinished").touch()
        assert stat.S_IMODE(cfg.parent.stat().st_mode) == 0o700
    finally:
        os.umask(previous)


@pytest.mark.parametrize(
    "destination",
    [
        "best_model.pt",
        "custom.json",
        "run_result.json",
        "foundation.pt",
        "reports/ablation_logs/squeeze_seed0.log",
    ],
)
def test_output_collision_stops_before_first_cell(tmp_path, monkeypatch, destination):
    _project(tmp_path, monkeypatch)
    ExperimentConfig(foundation_model_path="foundation.pt").save("custom.json")
    Path("foundation.pt").write_bytes(b"weights")
    output = Path(destination)
    before = output.read_bytes() if output.exists() else None
    monkeypatch.setattr(
        sys, "argv", [*sys.argv, "--config", "custom.json", "--out", destination]
    )
    started = []
    monkeypatch.setattr(ProcessSupervisor, "run", lambda *a, **kw: started.append(True))
    status = ablation.main()
    assert (output.read_bytes() if output.exists() else None) == before
    assert status != 0 and not started
    assert json.loads(Path("run_result.json").read_text()) == {"val_bpb": 9.0}
    assert not Path("reports").exists()


@pytest.mark.parametrize("kind", ["symlink", "hardlink"])
def test_later_log_link_preserves_incumbent(tmp_path, monkeypatch, kind):
    _project(tmp_path, monkeypatch)
    log = Path("reports/ablation_logs/squeeze_seed0.log")
    log.parent.mkdir(parents=True)
    incumbent = tmp_path / "best_model.pt"
    if kind == "symlink":
        log.symlink_to(incumbent)
    else:
        log.hardlink_to(incumbent)
    monkeypatch.setattr(ProcessSupervisor, "run", lambda *a, **kw: None)
    status = ablation.main()
    assert incumbent.read_bytes() == b"incumbent"
    assert status != 0 and not Path("ablation.csv").exists()
    assert not (log.parent / "baseline_seed0.log").exists()


def test_repeat_logs_match_distinct_csv_run_ids(tmp_path, monkeypatch):
    _project(tmp_path, monkeypatch)
    monkeypatch.setattr(
        sys, "argv", [*sys.argv, "--conditions", "baseline", "baseline"]
    )
    values = iter(["first", "second"])

    def run(self, cmd, **kwargs):
        kwargs["stdout"].write(next(values))

    monkeypatch.setattr(ProcessSupervisor, "run", run)
    assert ablation.main() == 0
    with Path("ablation.csv").open() as stream:
        names = [row["run_id"] for row in csv.DictReader(stream)]
    logs = Path("reports/ablation_logs")
    assert [(logs / f"{name}.log").read_text() for name in names] == ["first", "second"]


@pytest.mark.parametrize(
    "destination", ["ablation.csv", "reports/ablation_logs/squeeze_seed0.log"]
)
def test_output_link_created_during_training_is_rechecked(
    tmp_path, monkeypatch, destination
):
    _project(tmp_path, monkeypatch)
    incumbent = tmp_path / "best_model.pt"
    calls = []

    def run(self, cmd, **kwargs):
        calls.append(cmd)
        if len(calls) == 1:
            Path(destination).symlink_to(incumbent)

    monkeypatch.setattr(ProcessSupervisor, "run", run)
    assert ablation.main() != 0
    assert incumbent.read_bytes() == b"incumbent"
    assert _lock_is_free(tmp_path)
    if destination.endswith(".log"):
        assert len(calls) == 1
        assert not Path("ablation.csv").exists()


def test_regular_ablation_reports_can_be_replaced(tmp_path, monkeypatch):
    _project(tmp_path, monkeypatch)
    log = Path("reports/ablation_logs/baseline_seed0.log")
    log.parent.mkdir(parents=True)
    log.write_text("a longer previous log")
    log.chmod(0o640)
    Path("ablation.csv").write_text("old summary")
    monkeypatch.setattr(
        ProcessSupervisor, "run", lambda *a, **kw: kw["stdout"].write("new log")
    )
    assert ablation.main() == 0
    assert log.read_text() == "new log"
    assert stat.S_IMODE(log.stat().st_mode) == 0o640
    assert Path("ablation.csv").read_text().startswith("run_id,")


@pytest.mark.parametrize("kind", ["symlink", "hardlink"])
@pytest.mark.parametrize("report", ["log", "csv"])
def test_report_link_after_validation_preserves_incumbent(
    tmp_path, monkeypatch, kind, report, capsys
):
    _project(tmp_path, monkeypatch)
    incumbent = tmp_path / "best_model.pt"
    output = (
        tmp_path / "reports/ablation_logs/baseline_seed0.log"
        if report == "log"
        else tmp_path / "ablation.csv"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("old report")
    started = []
    monkeypatch.setattr(ProcessSupervisor, "run", lambda *a, **kw: started.append(True))

    # Both writers are called after the last path check. Change only the
    # directory entry, leaving the actual open and write to the harness.
    writer = "_run_one" if report == "log" else "_write_csv"
    original = getattr(ablation, writer)

    def swap_then_write(*args):
        output.unlink()
        if kind == "symlink":
            output.symlink_to(incumbent)
        else:
            output.hardlink_to(incumbent)
        return original(*args)

    monkeypatch.setattr(ablation, writer, swap_then_write)
    status = ablation.main()
    assert incumbent.read_bytes() == b"incumbent"
    assert status != 0
    assert output.name in capsys.readouterr().err
    assert _lock_is_free(tmp_path)
    if report == "log":
        assert not started
        assert not (tmp_path / "ablation.csv").exists()


def test_report_rejects_fifo_with_a_reader(tmp_path):
    fifo = tmp_path / "cell.log"
    os.mkfifo(fifo)
    # A waiting reader lets the open succeed. The descriptor check must
    # still reject this output before handing it to the trainer.
    reader = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)
    try:
        with pytest.raises(ablation._ReportOpenError, match="regular file"):
            with ablation._open_report(fifo):
                pytest.fail("accepted FIFO as a log")
    finally:
        os.close(reader)


@pytest.mark.parametrize("existing", [False, True])
def test_interrupted_summary_never_publishes_partial_rows(tmp_path, existing):
    summary = tmp_path / "summary.csv"
    if existing:
        summary.write_bytes(b"previous summary")

    def rows():
        yield {"run_id": "baseline_seed0"}
        raise OSError("interrupted after first row")

    with pytest.raises(OSError, match="interrupted after first row"):
        ablation._write_csv(summary, rows())
    if existing:
        assert summary.read_bytes() == b"previous summary"
    assert list(tmp_path.iterdir()) == ([summary] if existing else [])


def test_summary_replaces_only_after_rows_are_complete(tmp_path):
    summary = tmp_path / "summary.csv"
    summary.write_text("previous summary")
    summary.chmod(0o640)

    def rows():
        for name in ("baseline_seed0", "squeeze_seed0"):
            yield {"run_id": name}
            assert summary.read_text() == "previous summary"

    ablation._write_csv(summary, rows())
    assert stat.S_IMODE(summary.stat().st_mode) == 0o640
    with summary.open(newline="") as stream:
        assert [row["run_id"] for row in csv.DictReader(stream)] == [
            "baseline_seed0",
            "squeeze_seed0",
        ]
    assert list(tmp_path.iterdir()) == [summary]


def test_summary_refuses_link_added_during_serialization(tmp_path):
    summary = tmp_path / "summary.csv"
    original = tmp_path / "best_model.pt"
    original.write_bytes(b"incumbent")

    def rows():
        yield {"run_id": "baseline_seed0"}
        summary.symlink_to(original)

    with pytest.raises(ValueError, match="regular file"):
        ablation._write_csv(summary, rows())
    assert summary.is_symlink()
    assert original.read_bytes() == b"incumbent"
    assert set(tmp_path.iterdir()) == {summary, original}


def test_summary_replace_failure_keeps_previous_csv_and_releases_lock(
    tmp_path, monkeypatch, capsys
):
    _project(tmp_path, monkeypatch)
    summary = tmp_path / "ablation.csv"
    summary.write_text("previous summary")
    monkeypatch.setattr(ProcessSupervisor, "run", lambda *a, **kw: None)
    replace = Path.replace

    def fail_publish(self, target):
        if Path(target).resolve() == summary:
            raise OSError("cannot rename")
        return replace(self, target)

    monkeypatch.setattr(Path, "replace", fail_publish)
    assert ablation.main() != 0
    assert "cannot rename" in capsys.readouterr().err
    assert summary.read_text() == "previous summary"
    assert not list(tmp_path.glob(".ablation-*"))
    assert _lock_is_free(tmp_path)


def test_summary_preserves_report_without_write_access(tmp_path, monkeypatch):
    summary = tmp_path / "summary.csv"
    summary.write_text("previous summary")
    access = os.access

    def deny_summary(path, mode, **kwargs):
        if path == summary and mode == os.W_OK:
            return False
        return access(path, mode, **kwargs)

    monkeypatch.setattr(os, "access", deny_summary)
    with pytest.raises(PermissionError, match="read-only summary"):
        ablation._write_csv(summary, [])
    assert summary.read_text() == "previous summary"
    assert list(tmp_path.iterdir()) == [summary]


@pytest.mark.parametrize(
    "kind", ["config", "config_link", "foundation", "dangling", "hardlink"]
)
def test_unsafe_run_result_stops_before_first_cell(tmp_path, monkeypatch, kind, capsys):
    _project(tmp_path, monkeypatch)
    result = Path("run_result.json")
    if kind in {"config", "config_link"}:
        ExperimentConfig().save(result)
        config = result
        if kind == "config_link":
            config = Path("selected.json")
            config.symlink_to(result)
        monkeypatch.setattr(sys, "argv", [*sys.argv, "--config", str(config)])
    elif kind == "foundation":
        ExperimentConfig(foundation_model_path=str(result)).save("config.json")
    elif kind == "dangling":
        result.unlink()
        result.symlink_to("missing.json")
    else:
        Path("saved.json").hardlink_to(result)

    before = result.read_bytes() if result.exists() else None
    started = []
    monkeypatch.setattr(ProcessSupervisor, "run", lambda *a, **kw: started.append(True))
    status = ablation.main()
    if kind == "dangling":
        assert result.is_symlink() and not result.exists()
    else:
        assert result.read_bytes() == before
    assert status != 0 and not started
    assert "run_result.json" in capsys.readouterr().err
    assert not Path("reports").exists()


@pytest.mark.parametrize("during_read", [True, False])
def test_run_result_link_between_cells_stops_before_cleanup(
    tmp_path, monkeypatch, during_read
):
    _project(tmp_path, monkeypatch)
    result = Path("run_result.json")
    started = []

    def run(*args, **kwargs):
        started.append(True)
        result.symlink_to("best_model.pt")
        if not during_read:
            # A failed trainer skips result reading. Recheck before the next cell.
            raise subprocess.CalledProcessError(1, "train")

    monkeypatch.setattr(ProcessSupervisor, "run", run)
    assert ablation.main() != 0
    assert len(started) == 1
    assert result.is_symlink()
    assert Path("best_model.pt").read_bytes() == b"incumbent"
    assert not Path("ablation.csv").exists()
    assert _lock_is_free(tmp_path)


@pytest.mark.parametrize("kind", ["symlink", "hardlink"])
def test_result_link_after_path_check_cannot_supply_cell_metrics(
    tmp_path, monkeypatch, kind, capsys
):
    _project(tmp_path, monkeypatch)
    result = tmp_path / "run_result.json"
    previous = tmp_path / "previous.json"
    previous.write_text(json.dumps({"val_f1": 0.98}))
    summary = tmp_path / "ablation.csv"
    summary.write_text("prior summary")
    check = ablation.validate_output_file

    def swap_after_check(path, *args, **kwargs):
        check(path, *args, **kwargs)
        if path == result:
            result.unlink()
            if kind == "symlink":
                result.symlink_to(previous)
            else:
                result.hardlink_to(previous)

    def run(*args, **kwargs):
        result.write_text(json.dumps({"val_f1": 0.25}))

    monkeypatch.setattr(ablation, "validate_output_file", swap_after_check)
    monkeypatch.setattr(ProcessSupervisor, "run", run)
    assert ablation.main() != 0
    captured = capsys.readouterr()
    assert result.samefile(previous)
    assert "val_f1=0.980000" not in captured.out
    assert "unsafe ablation result" in captured.err
    assert summary.read_text() == "prior summary"
    assert _lock_is_free(tmp_path)


@pytest.mark.parametrize("source", ["untagged", "earlier", "nonobject"])
def test_unrelated_cell_result_cannot_replace_summary(
    tmp_path, monkeypatch, source, capsys
):
    _project(tmp_path, monkeypatch)
    monkeypatch.setattr(
        sys, "argv", [*sys.argv, "--conditions", "baseline", "baseline"]
    )
    summary = Path("ablation.csv")
    summary.write_text("prior summary")
    launches = []

    def run(self, cmd, **kwargs):
        launches.append(cmd)
        record = {"val_f1": 0.98}
        if len(launches) == 1 or source == "earlier":
            first = launches[0]
            if "--cell-id" in first:
                record["ablation_cell_id"] = first[first.index("--cell-id") + 1]
        elif source == "nonobject":
            record = []
        Path("run_result.json").write_text(json.dumps(record))

    monkeypatch.setattr(ProcessSupervisor, "run", run)
    status = ablation.main()
    captured = capsys.readouterr()
    assert len(launches) == 2
    assert captured.out.count("val_f1=0.980000") == 1
    assert status != 0 and "ablation cell" in captured.err
    assert summary.read_text() == "prior summary"
    assert _lock_is_free(tmp_path)
