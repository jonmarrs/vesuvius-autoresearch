"""Finding 153, a deviation from its registration: the outlines a section draws, as numbers. For nodes along one row or
column of a trace, the offsets (voxels along the normal, negative is up in the section) where the published prediction
is on, one number a run: its middle. It reads what corrected_trace.py's `look` already draws, and logs that it was used.

    section_numbers.py T row 32 [STEP]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import corrected_trace as ct  # noqa: E402


def runs(on: np.ndarray, half: int = ct.HALF) -> list[int]:
    """The middles of the runs of True, as offsets from the centre."""
    edge = np.diff(np.r_[0, on.astype(int), 0])
    start, stop = np.flatnonzero(edge == 1), np.flatnonzero(edge == -1)
    return [int(round((a + b - 1) / 2)) - half for a, b in zip(start, stop, strict=True)]  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    a = sys.argv[1:] if argv is None else argv
    t = ct.Trace(Path(a[0]).resolve())
    t.must_be_open()
    line, lines, step = a[1], [int(v) for v in a[2].split(",")], int(a[3]) if len(a) > 3 else 2  # fmt: skip
    xyz, valid = t.load()
    prediction = ct.ts.Prediction(ct.FL / "pherc0358_winner_f152/prediction_l0")
    for index in lines:
        points, good = ct.section(xyz, valid, line, index)
        on = ct.sample(prediction.chunk, ct.ts.CHUNK, points) >= ct.ts.ON
        print(f"{line} {index}: " + " | ".join(f"{n}: {' '.join(map(str, runs(on[:, n * ct.PER_NODE])))}"
              for n in range(0, len(good) // ct.PER_NODE, step) if good[n * ct.PER_NODE]))  # fmt: skip
    t.add(step="numbers", of=t.last["surface"], line=line, index=lines, every=step)
    return 0


if __name__ == "__main__":
    print(json.dumps({"exit": main()}))
