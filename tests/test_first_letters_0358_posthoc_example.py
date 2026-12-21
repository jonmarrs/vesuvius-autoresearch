"""Finding 149's post hoc example: cells land on the reading image's own pixels, and the two measures read right."""

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "repro/first_letters/pherc0358_winner"


@pytest.fixture(scope="module")
def ex():
    sys.path.insert(0, str(HERE))
    spec = importlib.util.spec_from_file_location(
        "posthoc_example", HERE / "posthoc_example.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "flip_ud, flip_lr", [(False, False), (False, True), (True, False), (True, True)]
)
def test_a_cell_is_painted_on_its_own_pixels_in_the_turned_image(ex, flip_ud, flip_lr):
    lat = ex.sv.analysis.LATTICE
    rng = np.random.default_rng(0)
    image = rng.integers(1, 255, (40, 64)).astype(np.uint8)  # the map's pixels
    cells_c = image.shape[1] // lat
    cell = np.array([3 * cells_c + 5, 7 * cells_c + 0, 0 * cells_c + 15])
    turn = {"flip_ud": flip_ud, "flip_lr": flip_lr}
    reading = image[::-1] if flip_ud else image
    reading = reading[:, ::-1] if flip_lr else reading
    r0, c0 = ex.cell_pixels(cell, cells_c)
    rr, cc = ex.reading_pixels(r0, c0, image.shape, turn)
    rr = rr - (lat - 1) * flip_ud
    cc = cc - (lat - 1) * flip_lr
    for k in range(cell.size):
        block_map = image[r0[k] : r0[k] + lat, c0[k] : c0[k] + lat]
        block_reading = reading[rr[k] : rr[k] + lat, cc[k] : cc[k] + lat]
        assert sorted(block_map.ravel()) == sorted(block_reading.ravel())
    painted = (
        ex.paint(image.shape, rr, cc, np.zeros((cell.size, 3), np.uint8))[..., 0] == 0
    )
    assert painted.sum() == cell.size * lat * lat


@pytest.mark.parametrize("degrees", [0.0, 30.0, -45.0, 80.0])
def test_the_text_line_direction_is_recovered(ex, degrees):
    ii, jj = np.meshgrid(np.arange(20), np.arange(30), indexing="ij")
    ii, jj = ii.ravel(), jj.ravel()
    t = math.radians(degrees)
    step = 2.0 * ex.sv.PX_PER_NODE  # 2 pixels a voxel
    rows = 500 - step * jj * math.sin(t) + step * ii * math.cos(t)
    cols = 100 + step * jj * math.cos(t) + step * ii * math.sin(t)
    got = ex.line_direction(ii, jj, rows, cols, np.ones(ii.size, bool))
    assert got["text_line_angle_degrees"] == pytest.approx(degrees, abs=0.1)
    assert got["pixels_per_voxel_along_lines"] == pytest.approx(2.0, abs=1e-3)
    assert got["affine_rms_pixels"] < 0.1
    reversed_chart = ex.line_direction(
        ii, -jj, rows, cols, np.ones(ii.size, bool)
    )  # a mirrored chart
    assert reversed_chart["text_line_angle_degrees"] == pytest.approx(degrees, abs=0.1)


def test_a_place_on_the_bright_pixels_stands_out_and_one_on_noise_does_not(ex):
    rng = np.random.default_rng(1)
    crop = rng.integers(1, 200, (100, 100)).astype(np.uint8)
    crop[:, :5] = 0  # off the surface
    mask = np.zeros(crop.shape, bool)
    mask[30:60, 30:60] = True  # 900 pixels, more than the brightest 5% (475)
    plain = ex.stands_out(crop, mask)
    assert plain["place_share_of_brightest_5pct"] == pytest.approx(
        plain["place_share_of_surface"], abs=0.03
    )
    crop[30:60, 30:60] = 255
    lit = ex.stands_out(crop, mask)
    assert lit["place_share_of_brightest_5pct"] == 1.0 and lit[
        "place_share_of_surface"
    ] == pytest.approx(900 / 9500, abs=1e-4)  # rounded to 4 places
