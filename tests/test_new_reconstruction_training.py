"""The equal-training study's own parts: which papyrus is trained on, what is drawn, and the network's input."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "repro" / "new_reconstruction" / "train_equal.py"  # fmt: skip


@pytest.fixture(scope="module")
def te():
    spec = importlib.util.spec_from_file_location("newct_train_equal", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["newct_train_equal"] = module
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop("newct_train_equal", None)


def write_layers(folder, array, packed):
    from numcodecs import Blosc

    (folder / "0" / "0").mkdir(parents=True)
    h, w = array.shape[1:]
    meta = {"shape": [31, h, w], "compressor": {"id": "blosc"} if packed else None}
    (folder / "0" / ".zarray").write_text(json.dumps(meta))
    pad = np.pad(array, ((0, 0), (0, -h % 128), (0, -w % 128)))
    for i, j in np.ndindex(pad.shape[1] // 128, pad.shape[2] // 128):
        part = pad[:, i * 128 : (i + 1) * 128, j * 128 : (j + 1) * 128]
        if part.any():
            path = folder / "0" / "0" / str(i) / str(j)
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(Blosc().encode(part.tobytes()) if packed else part.tobytes())  # fmt: skip


@pytest.mark.parametrize("packed", [True, False])
def test_a_crop_across_chunks(te, tmp_path, packed):
    pytest.importorskip("numcodecs")
    array = np.random.default_rng(0).integers(1, 255, (31, 300, 260)).astype(np.uint8)
    array[:, 128:256, :128] = 0  # a chunk that is not on the disk
    write_layers(tmp_path / "a", array, packed)
    layers = te.Layers(tmp_path / "a", hold=2)
    assert np.array_equal(layers.crop(60, 70, 7), array[7:24, 60:188, 70:198])
    edge = layers.crop(200, 200, 5)
    assert np.array_equal(edge[:, :100, :60], array[5:22, 200:, 200:])
    assert edge[:, 100:].sum() == 0 and len(layers.held) <= 2


def test_nothing_is_trained_on_near_what_is_scored(te):
    """A tile that holds a scored cell, and a training crop, never share a voxel's height in the scan."""
    z = np.broadcast_to(np.linspace(te.CUT - 1100, te.CUT + 1100, 550)[:, None], (550, 80)).astype(np.float32)  # fmt: skip
    use = np.ones_like(z, bool)
    for fold, other in (("low", "high"), ("high", "low")):
        crops = te.whole_crops(te.side(z, use, fold), step=1)
        trained = np.zeros_like(use)
        for r, c in crops:
            trained[r : r + 32, c : c + 32] = True
        read = np.zeros_like(use)
        for r, c in te.tiles_over(te.side(z, use, other)):
            read[r // 4 : (r + 128) // 4, c // 4 : (c + 128) // 4] = True
        assert trained.any() and read.any() and not (trained & read).any()
    assert not (te.side(z, use, "low") & te.side(z, use, "high")).any()


def test_whole_crops_lie_on_usable_cells(te):
    cells = np.ones((100, 90), bool)
    cells[50, 40] = False
    at = te.whole_crops(cells, step=1)
    want = [(r, c) for r in range(69) for c in range(59) if cells[r : r + 32, c : c + 32].all()]  # fmt: skip
    assert [tuple(a) for a in at] == want
    assert len(te.whole_crops(np.ones((20, 90), bool))) == 0


def test_inked_crops(te):
    ink = np.zeros((400, 400), np.uint8)
    ink[200:240, 200:240] = 200
    at = np.array([[0, 0], [48, 48], [40, 20]])  # none, all of it, a sliver
    share = [(ink[r * 4 : r * 4 + 128, c * 4 : c * 4 + 128] > 127).mean() for r, c in at]  # fmt: skip
    assert te.inked(ink, at).tolist() == [s >= te.INK_SHARE for s in share] == [False, True, False]  # fmt: skip


def test_the_draw_depends_on_seed_and_step_only(te):
    every = np.column_stack([np.zeros(500, int), np.arange(500), np.arange(500)])
    ink = every[:20]
    one = te.draw(np.random.default_rng([3, 7]), every, ink, 32)
    assert np.array_equal(one, te.draw(np.random.default_rng([3, 7]), every, ink, 32))
    assert not np.array_equal(one, te.draw(np.random.default_rng([3, 8]), every, ink, 32))  # fmt: skip
    assert one.shape == (32, 6) and (one[16:, 1] < 20).all()
    assert set(one[:, 3]) <= set(range(5, 10)) and set(one[:, 4]) <= {0, 1, 2, 3}


def test_image_and_label_turn_together(te):
    a = np.random.default_rng(1).integers(0, 255, (128, 128)).astype(np.uint8)
    stack = np.broadcast_to(a, (17, 128, 128))
    for turn in range(4):
        for mirror in (0, 1):
            assert np.array_equal(te.turned(stack, turn, mirror)[3], te.turned(a, turn, mirror))  # fmt: skip


def test_normalise_is_villas(te):
    """Against numpy's own percentile and median, as villa's normalize_robust takes them; and a flat patch."""
    torch = pytest.importorskip("torch")
    x = np.random.default_rng(2).normal(120, 30, (3, 17, 32, 32)).clip(0, 255).astype(np.uint8)  # fmt: skip
    x[2] = 9
    got = te.normalise(torch.from_numpy(x)).numpy()
    for one, mine in zip(x[:2], got, strict=False):
        v = one.astype(np.float32)
        v = v.clip(np.percentile(v, 1), np.percentile(v, 99))
        middle = np.median(v)
        assert np.allclose(mine, (v - middle) / (1.4826 * np.median(np.abs(v - middle))), atol=1e-4)  # fmt: skip
    assert np.allclose(got[2], 0)


def test_a_straight_change_of_grey_changes_nothing(te):
    torch = pytest.importorskip("torch")
    x = torch.from_numpy(np.random.default_rng(3).normal(size=(2, 17, 32, 32)))
    assert np.allclose(te.normalise(x).numpy(), te.normalise(1.14 * x - 24).numpy(), atol=1e-4)  # fmt: skip


def test_the_learning_rate_rises_then_falls_to_nothing(te):
    r = [te.rate(s, 4000, 1.0) for s in range(4000)]
    assert r[0] < 0.01 and np.isclose(max(r), 1.0) and r[-1] < 1e-5
    assert np.argmax(r) in (499, 500)


def test_tiles_cover_every_scored_cell(te):
    cells = np.zeros((130, 101), bool)
    cells[60:130, 0:101] = True
    seen = np.zeros_like(cells)
    for r, c in te.tiles_over(cells):
        seen[r // 4 : r // 4 + 32, c // 4 : c // 4 + 32] = True
    assert (seen | ~cells).all()


@pytest.fixture(scope="module")
def ce():
    before, path = {n: sys.modules.get(n) for n in ("compare", "train_equal", "compare_equal")}, list(sys.path)  # fmt: skip
    for n in before:
        sys.modules.pop(n, None)
    sys.path.insert(0, str(SCRIPT.parent))
    import compare_equal

    yield compare_equal
    sys.path[:] = path
    for n, m in before.items():
        sys.modules.pop(n, None)
        if m is not None:
            sys.modules[n] = m


def test_the_t_interval(ce):
    x = np.array([0.01, 0.03, 0.02, 0.04, 0.02, 0.03])
    got = ce.t_interval(x)
    assert got["pairs"] == 6
    assert np.isclose((got["low"] + got["high"]) / 2, x.mean(), atol=1e-3)
    assert np.isclose(got["high"] - x.mean(), 2.5706 * x.std(ddof=1) / np.sqrt(6), atol=1e-3)  # fmt: skip


@pytest.mark.parametrize(
    ("change", "papyrus", "training", "want"),
    [
        (0.03, (0.01, 0.05), (0.005, 0.055), "NEW_TEACHES_MORE"),
        (0.03, (0.01, 0.05), (-0.005, 0.065), "NOT_SHOWN"),
        (0.03, (-0.01, 0.07), (0.01, 0.05), "NOT_SHOWN"),
        (-0.03, (-0.05, -0.01), (-0.04, -0.02), "NEW_TEACHES_LESS"),
        (0.0, (-0.01, 0.01), (-0.015, 0.015), "ABOUT_THE_SAME"),
        (0.0, (-0.01, 0.01), (-0.03, 0.03), "NOT_SHOWN"),
    ],
)
def test_the_equal_training_verdicts(ce, change, papyrus, training, want):
    a, b = ({"low": v[0], "high": v[1]} for v in (papyrus, training))
    assert ce.verdict(change, a, b) == want


def test_a_unit_uses_only_cells_every_run_covers(ce):
    rng = np.random.default_rng(8)
    ink = rng.normal(size=(120, 120))
    good, hole = ink + rng.normal(size=ink.shape), ink.copy()
    hole[:30] = np.nan
    cells = np.ones(ink.shape, bool)
    cells[:, :10] = False
    got = ce.unit(ink, cells, [good, hole], np.zeros(ink.shape, np.int64))
    assert got["cells"] == 90 * 110
    assert got["r"][1] > 0.999 > got["r"][0] > 0.5
    assert np.isclose(ce.f158.r_from(got["sums"][0].sum(0)), got["r"][0])
    assert ce.unit(ink[:40, :40], cells[:40, :40], [good[:40, :40]], np.zeros((40, 40), np.int64)) is None  # fmt: skip


def test_a_verdict_is_refused_without_numbers(ce):
    fine, bad = {"low": -0.01, "high": 0.01}, {"low": np.nan, "high": np.nan}
    for change, a, b in ((0.0, fine, bad), (0.0, bad, fine), (np.nan, fine, fine)):
        with pytest.raises(ValueError, match="not finite"):
            ce.verdict(change, a, b)
