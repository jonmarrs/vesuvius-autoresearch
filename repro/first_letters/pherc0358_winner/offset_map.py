"""Finding 153, a deviation from its registration: the outlines the sections draw, as a map. At every node of a trace, how
far the nearest predicted sheet lies along the normal, and where the trace bends sharply. Used from round 8 on to find
patches off a sheet and to draw the rectangles left out at the freeze. No winners' data, ink or reach.

    offset_map.py T        . within 2 voxels   o 3-4   x 5-12   X none within 12   # a bend of more than 35 degrees
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import corrected_trace as ct  # noqa: E402

REACH = 12
BEND = 35.0


def nearest(on: np.ndarray) -> np.ndarray:
    """Along the last axis, centred: the distance from the middle to the nearest True, 99 where there is none."""
    half = on.shape[-1] // 2
    return np.where(on, np.abs(np.arange(-half, half + 1)), 99).min(-1)


def bends(n: np.ndarray, ok: np.ndarray) -> np.ndarray:
    """The larger angle, in degrees, between a node's normal and the next one's along its row and column."""
    out = np.zeros(ok.shape)
    for axis in (0, 1):
        cosine = np.clip((n * np.roll(n, -1, axis)).sum(-1), -1, 1)
        out = np.fmax(out, np.nan_to_num(np.degrees(np.arccos(cosine))))
    return out


def letters(distance: np.ndarray, bend: np.ndarray, ok: np.ndarray) -> list[str]:
    def one(r: int, c: int) -> str:
        if not ok[r, c]:
            return " "
        if bend[r, c] > BEND:
            return "#"
        d = distance[r, c]
        return "." if d <= 2 else "o" if d <= 4 else "x" if d <= REACH else "X"

    return ["".join(one(r, c) for c in range(ok.shape[1])) for r in range(ok.shape[0])]  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    t = ct.Trace(Path((sys.argv[1:] if argv is None else argv)[0]).resolve())
    t.must_be_open()
    xyz, valid = t.load()
    n, ok = ct.analysis.grid_normals(xyz, valid)
    ok = ok & valid
    off = np.arange(-REACH, REACH + 1)[None, None, :, None]
    points = xyz[:, :, None] + off * np.where(ok[..., None], n, 0.0)[:, :, None]
    points[~ok] = 0
    prediction = ct.ts.Prediction(ct.FL / "pherc0358_winner_f152/prediction_l0")
    on = ct.sample(prediction.chunk, ct.ts.CHUNK, points) >= ct.ts.ON
    for r, line in enumerate(letters(nearest(on), bends(n, ok), ok)):
        if r % 2 == 0:
            print(f"{r:3d} {line}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
