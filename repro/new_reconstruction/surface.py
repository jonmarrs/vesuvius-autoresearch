"""A published surface (tifxyz) drawn as layers of CT, exactly as villa's `vc_render_tifxyz` draws it.

villa publishes its flattened surfaces with their old-scan layers, 31 of them one voxel apart. `Surface.layers` gives the
same numbers from the same volume (checked: 99.8% of values equal, none off by more than one grey level), so the same
surface can be drawn from another reconstruction of the scan with nothing else changed.

villa's conventions: a mesh node every 20 pixels (`step` where a mesh has another spacing); pixel i lies at node
(i + 0.5) / 20 on the node grid, positions interpolated between four nodes; the normal is that of the NEAREST node, not
interpolated; values cut, not rounded.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
from ct_store import Volume
from scipy import ndimage

STEP = 20  # pixels between two mesh nodes
LAYERS = 31
Mapping = Callable[[np.ndarray], np.ndarray]  # old-volume positions (..., zyx) to the volume drawn from  # fmt: skip


def node_normals(nodes: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Unit normal of each node from its four neighbours; NaN on the border and beside a missing node."""
    out = np.full(nodes.shape, np.nan)
    along_rows = nodes[2:, 1:-1] - nodes[:-2, 1:-1]
    along_cols = nodes[1:-1, 2:] - nodes[1:-1, :-2]
    normal = np.cross(along_cols, along_rows)  # zyx order: the same direction as villa's x cross y in xyz  # fmt: skip
    length = np.linalg.norm(normal, axis=-1, keepdims=True)
    good = valid[2:, 1:-1] & valid[:-2, 1:-1] & valid[1:-1, 2:] & valid[1:-1, :-2] & valid[1:-1, 1:-1] & (length[..., 0] > 0)  # fmt: skip
    with np.errstate(invalid="ignore", divide="ignore"):
        out[1:-1, 1:-1] = np.where(good[..., None], normal / length, np.nan)
    return out


class Surface:
    def __init__(self, source: Path | np.ndarray, step: int = STEP) -> None:
        """`source`: a tifxyz folder, or its nodes as one (rows, columns, zyx) array."""
        if not isinstance(source, np.ndarray):
            import tifffile

            source = np.stack([tifffile.imread(source / f"{k}.tif") for k in "zyx"], -1)
        self.nodes, self.step = source.astype(np.float64), step
        self.valid = (self.nodes > 0).all(-1)
        self.normals = node_normals(self.nodes, self.valid)
        self.canvas = (self.nodes.shape[0] * step, self.nodes.shape[1] * step)

    def points(self, row: int, col: int, height: int, width: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:  # fmt: skip
        """Position, normal (zyx) and whether both exist, for each pixel of a tile of the canvas."""
        h, w = self.valid.shape
        u, v = (np.arange(row, row + height) + 0.5) / self.step, (np.arange(col, col + width) + 0.5) / self.step  # fmt: skip
        i, j = np.minimum(u.astype(int), h - 2), np.minimum(v.astype(int), w - 2)
        f, g = np.minimum(u - i, 1.0)[:, None, None], np.minimum(v - j, 1.0)[None, :, None]  # fmt: skip
        n = self.nodes
        a, b = np.ix_(i, j), np.ix_(i, j + 1)
        c, d = np.ix_(i + 1, j), np.ix_(i + 1, j + 1)
        at = (1 - f) * (1 - g) * n[a] + (1 - f) * g * n[b] + f * (1 - g) * n[c] + f * g * n[d]  # fmt: skip
        near = np.ix_(np.minimum(np.rint(u).astype(int), h - 1), np.minimum(np.rint(v).astype(int), w - 1))  # fmt: skip
        normal = self.normals[near]
        ok = self.valid[a] & self.valid[b] & self.valid[c] & self.valid[d] & np.isfinite(normal[..., 0])  # fmt: skip
        return at, normal, ok

    def layers(self, volume: Volume, row: int, col: int, height: int, width: int, mapping: Mapping | None = None,
               shift: float = 0.0, layers: int = LAYERS) -> np.ndarray:  # fmt: skip
        """uint8 (layers, height, width); the middle layer lies on the surface, later ones along the normal.

        `mapping` takes old-volume positions to `volume`'s. It is smooth, so it is taken at the two ends of each normal
        and is straight between them; the layers stay one OLD voxel apart. `shift` moves the whole stack along the
        normal, in old voxels.
        """
        out = np.zeros((layers, height, width), np.uint8)
        at, normal, ok = self.points(row, col, height, width)
        if not ok.any():
            return out
        depth = np.arange(layers) - (layers - 1) / 2 + shift
        first, last = at[ok] + depth[0] * normal[ok], at[ok] + depth[-1] * normal[ok]
        if mapping is not None:
            first, last = mapping(first), mapping(last)
        along = np.linspace(0, 1, layers)[:, None, None]
        p = first[None] * (1 - along) + last[None] * along
        low, high = np.floor(p.min((0, 1))).astype(int), np.floor(p.max((0, 1))).astype(int) + 2  # fmt: skip
        box = volume.block(tuple(low), tuple(high - low), only=touched(p, volume.chunk))  # type: ignore[arg-type]
        values = ndimage.map_coordinates(box, (p - low).reshape(-1, 3).T, order=1, output=np.float32)  # fmt: skip
        out[:, ok] = np.floor(values.reshape(layers, -1)).clip(0, 255).astype(np.uint8)  # fmt: skip
        return out


def touched(p: np.ndarray, chunk: int) -> set[tuple[int, int, int]]:
    """The chunks holding the eight voxels around any of these positions."""
    low = np.floor(p).astype(np.int32).reshape(-1, 3)
    first = low.min(0) // chunk
    grid = np.zeros((low.max(0) + 1) // chunk - first + 1, bool)
    near, far = low // chunk - first, (low + 1) // chunk - first
    # a sample crosses a chunk's face on few axes, so the far corners matter only where they differ from the near one
    grid[near[:, 0], near[:, 1], near[:, 2]] = True
    cross = (far != near).any(1)
    near, far = near[cross], far[cross]
    for corner in range(1, 8):
        c = np.where([(corner >> k) & 1 for k in range(3)], far, near)
        grid[c[:, 0], c[:, 1], c[:, 2]] = True
    found = np.argwhere(grid) + first
    return {(int(z), int(y), int(x)) for z, y, x in found[(found >= 0).all(1)]}
