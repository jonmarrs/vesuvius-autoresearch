"""v3_on_winner_surface.py (finding 151): Reader V3 on the winners' surface against ours, on finding 149's planes."""

import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "repro/first_letters/pherc0358_winner"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "repro/first_letters/eligible_band"))

import render_frame  # noqa: E402
import v3_on_winner_surface as ws  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "f149_fixtures", ROOT / "tests/test_first_letters_0358_studio_vs_winners.py"
)
f149 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(f149)
sv, v3m = ws.sv, ws.v3m
GRID = (f149.ROWS, f149.COLS)
CANVAS = (f149.ROWS * 4, f149.COLS * 4)


def _raw(values: np.ndarray) -> np.ndarray:
    return np.clip(np.rint(64 + 128 * values), 0, 255).astype(np.uint8)


def _render(field: np.ndarray, x0: float, y0: float, shape: tuple[int, int]) -> np.ndarray:  # fmt: skip
    """A map on one of the renderer's canvases, 1 voxel a pixel: pixel p samples the grid at p + 0.5 pixels."""
    from scipy.ndimage import map_coordinates

    py, px = np.mgrid[0 : shape[0], 0 : shape[1]] + 0.5
    at = [y0 + py - f149.Y0, x0 + px - f149.X0]
    return 0.5 + 0.15 * map_coordinates(field, at, order=3)


def _noise(shape, amount: float) -> np.ndarray:
    from scipy import ndimage

    n = ndimage.gaussian_filter(
        np.random.default_rng(7).standard_normal(shape), 6.0, mode="wrap"
    )
    return amount * 0.15 * n / n.std()


def _setup(tmp: Path, surface_noise: float = 0.0, x5c_noise: float = 0.0, x5c_dx: int = 0,
           our_z: float = 9001.0, zero_block: bool = False) -> Path:  # fmt: skip
    import cv2
    import zarr

    f149._setup(tmp, our_z=our_z)
    names = {n: "cons_rv3tta" for n in ws.THEIR_DEPTHS.values()}
    z = dict(np.load(tmp / "maps.npz"))
    z |= {n: z[src] for n, src in names.items()} | {
        "rv3_op00_reverse_r90": z["cons_rv3tta"]
    }
    np.savez(tmp / "maps.npz", **z)
    field, other = f149._field(1), f149._field(3)
    v3, maps = tmp / "v3", tmp / "x5c_maps"
    v3.mkdir()
    maps.mkdir()
    shape = (f149.OUR_ROWS * 20, f149.OUR_COLS * 20)
    for w in ("w001", "w002"):
        truth, wrong = (_render(f, 1960, 2960, shape) for f in (field, other))
        for d in v3m.DEPTHS:
            cv2.imwrite(str(v3m.v3_path(v3, w, d, "reverse")), _raw(truth + _noise(shape, surface_noise)))  # fmt: skip
            cv2.imwrite(str(v3m.v3_path(v3, w, d, "forward")), _raw(wrong))
    for d in ws.DEPTHS:
        cv2.imwrite(str(ws.x5c_path(maps, d, "reverse")),
                    _raw(_render(field, 2000 + x5c_dx, 3000, CANVAS) + _noise(CANVAS, x5c_noise)))  # fmt: skip
        cv2.imwrite(str(ws.x5c_path(maps, d, "forward")), _raw(_render(other, 2000, 3000, CANVAS)))  # fmt: skip
    data = np.ones((ws.SLICES, *CANVAS), np.uint8)
    if zero_block:
        data[3, 118:122, 158:162] = 0  # one layer empty over node (30, 40)
    g = zarr.open_group(str(tmp / "X5c_24.zarr"), mode="w")
    g.create_dataset("0", data=data, chunks=(ws.SLICES, 128, 128))
    return tmp


def _common(tmp: Path) -> list[str]:
    return [*f149._args(tmp), "--theirs", str(tmp / "maps.npz")]


def _run(tmp: Path, monkeypatch, expect: dict | None = None, flipped: str = "keep") -> dict:  # fmt: skip
    """The before step and the run; with `expect`, finding 150's cells and r are set to what the planes give."""
    monkeypatch.setattr(sv.wc, "X5C_VALID_NODES", f149.ROWS * f149.COLS)
    for k, v in (expect or {}).items():
        monkeypatch.setattr(ws, k, v)
    before, out = tmp / "before.json", tmp / "run" / "out.json"
    for old in (before, out):
        old.unlink(missing_ok=True)
    assert ws.main(["before", str(before), *_common(tmp), "--orient", str(tmp / "orient.json")]) == 0  # fmt: skip
    assert ws.main(["run", str(out), *_common(tmp), "--before", str(before), "--v3", str(tmp / "v3"),
                    "--x5c-maps", str(tmp / "x5c_maps"), "--x5c-render", str(tmp / "X5c_24.zarr"),
                    "--flipped", flipped, "--signs", str(tmp / "signs.json"),
                    "--images", str(tmp / "run" / "images")]) == 0  # fmt: skip
    return json.loads(out.read_text())


