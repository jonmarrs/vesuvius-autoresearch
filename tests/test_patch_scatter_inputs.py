"""Study isolation and data-dependent reporting for the real-patch scatter probe."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest
import tifffile

from scripts import probe_real_patch_scatter as scatter


def _study(root, name="patch", offset=10):
    patch = root / name
    patch.mkdir(parents=True)
    points = [{"z": z, "x": offset, "y": 20} for z in (1, 100)]
    (root / "umbilicus.json").write_text(json.dumps({"control_points": points}))
    i, j = np.mgrid[:3, :4]
    for coord, grid in zip("xyz", (offset + 100 + j, 20 + i, 10 + i), strict=True):
        tifffile.imwrite(patch / f"{coord}.tif", grid.astype(np.float32))
    return patch


def test_patch_discovery_is_literal_and_sorted(tmp_path):
    root = tmp_path / "run[1]"
    _study(tmp_path / "run1", "neighbor")
    b = _study(root, "b")
    a = _study(root, "a")
    _study(root, ".partial")
    assert scatter.patch_dirs(root) == [str(a), str(b)]


def test_collect_uses_axis_beside_patches(tmp_path):
    root = tmp_path / "study"
    _study(root, offset=1320)
    patches, _ = scatter.collect(root)
    expected = np.median(np.hypot(100 + np.arange(4), np.arange(3)[:, None]))
    assert patches[0]["median_radius"] == pytest.approx(expected)


def test_missing_coordinate_cannot_come_from_neighbor(tmp_path, monkeypatch):
    _study(tmp_path / "run1")
    patch = _study(tmp_path / "run?")
    (patch / "x.tif").unlink()
    read = tifffile.imread

    def read_single(path):
        # A string containing '?' can trigger an unbounded glob expansion in tifffile.
        assert isinstance(path, Path)
        return read(path)

    monkeypatch.setattr(tifffile, "imread", read_single)
    with pytest.raises(FileNotFoundError):
        scatter.load_patch(patch)


def test_mismatched_grids_are_not_broadcast(tmp_path):
    patch = _study(tmp_path)
    tifffile.imwrite(patch / "y.tif", np.ones((1, 4), dtype=np.float32))
    with pytest.raises(ValueError, match="patch"):
        scatter.load_patch(patch)


def test_nonfinite_cell_is_invalid(tmp_path):
    patch = _study(tmp_path)
    x = np.ones((3, 4), dtype=np.float32)
    x[0, 0] = np.inf
    tifffile.imwrite(patch / "x.tif", x)
    *_, valid = scatter.load_patch(patch)
    assert valid.sum() == 11


def test_report_does_not_assume_low_scatter_or_a_specific_window():
    step = (22 / 12, 4)
    patch = {
        "name": "p",
        "shape": (12, 16),
        "valid_frac": 1,
        "step": step,
        "median_radius": 10,
    }
    best, med = scatter.closest_window([patch])
    assert best == (12, 16)
    report = scatter.format_report(
        [patch], {(12, 16, 1): np.array([5.0, 6.0])}, best, med
    )
    assert "median 5.500" in report
    assert "100.00%" in report
    assert "sits below" not in report
    assert "five to fifteen times" not in report


def test_cli_uses_one_study_for_all_inputs(tmp_path, monkeypatch, capsys):
    root = tmp_path / "run[1]"
    _study(root, "selected")
    _study(tmp_path / "run1", "neighbor")
    monkeypatch.setattr(sys, "argv", ["scatter", "--root", str(root)])
    scatter.main()
    report = capsys.readouterr().out
    assert "selected" in report
    assert "neighbor" not in report


@pytest.mark.parametrize(
    "points", [[], [{"z": 1}], [{"x": 1, "y": 2, "z": float("nan")}]]
)
def test_cli_rejects_invalid_axis(tmp_path, monkeypatch, capsys, points):
    _study(tmp_path)
    (tmp_path / "umbilicus.json").write_text(json.dumps({"control_points": points}))
    monkeypatch.setattr(sys, "argv", ["scatter", "--root", str(tmp_path)])
    with pytest.raises(SystemExit) as error:
        scatter.main()
    assert error.value.code == 2
    assert "umbilicus.json" in capsys.readouterr().err


@pytest.mark.parametrize("step", [(0, 1), (1, np.nan)])
def test_unmeasurable_extent_has_no_comparable_window(step):
    with pytest.raises(ValueError, match="grid steps"):
        scatter.closest_window([{"step": step}])


def test_no_sample_is_reported_explicitly(tmp_path):
    _study(tmp_path)
    patches, _ = scatter.collect(tmp_path)
    best, med = scatter.closest_window(patches)
    report = scatter.format_report(patches, {}, best, med)
    assert "No fully valid plane-fit windows" in report
