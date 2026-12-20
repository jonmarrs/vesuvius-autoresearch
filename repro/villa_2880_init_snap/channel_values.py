"""The values protocols 2 and 3 wrote in their `pred_dt` channels, over the region they were built for (2026-12-19).

Run under the fit's venv with init_snap_2880's folder as the argument. Outside a predicted surface the encoding is
128 - clip(distance, 1, 48), so 80 to 127; on it, 127 + clip(inner distance, 1, 48). See writer_downsample_check.py
for why villa's channel holds 92, 104 and 116 as well as 80.
"""

import sys
from pathlib import Path

import numpy as np
import zarr

Z0, Z1, Y0, Y1, X0, X1 = (
    7552,
    9344,
    3328,
    4608,
    1792,
    4480,
)  # prep_pred_dt.py's region, full resolution
D = Path(sys.argv[1])
for run in ("run2", "run3"):
    level = zarr.open(
        str(D / run / "data" / "PHerc0211_pred_dt.ome.zarr" / "1"), mode="r"
    )  # 2x downsampled
    v = np.asarray(level[Z0 // 2 : Z1 // 2, Y0 // 2 : Y1 // 2, X0 // 2 : X1 // 2])
    out = v[(v > 0) & (v <= 127)]
    values, counts = np.unique(out, return_counts=True)
    print(
        f"{run}: shape {list(v.shape)}, unwritten {int((v == 0).sum())}, outside range {out.size}, "
        f"surface range {int((v >= 128).sum())}"
    )
    print(
        f"{run}: outside range holds {len(values)} values, {int(values.min())} to {int(values.max())}; "
        f"share 80 {float((out == 80).mean()):.4f}"
    )
    if len(values) <= 8:
        print(
            f"{run}: "
            + ", ".join(
                f"{int(a)}: {int(b)}" for a, b in zip(values, counts, strict=True)
            )
        )
