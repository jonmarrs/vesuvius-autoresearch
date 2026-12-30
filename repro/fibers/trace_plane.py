"""Check predicted plane orientation and position against separate fiber traces."""

from collections.abc import Iterator
from dataclasses import dataclass
from fractions import Fraction
from heapq import merge
from math import ceil
from numbers import Integral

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
    chords, _ = _clip_geometry(segments, center, radius)
    return chords


def _clip_geometry(
    segments: ArrayLike, center: ArrayLike, radius: float
) -> tuple[np.ndarray, np.ndarray]:
    """Displacements and center-relative midpoints, zero for absent pieces."""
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
        keep = fraction > 0
        mid = (lo[keep] / length_sq[keep]) + 0.5 * fraction[keep]
        midpoints = np.zeros_like(d)
        midpoints[keep] = d[keep] * mid[:, None] - v[keep]
        return d * fraction[:, None], midpoints


def _edge(edge: ArrayLike) -> np.ndarray:
    ref = _real(edge)
    if ref.shape != (2, 3):
        raise ValueError("expected two 3D endpoints for the reference edge")
    return ref


def grid_pieces(
    edge: ArrayLike, *, side: int, origin: ArrayLike = (0, 0, 0)
) -> Iterator[tuple[tuple[int, ...], np.ndarray]]:
    """Yield (cell index, endpoints) for each positive-length part of a hand edge.

    Cell indices are relative to origin. Endpoints remain in the input
    coordinate frame. Each half-open cube has side length `side` in voxels.
    A segment along a face belongs to the cell starting at that face.
    A stationary edge yields nothing.
    """
    if isinstance(side, bool) or not isinstance(side, Integral) or side <= 0:
        raise ValueError("expected a positive integer grid side")
    step = int(side)
    offset = _real(origin)
    if offset.shape != (3,):
        raise ValueError("expected a 3D grid origin")
    start, end = _edge(edge)
    if np.array_equal(start, end):
        return

    # Order crossings exactly for the supplied float64 coordinates. An
    # edge through a corner crosses several faces at the same parameter.
    a = [Fraction(float(x)) for x in start]
    delta = [Fraction(float(x)) - p for x, p in zip(end, a, strict=True)]

    # Subtract only after conversion. Floating-point subtraction can
    # round an endpoint just outside a cell onto its face.
    relative = [p - Fraction(float(o)) for p, o in zip(a, offset, strict=True)]

    def crossings(p: Fraction, d: Fraction) -> Iterator[Fraction]:
        lo, hi = sorted((p, p + d))
        faces = range(lo // step + 1, ceil(hi / step))
        for k in faces if d > 0 else reversed(faces):
            yield (k * step - p) / d

    streams = [crossings(p, d) for p, d in zip(relative, delta, strict=True) if d]
    prev = Fraction(0)
    left = start
    for t in merge(*streams, [Fraction(1)]):
        if t == prev:
            continue
        mid = (prev + t) / 2
        key = tuple((p + mid * d) // step for p, d in zip(relative, delta, strict=True))
        right = np.array([float(p + t * d) for p, d in zip(a, delta, strict=True)])
        if np.array_equal(left, right):
            raise FloatingPointError(
                "grid piece endpoints coincide at float64 precision"
            )
        yield key, np.stack((left, right))
        prev, left = t, right


@dataclass(frozen=True, eq=False)
class LocalPlane:
    """A fitted plane with signed offset measured from the query center."""

    center: np.ndarray
    normal: np.ndarray
    offset: float

    def distance(self, edge: ArrayLike) -> float | None:
        """RMS perpendicular distance along a complete nonzero edge in voxels."""
        ref = _edge(edge)
        if np.array_equal(ref[0], ref[1]):
            return None
        with np.errstate(over="raise", invalid="raise"):
            # Along the edge the signed distance is middle + t * rise.
            # Uniform t on [-1/2, 1/2] has zero mean and variance 1/12.
            middle = (ref.mean(axis=0) - self.center) @ self.normal - self.offset
            rise = (ref[1] - ref[0]) @ self.normal
            return float(np.hypot(middle, rise / np.sqrt(12)))

    def near_interval(
        self, edge: ArrayLike, *, tolerance: float, max_sine: float | None = None
    ) -> tuple[Fraction, Fraction] | None:
        """Return the positive-length interval within tolerance of this plane.

        Parameters run from 0 at the first endpoint to 1 at the second.
        Include the boundary. Misses, isolated touches and stationary
        edges return None. Split the edge wherever the fitted plane changes.
        With max_sine, also require the sine of the angle to the plane
        to be at most this bound (zero for parallel, one for normal).
        A straight piece has the same direction throughout.
        """
        ref = _edge(edge)
        limit = _real(tolerance)
        if limit.ndim or limit < 0:
            raise ValueError("expected a nonnegative scalar tolerance")
        bound = None if max_sine is None else _real(max_sine)
        if bound is not None and (bound.ndim or not 0 <= bound <= 1):
            raise ValueError("expected a scalar sine limit from zero to one")
        if np.array_equal(ref[0], ref[1]):
            return None

        with np.errstate(over="raise", invalid="raise"):
            if bound is not None and bound < 1:
                # Differencing rounded signed distances can erase the rise.
                sine = tangent_error(self.normal, np.diff(ref, axis=0))
                if sine is None or sine > bound:
                    return None
            signed = (ref - self.center) @ self.normal - self.offset
        # Keep distinct crossings even if both would round to the same
        # float parameter. Endpoint distances are still measured in float64.
        a, b = (Fraction(float(d)) for d in signed)
        r = Fraction(float(limit))
        if a == b:
            return (Fraction(0), Fraction(1)) if abs(a) <= r else None
        lo, hi = sorted((bound - a) / (b - a) for bound in (-r, r))
        lo, hi = max(Fraction(0), lo), min(Fraction(1), hi)
        return (lo, hi) if lo < hi else None


def local_plane(
    segments: ArrayLike, center: ArrayLike, *, radius: float
) -> LocalPlane | None:
    """Fit once at a fixed site, before choosing any reference edges.

    The predicted pieces inside the ball set both the orientation and
    the length-weighted centroid. An unresolved site returns None.
    """
    origin = _real(center).copy()
    with np.errstate(over="raise", invalid="raise"):
        chords, midpoints = _clip_geometry(segments, origin, radius)
        normal, _ = fit_plane(chords)
        if normal is None:
            return None
        lengths = np.hypot.reduce(chords, axis=1)
        offset = np.average(midpoints @ normal, weights=lengths)
        origin.setflags(write=False)
        normal.setflags(write=False)
        return LocalPlane(origin, normal, float(offset))


def _displacement(plane: LocalPlane, points: np.ndarray) -> np.ndarray:
    # Use relative displacements to preserve small offsets at large positions.
    signed = (points - plane.center) @ plane.normal - plane.offset
    return signed[..., None] * plane.normal


def projection_gap(left: LocalPlane, right: LocalPlane, point: ArrayLike) -> float:
    """Distance between the two orthogonal projections of one crossing.

    Supply resolved planes from local_plane in the same voxel frame.
    The two fitted normals need not share a sign convention.
    """
    p = _real(point)
    if p.shape != (3,):
        raise ValueError("expected a single 3D crossing point")

    with np.errstate(over="raise", invalid="raise"):
        gap = _displacement(left, p) - _displacement(right, p)
        return float(np.hypot.reduce(gap))


def projection_rms(
    left: LocalPlane, right: LocalPlane, edge: ArrayLike
) -> float | None:
    """RMS separation of two projections along one straight edge, in voxels.

    Use fixed planes throughout the edge. Split at changes to either plane
    and combine squared scores by length. A stationary edge has no score.
    """
    ref = _edge(edge)
    if np.array_equal(ref[0], ref[1]):
        return None
    with np.errstate(over="raise", invalid="raise"):
        # The vector gap is affine. On [-1, 1] its squared norm integrates
        # to a mean of |midpoint|² + |half change|² / 3.
        a, b = 0.5 * (_displacement(left, ref) - _displacement(right, ref))
        middle = np.hypot.reduce(a + b)
        change = np.hypot.reduce((b - a) / np.sqrt(3))
        return float(np.hypot(middle, change))


def trace_plane_distance(
    segments: ArrayLike, edge: ArrayLike, *, radius: float
) -> float | None:
    """RMS distance in voxels with the query centered on the reference edge.

    Return None for a zero-length edge or an unresolved orientation.
    """
    ref = _edge(edge)
    with np.errstate(over="raise", invalid="raise"):
        plane = local_plane(segments, ref.mean(axis=0), radius=radius)
    return None if plane is None else plane.distance(ref)
