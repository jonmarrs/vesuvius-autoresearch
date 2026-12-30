"""Storage boundaries in the ranked seam comparison."""

import weakref
from types import SimpleNamespace

import numpy as np
import pytest

from repro.fibers.fit_storage import FitStorage, fit_storage


def fit(points, mask):
    black = SimpleNamespace(any_zero=mask[::2], all_zero=mask[1::2])
    return SimpleNamespace(
        black=black, held=[("block", None, None, [(0, points)], None)]
    )


def test_small_slice_keeps_the_whole_spline_buffer():
    points = np.zeros((100, 3), dtype=np.float32)
    mask = np.zeros(8, dtype=bool)
    result = fit_storage([fit(points[:2], mask)])
    assert result == FitStorage(24, 8, 1208)


def test_shared_storage_is_counted_once_across_jobs_and_views():
    points = np.zeros((5, 3), dtype=np.float32)
    mask = np.zeros(8, dtype=bool)
    assert fit_storage([fit(points, mask), fit(points[::-1], mask)]) == FitStorage(
        120, 16, 68
    )
    assert fit_storage(
        [fit(points, mask), fit(points.copy(), mask.copy())]
    ) == FitStorage(120, 16, 136)


def test_snapshot_keeps_no_arrays_alive():
    assert fit_storage([]) == FitStorage(0, 0, 0)
    points = np.empty((3, 3))
    ref = weakref.ref(points)
    result = fit_storage([fit(points, np.zeros(8, bool))])
    del points
    assert ref() is None
    assert result.backing_bytes == 80


@pytest.mark.parametrize(
    "points",
    [
        np.zeros(3, object),
        np.ma.masked_all(3),
        [[0, 0, 0]],
        np.frombuffer(bytes(12), dtype=np.float32),
    ],
)
def test_unknown_backing_storage_is_not_reported_as_a_measured_size(points):
    with pytest.raises(ValueError):
        fit_storage([fit(points, np.zeros(8, bool))])
