"""PHerc. 0191 in the band scripts: clockwise, no published scroll axis, finding 144's band z 10250-11750."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BAND = ROOT / "repro/first_letters/eligible_band"
FIELDS = ("R", "SENSE", "VOLUME_ID", "UMBILICUS_STAMP", "CT_NAME", "SURF_NAME", "TRACKS_STEM",
          "Z_BEGIN", "Z_END", "SURF_CHUNKS", "CT_CHUNKS", "LASAGNA_CHUNKS", "CT_URL")  # fmt: skip


def _env(tmp_path, **extra):
    env = {"PATH": "/usr/bin:/bin", "FL_ROOT": str(tmp_path), **extra}
    show = " ".join(f'"[${f}]"' for f in FIELDS)
    out = subprocess.run(
        ["bash", "-c", f'. "$0"; printf "%s\\n" {show}', str(BAND / "env.sh")],
        env=env, capture_output=True, text=True, check=True,
    ).stdout.splitlines()  # fmt: skip
    return {k: v[1:-1] for k, v in zip(FIELDS, out, strict=True)}


def test_pherc0191_runs_clockwise_on_its_volume_with_no_stamp(tmp_path):
    v = _env(tmp_path, FL_SCROLL="PHerc0191")
    assert v["R"] == f"{tmp_path}/pherc0191_band" and v["SENSE"] == "CW"
    assert v["VOLUME_ID"] == "20250821151635" and v["UMBILICUS_STAMP"] == ""
    assert v["CT_NAME"] == "20250821151635-9.362um-1.2m-113keV-masked.zarr"
    assert (
        v["SURF_NAME"]
        == "20250821151635-surface-20260413222639-surface-m7-L0-th0.2.zarr"
    )
    assert v["TRACKS_STEM"] == "PHerc0191_20250821151635_surface_m7_L0_th0.2"
    assert v["CT_URL"].endswith(
        "/PHerc0191/volumes/20250821151635-9.362um-1.2m-113keV-masked.zarr"
    )


def test_the_registered_band_is_the_default_middle_band(tmp_path):
    v = _env(tmp_path, FL_SCROLL="PHerc0191")
    assert (v["Z_BEGIN"], v["Z_END"]) == ("10250", "11750")
    # band +/- 64 slices: surface level 1 (384 level-0 slices a chunk, one spare each side), CT level 1 (256),
    # lasagna group 2 (128)
    assert (
        v["SURF_CHUNKS"] == "25 31"
        and v["CT_CHUNKS"] == "39 46"
        and v["LASAGNA_CHUNKS"] == "79 92"
    )


def test_the_band_is_the_middle_1500_slices_of_the_tracked_range_and_inside_the_estimate():
    tracked = (4500, 17500)  # extract.json effective_z_bounds, read 2026-12-07
    estimate = (4500, 17500)  # the estimate's 53 control points, every 250 slices
    middle = (tracked[0] + tracked[1]) // 2
    band = (middle - 750, middle + 750)
    assert band == (10250, 11750)
    assert estimate[0] <= band[0] and band[1] <= estimate[1]


def test_the_other_scrolls_are_unchanged(tmp_path):
    for scroll, volume in (
        ("PHerc0257", "20250821151750"),
        ("PHerc0125", "20250821151825"),
    ):
        v = _env(tmp_path, FL_SCROLL=scroll, FL_SENSE="CW")
        assert v["VOLUME_ID"] == volume
