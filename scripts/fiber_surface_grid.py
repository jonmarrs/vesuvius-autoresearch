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
