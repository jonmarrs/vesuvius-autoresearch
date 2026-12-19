"""Why villa's `pred_dt` channel holds 92, 104 and 116 as well as 80 outside the surface (2026-12-19).

villa's per-voxel encode (`_compute_pred_dt_slab`, outer distance from `~m_gpu`), then its writer's step
(`_edt_writer_proc`: keep the chunk's centre, every second z-slice, `cv2.resize(..., INTER_AREA)` to half in y and x),
on a thin tilted synthetic sheet. Run under the fit's venv (CuPy).
"""

import cupy as cp
import cupyx.scipy.ndimage as cnd
import cv2
import numpy as np

n = 160
z, y, x = np.mgrid[:n, :n, :n]
m = (np.abs(z - 0.31 * y - 0.17 * x - 40) < 0.6).astype(
    np.uint8
)  # a thin tilted sheet, like `pred > 0`
g = cp.asarray(m)
outer = cnd.distance_transform_edt(~g)  # the builder's line
inner = cnd.distance_transform_edt(g)
enc = cp.where(
    g,
    (127 + cp.clip(cp.round(inner), 1, 48)).astype(cp.uint8),
    (128 - cp.clip(cp.round(outer), 1, 48)).astype(cp.uint8),
).get()
c = enc[48:-48, 48:-48, 48:-48]  # the writer keeps the chunk's centre (overlap 48)
mc = m[48:-48, 48:-48, 48:-48]
print(
    "full resolution, outside voxels:",
    np.unique(c[mc == 0]).tolist(),
    "surface voxels:",
    np.unique(c[mc == 1]).tolist(),
)
ds = np.stack(
    [
        cv2.resize(
            c[k], (c.shape[2] // 2, c.shape[1] // 2), interpolation=cv2.INTER_AREA
        )
        for k in range(0, c.shape[0], 2)
    ]
)
u, cnt = np.unique(ds, return_counts=True)
print(
    "after the writer's 2x downsample:",
    dict(zip(u.tolist(), cnt.tolist(), strict=True)),
)
k = np.stack(
    [
        mc[i].reshape(mc.shape[1] // 2, 2, mc.shape[2] // 2, 2).sum(axis=(1, 3))
        for i in range(0, mc.shape[0], 2)
    ]
)
print(
    "every value is 80 + 12 x (surface voxels in its 2x2 block):",
    bool((ds == 80 + 12 * k).all()),
)