def _run_as_registered(tmp: Path, monkeypatch, **kw) -> dict:
    first = _run(tmp, monkeypatch, **kw)
    assert not first["checks"]["finding_150_r"] and first["verdict"] == "DOES_NOT_RUN"
    p = ws.pieces(_namespace(tmp))
    carried = _surface(tmp, p)
    cells = p["on_chart"] & np.isfinite(carried)
    r = ws.r_of(ws.analysis.highpass(p["theirs"], cells), carried, cells)
    return _run(tmp, monkeypatch, {"SURFACE_CELLS": int(cells.sum()), "SURFACE_R": r}, **kw)  # fmt: skip


def _namespace(tmp: Path):
    import argparse

    return argparse.Namespace(winner=tmp / "X5c.tifxyz", zone=tmp / "zone.json", read=tmp / "finals",
                              renders=tmp / "renders", maps=tmp / "maps", theirs=tmp / "maps.npz")  # fmt: skip


def _surface(tmp: Path, c: dict) -> np.ndarray:
    p = c["p"]
    maps = [{"s": v3m.lattice_map(tmp / "v3", n, "reverse", s["canvas"])}
            for n, s in zip(p["near"], p["sides"], strict=True)]  # fmt: skip
    return ws.f121.carry(maps, p["which"], p["cell"])["s"]


def test_a_noisy_surface_under_a_clean_x5c_costs(tmp_path, monkeypatch):
    out = _run_as_registered(_setup(tmp_path, surface_noise=1.0), monkeypatch)
    reg = out["registered"]
    assert all(out["checks"].values()), out["checks"]
    assert out["verdict"] == "OUR_SURFACE_COSTS", reg
    assert reg["difference"] == round(reg["r"] - reg["our_surface_r_same_cells"], 4)
    assert reg["difference_bootstrap_95"]["low"] > 0
    assert (tmp_path / "run/images/x5c_our_v3.png").exists()


def test_two_clean_surfaces_read_at_the_same_offsets_differ_by_little(
    tmp_path, monkeypatch
):
    """The transfer's offsets take both down together; without them X5c would seem the better surface."""
    out = _run_as_registered(_setup(tmp_path), monkeypatch)
    reg, all_cells = out["registered"], out["described"]["all_cells"]
    assert out["verdict"] == "OUR_SURFACE_IS_NOT_THE_LIMIT", reg
    assert abs(reg["difference"]) < 0.03
    assert (
        all_cells["x5c_direct"] > 0.98 > 0.95 > all_cells["x5c_at_the_transfers_offsets"]
    )  # fmt: skip


def test_a_flip_other_than_the_before_steps_does_not_run(tmp_path, monkeypatch):
    out = _run_as_registered(_setup(tmp_path), monkeypatch, flipped="flip")
    assert not out["checks"]["render_flipped_as_the_before_step_says"]
    assert out["verdict"] == "DOES_NOT_RUN"


def test_a_map_three_pixels_off_the_chart_does_not_run(tmp_path, monkeypatch):
    out = _run_as_registered(_setup(tmp_path, x5c_dx=3), monkeypatch)
    assert (out["alignment"]["rows"], out["alignment"]["cols"]) == (0, -3)
    assert out["verdict"] == "DOES_NOT_RUN"


def test_a_cell_our_render_does_not_cover_is_left_out(tmp_path, monkeypatch):
    whole = _run(_setup(tmp_path / "a"), monkeypatch)["cells"]
    assert _run(_setup(tmp_path / "b", zero_block=True), monkeypatch)["cells"] == whole - 1  # fmt: skip


@pytest.mark.parametrize("our_z, expected", [(9001.0, 1.0), (8998.0, -2.0)])
def test_the_offsets_are_the_transfers(tmp_path, monkeypatch, our_z, expected):
    monkeypatch.setattr(sv.wc, "X5C_VALID_NODES", f149.ROWS * f149.COLS)
    c = ws.pieces(_namespace(_setup(tmp_path, our_z=our_z)))
    off, on = c["off"], c["p"]["carried"]
    on = on & np.isfinite(off["rows"])
    assert int(on.sum()) == (f149.ROWS - 2) * (f149.COLS - 2)
    # our cells' centres sit at 1960 + 4c + 2 by the renderer's rule, X5c's nodes at 2000 + 4j
    np.testing.assert_allclose(off["rows"][on], 2.0, atol=1e-3)
    np.testing.assert_allclose(off["cols"][on], 2.0, atol=1e-3)
    np.testing.assert_allclose(off["normal"][on], expected, atol=1e-3)
    inner = on & np.isfinite(off["cosine"])
    np.testing.assert_allclose(off["cosine"][inner], 1.0, atol=1e-6)


