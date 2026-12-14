"""Keep spiral ROI estimates and fetch lists within the selected metadata sweep."""

import json
import sys

import numpy as np
import pytest

from scripts import select_spiral_patches as select, size_spiral_roi as size


def _meta(root, name, z0=14000, z1=15000):
    folder = root / "metas"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.json"
    path.write_text(json.dumps({"bbox": [[0, 0, z0], [1, 1, z1]], "area_vx2": 1}))
    return path


def _select(root, monkeypatch):
    monkeypatch.setattr(select, "DATA", str(root))
    output = root / "patches_in_roi.txt"
    monkeypatch.setattr(sys, "argv", ["select", "--out", str(output)])
    select.main()
    return output


def test_selection_reads_literal_root(tmp_path, monkeypatch):
    root = tmp_path / "run[1]"
    _meta(root, "patch")
    _meta(tmp_path / "run1", "patch", 10, 20)
    (root / "patch_dirs.txt").write_text("patch/\n")
    assert _select(root, monkeypatch).read_text() == "patch\n"


def test_sizing_reads_literal_root(tmp_path, monkeypatch, capsys):
    root = tmp_path / "run[1]"
    _meta(root, "patch")
    _meta(tmp_path / "run1", "patch", 10, 20)
    monkeypatch.setattr(size, "DATA", str(root))
    monkeypatch.setattr(
        size, "pool_profile", lambda: (np.array([1.0, 2.0, 3.0]), 4096, 3, 0, 3)
    )
    size.main()
    assert "Patch bbox z runs 14500-14500" in capsys.readouterr().out


@pytest.mark.parametrize(
    "bad", ["missing", "invalid_json", "nonfinite", "reversed", "short", "boolean"]
)
def test_stale_metadata_cannot_complete_sweep(tmp_path, monkeypatch, capsys, bad):
    _meta(tmp_path, "listed")
    _meta(tmp_path, "stale")
    (tmp_path / "patch_dirs.txt").write_text("listed/\nneeded\n")
    if bad == "invalid_json":
        _meta(tmp_path, "needed").write_text("{")
    elif bad == "nonfinite":
        _meta(tmp_path, "needed", float("nan"), 15000)
    elif bad == "reversed":
        _meta(tmp_path, "needed", 15000, 14000)
    elif bad == "boolean":
        _meta(tmp_path, "needed", True, 15000)
    elif bad == "short":
        _meta(tmp_path, "needed").write_text('{"bbox": [[]]}')
    output = tmp_path / "patches_in_roi.txt"
    output.write_text("previous\n")
    _select(tmp_path, monkeypatch)
    assert output.read_text() == "previous\n"
    assert "1 of 2 listed  (SWEEP INCOMPLETE)" in capsys.readouterr().out


def test_only_unique_listed_patches_at_inclusive_edges(tmp_path, monkeypatch):
    _meta(tmp_path, "z", 12000, 13056)
    _meta(tmp_path, "a", 18432, 19000)
    _meta(tmp_path, "outside", 18433, 19000)
    _meta(tmp_path, "stale")
    (tmp_path / "patch_dirs.txt").write_text("z/\na\nz\noutside/\n")
    assert _select(tmp_path, monkeypatch).read_text() == "a\nz\n"


def test_empty_listing_does_not_replace_fetch_list(tmp_path, monkeypatch):
    _meta(tmp_path, "stale")
    (tmp_path / "patch_dirs.txt").write_text("\n")
    output = tmp_path / "patches_in_roi.txt"
    output.write_text("previous\n")
    with pytest.raises(SystemExit) as error:
        _select(tmp_path, monkeypatch)
    assert error.value.code == 2
    assert output.read_text() == "previous\n"
