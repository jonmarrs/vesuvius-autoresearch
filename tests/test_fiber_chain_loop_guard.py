"""Every GPU chain that checks for the autoresearch loop starts only when `loop_control.py status` says
nothing runs.

status exits 0 for a running loop, 1 for none, and 2 when it cannot tell, as when the lock is held
without a valid PID. start.sh and scripts/loop_watchdog.sh start only on 1. The fiber chains aborted
only on 0, so a 2, or an interpreter that is not there (127), let a GPU study start beside the loop.
The tracing-context and CT-context chains (#206, #209) copied the guard from the pitch and seeding
chains.

Each chain runs here against a stub checkout whose interpreter answers status with a chosen code. A
chain that passes the guard stops at the next step, freezing scripts the stub checkout does not have.
"""

import os
import shlex
import subprocess
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[1]
# Pause the loop themselves, for an owner-approved GPU job, and read status only to log it:
# * the seed-heading re-run: stop.sh, a guarded chain, start.sh
#   (test_the_pausing_wrapper_runs_a_guarded_chain_and_always_restarts);
# * villa #2880's protocol 4 (2026-12-19): waits for the loop's training run to end, stop.sh, its fits, then removes
#   .loop_paused for the cron watchdog (test_the_init_snap_wrapper_always_unpauses_and_never_runs_beside_training).
PAUSES_THE_LOOP = {"run_villa_seed_heading_rerun_paused.sh", "run4_with_loop_stop.sh"}
CHAINS = sorted(
    p
    for p in (_REPO / "repro").rglob("*.sh")
    if 'loop_control.py" status' in p.read_text() and p.name not in PAUSES_THE_LOOP
)
RUNNING = "SC_ABORTED the autoresearch loop is running"
UNKNOWN = "SC_ABORTED loop_control.py status cannot tell"


def test_the_guarded_chains_are_found():
    assert {
        "run_neural_tracer_pitch_chain.sh",
        "run_neural_tracer_seeding_chain.sh",
        "run_tracing_context_chain.sh",
        "run_neural_tracer_ct_context_chain.sh",
    } <= {p.name for p in CHAINS}


def _run(chain: Path, tmp_path: Path, rc: int) -> tuple[int, str]:
    repo = tmp_path / "repo"
    py = repo / ".venv" / "bin" / "python"
    py.parent.mkdir(parents=True)
    py.write_text(
        '#!/bin/sh\ncase "$1" in *loop_control.py) exit "$STATUS_RC" ;; esac\nexit 1\n'
    )
    py.chmod(0o755)
    # The seed-heading re-run refuses a missing status helper before its loop guard.
    helper = repo / "scripts" / "seed_heading_chain_status.py"
    helper.parent.mkdir()
    helper.touch()
    w = tmp_path / "w"
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path),
        "STATUS_RC": str(rc),
        "REPO": str(repo),
        "LOOPDIR": str(repo),
        "T": str(tmp_path / "t"),
        "W": str(w),
        "D": str(tmp_path / "data"),
        "G": str(tmp_path / "g"),
        "HELDOUT": str(tmp_path / "heldout"),
    }
    proc = subprocess.run(
        ["bash", str(chain)], env=env, capture_output=True, text=True, timeout=120
    )
    log = w / "chain.log"
    return proc.returncode, log.read_text() if log.exists() else ""


@pytest.mark.parametrize("chain", CHAINS, ids=lambda p: p.name)
@pytest.mark.parametrize(
    "rc,refusal", [(0, RUNNING), (2, UNKNOWN), (127, UNKNOWN), (1, None)]
)
def test_a_chain_starts_only_when_nothing_runs(tmp_path, chain, rc, refusal):
    code, log = _run(chain, tmp_path, rc)
    if refusal is not None:
        assert code == 3 and refusal in log, log
        assert "CHAIN_START" not in log
    else:
        assert RUNNING not in log and UNKNOWN not in log, log
        # past the guard: the stub checkout has no scripts to freeze
        assert code == 3 and (
            "SC_ABORTED freeze" in log or "another GPU job is running" in log
        ), log


def test_the_pausing_wrapper_runs_a_guarded_chain_and_always_restarts():
    (wrapper,) = [
        p
        for p in (_REPO / "repro").rglob("*.sh")
        if p.name == "run_villa_seed_heading_rerun_paused.sh"
    ]
    lines = wrapper.read_text().splitlines()
    stop = next(i for i, s in enumerate(lines) if 'bash "$L/stop.sh"' in s)
    chain = next(i for i, s in enumerate(lines) if "repro/fibers/run_villa_seed_heading_rerun.sh" in s and "bash" in s)  # fmt: skip
    start = next(i for i, s in enumerate(lines) if 'bash "$L/start.sh"' in s)
    assert stop < chain < start
    # nothing between stopping the loop and starting it again can leave the loop stopped
    assert not any("exit" in s for s in lines[stop:start])
    # the chain it runs checks the loop itself
    assert "run_villa_seed_heading_rerun.sh" in {p.name for p in CHAINS}


