"""Tests for the slice-profile readers' corrupt-input refusal.

THR=128 is a cut on a 0-255 grayscale layer, and the composite-versus-
scored-ink comparison is only as good as the counts fed to it. Before
these guards an RGB or uint16 layer was profiled as if it were uint8
grayscale, shape-mismatched layers broadcast in the max-composite, and a
bool/float/non-positive total_fg_pixels printed as a plausible count
(or, as a string, crashed the table) instead of being refused by name.
"""

import json
import os
import sys

import numpy as np
import pytest
from PIL import Image

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_REPO, "scripts"))

import analyse_slice_profiles as mod  # noqa: E402


def _arm(tmp_path, arrays):
    d = tmp_path / "meshes/concat/w120-129_flat/ink"
    d.mkdir(parents=True)
    for k, a in enumerate(arrays):
        Image.fromarray(a).save(d / f"{k:02d}.tif")
    return tmp_path


def _uint8(value=10, shape=(4, 4)):
    return np.full(shape, value, np.uint8)


def test_valid_uint8_layers_profile_as_before(tmp_path):
    arm = _arm(tmp_path, [_uint8(10 * k) for k in range(5)])
    rows = mod.profile(arm)
    assert [r["slice"] for r in rows] == list(range(5))
    assert [r["mean"] for r in rows] == [0.0, 10.0, 20.0, 30.0, 40.0]
    assert all(r["frac_bright"] == 0.0 for r in rows)
    bright = _arm(tmp_path / "b", [_uint8(200)] * 5)
    assert mod.profile(bright)[0]["frac_bright"] == 1.0


@pytest.mark.parametrize(
    "bad",
    [
        np.full((4, 4, 3), 200, np.uint8),  # RGB: channels averaged in
        np.full((4, 4), 1000, np.uint16),  # uint16: nearly all > THR
        np.full((4, 4), 0.5, np.float32),  # float 0-1: none > THR
    ],
)
def test_non_uint8_grayscale_layers_are_refused_by_name(tmp_path, bad):
    arm = _arm(tmp_path, [_uint8()] * 4 + [bad])
    with pytest.raises(SystemExit, match="04.tif.*refused"):
        mod.profile(arm)


def test_shape_mismatched_layers_are_refused_not_broadcast(tmp_path):
    arm = _arm(tmp_path, [_uint8()] * 4 + [_uint8(shape=(2, 4))])
    with pytest.raises(SystemExit, match="04.tif.*differs from slice 0"):
        mod.layers(arm)


def test_corrupt_layer_is_refused_by_name(tmp_path):
    arm = _arm(tmp_path, [_uint8()] * 5)
    (arm / "meshes/concat/w120-129_flat/ink/02.tif").write_bytes(b"not a tif")
    with pytest.raises(SystemExit, match="02.tif.*refused"):
        mod.profile(arm)


def _metrics(tmp_path, arm, text):
    d = tmp_path / f"flat_study_{arm}" / "ink_metric"
    d.mkdir(parents=True)
    (d / "metrics.json").write_text(text)
    return tmp_path


def test_valid_fg_count_is_returned(tmp_path):
    root = _metrics(
        tmp_path, "zero", json.dumps({"summary": {"total_fg_pixels": 12345}})
    )
    assert mod.fg_pixels(root, "zero") == 12345


@pytest.mark.parametrize("value", [True, 1.5, "12345", 0, -7, None, [12345]])
def test_corrupt_fg_counts_are_refused_by_name(tmp_path, value):
    root = _metrics(tmp_path, "in", json.dumps({"summary": {"total_fg_pixels": value}}))
    with pytest.raises(SystemExit, match="in: total_fg_pixels.*refused"):
        mod.fg_pixels(root, "in")


@pytest.mark.parametrize(
    "text",
    [
        '{"summary": {"total_fg_pixels": NaN}}',
        '{"summary": {}}',
        "not json",
    ],
)
def test_corrupt_metrics_files_are_refused_by_name(tmp_path, text):
    root = _metrics(tmp_path, "out", text)
    with pytest.raises(SystemExit, match="out: corrupt metrics.*refused"):
        mod.fg_pixels(root, "out")
