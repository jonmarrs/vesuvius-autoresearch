"""Pure-Python stand-in for the parts of villa's native ``vc_reader`` that stos and its PHerc0841 benchmark reach.

villa's ``vc_reader`` is a compiled package; building it here needs the owner's approval, and the 3D ink pilot only
needs four of its calls: tifxyz read/write, opening a remote label array, and writing a TIFF. Volumes never come
through here: they are local uncompressed zarr v2 copies, which stos opens itself (``try_open_raw_zarr``).

The semantics follow ``vc_reader`` at villa 20d3626e9 (``vc_reader/include/vc_reader/tifxyz.hpp``): a vertex is
valid when its three coordinates are finite and non-negative; an invalid vertex reads as (-1, -1, -1); ``meta.json``
stores ``scale`` as [columns, rows]. The finding-143 harness check (stos's published PHerc0841 scores reproduced)
is what shows the stand-in is faithful enough.
"""

STANDIN = True
