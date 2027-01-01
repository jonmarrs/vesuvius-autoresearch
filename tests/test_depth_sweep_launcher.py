"""Exercise the v2 launcher with empty inputs and stand-ins for GPU commands."""

import json
import os
import subprocess
from pathlib import Path

import pytest

LAUNCHER = (
    Path(__file__).resolve().parents[1]
    / "repro/first_letters/pherc0211_control/run_depth_sweep_v2.sh"
)


def stub(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/bash\n" + body)
    path.chmod(0o755)


@pytest.fixture
def sweep(tmp_path):
    control = tmp_path / "pherc0211_control"
    work = control / "work"
    band = tmp_path / "pherc0211_band_z7650/work"
    for arm, maps in [
        ("e2e", "studio_e2e/maps"),
        ("e2e_dense2s3", "snap_passes/maps/e2e_dense2s3"),
    ]:
        (work / maps).mkdir(parents=True)
        for winding in ["w033", "w034", "w035", "w036"]:
            (band / f"render_{arm}/{winding}_66.zarr/0").mkdir(parents=True)
            for suffix in ["", "_reversed"]:
                (work / maps / f"{winding}{suffix}.npy").touch()
    (band / "surf_sdt/test_surf_sdt.ome.zarr").mkdir(parents=True)
    other = tmp_path / "pherc343_repro/work"
    (other / "concat_w047-w048_R5B2_z9500-11000_66.zarr/0").mkdir(parents=True)
    (other / "studio_343/maps").mkdir(parents=True)
    (other / "studio_343/maps/forward.npy").touch()
    (control / "inputs/winner/v9/inference").mkdir(parents=True)
    stub(work / "studio_env/bin/python", "exit 0")
    commands = tmp_path / "bin"
    stub(commands / "sha256sum", 'cat >/dev/null; exit "$CHECK_RC"')
    stub(
        commands / "nvidia-smi",
        """
exec 2>/dev/null
if [[ $IGNORE_TERM == 1 ]]; then trap '' TERM; fi
echo 'now, 123 MiB, 25 %'
echo $$ > "$FL_ROOT/sampler.pid"
exec sleep 120
""",
    )
    stub(
        commands / "planes",
        """
# Fail only after the sampler has installed its signal disposition.
for ((i=0; i<500; i++)); do
    if [[ -s "$FL_ROOT/sampler.pid" ]]; then exit "$PLANES_RC"; fi
    sleep 0.01
done
exit 99
""",
    )

    def run(**settings):
        env = {
            "PATH": f"{commands}:/usr/bin:/bin",
            "FL_ROOT": str(tmp_path),
            "PYW": str(commands / "planes"),
            "CHECK_RC": "0",
            "PLANES_RC": "1",
            "IGNORE_TERM": "0",
            **settings,
        }
        return subprocess.run(
            ["bash", str(LAUNCHER)],
            env=env,
            cwd=tmp_path,
            capture_output=True,
            text=True,
            timeout=60,
        )

    try:
        yield run, work
    finally:
        pid = tmp_path / "sampler.pid"
        if pid.exists():
            try:
                os.kill(int(pid.read_text()), 9)
            except ProcessLookupError:
                pass


def assert_reaped(tmp_path):
    marker = tmp_path / "sampler.pid"
    with pytest.raises(ProcessLookupError):
        os.kill(int(marker.read_text()), 0)
    marker.unlink()


def test_check_failure_preserves_status_without_starting_sampler(sweep, tmp_path):
    run, work = sweep
    with subprocess.Popen(["sleep", "120"]) as unrelated:
        try:
            result = run(CHECK_RC="7", SMI=str(unrelated.pid))
            assert unrelated.poll() is None
        finally:
            unrelated.terminate()
    assert result.returncode == 7, result.stderr
    assert not (tmp_path / "sampler.pid").exists()
    assert json.loads((work / "gate/depth_sweep_check.json").read_text())["exit"] == 7


@pytest.mark.parametrize("ignore_term", ["0", "1"])
def test_failed_step_reaps_the_sampler(sweep, tmp_path, ignore_term):
    run, work = sweep
    result = run(IGNORE_TERM=ignore_term)
    assert result.returncode == 1, result.stderr
    assert (
        json.loads((work / "gate/depth_sweep_sweep211.json").read_text())["exit"] == 1
    )
    assert not (work / "gate/depth_sweep_sweep343.json").exists()
    assert not (work / "depth_sweep/gpu_peak.json").exists()
    assert_reaped(tmp_path)


def test_success_retains_peak_and_single_run_guard(sweep, tmp_path):
    run, work = sweep
    result = run(PLANES_RC="0")
    assert result.returncode == 0, result.stderr
    assert json.loads((work / "depth_sweep/gpu_peak.json").read_text()) == {
        "gpu_peak_mib_all_processes": 123
    }
    assert json.loads((work / "gate/depth_sweep_compare.json").read_text())["exit"] == 0
    assert_reaped(tmp_path)
    repeat = run()
    assert repeat.returncode == 2
    assert "runs once" in repeat.stderr
