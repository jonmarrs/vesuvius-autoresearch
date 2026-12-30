"""Move a surface from an old volume onto the new reconstruction of the same scan, with HARMOS's published transforms.

The transforms are AndreasHad04/vctomo-align's (HARMOS, commit a257f104, MIT licence), read as data. `to_new` is a port of
the point mode of that project's `align.py`: a matrix, a smooth field, a drift in z, what the old scan's views got wrong
as a function of the place on the camera and the moment in the turn, and a small rest on a grid. Its `--sheet` mode, its
way back and its jump table (8.64 um scans only) are left out; a file that needs one is refused.

    moved.py check TRANSFORM.json POINTS.csv SCROLL     the port, scored on that project's own measured test points
"""

from __future__ import annotations

import base64
import csv
import json
import sys
import zlib
from pathlib import Path

import numpy as np


def _cell(knots: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    i = np.clip(np.searchsorted(knots, x, "right") - 1, 0, len(knots) - 2)
    return i, np.clip((x - knots[i]) / (knots[i + 1] - knots[i]), 0, 1)


class ToNew:
    """Old-volume positions (N, 3), x y z, to the new volume's."""

    def __init__(self, file: Path) -> None:
        t = json.loads(Path(file).read_text())
        fine = t.get("fit", {}).get("fine")
        if not fine or fine.get("version") != 2 or "jump" in fine["point"]:
            raise SystemExit(f"{file}: not a transform this port covers")
        self.old_volume: str = t["fixed_volume"]
        self.e, self.g = fine, fine["point"]
        self.parts = {k: {n: np.array(v) for n, v in self.g[k].items()} for k in ("across", "along")}  # fmt: skip
        rest = self.g["rest"]
        shift = rest["shift"]
        if isinstance(shift, str):
            shift = np.frombuffer(zlib.decompress(base64.b64decode(shift)), "<i2").reshape(*rest["nodes"], 3) * rest["unit"]  # fmt: skip
        self.rest = np.asarray(shift, float)

    def __call__(self, points: np.ndarray) -> np.ndarray:
        p = np.asarray(points, float)
        if not len(p):
            return p.copy()
        return np.concatenate([self._some(q) for q in np.array_split(p, len(p) // 50000 + 1)])  # fmt: skip

    def _some(self, points: np.ndarray) -> np.ndarray:
        e, g, p = self.e, self.g, points.copy()
        for first in e["missing_slices"]:
            p[:, 2] += np.clip(points[:, 2] - first + 1, 0, 1)
        d, z = p[:, :2] - e["centre"], p[:, 2]
        x, y = d.T / 4000
        q = p + np.stack([np.ones(len(p)), x, y, x * x, x * y, y * y, z / 1e4 - 1], 1) @ np.array(g["smooth"])  # fmt: skip
        q += np.stack([np.interp(z, e["z"], a) for a in np.transpose(g["drift"])], 1)
        return q + self._views(d, z) + self._grid(p)

    def _views(self, d: np.ndarray, z: np.ndarray) -> np.ndarray:
        """The mean, over the views that see a place, of what each view put it off by."""
        e, s, n = self.e, np.array(self.e["s"]), self.e["views"]
        joint, floors = np.array(e["joint"]), np.array(e["floors"])
        h, (k0, w) = z / e["height"] - 0.5, _cell(floors, z)
        left, right = np.zeros((len(d), 3, 3)), np.zeros((len(d), 3))
        for f in np.arange(n) * 2 * np.pi / n:
            c, b = np.cos(f), np.sin(f)
            a, t = d @ [c, b], d @ [-b, c] / 3000
            u = (z / e["pitch"] - e["sense"] * f / (2 * np.pi)) % 1
            (i, x), (i0, x0) = _cell(s, a), _cell(joint, a)
            off = []
            for v in self.parts.values():
                m = v["turn"].shape[1]
                j = np.floor(u * m).astype(int)
                y, j, k = u * m - j, j % m, (j + 1) % m
                r = (1 - x) * ((1 - y) * v["turn"][i, j] + y * v["turn"][i, k])
                r += x * ((1 - y) * v["turn"][i + 1, j] + y * v["turn"][i + 1, k])
                r += np.interp(a, s, v["still"][:, :4] @ [c, b, np.cos(2 * f), np.sin(2 * f)])  # fmt: skip
                r += h * np.interp(a, s, v["still"][:, 4:] @ [1, c, b])
                r += t * (np.interp(a, s, v["deep"] @ [1, 0, c, b]) + h * np.interp(a, s, v["deep"][:, 1])
                          + (1 - y) * v["late"][j] + y * v["late"][k])  # fmt: skip
                o = v["moves"] @ [1, c, b]
                r += (1 - x0) * ((1 - w) * o[i0, k0] + w * o[i0, k0 + 1])
                r += x0 * ((1 - w) * o[i0 + 1, k0] + w * o[i0 + 1, k0 + 1])
                off.append(r)
            share = np.clip(0.5 - a / (2 * e["overlap"]), 0, 1)
            left += share[:, None, None] * np.array([[c * c, c * b, 0], [c * b, b * b, 0], [0, 0, 1]])  # fmt: skip
            right += share[:, None] * np.stack([off[0] * c, off[0] * b, off[1]], 1)
        return np.linalg.solve(left, right[..., None])[..., 0]

    def _grid(self, p: np.ndarray) -> np.ndarray:
        r, last = self.g["rest"], np.array(self.g["rest"]["nodes"])
        q = np.clip((p - r["corner"]) / r["step"], 0, last - 1)
        i = np.minimum(q.astype(int), last - 2)
        t, out = q - i, np.zeros(p.shape)
        for c in np.ndindex(2, 2, 2):
            out += np.prod(np.where(c, t, 1 - t), 1)[:, None] * self.rest[tuple((i + c).T)]  # fmt: skip
        return out


def move_nodes(nodes: np.ndarray, to_new: ToNew) -> np.ndarray:
    """A mesh's nodes (rows, columns, zyx) on the new volume; a missing node (not above zero) stays missing."""
    out = np.full(nodes.shape, -1.0)
    there = (nodes > 0).all(-1)
    out[there] = to_new(nodes[there][:, ::-1])[:, ::-1]
    return out


def score(to_new: ToNew, points: Path, scroll: str) -> dict:
    with points.open() as f:
        rows = [r for r in csv.DictReader(f) if r["scroll"] == scroll and r["status"] == "kept"]  # fmt: skip

    def at(name: str) -> np.ndarray:
        return np.array([[float(r[f"{k}_{name}"]) for k in "xyz"] for r in rows])

    old, new = at("old"), at("new_block")
    miss, still = np.linalg.norm(to_new(old) - new, axis=1), np.linalg.norm(old - new, axis=1)  # fmt: skip
    return {"scroll": scroll, "points": len(rows), "median": round(float(np.median(miss)), 3), "p90": round(float(np.percentile(miss, 90)), 3),
            "not_moved_median": round(float(np.median(still)), 3)}  # fmt: skip


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] != "check":
        raise SystemExit(__doc__)
    print(json.dumps(score(ToNew(Path(sys.argv[2])), Path(sys.argv[3]), sys.argv[4])))
