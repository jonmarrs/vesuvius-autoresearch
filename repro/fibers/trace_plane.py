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


def clip_chords(segments: ArrayLike, center: ArrayLike, *, radius: float) -> np.ndarray:
    """Return the displacement inside a ball for each finite voxel segment.

    Supply N pairs of endpoints in the same three axes as the center.
    Keep segment order and direction. Misses, touches and stationary
    segments return zero vectors, which fit_plane ignores.
    """
    pairs, origin, r = _real(segments), _real(center), _real(radius)
    if pairs.ndim != 3 or pairs.shape[1:] != (2, 3) or origin.shape != (3,):
        raise ValueError("expected N pairs of 3D points and one 3D center")
    if r.ndim or r < 0:
        raise ValueError("expected a nonnegative scalar radius")

    with np.errstate(over="raise", invalid="raise", divide="raise"):
        d = pairs[:, 1] - pairs[:, 0]
        v = origin - pairs[:, 0]
        # For p(t) = start + t*d, work in units of t * squared length.
        # This keeps a stationary segment out of the division below.
        length_sq = np.sum(d * d, axis=1)
        projection = np.sum(v * d, axis=1)
        half = np.sqrt(
            np.maximum(0, r * r * length_sq - np.sum(np.cross(v, d) ** 2, axis=1))
        )
        lo = np.maximum(0, projection - half)
        hi = np.minimum(length_sq, projection + half)
        fraction = np.zeros_like(length_sq)
        np.divide(hi - lo, length_sq, out=fraction, where=hi > lo)
        return d * fraction[:, None]
