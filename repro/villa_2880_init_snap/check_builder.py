"""PROTOCOL_3.md check (a), plus an end-to-end run of villa's `_compute_pred_dt_slab` on a synthetic volume.

(a) the fixed expression on a uint8 0/1 sheet gives the true outside distances (1, 8, 28, 48).
(e2e) a 512 x 384 x 384 prediction with one sheet at z = 300, built by the builder in the current folder (villa's
lasagna folder: buggy 801e4cc82 or the fix), level 1 (scaledown 2); prints the encoded value at several z.

usage: (cd <villa>/lasagna && PYTHONPATH=<villa>/vesuvius/src:<villa> python check_builder.py OUT_DIR)
"""

import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, os.getcwd())


import cupy as cp  # noqa: E402
import cupyx.scipy.ndimage as cnd  # noqa: E402
import preprocess_cos_omezarr as pp  # noqa: E402
import zarr  # noqa: E402
from tiled_predict3d import _open_or_create_omezarr  # noqa: E402
from vc_reader.reader import open_zarr  # noqa: E402



def main() -> None:
    out_dir = Path(sys.argv[1])
    assert not out_dir.exists(), f"{out_dir} exists"
    out_dir.mkdir(parents=True)
    result: dict = {"villa_lasagna": os.getcwd()}

    m = np.zeros((96, 96, 96), np.uint8)
    m[48] = 1
    fixed = cnd.distance_transform_edt(cp.asarray(m) == 0)
    buggy = cnd.distance_transform_edt(~cp.asarray(m))
    result["a_expression"] = {
        str(48 - z): {"fixed": float(fixed[z, 48, 48]), "buggy": float(buggy[z, 48, 48])} for z in (47, 40, 20, 0)
    }
    result["a_pass"] = all(float(fixed[z, 48, 48]) == 48 - z for z in (47, 40, 20, 0))

    SHAPE, SHEET = (512, 384, 384), 300
    src = out_dir / "pred.zarr"
    p = zarr.open_array(str(src), mode="w", shape=SHAPE, chunks=(128, 128, 128), dtype="u1", fill_value=0, zarr_format=2)
    vol = np.zeros(SHAPE, np.uint8)
    vol[SHEET] = 255
    p[:] = vol
    dst = out_dir / "pred_dt.ome.zarr"
    group = _open_or_create_omezarr(str(dst), SHAPE, 1, 2, 64, "pred_dt")
    pp._compute_pred_dt_slab(
        pred_zarr=open_zarr(str(src)), pred_path=str(src), output_level_arr=group["1"], output_omezarr_path=str(dst),
        output_level_key="1", pred_z0=0, pred_z1=512, pred_y0=0, pred_y1=384, pred_x0=0, pred_x1=384,
        out_z0=0, out_y0=0, out_x0=0, scaledown=2, ome_chunk=64, n_levels=2,
    )
    lv = open_zarr(str(dst / "1"))
    col = np.asarray(lv[:, 96, 96]).astype(int)  # level-1 z index k is prediction z 2k
    expect = {k: (128 - int(np.clip(abs(2 * k - SHEET), 1, 48)) if 2 * k != SHEET else 127 + 1) for k in range(256)}
    result["e2e_values_at_level1_z"] = {str(k): int(col[k]) for k in (100, 120, 140, 145, 149, 150, 151, 155, 160, 180)}
    result["e2e_expected"] = {str(k): expect[k] for k in (100, 120, 140, 145, 149, 150, 151, 155, 160, 180)}
    result["e2e_matches"] = int(sum(int(col[k]) == expect[k] for k in range(256)))
    print(json.dumps(result, indent=1))
    (out_dir / "check.json").write_text(json.dumps(result, indent=1) + "\n")


if __name__ == "__main__":
    main()
