"""Read a pinned ordered Volume Cartographer surface for fiber contact tests."""

import hashlib
import json
import re
from pathlib import Path

import numpy as np

_HEADER = re.compile(
    rb"width: ([0-9]+)\nheight: ([0-9]+)\ndim: 3\nordered: true\n"
    rb"type: double\nversion: 1\n<>\n"
)


def read_surface_grid(
    path: Path,
    metadata: Path,
    *,
    surface_id: str,
    volume_id: str,
    sha256: str,
) -> np.ndarray:
    """Return (rows, columns, XYZ) float32 coordinates for the native index.

    Supply the expected IDs and pointset digest from an independent manifest.
    Accept the published little-endian ordered v1 double layout only. Retain
    missing vertices in place so neighboring grid cells keep their indices.
    """
    meta = json.loads(metadata.read_bytes())
    if not isinstance(meta, dict) or meta.get("type") != "seg":
        raise ValueError(f"{metadata}: expected segmentation metadata")
    for key, expected in (("uuid", surface_id), ("volume", volume_id)):
        if (
            not isinstance(expected, str)
            or not expected.strip()
            or meta.get(key) != expected
        ):
            raise ValueError(f"{metadata}: unexpected {key}")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise ValueError(f"{path}: pointset digest mismatch")
    header = _HEADER.match(data)
    if not header:
        raise ValueError(f"{path}: expected ordered XYZ double VCPS v1")
    width, height = map(int, header.groups())
    if min(width, height) < 2 or len(data) - header.end() != width * height * 24:
        raise ValueError(f"{path}: invalid surface dimensions or payload length")
    points = np.frombuffer(data, dtype="<f8", offset=header.end())
    with np.errstate(over="ignore"):
        grid = points.reshape(height, width, 3).astype(np.float32)
    if not np.isfinite(grid).all():
        raise ValueError(f"{path}: nonfinite surface coordinates at index precision")
    return grid


def _below(lo, mid, hi, cut):
    """Fraction strictly below a signed distance, given sorted vertex distances."""
    # A plane cuts off a similar triangle in barycentric coordinates.
    # Use its two edge ratios, or subtract the opposite corner above mid.
    result = (hi < cut).astype(float)
    left = (lo < cut) & (cut <= mid)
    right = (mid < cut) & (cut <= hi)
    a = cut - lo[left]
    result[left] = (a / (mid[left] - lo[left])) * (a / (hi[left] - lo[left]))
    b = hi[right] - cut
    result[right] = 1 - (b / (hi[right] - mid[right])) * (b / (hi[right] - lo[right]))
    return result


def plane_band_area(triangles, point, normal, tolerance: float) -> float:
    """Sum 3D triangle area within an inclusive distance of a plane.

    Supply (N, 3, 3) XYZ triangles and a point and nonzero normal in the
    same frame. Clip to the evaluation region first. Each face counts once,
    including overlapping faces. This measures proximity of existing mesh.
    """
    faces = np.asarray(triangles, dtype=float)
    origin = np.asarray(point, dtype=float)
    axis = np.asarray(normal, dtype=float)
    if faces.ndim != 3 or faces.shape[1:] != (3, 3) or not np.isfinite(faces).all():
        raise ValueError("expected finite (N, 3, 3) triangles")
    if origin.shape != (3,) or not np.isfinite(origin).all():
        raise ValueError("expected a finite XYZ point")
    if axis.shape != (3,) or not np.isfinite(axis).all() or not axis.any():
        raise ValueError("expected a finite nonzero XYZ normal")
    if np.ndim(tolerance) != 0:
        raise ValueError("expected a scalar tolerance")
    tolerance = float(tolerance)  # Negating an unsigned NumPy scalar can overflow.
    if not np.isfinite(tolerance) or tolerance < 0:
        raise ValueError("expected a finite nonnegative tolerance")

    axis = axis / np.max(np.abs(axis))
    with np.errstate(over="raise", invalid="raise"):
        signed = (faces - origin) @ (axis / np.linalg.norm(axis))
        lo, mid, hi = np.sort(signed, axis=1).T
        if tolerance == 0:
            inside = (lo == 0) & (hi == 0)
        else:
            outside = _below(lo, mid, hi, -tolerance) + _below(
                -hi, -mid, -lo, -tolerance
            )
            inside = np.clip(1 - outside, 0, 1)
        a, b, c = faces.transpose(1, 0, 2)
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
        return float(area @ inside)


def check_quad_support(quads: np.ndarray, allowed_vertices: np.ndarray) -> int:
    """Verify that every selected grid cell uses only allowed vertices.

    Supply a boolean (rows - 1, columns - 1) cell mask and a boolean
    (rows, columns) vertex mask from the same ordered grid. Bilinear
    interpolation can use all four corners. Return the number of distinct
    vertices supporting this selection, including shared corners just once.
    An empty selection has no support.
    """
    cells = np.asarray(quads)
    allowed = np.asarray(allowed_vertices)
    if cells.dtype != np.bool_ or allowed.dtype != np.bool_:
        raise ValueError("expected boolean quad and vertex masks")
    if cells.ndim != 2 or min(cells.shape) < 1:
        raise ValueError("expected a two-dimensional grid with at least one cell")
    rows, columns = cells.shape
    if allowed.shape != (rows + 1, columns + 1):
        raise ValueError("vertex and quad masks must describe the same grid")

    support = np.zeros_like(allowed)
    for i in (0, 1):
        for j in (0, 1):
            support[i : i + rows, j : j + columns] |= cells
    if (support & ~allowed).any():
        raise ValueError("selected quad uses an excluded vertex")
    return int(np.count_nonzero(support))
