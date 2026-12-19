"""PROTOCOL_3.md (a copy of prep_pred_dt.py writing run3), the `pred_dt` channel: check (and fetch) the surface-prediction chunks the build reads, build the
channel with villa's `_compute_pred_dt_slab`, and write run2's manifest. Run from villa 801e4cc82's lasagna folder with
PYTHONPATH=<villa>/vesuvius/src, as run.sh runs fit.py.

usage: python prep_pred_dt.py D   (D = the measurement folder; writes D/run3/data and D/run3/logs/pred_dt_*.json)
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

D = Path(sys.argv[1])
R2 = D / "run3"
BAND = Path("/home/jon/openclaw-workspace/Neo-VM/spiral_out/first_letters/pherc0211_band_z7650")
NAME = "20250821151803-surface-20260413222639-surface-m7-L0-th0.2.zarr"
MIRROR = BAND / "inputs" / "surface" / NAME
BUCKET = "https://vesuvius-challenge-open-data.s3.us-east-1.amazonaws.com"
KEY = f"PHerc0211/representations/predictions/surfaces/{NAME}/0/"
CHUNK = 192
Z_IDX, Y_IDX, X_IDX = range(39, 49), range(17, 25), range(9, 24)
# full-resolution region, aligned to 128 (= scaledown 2 x OME chunk 64)
Z0, Z1, Y0, Y1, X0, X1 = 7552, 9344, 3328, 4608, 1792, 4480
BASE_SHAPE = (19416, 7948, 7948)  # the published manifest's base_shape_zyx
COS_LEVEL, SCALEDOWN, OME_CHUNK = 1, 2, 64


def server_x(z: int, y: int) -> set[int]:
    query = urllib.parse.urlencode({"list-type": "2", "prefix": f"{KEY}{z}/{y}/"})
    xml = urllib.request.urlopen(f"{BUCKET}/?{query}", timeout=60).read().decode()
    import re

    assert "<IsTruncated>false</IsTruncated>" in xml
    return {int(k.rsplit("/", 1)[1]) for k in re.findall(r"<Key>([^<]+)</Key>", xml)}


def chunks() -> dict:
    fetched, absent, local = [], [], 0
    for z in Z_IDX:
        for y in Y_IDX:
            on_server = server_x(z, y)
            for x in X_IDX:
                rel = f"{z}/{y}/{x}"
                path = MIRROR / "0" / rel
                if x not in on_server:
                    absent.append(rel)
                    assert not path.exists(), rel
                elif path.exists():
                    local += 1
                else:
                    data = urllib.request.urlopen(f"{BUCKET}/{KEY}{rel}", timeout=120).read()
                    path.parent.mkdir(parents=True, exist_ok=True)
                    tmp = path.with_suffix(".part")
                    tmp.write_bytes(data)
                    os.replace(tmp, path)
                    fetched.append(rel)
    n = len(Z_IDX) * len(Y_IDX) * len(X_IDX)
    return {"chunks_read": n, "already_local": local, "fetched": fetched, "absent_on_server": absent}


def build() -> dict:
    sys.path.insert(0, os.getcwd())
    import preprocess_cos_omezarr as pp
    from tiled_predict3d import _open_or_create_omezarr
    from vc_reader.reader import open_zarr

    out = R2 / "data" / "PHerc0211_pred_dt.ome.zarr"
    assert not out.exists(), f"{out} exists: built once"
    group = _open_or_create_omezarr(str(out), BASE_SHAPE, COS_LEVEL, COS_LEVEL + 1, OME_CHUNK, "pred_dt")
    level = group[str(COS_LEVEL)]
    pred_path = str(MIRROR / "0")
    t0 = time.time()
    pp._compute_pred_dt_slab(
        pred_zarr=open_zarr(pred_path),
        pred_path=pred_path,
        output_level_arr=level,
        output_omezarr_path=str(out),
        output_level_key=str(COS_LEVEL),
        pred_z0=Z0, pred_z1=Z1, pred_y0=Y0, pred_y1=Y1, pred_x0=X0, pred_x1=X1,
        out_z0=Z0 // SCALEDOWN, out_y0=Y0 // SCALEDOWN, out_x0=X0 // SCALEDOWN,
        scaledown=SCALEDOWN,
        ome_chunk=OME_CHUNK,
        n_levels=COS_LEVEL + 1,
    )
    seconds = round(time.time() - t0, 1)
    arr = open_zarr(str(out / str(COS_LEVEL)))
    region = np.asarray(arr[Z0 // 2 : Z1 // 2, Y0 // 2 : Y1 // 2, X0 // 2 : X1 // 2])
    counts = {
        "unwritten_0": int((region == 0).sum()),
        "outside_80_127": int(((region >= 80) & (region <= 127)).sum()),
        "inside_128_175": int(((region >= 128) & (region <= 175)).sum()),
        "other": int(((region > 0) & ((region < 80) | (region > 175))).sum()),
    }
    return {"seconds": seconds, "shape": [int(v) for v in arr.shape], "region_full_res_zyx":
            [[Z0, Z1], [Y0, Y1], [X0, X1]], "region_voxel_counts": counts}


def manifest() -> None:
    data = R2 / "data"
    for g in ("nx", "ny", "grad_mag"):
        link = data / f"PHerc0211_{g}.ome.zarr"
        if not link.exists():
            link.symlink_to(BAND / "inputs" / "lasagna" / f"PHerc0211_{g}.ome.zarr")
    (data / "umbilicus.json").write_bytes((D / "run" / "data" / "umbilicus.json").read_bytes())
    m = json.loads((D / "run" / "data" / "PHerc0211.lasagna.json").read_text())
    assert "pred_dt" not in m["groups"] and "cos" not in m["groups"]
    m["groups"]["pred_dt"] = {"zarr": "PHerc0211_pred_dt.ome.zarr/1", "scaledown": 1, "channels": ["pred_dt"]}
    (data / "PHerc0211.lasagna.json").write_text(json.dumps(m, indent=1) + "\n")


if __name__ == "__main__":
    (R2 / "data").mkdir(parents=True, exist_ok=True)
    (R2 / "logs").mkdir(parents=True, exist_ok=True)
    c = chunks()
    (R2 / "logs" / "pred_dt_chunks.json").write_text(json.dumps(c, indent=1) + "\n")
    print("chunks:", {k: (v if isinstance(v, int) else len(v)) for k, v in c.items()}, flush=True)
    b = build()
    (R2 / "logs" / "pred_dt_build.json").write_text(json.dumps(b, indent=1) + "\n")
    print("build:", b, flush=True)
    manifest()
    print("PREP_DONE", time.strftime("%Y-%m-%dT%H:%M:%S%z"), flush=True)