def test_the_offsets_follow_the_surface_when_it_is_stretched_and_turned():
    i, j = np.mgrid[0:9, 0:9].astype(float)
    # rows step 5 voxels along y, columns 3 voxels along x and 1 along y: not orthogonal
    ref = np.stack([3 * j, 5 * i + j, 0 * i], -1)
    here = (4, 4)
    want_rows, want_cols = 0.75, -1.25  # in pixels, a quarter of a node each
    q = ref[here] + want_rows / 4 * np.array([0, 5, 0]) + want_cols / 4 * np.array([3, 1, 0]) + [0, 0, 2]  # fmt: skip
    # our cell (1, 1) is centred on pixel 5.5, grid coordinate 6 / 20, of a plane through q
    r, c = np.mgrid[0:3, 0:3] - 0.3
    xyz = q + np.stack([20 * c, 20 * r, 0 * r], -1)
    points = xyz[:1, :1] + np.stack([*np.mgrid[0:3, 0:3][::-1] * 4.0, np.zeros((3, 3))], -1)  # fmt: skip
    which = np.full((9, 9), -1)
    which[here] = 0
    p = {"ref": ref, "valid": np.ones((9, 9), bool), "carried": which == 0, "which": which,
         "cell": np.full((9, 9), 4), "sides": [{"points": points, "ok": np.ones((3, 3), bool), "xyz": xyz}]}  # fmt: skip
    off = ws.offsets(p)
    assert off["rows"][here] == pytest.approx(want_rows)
    assert off["cols"][here] == pytest.approx(want_cols)
    assert abs(off["normal"][here]) == pytest.approx(2.0)
    assert np.isnan(off["rows"][3, 3])


def test_read_at_is_finding_149s_cell_at_no_offset_and_moves_with_the_offset():
    rng = np.random.default_rng(0)
    image = rng.random((37, 45))
    valid = np.ones(image.shape, bool)
    valid[20, 30] = False
    grid = (10, 12)
    zero = np.zeros(grid)
    want, ok = sv.chart_cells(image, valid, grid)
    got = ws.read_at(image, valid, zero - 0.5, zero - 0.5, ws.CHART)
    np.testing.assert_array_equal(np.isfinite(got), ok)
    np.testing.assert_allclose(got[ok], want[ok])
    np.testing.assert_array_equal(ws.read_at(image, valid, zero, zero, ws.OURS), got)
    moved = ws.read_at(image, valid, zero + 1, zero - 1, ws.OURS)
    assert moved[3, 3] == pytest.approx(image[11:15, 9:13].mean())
    half = ws.read_at(image, valid, zero + 0.5, zero, ws.OURS)
    assert half[3, 3] == pytest.approx((image[10:14, 10:14].mean() + image[11:15, 10:14].mean()) / 2)  # fmt: skip
    assert np.isnan(ws.read_at(image, valid, zero * np.nan, zero, ws.OURS)).all()


def test_a_cells_centre_is_where_the_renderer_samples_it():
    i, j = np.mgrid[0:4, 0:5].astype(float)
    s = {"xyz": np.stack([20 * j, 20 * i, 0 * i], -1), "points": np.zeros((20, 25, 3))}
    # cell (7, 11): pixels 28..31 by 44..47, sampled at 28.5..31.5 and 44.5..47.5 voxels
    np.testing.assert_allclose(ws.block_centres(s, np.array([7 * 25 + 11])), [[46.0, 30.0, 0.0]])  # fmt: skip


def test_at_depth_is_linear_between_maps_and_held_at_the_ends():
    stack = {-0.5: np.zeros((1, 5)), 0.5: np.ones((1, 5)), 2.5: np.full((1, 5), 3.0)}
    where = np.array([[-9.0, 0.0, 0.5, 1.5, 9.0]])
    assert ws.at_depth(stack, where).tolist() == [[0.0, 0.5, 1.0, 2.0, 3.0]]


