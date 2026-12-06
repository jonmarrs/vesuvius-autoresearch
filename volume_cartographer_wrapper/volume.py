"""Volume Cartographer-aligned local volume access.

Villa maintainers deprecated ``vesuvius-c`` in favor of
``volume-cartographer``. Autoresearch still needs a small Python-side data
access surface for training and non-GPU handoff gates, so this module mirrors
the chunk API the project used while staying aligned with VC3D's OME-Zarr
volume conventions.

Native Volume Cartographer is C++/CLI today, not a Python package. This wrapper
therefore uses direct Zarr reads for Python training and records the backend as
``volume-cartographer-zarr``. The C++ bridge can be added here later without
reintroducing a dependency on deprecated ``vesuvius-c``.
"""

from __future__ import annotations

from math import prod
from numbers import Integral
from pathlib import Path
from urllib.parse import unquote, urlparse

import numpy as np
import zarr

from vesuvius_autoresearch.core.local_zarr import open_local_zarr
from vesuvius_autoresearch.core.volume_paths import select_local_zarr_array


class VolumeCartographerUnavailable(RuntimeError):
    """Raised when a requested Volume Cartographer path cannot be opened."""


def local_volume_path(path_or_url: str | Path | None) -> Path:
    """Normalize the local path/file-URI contract shared by readers and planners."""
    if path_or_url is None:
        raise VolumeCartographerUnavailable("a local OME-Zarr path is required")

    value = str(path_or_url)
    parsed = urlparse(value)
    if parsed.scheme == "file":
        if (
            parsed.netloc not in {"", "localhost"}
            or parsed.query
            or parsed.fragment
            or not parsed.path.startswith("/")
        ):
            raise VolumeCartographerUnavailable(
                "file URI must identify an absolute local path"
            )
        return Path(unquote(parsed.path))
    if parsed.scheme in {"http", "https", "s3"}:
        raise VolumeCartographerUnavailable(
            "remote Volume Cartographer reads are not exposed through the "
            "Python wrapper yet; use a local OME-Zarr mirror or VC3D tooling"
        )
    if "://" in value:
        raise VolumeCartographerUnavailable(
            "only local paths and local file URIs are supported"
        )
    return Path(value)


def local_volume_array_path(path_or_url: str | Path) -> Path:
    """Resolve the actual array selected from a local array or OME level-0 group."""
    return select_local_zarr_array(local_volume_path(path_or_url))


def open_local_volume_zarr(path: Path, *, require_defined_chunks: bool = False):
    """Open the selected volume and name it when Zarr cannot load its metadata."""
    try:
        return open_local_zarr(path, require_defined_chunks=require_defined_chunks)
    except (
        zarr.errors.MetadataError,
        AttributeError,
        KeyError,
        TypeError,
        ValueError,
    ) as exc:
        raise ValueError(f"cannot open local Zarr volume {path}: {exc}") from exc


def zarr_chunk_separator(array: zarr.Array, path: Path) -> str:
    """Check the separator the opened array uses to look up its chunks."""
    # Zarr 2 resolves an omitted separator against the store when it opens.
    separator = getattr(array, "_dimension_separator", ".")
    if separator not in (".", "/"):
        raise ValueError(f"invalid Zarr chunk separator for {path}: {separator!r}")
    return separator


def validate_zarr_memory_order(array: zarr.Array, path: Path) -> None:
    """Require one of the two storage orders defined by Zarr v2."""
    # Zarr 2 can open an invalid order and fail or change layout on the first read.
    order = array.order
    if order not in ("C", "F"):
        raise ValueError(f"invalid Zarr memory order for {path}: {order!r}")


def zarr_codec_configs(array: zarr.Array):
    """Return the opened compressor and ordered filter configurations."""
    compressor = array.compressor
    return {
        "compressor": compressor.get_config() if compressor is not None else None,
        "filters": [codec.get_config() for codec in (array.filters or ())],
    }


