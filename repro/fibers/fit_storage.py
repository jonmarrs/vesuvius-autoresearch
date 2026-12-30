"""Account for spline and exterior grid arrays in deferred seam fits."""

from collections.abc import Iterable
from typing import NamedTuple
from weakref import WeakValueDictionary

import numpy as np


class FitStorage(NamedTuple):
    spline_bytes: int
    mask_bytes: int
    backing_bytes: int


def fit_storage(trims: Iterable) -> FitStorage:
    """Snapshot live prepare_joins callbacks without retaining them.

    Spline and mask bytes sum the logical sizes of the referenced arrays.
    Backing bytes count their NumPy-owned buffers once across all fits,
    including unused portions of views. This excludes paths, geometry
    metadata and temporary workspaces and does not measure resident memory.
    """
    return _snapshot(trims, {})


class FitBufferTracker:
    """Follow observed NumPy owners across successive samples of one batch."""

    def __init__(self) -> None:
        self._seen: WeakValueDictionary[int, np.ndarray] = WeakValueDictionary()

    def sample(self, trims: Iterable) -> tuple[FitStorage, int]:
        """Return current fit storage and additional surviving backing bytes.

        Pass all active and pending callbacks, including an empty collection
        after release. The second count covers previously observed owners
        still alive outside this sample. Neither result keeps arrays alive.
        """
        current: dict[int, np.ndarray] = {}
        storage = _snapshot(trims, current)
        surviving = sum(
            owner.nbytes for key, owner in self._seen.items() if key not in current
        )
        self._seen.update(current)
        return storage, surviving


def _snapshot(trims: Iterable, owners: dict[int, np.ndarray]) -> FitStorage:
    def record(array: np.ndarray) -> int:
        owner = array
        while True:
            if type(owner) is not np.ndarray or owner.dtype.hasobject:
                raise ValueError("expected plain NumPy arrays with NumPy-owned storage")
            if owner.flags.owndata:
                break
            owner = owner.base
        # Keep owners alive within this snapshot so IDs cannot be recycled.
        owners[id(owner)] = owner
        return array.nbytes

    splines = masks = 0
    for trim in trims:
        masks += record(trim.black.any_zero) + record(trim.black.all_zero)
        for _, _, _, traces, _ in trim.held:
            for _, points in traces:
                splines += record(points)
    return FitStorage(splines, masks, sum(a.nbytes for a in owners.values()))
