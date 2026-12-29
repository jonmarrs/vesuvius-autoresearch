"""Attribute the unattached fiber radius loss to strips in one fixed draw."""

from collections.abc import Iterable
from math import isfinite
from typing import NamedTuple

import numpy as np


class StripTerm(NamedTuple):
    points: int
    loss: float
    derivative: float


def _vector(values: np.ndarray) -> np.ndarray:
    if np.ma.isMaskedArray(values):
        raise ValueError("supply only retained points")
    a = np.asarray(values)
    if a.ndim != 1 or a.size < 2 or a.dtype.kind not in "iuf":
        raise ValueError("expected a vector of at least two real values")
    a = a.astype(np.float64, copy=False)
    if not np.isfinite(a).all():
        raise ValueError("expected finite values")
    return a


def strip_loss_terms(
    strips: Iterable[tuple[np.ndarray, np.ndarray]], *, margin: float
) -> tuple[StripTerm, ...]:
    """Return additive contributions in strip order, including zero terms.

    Each pair gives the fitter's normalized radii and their derivatives
    along one fixed perturbation, after sampling and winding corrections.
    Keep the margin fixed in radius units. At the hinge use the fitter's
    zero subgradient. Sum terms by group only after scoring the whole job.
    """
    if not isfinite(margin) or margin < 0:
        raise ValueError("expected a finite nonnegative margin")

    sums = []
    for radii, rates in strips:
        r, v = _vector(radii), _vector(rates)
        if r.shape != v.shape:
            raise ValueError("expected one derivative per radius")
        delta = r - r.mean()
        excess = np.abs(delta) - margin
        active = excess > 0
        # Even inactive points move the strip center.
        slope = np.sign(delta[active]) * (v[active] - v.mean())
        sums.append((len(r), float(excess[active].sum()), float(slope.sum())))

    if not sums:
        raise ValueError("expected at least one strip")
    total = sum(n for n, _, _ in sums)
    return tuple(StripTerm(n, loss / total, slope / total) for n, loss, slope in sums)
