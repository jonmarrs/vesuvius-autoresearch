"""tifxyz surfaces (x.tif, y.tif, z.tif, meta.json) with vc_reader's validity rule; see the package docstring."""

from __future__ import annotations

import json
import os
import shutil
import uuid as uuid_mod
from pathlib import Path

import numpy as np


class Surface:
    def __init__(self, xyz, scale=(1.0, 1.0), valid=None, uuid=None):
        xyz = np.array(xyz, dtype=np.float32, copy=True)
        if xyz.ndim != 3 or xyz.shape[-1] != 3:
            raise ValueError(f"xyz must be (rows, cols, 3), not {xyz.shape}")
        ok = np.isfinite(xyz).all(-1) & (xyz >= 0).all(-1)
        if valid is not None:
            ok &= np.asarray(valid, dtype=bool)
        xyz[~ok] = -1.0
        self.xyz = xyz
        self.valid = ok
        self.scale = (float(scale[0]), float(scale[1]))
        self.uuid = uuid


def read(location, *, mask=True, **_options):
    loc = Path(os.fspath(location))
    xyz = np.stack([_read_tif(loc / f"{c}.tif") for c in "xyz"], axis=-1)
    meta = json.loads((loc / "meta.json").read_text())
    sx, sy = meta.get("scale", [1.0, 1.0])
    valid = None
    if mask and (loc / "mask.tif").is_file():
        m = _read_tif(loc / "mask.tif")
        if m.ndim == 3:
            m = m[..., 0] if m.shape[-1] < m.shape[0] else m[0]
        if m.shape == xyz.shape[:2]:
            valid = m != 0
    return Surface(
        xyz, scale=(float(sy), float(sx)), valid=valid, uuid=meta.get("uuid")
    )


def write(
    path,
    surface,
    *,
    compression="lzw",
    tile=1024,
    mask=True,
    overwrite=False,
    pixel_um=None,
    channels=None,
):
    import tifffile

    out = Path(os.fspath(path))
    if out.exists():
        if not overwrite:
            raise FileExistsError(out)
        shutil.rmtree(out)
    out.mkdir(parents=True)
    xyz = np.where(surface.valid[..., None], surface.xyz, -1.0).astype(np.float32)
    for i, c in enumerate("xyz"):
        tifffile.imwrite(
            out / f"{c}.tif",
            xyz[..., i],
            compression=None if compression in (None, "none") else compression,
        )
    if surface.uuid is None:
        surface.uuid = str(uuid_mod.uuid4())
    meta = {
        "uuid": surface.uuid,
        "type": "seg",
        "format": "tifxyz",
        "scale": [surface.scale[1], surface.scale[0]],
    }
    (out / "meta.json").write_text(json.dumps(meta))
    if mask:
        tifffile.imwrite(out / "mask.tif", (surface.valid * 255).astype(np.uint8))


def _read_tif(path: Path) -> np.ndarray:
    import tifffile

    return np.asarray(tifffile.imread(path))