def test_the_init_snap_wrapper_always_unpauses_and_never_runs_beside_training():
    """It already ran (its sha256 is in villa_2880_init_snap_pred_dt_seeds_2026-12-19.json), so it is checked as is."""
    (wrapper,) = [
        p for p in (_REPO / "repro").rglob("*.sh") if p.name == "run4_with_loop_stop.sh"
    ]
    lines = wrapper.read_text().splitlines()

    def at(text: str) -> int:
        (i,) = [i for i, s in enumerate(lines) if text in s]
        return i

    refuse, wait = at('[ -e "$REPO/.loop_paused" ] &&'), at("while training; do")
    resume, trap = at('resume() { rm -f "$REPO/.loop_paused"'), at("trap resume EXIT")
    stop, beside = at('bash "$REPO/stop.sh"'), at("if training; then")
    job = at('bash "$D/run4.sh"')
    # a pause someone else set is left alone; the stop waits for the training run to end
    assert "exit" in lines[refuse] and refuse < wait < stop
    # from before the stop to the end, any exit removes the pause flag the stop sets
    assert resume < trap < stop < beside < job
    assert "exit" in lines[beside]
    assert 'loop_control.py" status' in wrapper.read_text()


# These launchers deliberately guard different sets of GPU jobs.
BENCH = ("bench_cli trace", "bench_cli score", "bench_cli floors")
SCORING = (*BENCH, "get_ink_metrics.py")
TRACING = ("tracers.fibers.tracing.volume", "f1_noise_probe.py")
CONTEXT = (*TRACING, *BENCH)
HEADING = (*CONTEXT, "neural_tracer_heading_arm.py")
REFIT = (*HEADING, "neural_tracer_refit_arm.py")
GPU_JOBS = {
    "run_afv_generator_chain.sh": (*SCORING, "afv_spline_generator.py"),
    "run_heldout_chain.sh": SCORING,
    "run_tracer_rescore.sh": SCORING,
    "run_neural_tracer_chain.sh": TRACING,
    "run_neural_tracer_pitch_chain.sh": TRACING,
    "run_neural_tracer_seeding_chain.sh": (*TRACING, "neural_tracer_seeding.py"),
    "run_tracing_context_chain.sh": CONTEXT,
    "run_neural_tracer_ct_context_chain.sh": CONTEXT,
    "run_neural_tracer_ct_context_512_chain.sh": CONTEXT,
    "run_neural_tracer_steep_heading_chain.sh": HEADING,
    "run_neural_tracer_refit_retry_chain.sh": REFIT,
    "run_seed_heading_confirmation_chain.sh": (
        *REFIT,
        "seed_heading_confirmation.py presence",
    ),
}


@pytest.mark.parametrize("name", GPU_JOBS)
@pytest.mark.parametrize("job", sorted({"bench_cli inspect"}.union(*GPU_JOBS.values())))
def test_job_scan(tmp_path, monkeypatch, name, job):
    proc = tmp_path / "fixture proc"
    for pid in ("100", "101", "102", "103"):
        (proc / pid).mkdir(parents=True)
    (proc / "100/cmdline").touch()
    # PID 101 exited. PID 102 represents the launcher itself.
    (proc / "102/cmdline").write_bytes(b"bench_cli\0trace\0f1_noise_probe.py\0")
    (proc / "103/cmdline").write_bytes(
        b"/venv with spaces/python\0" + job.replace(" ", "\0").encode() + b"\0"
    )

    source = (_REPO / "repro/fibers" / name).read_text()
    assert "/proc/[0-9]*" in source and "/proc/$$" in source
    launcher = tmp_path / name
    launcher.write_text(
        source.replace("/proc/[0-9]*", f"{shlex.quote(str(proc))}/[0-9]*").replace(
            "/proc/$$", str(proc / "102")
        )
    )

    # Count the old pipeline's subprocesses independently of host load.
    calls = tmp_path / "calls"
    for tool in ("tr", "grep"):
        wrapper = tmp_path / tool
        wrapper.write_text(
            f'#!/bin/sh\necho {tool} >> {shlex.quote(str(calls))}\nexec /usr/bin/{tool} "$@"\n'
        )
        wrapper.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")

    code, log = _run(launcher, tmp_path, 1)
    assert code == 3, log
    if job in GPU_JOBS[name]:
        assert "another GPU job is running" in log
    else:
        assert "SC_ABORTED freeze" in log
    assert not calls.exists()
