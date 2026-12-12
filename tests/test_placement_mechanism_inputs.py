"""Keep placement inputs together even when a study name looks like a glob."""

import sys

import numpy as np
import pytest
import tifffile
from PIL import Image

from scripts import analyse_placement_mechanism as placement


def _arm(root, *, x=12, depth=3, mask=255):
    arm = root / "outer_curbase_s4"
    flat = arm / "meshes/concat/w120-129_flat"
    layers = flat / "ink"
    layers.mkdir(parents=True)
    for coord, value in zip("xyz", (x, 7, 14000), strict=True):
        tifffile.imwrite(flat / f"{coord}.tif", np.array([[value]], dtype=np.float32))
    predictions = arm / "ink_metric/predictions"
    predictions.mkdir(parents=True)
    Image.new("L", (10, 10), mask).save(predictions / "tile_mask.000.png")
    for k in range(5):
        tifffile.imwrite(
            layers / f"{k:02d}.tif", np.full((10, 10), int(k == depth), dtype=np.uint8)
        )
    return flat


@pytest.mark.parametrize("name", ["run[1]", "run?"])
def test_geometry_mask_and_depth_come_from_one_arm(tmp_path, name):
    _arm(tmp_path / "run1", x=97, depth=1, mask=0)
    flat = _arm(tmp_path / name)
    tifffile.imwrite(flat / "ink/05.tif", np.ones((10, 10), dtype=np.uint8))
    _, ink, layer, count, axis = placement._binned("curbase_s4", None, tmp_path / name)
    assert axis == (12, 7)
    assert ink.sum() == 100
    assert layer[count > 0].item() == 3


@pytest.mark.parametrize("missing", ["x.tif", "ink/02.tif"])
def test_neighbor_cannot_supply_missing_input(tmp_path, missing):
    _arm(tmp_path / "run1")
    root = tmp_path / "run?"
    flat = _arm(root)
    (flat / missing).unlink()
    with pytest.raises(ValueError, match="outer_curbase_s4"):
        placement._binned("curbase_s4", None, root)


def test_incomplete_stack_stops_all_before_writing(tmp_path, monkeypatch, capsys):
    flat = _arm(tmp_path)
    (flat / "ink/02.tif").unlink()
    monkeypatch.setattr(placement, "REPORTS", tmp_path)
    monkeypatch.setattr(placement, "PAIRS", (("curbase_s4", "curbase_s4"),))
    monkeypatch.setattr(
        sys, "argv", ["placement", "--spiral-out", str(tmp_path), "--all"]
    )
    with pytest.raises(SystemExit) as error:
        placement.main()
    assert error.value.code == 2
    assert "02.tif" in capsys.readouterr().err
    assert not list(tmp_path.glob("*.json"))


@pytest.mark.parametrize("bad_input", ["mask", "shape", "empty", "layer"])
def test_incompatible_inputs_identify_the_arm(tmp_path, bad_input):
    flat = _arm(tmp_path, x=0 if bad_input == "empty" else 12)
    if bad_input == "mask":
        mask = next(tmp_path.rglob("*.png"))
        Image.new("L", (9, 10)).save(mask)
    elif bad_input == "shape":
        tifffile.imwrite(flat / "y.tif", np.ones((1, 2), dtype=np.float32))
    elif bad_input == "layer":
        tifffile.imwrite(flat / "ink/02.tif", np.ones((9, 10), dtype=np.uint8))
    with pytest.raises(ValueError, match="outer_curbase_s4"):
        placement._binned("curbase_s4", None, tmp_path)


def test_non_layer_study_needs_no_depth_stack(tmp_path, monkeypatch):
    flat = _arm(tmp_path)
    (flat / "ink").rename(flat / "unused")

    def check_cache(cache, axis, rng):
        _, ink, layers, _ = cache["curbase_s4"]
        assert layers is None
        assert ink.sum() == 100
        return {}

    monkeypatch.setattr(placement, "REPORTS", tmp_path)
    monkeypatch.setattr(placement, "PAIRS", (("curbase_s4", "curbase_s4"),))
    monkeypatch.setitem(placement.TESTS, "sampling_density", (check_cache, "density"))
    monkeypatch.setattr(
        sys,
        "argv",
        ["placement", "--spiral-out", str(tmp_path), "--test", "sampling_density"],
    )
    assert placement.main() == 0
    assert (tmp_path / "density.json").exists()
