"""Check a common plane orientation against a separate set of fiber directions."""

import numpy as np
from numpy.typing import ArrayLike


def _real(values: ArrayLike) -> np.ndarray:
    a = np.asarray(values)
    if np.ma.isMaskedArray(values) or a.dtype.kind not in "iuf":
        raise ValueError("expected unmasked real coordinates")
    a = a.astype(np.float64, copy=False)
    if not np.isfinite(a).all():
        raise ValueError("expected finite coordinates")
    return a


def _directions(chords: ArrayLike) -> tuple[np.ndarray, np.ndarray]:
    edges = _real(chords)
    if edges.ndim != 2 or edges.shape[1] != 3:
        raise ValueError("expected an N by 3 array of displacements")
    # A common scale cancels in both the directions and relative lengths.
    scale = np.max(np.abs(edges), initial=0.0)
    if scale:
        edges = edges / scale
    lengths = np.hypot.reduce(edges, axis=1)
    keep = lengths > 0
    return edges[keep] / lengths[keep, None], lengths[keep]


def fit_plane(chords: ArrayLike) -> tuple[np.ndarray | None, float | None]:
    """Return a unit normal (up to sign) and the two lowest eigenvalues' gap.

    Pass consecutive displacements within strips, in common voxel axes.
    The normal minimizes mean squared out-of-plane direction weighted by
    length. No positive length gives no gap. A gap at or below 1e-8
    leaves the orientation unresolved.
    """
    unit, lengths = _directions(chords)
    if not len(lengths):
        return None, None
    moment = (unit.T * lengths) @ unit / lengths.sum()
    values, vectors = np.linalg.eigh(moment)
    gap = float(values[1] - values[0])
    return (vectors[:, 0] if gap > 1e-8 else None), gap


def tangent_error(normal: ArrayLike, chords: ArrayLike) -> float | None:
    """Length-weighted RMS sine of edge angles to the plane, or None without length."""
    n = _real(normal)
    if n.shape != (3,) or abs(np.hypot.reduce(n) - 1) > 1e-10:
        raise ValueError("expected a unit normal with three components")
    unit, lengths = _directions(chords)
    if not len(lengths):
        return None
    return float(np.sqrt(np.average((unit @ n) ** 2, weights=lengths)))
