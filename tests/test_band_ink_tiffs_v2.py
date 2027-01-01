"""Pair publication for the standalone band ink converter, using synthetic maps."""

import json
import runpy
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import tifffile

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "repro/first_letters/submission/ink_tiffs_v2.py"
)
ink_tiffs = runpy.run_path(str(SCRIPT))["ink_tiffs"]


@pytest.fixture
def maps(tmp_path):
    reading, control = tmp_path / "reading.npy", tmp_path / "control.npy"
    values = np.arange(16, dtype=np.float32).reshape(4, 4)
    np.save(reading, values)
    np.save(control, values[::-1])
    return reading, control, (4, 4), tmp_path / "maps", "w"


def test_bad_control_leaves_empty_directory_ready_for_cli_retry(maps):
    reading, control, _, out, stem = maps
    out.mkdir()
    np.save(control, np.zeros((4, 5), np.float32))
    with pytest.raises(SystemExit, match="shape"):
        ink_tiffs(*maps)
    assert not list(out.iterdir())

    np.save(control, np.load(reading)[::-1])
    run = subprocess.run(
        [
            sys.executable,
            "-I",
            str(SCRIPT),
            str(reading),
            str(control),
            "--render-hw",
            "4",
            "4",
            "--out-dir",
            str(out),
            "--stem",
            stem,
        ],
        cwd=out.parent,
        capture_output=True,
        text=True,
        check=True,
    )
    result = json.loads(run.stdout)
    assert len(list(out.iterdir())) == 2
    for role, src, suffix in (
        ("reading", reading, "_reverse"),
        ("control", control, ""),
    ):
        name = f"w__studio__L66zc33.50{suffix}.tif"
        assert result[role] == {"source": src.name, "file": name, "shape": [4, 4]}
        np.testing.assert_array_equal(
            tifffile.imread(out / name), np.load(src), strict=True
        )
    with pytest.raises(SystemExit, match="exists"):
        ink_tiffs(*maps)


def test_partial_control_write_cleans_staging_and_allows_retry(maps, monkeypatch):
    _, _, _, out, _ = maps
    write = tifffile.imwrite

    def fail_control(path, values):
        assert not out.exists()
        if path.name.endswith("_reverse.tif"):
            return write(path, values)
        path.write_bytes(b"partial")
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(tifffile, "imwrite", fail_control)
        with pytest.raises(OSError, match="disk full"):
            ink_tiffs(*maps)
    assert not out.exists()
    assert not list(out.parent.glob(".ink-*"))
    ink_tiffs(*maps)
    assert len(list(out.iterdir())) == 2


def test_competing_output_survives_publication(maps, monkeypatch):
    _, _, _, out, _ = maps
    write = tifffile.imwrite

    def competing_write(path, values):
        write(path, values)
        if not out.exists():
            out.mkdir()
            (out / "other").write_bytes(b"keep")

    monkeypatch.setattr(tifffile, "imwrite", competing_write)
    with pytest.raises(OSError):
        ink_tiffs(*maps)
    assert list(out.iterdir()) == [out / "other"]
    assert (out / "other").read_bytes() == b"keep"
    assert not list(out.parent.glob(".ink-*"))


def test_refuse_stem_outside_staging_and_symlink_destination(maps):
    _, _, _, out, _ = maps
    with pytest.raises(SystemExit, match="stem"):
        ink_tiffs(*maps[:-1], str(out.parent / "escape"))
    assert not list(out.parent.glob("*.tif"))
    out.symlink_to(out.parent / "missing")
    with pytest.raises(SystemExit, match="exists"):
        ink_tiffs(*maps)
    assert out.is_symlink()
