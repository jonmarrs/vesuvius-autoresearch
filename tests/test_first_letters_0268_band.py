"""PHerc. 0268 in the band scripts: clockwise, scanned at 8.64 um, no published scroll axis, band z 8916-10416."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BAND = ROOT / "repro/first_letters/eligible_band"
FIELDS = ("R", "SENSE", "VOLUME_ID", "UMBILICUS_STAMP", "SCAN", "VOXEL_UM", "CT_NAME", "SURF_NAME", "TRACKS_STEM",
          "LASAGNA", "Z_BEGIN", "Z_END", "SURF_CHUNKS", "CT_CHUNKS", "LASAGNA_CHUNKS", "CT_URL")  # fmt: skip


def _env(tmp_path, **extra):
    env = {"PATH": "/usr/bin:/bin", "FL_ROOT": str(tmp_path), **extra}
    show = " ".join(f'"[${f}]"' for f in FIELDS)
    out = subprocess.run(
        ["bash", "-c", f'. "$0"; printf "%s\\n" {show}', str(BAND / "env.sh")],
        env=env, capture_output=True, text=True, check=True,
    ).stdout.splitlines()  # fmt: skip
    return {k: v[1:-1] for k, v in zip(FIELDS, out, strict=True)}


def test_pherc0268_runs_clockwise_on_its_8_64_um_volume_with_no_stamp(tmp_path):
    v = _env(tmp_path, FL_SCROLL="PHerc0268")
    assert v["R"] == f"{tmp_path}/pherc0268_band" and v["SENSE"] == "CW"
    assert v["VOLUME_ID"] == "20251110183117" and v["UMBILICUS_STAMP"] == ""
    assert v["SCAN"] == "8.640um-1.2m-116keV" and v["VOXEL_UM"] == "8.640"
    # the names listed in the open-data bucket and on dl.ash2txt.org, 2026-12-13
    assert v["CT_NAME"] == "20251110183117-8.640um-1.2m-116keV-masked.zarr"
    assert (
        v["SURF_NAME"]
        == "20251110183117-surface-20260413222639-surface-m7-L0-th0.2.zarr"
    )
    assert v["TRACKS_STEM"] == "PHerc0268_20251110183117_surface_m7_L0_th0.2"
    assert v["LASAGNA"] == (
        "PHerc0268/representations/predictions/lasagna/20251110183117-lasagna-20260419180421"
    )
    assert v["CT_URL"].endswith(
        "/PHerc0268/volumes/20251110183117-8.640um-1.2m-116keV-masked.zarr"
    )


def test_its_band_is_the_middle_1500_slices_of_the_tracked_range_and_inside_the_estimate(
    tmp_path,
):
    tracked = (4500, 14833)  # extract.json effective_z_bounds, read 2026-12-13
    estimate = (4500, 14750)  # the estimate's 42 control points, every 250 slices
    middle = (tracked[0] + tracked[1]) // 2
    band = (middle - 750, middle + 750)
    assert band == (8916, 10416)
    assert estimate[0] <= band[0] and band[1] <= estimate[1]
    v = _env(tmp_path, FL_SCROLL="PHerc0268", FL_Z_BEGIN="8916", FL_Z_END="10416")
    assert (v["Z_BEGIN"], v["Z_END"]) == ("8916", "10416")
    # band +/- 64 slices: surface level 1 (384 level-0 slices a chunk, one spare each side), CT level 1 (256),
    # lasagna group 2 (128)
    assert (v["SURF_CHUNKS"], v["CT_CHUNKS"], v["LASAGNA_CHUNKS"]) == (
        "22 28",
        "34 40",
        "69 81",
    )


def test_the_other_scrolls_are_unchanged(tmp_path):
    for scroll, volume, scan in (
        ("PHerc0191", "20250821151635", "9.362um-1.2m-113keV"),
        ("PHerc0257", "20250821151750", "9.362um-1.2m-113keV"),
        ("PHerc0800", "20250521135224", "8.640um-1.2m-116keV"),
    ):
        v = _env(tmp_path, FL_SCROLL=scroll)
        assert (v["VOLUME_ID"], v["SCAN"]) == (volume, scan)
