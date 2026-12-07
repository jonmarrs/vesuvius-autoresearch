"""TIFF writing through tifffile."""

from __future__ import annotations


def write_tiff(path, array, compression="lzw", **kwargs):
    import tifffile

    tifffile.imwrite(
        str(path),
        array,
        compression=None if compression in (None, "none") else compression,
    )
