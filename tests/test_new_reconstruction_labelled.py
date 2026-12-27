"""PHerc. 1447's labelled windings: drawing a dense mesh, the mapping to the new volume, and the score against labels."""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path

import numpy as np
import pytest
from scipy import ndimage

HERE = Path(__file__).resolve().parents[1] / "repro" / "new_reconstruction"


@pytest.fixture(scope="module")
def tools():
    names = ("ct_store", "surface", "align", "render", "pack_layers", "labelled", "compare_labelled", "read_v5")  # fmt: skip
    before, path = {n: sys.modules.get(n) for n in names}, list(sys.path)
    sys.path.insert(0, str(HERE))
    loaded = {}
    try:
        for n in names:
            spec = importlib.util.spec_from_file_location(n, HERE / f"{n}.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[n] = module
            spec.loader.exec_module(module)
            loaded[n] = module
        yield types.SimpleNamespace(**loaded)
    finally:
        sys.path[:] = path
        for n, m in before.items():
            if m is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = m


class Box:
    """A volume held in memory."""

    def __init__(self, array):
        self.array, self.chunk, self.shape = array, 32, array.shape

    def block(self, start, size, only=None):
        out = np.zeros(size, np.uint8)
        lo = [max(s, 0) for s in start]
        hi = [min(s + n, m) for s, n, m in zip(start, size, self.shape, strict=True)]
        out[tuple(slice(a - s, b - s) for a, b, s in zip(lo, hi, start, strict=True))] = self.array[tuple(map(slice, lo, hi))]  # fmt: skip
        return out


def flat_sheet(z, rows, cols, step, start=20.0):
    """Nodes (zyx) of a sheet at height z, a node every `step` voxels."""
    y, x = np.meshgrid(start + step * np.arange(rows), start + step * np.arange(cols), indexing="ij")  # fmt: skip
    return np.stack([np.full_like(y, z), y, x], -1)


@pytest.fixture(scope="module")
def ct():
    v = ndimage.gaussian_filter(np.random.default_rng(0).normal(size=(80, 180, 180)), 1.5)  # fmt: skip
    return np.clip(128 + 40 * v / v.std(), 1, 255).astype(np.uint8)


@pytest.mark.parametrize("step", [4, 20])
def test_node_spacing_only_changes_where_the_nodes_are(tools, ct, step):
    nodes = flat_sheet(40.0, 1 + 120 // step, 1 + 120 // step, step)
    surface = tools.surface.Surface(nodes, step)
    assert surface.canvas == ((1 + 120 // step) * step,) * 2
    at, _, ok = surface.points(40, 40, 40, 40)
    assert ok.all() and np.allclose(at[0, 0], (40, 60.5, 60.5))
    drawn = surface.layers(Box(ct), 40, 40, 40, 40)
    want = ndimage.map_coordinates(ct.astype(np.float32), np.stack(np.meshgrid(40, 60.5 + np.arange(40), 60.5 + np.arange(40), indexing="ij")), order=1)  # fmt: skip
    assert np.abs(drawn[15].astype(float) - np.floor(want[0])).max() <= 1


def test_the_check_sees_layers_in_the_other_order(tools, ct):
    surface = tools.surface.Surface(flat_sheet(40.0, 34, 34, 4).repeat(1, 0), 4)
    surface.canvas = (257, 257)  # one block of 256, partly on the sheet
    ours = np.zeros((24, 257, 257), np.uint8)
    ours[:, :256, :256] = surface.layers(Box(ct), 0, 0, 256, 256, layers=24)
    seen = {}
    for name, layers in (("turned", ours[::-1]), ("same", ours)):
        surface_there = (layers > 0).mean() >= 0.2
        assert surface_there
        padded = np.maximum(layers, 1)  # so that the block counts as covered
        seen[name] = tools.labelled.check_published(surface, Box(ct), padded, blocks=1)
    assert seen["turned"]["equal"] == 1.0 and seen["turned"]["largest_difference"] == 0
    assert seen["same"]["equal"] < 0.5


def test_the_matrix_is_turned_the_right_way(tools):
    m = np.array(tools.labelled.START)
    new = np.array([[12000.0, 3000.0, 4000.0], [14000.0, 5000.0, 2500.0]])  # zyx
    old = (m[:, :3] @ new[:, ::-1].T + m[:, 3:]).T[:, ::-1]
    assert np.allclose(tools.labelled.matrix_mapping(m)(old), new)
    grid = old.reshape(2, 1, 3)
    assert np.allclose(tools.labelled.matrix_mapping(m)(grid), new.reshape(2, 1, 3))


def test_a_smooth_move_is_learnt_from_its_places(tools):
    rng = np.random.default_rng(1)

    def move(p):
        return np.stack([0.8 * np.sin(p[..., 0] / 170), 0.3 * np.cos(p[..., 1] / 300), 0 * p[..., 0]], -1)  # fmt: skip

    def places(n):
        return np.stack([rng.uniform(11000, 13000, n), rng.uniform(3000, 3400, n), rng.uniform(2000, 2400, n)], -1)  # fmt: skip

    at, there = places(1500), places(200)
    mapping = tools.labelled.smooth_mapping(at, move(at), smoothing=1.0, near=40)
    line = tools.labelled.matrix_mapping(tools.labelled.START)
    miss = np.linalg.norm(mapping(there) - line(there) - move(there), axis=1)
    assert np.median(miss) < 0.12 < np.median(np.linalg.norm(move(there), axis=1))
    rows = [{"at": p.tolist(), "left_by_matrix": m.tolist()} for p, m in zip(there, move(there), strict=True)]  # fmt: skip
    assert tools.labelled.left_over(mapping, rows)["median"] == pytest.approx(np.median(miss), abs=1e-3)  # fmt: skip


def test_auc_is_the_chance_that_ink_is_brighter(tools):
    c, rng = tools.compare_labelled, np.random.default_rng(2)
    ink = rng.random((700, 600)) < 0.3
    use = rng.random((700, 600)) < 0.5
    values = rng.normal(size=ink.shape) + 0.8 * ink
    values[~use] = 100  # what lies outside the mask says nothing
    got = c.auc(c.counts(values, ink, use).sum(0))
    a, b = values[use & ink], values[use & ~ink]
    want = np.searchsorted(np.sort(b), a).mean() / len(b)
    assert got == pytest.approx(want, abs=1e-3)
    flat = c.auc(c.counts(np.zeros(ink.shape), ink, use).sum(0))
    assert flat == pytest.approx(0.5)


def labelled_pair(c, gain, seed=3):
    rng, out = np.random.default_rng(seed), {}
    for w in c.WINDINGS:
        ink = ndimage.gaussian_filter(rng.normal(size=(2048, 2048)), 12) > 0.02
        use, noise = np.ones_like(ink), rng.normal(size=ink.shape)
        out[w] = {a: c.counts(noise + s * ink, ink, use) for a, s in (("old", 1.0), ("new", 1.0 + gain))}  # fmt: skip
    return out


@pytest.mark.parametrize(("gain", "want"), [(0.2, "NEW_READS_BETTER"), (-0.2, "OLD_READS_BETTER"), (0.0, "ABOUT_THE_SAME")])  # fmt: skip
def test_a_planted_change_gets_its_verdict(tools, gain, want):
    got = tools.compare_labelled.paired(labelled_pair(tools.compare_labelled, gain))
    assert got["verdict"] == want
    assert got["interval"][0] <= got["change"] <= got["interval"][1]
    assert got["windings"]["w058"]["squares"] == 16


def test_the_verdict_lines(tools):
    v = tools.compare_labelled.verdict
    assert v(0.012, 0.001, 0.022) == "NEW_READS_BETTER"
    assert v(0.008, 0.001, 0.015) == "NOT_SETTLED"  # sure, but smaller than the line
    assert v(0.012, -0.001, 0.025) == "NOT_SETTLED"
    assert v(0.001, -0.006, 0.008) == "ABOUT_THE_SAME"
    assert v(-0.02, -0.03, -0.01) == "OLD_READS_BETTER"


def test_the_run_end_to_end(tools, tmp_path, capsys):
    cv2 = pytest.importorskip("cv2")
    c, rng = tools.compare_labelled, np.random.default_rng(4)
    base = tmp_path / "p1447"
    for w in c.WINDINGS:
        ink = np.zeros((600, 1100), np.uint8)
        ink[100:500, 100:300] = ink[100:500, 700:900] = 255
        mask = np.zeros_like(ink)
        mask[50:550, 50:1050] = 1
        (base / "data" / w / "labels").mkdir(parents=True)
        for n, image in (("inklabels", ink), ("mask", mask)):
            cv2.imwrite(str(base / "data" / w / "labels" / f"{n}.png"), cv2.merge([image] * 3))  # fmt: skip
        for a, s in (("old", 1.0), ("new", 2.0)):
            for folder in (base / "layers" / a, base / "maps" / "v5"):
                folder.mkdir(parents=True, exist_ok=True)
            np.save(base / "layers" / a / f"{w}.npy", np.full((31, 600, 1100), 9, np.uint8))  # fmt: skip
            np.save(base / "maps" / "v5" / f"{a}_{w}.npy", (rng.normal(size=ink.shape) + s * (ink > 0)).astype(np.float32))  # fmt: skip
        np.save(
            base / "maps" / "v5" / f"published_{w}.npy", np.where(ink > 0, 0.9, 0.1)
        )
    out = tmp_path / "result.json"
    assert c.main([str(tmp_path), str(out), "--reader", "v5"]) == 0
    got = json.loads(out.read_text())
    v5 = got["readers"]["v5"]
    assert v5["as_released"]["change"] > 0.1
    assert v5["on_the_published_layers"] == {"w058": 1.0, "w060": 1.0}
    assert (
        got["guard"]["within_0.005"] is False
    )  # a perfect map is not the author's 0.883
    assert v5["both_maps_blurred"]["sigma_8"]["windings"]["w058"]["old"] > v5["as_released"]["windings"]["w058"]["old"]  # fmt: skip
    assert c.main([str(tmp_path), str(out), "--reader", "v5"]) == 2  # read once


def test_other_code_or_weights_are_refused(tools, tmp_path):
    package = tmp_path / "code" / "reader_v5"
    package.mkdir(parents=True)
    for n in ("infer.py", "network.py"):
        (package / n).write_text("raise RuntimeError('must not run')")
    (tmp_path / "w.pt").write_bytes(b"other weights")
    np.save(tmp_path / "layers.npy", np.zeros((31, 8, 8), np.uint8))
    args = [str(tmp_path / n) for n in ("code", "w.pt", "layers.npy", "out.npy")]
    with pytest.raises(SystemExit, match="not the file that was checked"):
        tools.read_v5.main(args)
    assert not (tmp_path / "out.npy").exists()


def test_packed_layers_open_as_they_were(tools, tmp_path):
    zarr = pytest.importorskip("zarr")
    pytest.importorskip("numcodecs")
    layers = np.random.default_rng(5).integers(1, 255, (31, 300, 270)).astype(np.uint8)
    layers[:, 128:256, 128:256] = 0  # a chunk that is not written
    np.save(tmp_path / "layers.npy", layers)
    out = tmp_path / "packed.zarr"
    assert tools.pack_layers.main([str(tmp_path / "layers.npy"), str(out)]) == 0
    assert np.array_equal(np.asarray(zarr.open(str(out), mode="r")["0"][:]), layers)
    assert not (out / "0" / "0" / "1" / "1").exists()
    assert tools.pack_layers.main([str(tmp_path / "layers.npy"), str(out)]) == 2