class FastLocalVolume:
    """Read local OME-Zarr volumes with the chunk API Autoresearch expects.

    ``get_chunk`` supports both grid-indexed chunk reads
    ``get_chunk(z_chunk, y_chunk, x_chunk)`` and voxel-coordinate reads
    ``get_chunk(z, y, x, depth, height, width)``.
    Origins must be inside the volume; positive requested sizes clip only at
    the high boundary, including partial edge chunks. No implicit padding.
    """

    def __init__(
        self,
        path: str | Path,
        prefer_native: bool | None = None,
        *,
        require_defined_chunks: bool = False,
    ):
        del prefer_native  # Kept for compatibility with old call sites.
        self.source_path = local_volume_path(path).resolve()
        self.path = local_volume_array_path(self.source_path)
        self._zarr = open_local_volume_zarr(
            self.path, require_defined_chunks=require_defined_chunks
        )
        if not isinstance(self._zarr, zarr.Array):
            raise ValueError(
                "local volume must be a nonempty 3D Zarr array or group with array '0'"
            )
        self.shape = self._axis_sizes(self._zarr.shape, "shape")
        self.chunks = self._axis_sizes(self._zarr.chunks, "chunk geometry")
        if self._zarr.dtype.kind not in "uifb":
            raise ValueError("local volume must contain real numeric or boolean voxels")
        validate_zarr_memory_order(self._zarr, self.path)
        self.dtype = self._zarr.dtype
        self.fill_value = self._zarr.fill_value
        self.sep = zarr_chunk_separator(self._zarr, self.path)
        self.backend = "volume-cartographer-zarr"

    @property
    def decoded_chunk_bytes(self) -> int:
        """Return the full decoded chunk size, including padding at array edges."""
        return prod(self.chunks) * self.dtype.itemsize

    def matches_read_metadata(self, array: object) -> bool:
        """Compare the geometry and decoding settings of two open Zarr readers."""
        from zarr.util import json_dumps as zarr_json_dumps

        if (
            not isinstance(array, zarr.Array)
            or array.shape != self.shape
            or array.chunks != self.chunks
            or array.dtype != self.dtype
            or zarr_chunk_separator(array, self.path) != self.sep
            or array.order != self._zarr.order
        ):
            return False

        # Zarr's sorted encoding preserves signed zeros that codec equality ignores.
        if zarr_json_dumps(zarr_codec_configs(array)) != zarr_json_dumps(
            zarr_codec_configs(self._zarr)
        ):
            return False

        fill = array.fill_value
        if self.fill_value is None or fill is None:
            return self.fill_value is fill
        # Compare encoded scalars so equal NaN fills and signed zeros have defined equality.
        return (
            np.asarray(fill, dtype=self.dtype).tobytes()
            == np.asarray(self.fill_value, dtype=self.dtype).tobytes()
        )

    def _axis_sizes(self, sizes, name):
        if len(sizes) != 3 or any(
            not isinstance(size, Integral) or isinstance(size, bool) or size < 1
            for size in sizes
        ):
            raise ValueError(
                f"invalid Zarr {name} for {self.path}: expected three positive integer Z/Y/X sizes"
            )
        return tuple(map(int, sizes))

    def get_chunk(self, z: int, y: int, x: int, depth=None, height=None, width=None):
        def integer(value, name, minimum):
            if (
                isinstance(value, (bool, np.bool_))
                or not isinstance(value, Integral)
                or value < minimum
            ):
                raise ValueError(f"{name} must be an integer >= {minimum}")
            return int(value)

        origin = tuple(integer(value, "origin", 0) for value in (z, y, x))
        if depth is None and height is None and width is None:
            start = (
                origin[0] * self.chunks[0],
                origin[1] * self.chunks[1],
                origin[2] * self.chunks[2],
            )
            dims = self.chunks
        else:
            if depth is None or height is None or width is None:
                raise ValueError("depth, height, and width must be provided together")
            start = origin
            dims = tuple(integer(value, "size", 1) for value in (depth, height, width))

        if any(
            axis_start >= size
            for axis_start, size in zip(start, self.shape, strict=True)
        ):
            raise ValueError("read origin must lie inside the source volume")

        stop = tuple(
            min(axis_start + dim, shape)
            for axis_start, dim, shape in zip(start, dims, self.shape, strict=True)
        )
        return np.asarray(
            self._zarr[
                start[0] : stop[0],
                start[1] : stop[1],
                start[2] : stop[2],
            ]
        )


class VolumeCartographerVolume(FastLocalVolume):
    """Compatibility constructor for local Volume Cartographer OME-Zarr reads."""

    def __init__(
        self,
        cache_dir: str | Path | None = None,
        url: str | None = None,
        *,
        require_defined_chunks: bool = False,
    ):
        super().__init__(
            url or cache_dir, require_defined_chunks=require_defined_chunks
        )
