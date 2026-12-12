"""Read-only local Zarr opening with optional strict chunk reads."""

import zarr

from .volume_paths import volume_location

if hasattr(zarr.storage, "DirectoryStore"):

    class _CheckedChunkStore(zarr.storage.DirectoryStore):
        require_stored_chunks = False

        def getitems(self, keys, *, contexts):
            if not self.require_stored_chunks:
                return super().getitems(keys, contexts=contexts)
            try:
                return {key: self[key] for key in keys}
            except KeyError as exc:
                raise ValueError(
                    f"{self.path}: undefined fill_value and missing chunk {exc.args[0]}"
                ) from exc


def open_local_zarr(path, *, require_defined_chunks=False):
    """Open a local array, optionally refusing undefined missing Zarr v2 chunks."""
    if not require_defined_chunks:
        return zarr.open(str(path), mode="r")
    local, _ = volume_location(str(path), ".")
    if local is None or not (local / ".zarray").is_file():
        return zarr.open(str(path), mode="r")
    if not hasattr(zarr.storage, "DirectoryStore"):
        raise ValueError(f"{local}: strict local chunk checks require Zarr 2")
    chunks = _CheckedChunkStore(str(local))
    array = zarr.open(str(local), mode="r", chunk_store=chunks)
    if isinstance(array, zarr.Array):
        chunks.require_stored_chunks = array.fill_value is None
    return array
