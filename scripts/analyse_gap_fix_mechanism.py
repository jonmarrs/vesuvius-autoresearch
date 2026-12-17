"""Compare ink and coverage for the six baseline and six gap133 fits.

Run measure_winding_overlap.py with 4 first in --quant and --dump-windings
for each fit before this comparison.
Relative changes use the baseline mean. Welch p-values compare the raw
measurements. An unavailable statistic is N/A in the table and null in JSON.

For the original data and interpretation see
reports/the_gap_fix_does_not_remove_duplicated_coverage.md.
"""

import argparse
import json
import math
import statistics as st
import sys
from pathlib import Path

import numpy as np
from scipy import stats

BASE = ("baseline01", "seed02", "seed03", "seed04", "seed05", "seed06")
GAP = ("gap133", "gap133s2", "gap133s3", "gap133s4", "gap133s5", "gap133s6")
OUTER_FROM = 120  # the scored ROI is w120-w129


def compare(b: list[float], g: list[float]) -> tuple[float | None, float | None]:
    baseline = st.mean(b)
    rel = (st.mean(g) - baseline) / baseline if baseline else None
    if min(b) == max(b) and min(g) == max(g):
        return rel, None
    _, p = stats.ttest_ind(b, g, equal_var=False)
    return rel, float(p) if math.isfinite(p) else None


def measurements(spiral: Path, overlap: Path, tag: str) -> dict[str, float]:
    path = spiral / f"outer_{tag}" / "ink_metric" / "metrics.json"
    ink = json.loads(path.read_text())["summary"]
    cells = json.loads((overlap / f"ovw_{tag}.json").read_text())["quant"]["4"]
    w = np.load(overlap / f"w_{tag}.npy")
    if w.shape == (0,):  # measure_winding_overlap saves np.array([]) for no duplicates
        w = w.reshape(0, 3)
    if w.shape != (cells["far_gap2"], 3) or not np.issubdtype(w.dtype, np.integer):
        raise ValueError(
            f"{tag}: expected one integer winding triple per gap>=2 cell at quant 4"
        )
    values = {
        "ink  total_fg_pixels": ink["total_fg_pixels"],
        "ink density  fg_fraction": ink["overall_fg_fraction"],
        "2D strip area": ink["total_pixels"],
        "3D occupied cells": cells["occupied"],
        "duplicated cells (all w)": cells["far_gap2"],
        f"duplicated cells (w>={OUTER_FROM})": float(
            ((w[:, 1] >= OUTER_FROM) | (w[:, 2] >= OUTER_FROM)).sum()
        ),
    }
    for label, value in values.items():
        if type(value) not in (float, int) or not math.isfinite(value):
            raise ValueError(f"{tag}: expected a finite number for {label}")
    return values


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--spiral-out", default="/home/jon/openclaw-workspace/Neo-VM/spiral_out"
    )
    ap.add_argument(
        "--overlap-dir",
        required=True,
        help="dir holding ovw_<arm>.json and w_<arm>.npy from measure_winding_overlap.py",
    )
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    fits = {
        tag: measurements(Path(a.spiral_out), Path(a.overlap_dir), tag)
        for tag in BASE + GAP
    }

    print("GAP-EXPANDER FIX: what moved, baseline(6) vs gap133(6)\n")
    print(f"{'quantity':<34}{'baseline':>16}{'gap133':>16}{'rel':>9}{'p':>10}")
    out = {}
    for label in fits[BASE[0]]:
        b = [fits[t][label] for t in BASE]
        g = [fits[t][label] for t in GAP]
        rel, p = compare(b, g)
        base_mean, gap_mean = st.mean(b), st.mean(g)
        out[label] = {"baseline": base_mean, "gap133": gap_mean, "rel": rel, "p": p}
        change = f"{rel:+.2%}" if rel is not None else "N/A"
        significance = f"{p:.4g}" if p is not None else "N/A"
        print(
            f"{label:<34}{base_mean:>16,.4g}{gap_mean:>16,.4g} {change:>8} {significance:>9}"
        )

    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, allow_nan=False) + "\n")
        print(f"\nwrote {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
