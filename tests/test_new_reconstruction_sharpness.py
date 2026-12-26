"""The sharpness check of finding 158: the filter gives one stack the other's spectrum, moves nothing, and undoes itself."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from scipy import ndimage

HERE = Path(__file__).resolve().parents[1] / "repro" / "new_reconstruction"


@pytest.fixture(scope="module")
def sharp():
    pytest.importorskip("torch")
    names = ("train_equal", "sharpness")
    before, path = {n: sys.modules.pop(n, None) for n in names}, list(sys.path)
    sys.path.insert(0, str(HERE))
    import sharpness

    yield sharpness
    sys.path[:] = path
    for n, m in before.items():
        sys.modules.pop(n, None)
        if m is not None:
            sys.modules[n] = m


def stack(seed, sigma, shape=(31, 160, 160), spread=25):
    v = ndimage.gaussian_filter(np.random.default_rng(seed).normal(size=shape), sigma)
    return np.clip(np.rint(125 + spread * v / v.std()), 1, 255).astype(np.uint8)


def record_of(sharp, a, b):
    gain = np.sqrt(sharp.power(b) / sharp.power(a))
    return {"gain_by_shell": gain.tolist(), "shell_centres": ((np.arange(sharp.BINS) + 0.5) / (2 * sharp.BINS)).tolist()}  # fmt: skip


def test_the_filter_gives_the_other_spectrum(sharp):
    noise = np.random.default_rng(0).normal(size=(31, 160, 160))
    soft, crisp = (ndimage.gaussian_filter(noise, s) for s in (1.4, 1.0))
    soft, crisp = (np.clip(np.rint(125 + v * 600), 1, 255).astype(np.uint8) for v in (soft, crisp))  # fmt: skip
    record = record_of(sharp, soft, crisp)
    got = sharp.apply(soft, record, undo=False)
    ratio = np.sqrt(sharp.power(got) / sharp.power(crisp))[1:16]
    assert np.abs(ratio - 1).max() < 0.15
    assert np.corrcoef(got.ravel(), crisp.ravel())[0, 1] > np.corrcoef(soft.ravel(), crisp.ravel())[0, 1]  # fmt: skip


def test_it_moves_nothing_and_keeps_the_mean(sharp):
    a = np.full((31, 96, 96), 100, np.uint8)
    a[15, 48, 48] = 200
    record = {"gain_by_shell": np.linspace(1, 1.5, sharp.BINS).tolist(), "shell_centres": ((np.arange(sharp.BINS) + 0.5) / (2 * sharp.BINS)).tolist()}  # fmt: skip
    got = sharp.apply(a, record, undo=False).astype(int)
    assert np.unravel_index(got.argmax(), got.shape) == (15, 48, 48)
    assert np.array_equal(got[15, 48, 40:48], got[15, 48, 49:57][::-1])
    b = stack(1, 1.5)
    assert abs(sharp.apply(b, record, undo=False).mean() - b.mean()) < 0.5


def test_undoing_it_comes_back(sharp):
    a = stack(2, 1.5, spread=12)
    record = {"gain_by_shell": np.linspace(1, 1.6, sharp.BINS).tolist(), "shell_centres": ((np.arange(sharp.BINS) + 0.5) / (2 * sharp.BINS)).tolist()}  # fmt: skip
    back = sharp.apply(sharp.apply(a, record, undo=False), record, undo=True)
    inside = (slice(4, -4), slice(20, -20), slice(20, -20))
    assert np.abs(back[inside].astype(int) - a[inside]).mean() < 1


def test_where_there_is_no_ct_there_is_still_none(sharp):
    a = stack(3, 1.5)
    a[:, :40] = 0
    record = {"gain_by_shell": [1.2] * sharp.BINS, "shell_centres": ((np.arange(sharp.BINS) + 0.5) / (2 * sharp.BINS)).tolist()}  # fmt: skip
    got = sharp.apply(a, record, undo=False)
    assert np.array_equal(got > 0, a > 0)
