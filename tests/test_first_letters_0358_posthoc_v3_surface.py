"""Finding 151's post hoc scripts: the turned-page control and the surroundings table, on made-up surfaces."""

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "repro/first_letters/pherc0358_winner"))

import posthoc_turned_x5c as turned  # noqa: E402
import posthoc_v3_surroundings as around  # noqa: E402
import v3_on_winner_surface as ws  # noqa: E402

SHAPE = (60, 80)


def _wave(rows: np.ndarray, cols: np.ndarray) -> np.ndarray:
    """A smooth map over the chart, in nodes."""
    return np.sin(rows / 3.0) + np.cos(cols / 4.0) + 0.02 * rows - 0.01 * cols


@pytest.mark.parametrize("deg", [0.0, 30.0, -157.0, 168.0])
@pytest.mark.parametrize("mirrored", [True, False])
def test_the_turned_page_reads_back_the_chart(deg, mirrored):
    zone = np.zeros(SHAPE, bool)
    zone[10:50, 15:65] = True
    m = turned.matrix(deg, mirrored)
    assert np.linalg.det(m) == pytest.approx(-1 if mirrored else 1)
    pg = turned.page(zone, m)
    # the page as our renderer makes it: pixel p samples node (p + 0.5) / 4
    u, v = (np.mgrid[0 : pg["shape"][0] * 4, 0 : pg["shape"][1] * 4] + 0.5) / 4
    i = pg["first"][0] + m[0, 0] * u + m[0, 1] * v
    j = pg["first"][1] + m[1, 0] * u + m[1, 1] * v
    off = {"rows": np.full(SHAPE, 1.0), "cols": np.full(SHAPE, -2.0)}  # chart pixels
    got = turned.read_page(_wave(i, j), np.ones(i.shape, bool), m, pg, off)
    r, c = np.nonzero(zone)
    np.testing.assert_allclose(got[zone], _wave(r + 0.25, c - 0.5), atol=0.02)


def test_the_resampled_mesh_lies_on_the_surface_and_drops_holes():
    i, j = np.mgrid[0 : SHAPE[0], 0 : SHAPE[1]].astype(float)
    ref = np.stack([100 + 4 * j, 200 + 4 * i, 300 + 0.5 * i + 0.25 * j], -1)
    valid = np.ones(SHAPE, bool)
    valid[30, 40] = False
    zone = np.zeros(SHAPE, bool)
    zone[20:40, 30:50] = True
    m = turned.matrix(168.0, True)
    xyz, ok = turned.resample(ref, valid, m, turned.page(zone, m))
    x, y, z = xyz[ok].T
    np.testing.assert_allclose(z, 300 + 0.5 * (y - 200) / 4 + 0.25 * (x - 100) / 4)
    near = np.hypot((x - 100) / 4 - 40, (y - 200) / 4 - 30)
    assert near.min() >= 1.0 - 1e-9  # nothing interpolated from the hole
    assert (xyz[~ok] == -1).all() and 0 < ok.sum() < ok.size


@pytest.mark.parametrize("deg, mirrored", [(20.0, True), (-157.0, True), (40.0, False)])
def test_the_layout_is_measured_back(monkeypatch, deg, mirrored):
    monkeypatch.setattr(ws.sv, "MIN_CELLS", 10)
    i, j = np.mgrid[0:20, 0:20].astype(float)
    ref = np.stack([4 * j, 4 * i, 0 * i], -1)
    m = turned.matrix(deg, mirrored)
    u, v = np.mgrid[0:20, 0:20].astype(float)
    ours = np.stack([4 * (m[1, 0] * u + m[1, 1] * v), 4 * (m[0, 0] * u + m[0, 1] * v), 0 * u], -1)  # fmt: skip
    inner = np.zeros((20, 20), bool)
    inner[2:18, 2:18] = True
    p = {"ref": ref, "valid": np.ones((20, 20), bool), "near": ["w001"], "carried": inner,
         "which": np.where(inner, 0, -1), "cell": np.arange(400).reshape(20, 20),
         "sides": [{"points": ours, "ok": np.ones((20, 20), bool)}]}  # fmt: skip
    got = turned.layout(p)
    assert got["mirrored"] is mirrored
    assert got["columns_turned_deg"] == pytest.approx(deg)


def test_the_surroundings_count_the_cells_own_winding_on_the_sheet():
    which = np.zeros((9, 9), int)
    which[:, 5:] = 1
    on_sheet = np.ones((9, 9), bool)
    on_sheet[3, 3] = False
    zone = np.ones((9, 9), bool)
    zone[0] = False
    got = around.surroundings(which, on_sheet, zone, 3)
    assert got[4, 1] == pytest.approx(1.0)
    assert got[4, 4] == pytest.approx(5 / 9)  # 3 of 9 are the other winding's, 1 is off
    assert got[1, 1] == pytest.approx(1.0)  # the row outside the zone does not count
    which[4, 4] = -1
    assert np.isnan(around.surroundings(which, on_sheet, zone, 3)[4, 4])
