"""PHerc. 0257 in the band scripts: clockwise, no published scroll axis, so the axis the read registered is copied in."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BAND = ROOT / "repro/first_letters/eligible_band"
FETCH = (BAND / "setup" / "fetch_volumes.sh").read_text()


def _env(tmp_path, **extra):
    env = {"PATH": "/usr/bin:/bin", "FL_ROOT": str(tmp_path), **extra}
    out = subprocess.run(
        ["bash", "-c", '. "$0"; printf "%s\\n" "$R" "$SENSE" "$VOLUME_ID" "[$UMBILICUS_STAMP]" "$CT_NAME" "$SURF_NAME" "$TRACKS_STEM"', str(BAND / "env.sh")],
        env=env, capture_output=True, text=True, check=True,
    ).stdout.splitlines()  # fmt: skip
    return dict(
        zip(
            ("R", "sense", "volume", "stamp", "ct_name", "surf_name", "tracks"),
            out,
            strict=True,
        )
    )


def test_pherc0257_runs_clockwise_on_its_volume_with_no_stamp(tmp_path):
    v = _env(tmp_path, FL_SCROLL="PHerc0257")
    assert v["R"] == f"{tmp_path}/pherc0257_band" and v["sense"] == "CW"
    assert v["volume"] == "20250821151750" and v["stamp"] == "[]"
    assert v["ct_name"] == "20250821151750-9.362um-1.2m-113keV-masked.zarr"
    assert (
        v["surf_name"]
        == "20250821151750-surface-20260413222639-surface-m7-L0-th0.2.zarr"
    )
    assert v["tracks"] == "PHerc0257_20250821151750_surface_m7_L0_th0.2"


def _axis_step(tmp_path, stamp, axis, sha=None):
    """fetch_volumes.sh's umbilicus step alone, with the network left out: its exit flag and what it wrote."""
    start = FETCH.index('if [ -n "$UMBILICUS_STAMP" ]; then')
    block = FETCH[start : FETCH.index("\nfi\n", start) + 4]
    r = tmp_path / "run"
    (r / "dataset").mkdir(parents=True, exist_ok=True)
    (r / "dataset" / "umbilicus.json").unlink(missing_ok=True)
    script = f'set -u\nrc=0\ncurl() {{ echo "curl $*"; }}\n{block}echo "rc=$rc"\n'
    env = {"PATH": "/usr/bin:/bin", "R": str(r), "SCROLL": "PHerc0257", "UMBILICUS_STAMP": stamp,
           "UMBILICUS_KEY": "KEY", **({"FL_AXIS": str(axis)} if axis is not None else {}),
           **({"FL_AXIS_SHA256": sha} if sha is not None else {})}  # fmt: skip
    done = subprocess.run(
        ["bash", "-c", script], env=env, capture_output=True, text=True
    )
    wrote = r / "dataset" / "umbilicus.json"
    return done, (wrote.read_text() if wrote.exists() else None)


def test_with_no_stamp_the_axis_file_is_copied_and_its_hash_printed(tmp_path):
    axis = tmp_path / "estimate.json"
    axis.write_text('{"control_points": [{"x": 1, "y": 2, "z": 4500}]}\n')
    done, wrote = _axis_step(tmp_path, "", axis)
    assert "rc=0" in done.stdout and wrote == axis.read_text()
    assert f"AXIS {axis} sha256 " in done.stdout and "curl" not in done.stdout


def test_with_no_stamp_and_no_axis_file_the_step_fails(tmp_path):
    for axis in (None, tmp_path / "missing.json"):
        done, wrote = _axis_step(tmp_path, "", axis)
        assert "rc=1" in done.stdout and wrote is None
        assert "PHerc0257 has no published scroll axis: set FL_AXIS" in done.stderr
    empty = tmp_path / "empty.json"
    empty.write_text("")
    assert "rc=1" in _axis_step(tmp_path, "", empty)[0].stdout


def test_a_published_axis_is_still_fetched_and_an_axis_file_is_ignored(tmp_path):
    axis = tmp_path / "estimate.json"
    axis.write_text("{}")
    done, wrote = _axis_step(tmp_path, "20260924033203", axis)
    assert "rc=0" in done.stdout and wrote is None
    assert (
        "curl -fsS -o" in done.stdout
        and "/KEY" in done.stdout
        and "AXIS" not in done.stdout
    )


def test_the_band_is_the_middle_1500_slices_of_the_tracked_range():
    begin, end = 4500, 17500  # the tracks' effective_z_bounds, read 2026-11-30
    middle = (begin + end) // 2
    assert (middle - 750, middle + 750) == (10250, 11750)


def test_an_axis_file_that_is_not_the_registered_one_is_refused(tmp_path):
    import hashlib

    axis = tmp_path / "estimate.json"
    axis.write_text('{"control_points": []}\n')
    good = hashlib.sha256(axis.read_bytes()).hexdigest()
    done, wrote = _axis_step(tmp_path, "", axis, sha=good)
    assert "rc=0" in done.stdout and wrote == axis.read_text()
    done, wrote = _axis_step(tmp_path, "", axis, sha="0" * 64)
    assert "rc=1" in done.stdout and wrote is None
    assert f"{axis} is not the registered axis" in done.stderr


# --- review of #676: a copy that fails fails the axis step ---


def test_an_axis_that_cannot_be_copied_fails_the_step(tmp_path):
    """FL_AXIS naming a folder passes the step's non-empty check, but cp will not copy a folder without -r: the step
    fails, and no axis is written for the band scripts to read."""
    axis = tmp_path / "estimate"
    (axis / "control_points").mkdir(parents=True)
    done, wrote = _axis_step(tmp_path, "", axis)
    assert f"AXIS {axis} sha256 " in done.stdout
    assert "rc=1" in done.stdout and wrote is None
