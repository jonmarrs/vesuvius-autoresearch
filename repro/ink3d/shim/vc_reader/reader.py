"""``open_node`` for public arrays (zarr v2 or v3 over HTTP or on disk); the rest refuses, so nothing silently
substitutes for vc_reader's remote volume transport."""

from __future__ import annotations


def open_node(path, *args, **kwargs):
    import zarr

    return zarr.open_array(str(path), mode="r")


def load_basic_auth(*args, **kwargs):
    raise NotImplementedError("the vc_reader stand-in reads public data only")


def _refuse(*args, **kwargs):
    raise NotImplementedError(
        "the vc_reader stand-in does not write OME-Zarr; write .npz output instead"
    )


create_group = ome_multiscales = write_pyramid_level = _refuse
