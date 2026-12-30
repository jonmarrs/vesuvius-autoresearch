"""docs/preregistration/2026-10-04_soft_count.md -- per-arm soft and hard counts from a re-scored strip.

Reads <scored>/metrics.json (H, villa's own count, computed in float32 before saving) and the float16 probability map
<scored>/predictions/*_flat_prob.npy (S = sum, accumulated in float64). Writes one JSON.

Usage: soft_count_sums.py <scored_dir> <out_json>
"""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import numpy as np

ROWS = 256


def probability_rows(prob: np.ndarray):
    """Yield float64 row blocks of a probability map, refusing corrupt maps.

    A NaN used to flow into S (and out as invalid JSON), a negative or
    over-1 value into a soft count no probability map can produce, and the
    threshold reader counted NaN as background and cached the counts. The
    study takes logs of S, so none of those may pass silently.
    """
    prob = np.asarray(prob)
    if prob.ndim != 2 or not prob.size or prob.dtype.kind != "f":
        raise ValueError("probability map must be a nonempty 2D float array")
    for i in range(0, prob.shape[0], ROWS):
        b = np.asarray(prob[i : i + ROWS], dtype=np.float64)
        if not np.isfinite(b).all() or (b < 0).any() or (b > 1).any():
            raise ValueError("probability map values must be finite and in [0, 1]")
        yield b


def sums(prob: np.ndarray) -> dict:
    soft = sub = 0.0
    hard16 = n = 0
    for b in probability_rows(prob):
        hi = b >= 0.5
        soft += float(b.sum())
        sub += float(b[~hi].sum())
        hard16 += int(hi.sum())
        n += b.size
    return {"S": soft, "S_sub_threshold": sub, "H_from_float16": hard16, "pixels": n}


def main(argv: list[str]) -> int:
    scored, out = Path(argv[1]), Path(argv[2])
    predictions = scored / "predictions"
    probs = glob.glob("*_flat_prob.npy", root_dir=predictions)
    if len(probs) != 1:
        raise SystemExit(f"{scored}: expected one probability map, found {len(probs)}")
    summary = json.loads((scored / "metrics.json").read_text())["summary"]
    prob = predictions / probs[0]
    res = {
        "scored": str(scored),
        "prob": str(prob),
        "H": int(summary["total_fg_pixels"]),
        **sums(np.load(prob, mmap_mode="r")),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps({k: res[k] for k in ("H", "S", "pixels")}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