@pytest.mark.parametrize(
    "cosines, renders, expected",
    [
        ((0.9, 0.8), ("flip", "flip"), True),
        ((-0.9, -0.8), ("flip", "flip"), False),
        ((0.9, 0.8), ("keep", "keep"), False),
        ((-0.9, -0.8), ("keep", "keep"), True),
        ((0.9, -0.8), ("flip", "keep"), True),
        ((0.9, -0.8), ("flip", "flip"), None),
    ],
)
def test_x5c_is_flipped_to_match_the_band_renders(cosines, renders, expected):
    which = np.repeat([[0], [1]], sv.MIN_CELLS, axis=1)
    p = {"near": ["a", "b"], "which": which, "carried": np.ones(which.shape, bool)}
    orient = {"windings": {n: {"render": r} for n, r in zip("ab", renders, strict=True)}}  # fmt: skip
    off = {"cosine": np.where(which == 0, *cosines)}
    assert ws.flip_of(p, orient, off)["flip"] is expected
    p["carried"][1, 0] = False  # too few cells: the second winding has no vote
    if expected is None:
        assert ws.flip_of(p, orient, off)["flip"] is True


def test_the_offset_along_the_render_normal_turns_with_the_flip():
    off = {"normal": np.array([1.0, -2.0])}
    assert ws.along_render(off, False).tolist() == [1.0, -2.0]
    assert ws.along_render(off, True).tolist() == [-1.0, 2.0]


@pytest.mark.parametrize(
    "r, slid, rev, other, surface, low, expected",
    [
        (0.90, 0.1, 0.0, 0.0, 0.7159, 0.05, "OUR_SURFACE_COSTS"),
        (0.8159, 0.1, 0.0, 0.0, 0.7159, 0.05, "OUR_SURFACE_COSTS"),
        (0.90, 0.1, 0.0, 0.0, 0.7159, -0.01, "BETWEEN"),
        (0.80, 0.1, 0.0, 0.0, 0.7159, 0.05, "BETWEEN"),
        (0.7659, 0.1, 0.0, 0.0, 0.7159, 0.01, "OUR_SURFACE_IS_NOT_THE_LIMIT"),
        (0.60, 0.1, 0.0, 0.0, 0.7159, -0.2, "OUR_SURFACE_IS_NOT_THE_LIMIT"),
        (0.90, 0.46, 0.0, 0.0, 0.7159, 0.05, "X5C_NOT_CLEAR"),
        (0.90, 0.1, -0.46, 0.0, 0.7159, 0.05, "X5C_NOT_CLEAR"),
        (0.90, 0.1, 0.0, 0.46, 0.7159, 0.05, "X5C_NOT_CLEAR"),
        (None, 0.1, 0.0, 0.0, 0.7159, 0.05, "DOES_NOT_RUN"),
        (0.90, 0.1, 0.0, None, 0.7159, 0.05, "DOES_NOT_RUN"),
    ],
)
def test_the_registered_table(r, slid, rev, other, surface, low, expected):
    numbers = {"r": r, "control_slid": {"largest_absolute": slid}, "control_reversed_depth": rev,
               "control_other_order": other}  # fmt: skip
    assert ws.verdict(numbers, surface, low) == expected


@pytest.mark.parametrize("move, passed", [((0, 0), True), ((1, -1), True), ((-2, 0), False)])  # fmt: skip
def test_the_best_shift_is_the_move_that_was_made(move, passed):
    theirs = f149._field(5)[:120, :150]
    ours = np.roll(theirs, move, axis=(0, 1))
    got = ws.best_shift(ours, theirs, np.ones(theirs.shape, bool))
    assert (got["rows"], got["cols"], got["passed"]) == (*move, passed)


def test_the_sign_boxes_share_of_the_brightest_cells():
    values = np.arange(1000.0).reshape(10, 100)
    cells = np.ones(values.shape, bool)
    signs = np.zeros(values.shape, bool)
    signs[9] = True  # a tenth of the cells, all of the brightest 5%
    assert ws.bright_ratio(values, cells, signs) == 10.0


def test_the_scripts_windows_are_the_frames():
    text = (HERE / "run_reader_v3_x5c.sh").read_text()
    depths = re.search(r"^for d in (.*); do$", text, re.M).group(1)
    assert tuple(map(int, depths.split())) == ws.DEPTHS
    assert '--layer-start "$(( d + 4 ))" --layer-end "$(( d + 21 ))"' in text
    for d in ws.DEPTHS:
        first = render_frame.frame_index(ws.SLICES, d + 25)
        assert first == d + 4 and first + 17 == d + 21 <= ws.SLICES
        assert ws.x5c_path(Path("m"), d, "reverse").name == f"X5c_24__reader_v3__L66s{d + 25}_reverse.tif"  # fmt: skip
    render = (HERE / "run_render_x5c.sh").read_text()
    assert f"--num-slices {ws.SLICES} " in render


def test_the_reader_is_called_as_in_finding_150():
    def call(name: str) -> str:
        text = (HERE / name).read_text()
        got = re.search(r"-m vesuvius\.ink_detection.*?--direction both", text, re.S)
        return re.sub(r"\s+", " ", got.group(0))

    assert call("run_reader_v3_x5c.sh") == call("run_reader_v3_band.sh")
