"""Guards on the unattended analysis runner.

Running the registered analysis with nobody in the loop does not weaken the
pre-registration; it strengthens it. The decision rule, the validity gate and the
retirement of the A-vs-B comparison all live in committed code, so no human sits
between seeing a number and deciding what it means. These tests keep that true.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "repro"
    / "spiral_render"
    / "run_consensus_analysis_when_ready.sh"
)


def _code(src: str) -> str:
    return "\n".join(ln for ln in src.splitlines() if not ln.lstrip().startswith("#"))


def test_script_exists_and_is_executable():
    assert SCRIPT.exists() and SCRIPT.stat().st_mode & 0o111


def test_waits_on_the_artifacts_it_will_consume():
    """Not on a process, and not on a completion message: fit_spiral.py once wrote
    its 'done' json a minute before its meshes and a driver woke early on it."""
    code = _code(SCRIPT.read_text())
    assert "ink_metric/metrics.json" in code
    assert "pgrep" not in code and "pkill" not in code


def test_refuses_rather_than_reporting_a_partial_sample():
    src = SCRIPT.read_text()
    assert "Analysis NOT run" in src
    assert "partial" in src


def test_runs_the_registered_control_before_loading_maps(tmp_path):
    script = tmp_path / "repro/spiral_render" / SCRIPT.name
    script.parent.mkdir(parents=True)
    shutil.copy2(SCRIPT, script)
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "guard_heavy_analysis.py").write_text("raise SystemExit(0)")
    analysis = "analyse_consensus_retest.py"
    (scripts / analysis).symlink_to(SCRIPT.parents[2] / "scripts" / analysis)
    python = tmp_path / ".venv/bin/python"
    python.parent.mkdir(parents=True)
    python.write_text('#!/bin/sh\nexec "$TEST_PYTHON" "$@"\n')
    python.chmod(0o755)

    root = tmp_path / "custom root"
    for i in (7, 8, 9):
        folder = root / f"outer_curbase_s{i}/ink_metric"
        (folder / "predictions").mkdir(parents=True)
        (folder / "metrics.json").touch()
        # A bright full strip passes p95 but exceeds the registered range.
        Image.new("L", (5000, 8), 255).save(
            folder / "predictions/w120-129_flat.000.jpg"
        )

    run = subprocess.run(
        [script],
        env=dict(os.environ, ROOT=str(root), TEST_PYTHON=sys.executable),
        text=True,
        capture_output=True,
        timeout=15,
    )
    assert run.returncode == 2, run
    assert "curbase_s7" in run.stdout and "outside the registered" in run.stdout
    assert "verdict json at" not in run.stdout


def test_waits_for_the_box_to_be_clear():
    """Loading nine arms beside a render drove MemAvailable to 0G once already."""
    assert "--fail-if-any" in _code(SCRIPT.read_text())


def test_writes_the_verdict_to_a_json_artifact():
    assert "consensus_retest_verdict.json" in SCRIPT.read_text()


@pytest.mark.parametrize(
    "deadline,analysis,expected",
    [(0, 0, 1), (1, 2, 2), (1, 0, 0)],
)
def test_waiter_run(tmp_path, deadline, analysis, expected):
    script = tmp_path / "repro/spiral_render" / SCRIPT.name
    script.parent.mkdir(parents=True)
    shutil.copy2(SCRIPT, script)
    root = tmp_path / "custom root"
    for i in (7, 8, 9):
        metrics = root / f"outer_curbase_s{i}/ink_metric/metrics.json"
        metrics.parent.mkdir(parents=True)
        metrics.touch()

    python = tmp_path / ".venv/bin/python"
    python.parent.mkdir(parents=True)
    python.write_text(
        """#!/bin/bash
case "$1" in
    */guard_heavy_analysis.py) exit 0 ;;
    */analyse_consensus_retest.py) echo "called-analysis"
        if [[ "$2" == --spiral-out && "$3" == "$ROOT" ]]; then echo matched-root; fi
        exit "$ANALYSIS" ;;
    *) exit 99 ;;
esac
"""
    )
    python.chmod(0o755)
    run = subprocess.run(
        [script],
        env=dict(
            os.environ,
            ROOT=str(root),
            DEADLINE_H=str(deadline),
            ANALYSIS=str(analysis),
        ),
        text=True,
        capture_output=True,
        timeout=5,
    )
    assert run.returncode == expected, run
    assert ("called-analysis" in run.stdout) == bool(deadline)
    assert ("matched-root" in run.stdout) == bool(deadline)
    assert ("verdict json at" in run.stdout) == (expected == 0)
