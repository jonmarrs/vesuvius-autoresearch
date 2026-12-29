"""Compare hand-traced length near two sets of retained fitter samples."""

from math import fsum, isfinite, sqrt
from typing import NamedTuple

import numpy as np
from scipy.spatial import cKDTree


class TraceCoverage(NamedTuple):
    common: float
    lost: float
    gained: float


def _coordinates(values: np.ndarray, shape: tuple[int, ...]) -> np.ndarray:
    a = np.asarray(values)
    if a.ndim != len(shape) + 1 or a.shape[1:] != shape or a.dtype.kind not in "iuf":
        raise ValueError(f"expected real coordinates with trailing shape {shape}")
    a = a.astype(np.float64, copy=False)
    if not np.isfinite(a).all():
        raise ValueError("expected finite coordinates")
    return a


def trace_coverage(
    edges: np.ndarray, before: np.ndarray, after: np.ndarray, *, radius: float
) -> TraceCoverage:
    """Measure lengths near both point sets, only before and only after.

    Supply (n, 2, 3) finite edges and two (m, 3) point clouds in the
    same voxel frame. Each edge contributes independently. Samples
    cover balls, without interpolation or any trace identity assignment.
    """
    edges = _coordinates(edges, (2, 3))
    before = _coordinates(before, (3,))
    after = _coordinates(after, (3,))
    if not isfinite(radius) or radius < 0:
        raise ValueError("expected a finite nonnegative radius")
    points = np.concatenate((before, after))
    if not radius or not len(points):
        return TraceCoverage(0.0, 0.0, 0.0)

    start = edges[:, 0]
    delta = edges[:, 1] - start
    lengths = np.linalg.norm(delta, axis=1)
    # Any ball meeting the edge has its center within this midpoint bound.
    nearby = cKDTree(points).query_ball_point(start + delta / 2, lengths / 2 + radius)
    common, lost, gained = [], [], []
    for a, d, length, indices in zip(start, delta, lengths, nearby, strict=True):
        if not indices or not length:
            continue
        events = []
        for i in indices:
            v = points[i] - a
            cross = np.cross(d, v)
            # Squared half-chord scaled by the squared edge length.
            disc = radius**2 * (d @ d) - cross @ cross
            if disc <= 0:
                continue
            center, half = v @ d / length, sqrt(disc) / length
            lo, hi = max(0.0, center - half), min(length, center + half)
            if lo < hi:
                arm = int(i >= len(before))
                events.extend(((lo, arm, 1), (hi, arm, -1)))

        # Multiple samples can cover the same stretch within either arm.
        active = [0, 0]
        previous = 0.0
        for pos, arm, change in sorted(events):
            if active[0]:
                (common if active[1] else lost).append(pos - previous)
            elif active[1]:
                gained.append(pos - previous)
            active[arm] += change
            previous = pos
    return TraceCoverage(fsum(common), fsum(lost), fsum(gained))
