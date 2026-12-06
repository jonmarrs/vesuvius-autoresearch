import hashlib
import itertools
import json
import os
import sys
from collections import defaultdict
from io import BytesIO
from numbers import Integral, Real
from zipfile import BadZipFile

import numpy as np
import torch
from PIL import Image

# Add villa to path for ridge detection and official Volume class
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
VILLA_SRC = os.path.join(PROJECT_ROOT, "villa/vesuvius/src")
FIBER_TOOLS_PATH = os.path.join(
    PROJECT_ROOT, "villa/foundation/datasets/fibers-dataset"
)
# Where volume and valid_coords caches go when the caller passes no cache_dir.
DEFAULT_CACHE_DIR = os.path.join(PROJECT_ROOT, "test_cache")

for p in [VILLA_SRC, FIBER_TOOLS_PATH]:
    if p not in sys.path:
        sys.path.append(p)
from vesuvius_autoresearch.fibers import detect_ridges
from vesuvius_autoresearch.fibers.provenance import atomic_file

from .file_capture import MAX_VALIDATION_IMAGE_BYTES, capture_bytes
from .patch_catalog import read_patch_catalog
from .tensor_validation import all_finite


def frangi_vesselness_zcollapsed(ct_np, sigma=2.0):
    """Frangi vesselness of a [Z, H, W] CT patch, z-collapsed via mean to [H, W].

    Uses skimage's CPU Frangi filter rather than the villa clone's tools.py: the
    upstream tools.py binds a single global array backend (cupy when a GPU is
    present) whose hessian path rejects numpy input AND whose cupy path hits the
    cuSolver eigvalsh failure (the bug PR #1033 fixed but upstream still carries),
    so both branches raise here and the fiber target silently fell back to zeros.
    skimage.filters.frangi is pure-CPU, dependency-light, and matches the
    original per-patch CPU intent. black_ridges=False detects bright ridges
    (fibers brighter than background in CT).
    """
    from skimage.filters import frangi

    vesselness = frangi(ct_np.astype(np.float32), sigmas=(sigma,), black_ridges=False)
    return np.nan_to_num(np.asarray(vesselness, dtype=np.float32)).mean(axis=0)


try:
    from volume_cartographer_wrapper.volume import (
        FastLocalVolume,
        VolumeCartographerVolume,
    )
except ImportError as exc:
    print(
        f"Warning: volume_cartographer_wrapper unavailable; using direct Zarr fallback: {exc}"
    )
    from .local_zarr import open_local_zarr

    class FastLocalVolume:  # type: ignore[no-redef]
        def __init__(self, path, *, require_defined_chunks=False):
            self.path = path
            self.arr = open_local_zarr(
                path, require_defined_chunks=require_defined_chunks
            )
            self.shape = self.arr.shape
            self.backend = "zarr"

        def get_chunk(self, z, y, x, depth, height, width):
            return np.asarray(self.arr[z : z + depth, y : y + height, x : x + width])

    class VolumeCartographerVolume(FastLocalVolume):  # type: ignore[no-redef]
        def __init__(self, cache_dir=None, url=None, *, require_defined_chunks=False):
            super().__init__(
                url or cache_dir, require_defined_chunks=require_defined_chunks
            )


Image.MAX_IMAGE_PIXELS = None
_WARNING_COUNTS = defaultdict(int)


# Largest per-axis size difference accepted between a 2D label/mask and its
# volume: export rounding, not a different crop or scale.
LABEL_SHAPE_TOLERANCE_PX = 2


def _coordinate_cache_path(
    cache_dir, uri, shape, patch_size, target, bbox_threshold, label_threshold
):
    """Identify the fitted selection pixels/settings, without another full-image copy.

    Bump the namespace when the coordinate finder or fallback recipe changes.
    An absent target means the sampler receives implicit uint8 ones on the grid.
    """
    if (
        not isinstance(patch_size, Integral)
        or isinstance(patch_size, bool)
        or patch_size <= 0
    ):
        raise ValueError("coordinate-cache patch_size must be a positive integer")
    for name, value in (
        ("bbox_threshold", bbox_threshold),
        ("label_threshold", label_threshold),
    ):
        if (
            not isinstance(value, Real)
            or isinstance(value, bool)
            or not 0 <= value <= 1
        ):
            raise ValueError(
                f"coordinate-cache {name} must be a finite ratio in [0, 1]"
            )
    recipe = {
        "volume_uri": str(uri),
        "volume_shape": [int(n) for n in shape],
        "patch_size": int(patch_size),
        # Keep type and precision: float() can collapse a longdouble/Fraction
        # threshold onto a value with different comparison semantics.
        "thresholds": [
            (type(value).__module__, type(value).__qualname__, repr(value))
            for value in (bbox_threshold, label_threshold)
        ],
        "fallback_thresholds": [0.01, 0.01],
        "target": {"implicit_ones": True}
        if target is None
        else {"shape": list(target.shape), "dtype": target.dtype.str},
    }
    digest = hashlib.sha256(
        json.dumps(
            recipe, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    )
    if target is not None:
        for start in range(0, len(target), 64):
            rows = np.ascontiguousarray(target[start : start + 64])
            digest.update(memoryview(rows).cast("B"))
    return os.path.join(
        cache_dir, f"valid_coords_villa_content_v1_{digest.hexdigest()}.npy"
    )


def _load_coordinate_cache(path, shape, patch_size):
    """Reuse complete coordinate arrays; damaged derived caches are misses.

    Do not unlink a rejected file: a concurrent writer may have replaced it.
    Permission and other operating-system failures still propagate.
    """
    try:
        coords = np.load(path, allow_pickle=False)
    except FileNotFoundError:
        return None
    except (EOFError, ValueError, BadZipFile):
        print(f"Warning: ignoring unreadable coordinate cache {path}; recomputing")
        return None
    if isinstance(coords, np.ndarray):
        if (
            coords.ndim == 2
            and coords.shape[1] == 2
            and len(coords) > 0
            and coords.dtype.kind in "iu"
            and np.all(coords >= 0)
            and np.all(coords[:, 0] <= shape[1] - patch_size)
            and np.all(coords[:, 1] <= shape[2] - patch_size)
        ):
            return coords
    else:
        coords.close()  # np.load can return an NPZ archive instead of an array.
    print(f"Warning: ignoring invalid coordinate cache {path}; recomputing")
    return None


# A DataLoader worker's own counts end with it; share_warning_counts gives it
# a store the training process can read: (Manager dict, Manager lock).
_SHARED_COUNTS = None


def warning_counts() -> dict:
    """How often each degraded-input fallback fired in this process.

    The messages stop after a few per key; the counts do not, so a run can
    record that it trained on unwarped or zero-ridge patches. DataLoader
    workers count in a shared store as well (share_warning_counts).
    """
    return dict(_WARNING_COUNTS)


def share_warning_counts(counts, lock, worker_id=None):
    """Also count this process's warnings in ``counts`` (a Manager dict, under
    ``lock``). A DataLoader worker_init_fn: the worker's own counts are lost
    when it exits."""
    global _SHARED_COUNTS
    _SHARED_COUNTS = (counts, lock)


def _warn_limited(key, message, limit=5):
    _WARNING_COUNTS[key] += 1
    if _SHARED_COUNTS is not None:
        counts, lock = _SHARED_COUNTS
        with lock:
            counts[key] = counts.get(key, 0) + 1
    count = _WARNING_COUNTS[key]
    if count <= limit:
        print(f"Warning: {message}")
    elif count == limit + 1:
        print(f"Warning: suppressing further {key} warnings")


class CTReadCounts:
    """Completed backend calls for one training loader.

    Each worker writes its own pair of counters. Take the snapshot after
    stopping the loader, so the hot path needs neither locks nor Manager RPCs.
    """

    def __init__(self, workers: int = 0):
        self._slots = [0, 0]
        if workers:
            from multiprocessing import get_context

            self._slots = get_context("spawn").RawArray("Q", 2 * (workers + 1))

    def record(self, *, raised: bool):
        worker = torch.utils.data.get_worker_info()
        offset = 2 * (worker.id + 1) if worker is not None else 0
        self._slots[offset + int(raised)] += 1

    def snapshot(self) -> dict[str, int]:
        return {
            "returned": sum(self._slots[::2]),
            "raised": sum(self._slots[1::2]),
        }


def _mismatch_hint(label_hw, volume_shape):
    """Why a 2D label might not fit a ``(depth, H, W)`` volume, for the error."""
    tol = LABEL_SHAPE_TOLERANCE_PX
    for a, b in itertools.permutations(range(3), 2):
        if (a, b) == (1, 2):
            continue  # (H, W) is the expected plane
        plane = (volume_shape[a], volume_shape[b])
        if all(abs(x - y) <= tol for x, y in zip(label_hw, plane, strict=True)):
            return (
                "The label matches another pair of the volume's axes (full shape "
                f"{tuple(volume_shape)}): the volume or the label is likely "
                "transposed; fix the axis order before training."
            )
    return (
        "A size difference this large is a different crop or scale, not export "
        "rounding; register the label to the volume grid before training."
    )


_CUPY_UNSET = object()
_CUPY = _CUPY_UNSET


def _cupy():
    """CuPy when the fibers backend can use it and a device is present, else None.

    Decided once per process. Uses fibers.detection's own check (CuPy and
    cupyx.scipy.ndimage), so this never hands CuPy arrays to a detect_ridges that
    would treat them as NumPy, and asks for a device like fibers.cli does: CuPy
    is a hard dependency, so importable is not the same as usable.
    """
    global _CUPY
    if _CUPY is _CUPY_UNSET:
        _CUPY = None
        from vesuvius_autoresearch.fibers import detection

        if detection.HAS_CUPY:
            try:
                if detection.cp.cuda.runtime.getDeviceCount() > 0:
                    _CUPY = detection.cp
            except Exception:
                pass
    return _CUPY


def _finite_extrema(array: np.ndarray) -> bool:
    """Check a nonempty real array without allocating a full boolean mask."""
    # Both reductions propagate NaN. The extrema also expose either infinity.
    return bool(np.isfinite(array.min()) and np.isfinite(array.max()))


def ridge_channel(ct, sigma, uri, strict=False) -> torch.Tensor:
    """The ridge channel for a ``[Z, H, W]`` CT patch, as float32 on the CPU.

    The single implementation behind both datasets: CuPy when it imports, the
    CPU otherwise. Two diverging copies were how one of them came to discard
    every GPU result (``.to(self.device)``, an attribute never set). A failure
    is an error under ``strict`` and otherwise a counted warning with a zero
    channel, which is a different input, never a quiet substitute.
    """
    ct = np.asarray(ct, dtype=np.float32)
    # Input problems are the data's, not the GPU's: report them once instead of
    # failing on the GPU, counting a GPU fallback, and failing again on the CPU.
    if min(ct.shape) < 3:
        return _ridge_failure(
            ct, uri, strict, f"a {ct.shape} patch is too small for ridge detection"
        )
    if not _finite_extrema(ct):
        return _ridge_failure(ct, uri, strict, "non-finite CT values")

    def checked(ridges):
        # A result of the wrong shape or with non-finite values is a failure,
        # not a feature (from #48's strict-preprocessing contract).
        ridges = np.asarray(ridges, dtype=np.float32)
        if ridges.shape != ct.shape or not _finite_extrema(ridges):
            raise ValueError("ridge detection returned invalid shape or values")
        return torch.from_numpy(ridges)

    cp = _cupy()
    if cp is not None:
        try:
            return checked(cp.asnumpy(detect_ridges(cp.asarray(ct), sigma=sigma)))
        except Exception as exc:
            _warn_limited(
                "ridge_gpu_fallback",
                f"GPU ridge detection failed for {uri}; using the CPU: "
                f"{type(exc).__name__}: {exc}",
            )
    try:
        return checked(detect_ridges(ct, sigma=sigma))
    except Exception as exc:
        return _ridge_failure(
            ct, uri, strict, f"ridge detection failed: {type(exc).__name__}: {exc}", exc
        )


def _ridge_failure(ct, uri, strict, reason, cause=None):
    if strict:
        raise RuntimeError(f"{uri}: {reason}") from cause
    _warn_limited("ridge_fallback", f"{uri}: {reason}; using zero ridges")
    return torch.zeros(ct.shape, dtype=torch.float32)


class FastVesuviusVolume:
    """
    Optimized volume loader aligned with Villa Volume Cartographer / VC3D
    OME-Zarr conventions plus CuPy tools for on-the-fly ridge detection.

    strict_reads checks complete supported CT reads and requires real ridge
    features. Permissive mode keeps the legacy counted fallbacks.
    """

    def __init__(
        self,
        volume_uri,
        cache_dir=None,
        use_ridges=False,
        ridge_sigma=2.0,
        strict_reads=False,
        read_counts: CTReadCounts | None = None,
    ):
        if not isinstance(strict_reads, bool):
            raise ValueError("strict_reads must be a boolean")
        self.uri = volume_uri
        self.cache_dir = cache_dir or DEFAULT_CACHE_DIR
        self.use_ridges = use_ridges
        self.ridge_sigma = ridge_sigma
        self.strict_reads = strict_reads
        self._read_counts = read_counts

        self._init_vol()
        self.shape = self.vol.shape
        if self.strict_reads:
            self._validate_shape()

    def _validate_shape(self):
        if len(self.shape) != 3 or any(
            not isinstance(value, Integral) or isinstance(value, bool) or value <= 0
            for value in self.shape
        ):
            raise ValueError(
                f"{self.uri}: strict CT reads require a nonempty Z/Y/X volume"
            )

    def _read_chunk(self, z, y, x, d, h, w):
        if self.strict_reads:
            request = (z, y, x, d, h, w)
            if any(
                not isinstance(value, Integral) or isinstance(value, bool)
                for value in request
            ):
                raise ValueError(
                    f"{self.uri}: CT coordinates and lengths must be integers"
                )
            z, y, x, d, h, w = map(int, request)
            if (
                min(z, y, x) < 0
                or min(d, h, w) <= 0
                or any(
                    end > limit
                    for end, limit in zip(
                        (z + d, y + h, x + w), self.shape, strict=True
                    )
                )
            ):
                raise ValueError(
                    f"{self.uri}: CT request must be nonempty and within volume shape {self.shape}"
                )
        try:
            ct = self.vol.get_chunk(z, y, x, d, h, w)
        except Exception:
            if self._read_counts is not None:
                self._read_counts.record(raised=True)
            raise
        if self._read_counts is not None:
            self._read_counts.record(raised=False)
        if self.strict_reads:
            ct = np.asarray(ct)
            if ct.shape != (d, h, w):
                raise ValueError(
                    f"{self.uri}: CT read returned shape {ct.shape}, expected {(d, h, w)}"
                )
            if not (
                (ct.dtype.kind == "u" and ct.dtype.itemsize in (1, 2))
                or ct.dtype.kind == "f"
            ):
                raise ValueError(
                    f"{self.uri}: unsupported CT dtype {ct.dtype}; strict reads require uint8, uint16 or floating CT"
                )
            if ct.dtype.kind == "f":
                limit = np.finfo(np.float32).max
                # The reductions propagate NaN, which fails the range comparison.
                if not (-limit <= ct.min() and ct.max() <= limit):
                    raise ValueError(
                        f"{self.uri}: CT values must remain finite as float32"
                    )
        return ct

    def _init_vol(self):
        if os.path.exists(self.uri):
            # Auto-detect OME-Zarr resolution levels
            local_path = self.uri
            if not os.path.exists(os.path.join(local_path, ".zarray")):
                # Check for OME-Zarr structure (level 0 is full res)
                level0_path = os.path.join(local_path, "0")
                if os.path.exists(os.path.join(level0_path, ".zarray")):
                    local_path = level0_path
                    print(f"Detected OME-Zarr: Using level 0 at {local_path}")
            self.vol = FastLocalVolume(
                local_path, require_defined_chunks=self.strict_reads
            )
            self.backend = "zarr"
        else:
            self.vol = VolumeCartographerVolume(
                cache_dir=self.cache_dir,
                url=self.uri,
                require_defined_chunks=self.strict_reads,
            )
            self.backend = "volume-cartographer"

    def __getstate__(self):
        state = self.__dict__.copy()
        state.pop("vol", None)
        return state

    def __setstate__(self, state):
        self.__dict__.update(state)
        self.__dict__.setdefault("strict_reads", False)
        self.__dict__.setdefault("_read_counts", None)
        self._init_vol()
        if self.strict_reads:
            self.shape = self.vol.shape
            self._validate_shape()

    def normalize(self, patch):
        if isinstance(patch, torch.Tensor):
            result = patch.float()
        else:
            result = torch.from_numpy(patch).float()
        if self.strict_reads and not all_finite(result):
            raise ValueError(f"{self.uri}: normalized model input must be finite")
        return result

    def read_ct(self, z, y, x, d, h, w) -> np.ndarray:
        """Scale uint8/uint16 to unit range; pass floating CT through as float32."""
        # Fetch raw CT data through the Volume Cartographer-aligned local
        # OME-Zarr compatibility layer.
        ct = self._read_chunk(z, y, x, d, h, w)
        # Classify in native byte order. The float32 cast also converts the data
        # to native byte order, so scaling can reuse that copy.
        dtype = ct.dtype.newbyteorder("=")
        if np.issubdtype(dtype, np.floating):
            return ct.astype(np.float32)
        if dtype == np.uint16:
            scale = 65535.0
        else:
            scale = 255.0
            if dtype != np.uint8:
                _warn_limited(
                    "ct_unknown_dtype",
                    f"unknown CT dtype {dtype} for {self.uri}; falling back to /255.0 normalization.",
                )
        normalized = ct.astype(np.float32)
        normalized /= scale
        return normalized

    def __getitem__(self, key) -> torch.Tensor:
        """
        Supports slicing like [z0:z1, y0:y1, x0:x1]
        Computes ridges on-the-fly if enabled.
        """
        z_slice, y_slice, x_slice = key
        if self.strict_reads and any(
            not isinstance(axis, slice)
            or axis.start is None
            or axis.stop is None
            or (
                axis.step is not None
                and (
                    not isinstance(axis.step, Integral)
                    or isinstance(axis.step, bool)
                    or axis.step != 1
                )
            )
            for axis in key
        ):
            raise ValueError(
                f"{self.uri}: strict CT slices need explicit bounds and a unit step"
            )
        ct_norm = self.read_ct(
            z_slice.start,
            y_slice.start,
            x_slice.start,
            z_slice.stop - z_slice.start,
            y_slice.stop - y_slice.start,
            x_slice.stop - x_slice.start,
        )
        ct_tensor = torch.from_numpy(ct_norm)

        if self.use_ridges:
            ridges_tensor = ridge_channel(
                ct_norm, self.ridge_sigma, self.uri, strict=self.strict_reads
            )
            return torch.stack([ct_tensor, ridges_tensor], dim=0)

        return ct_tensor

    def get_raw_patch(self, z, y, x, d, h, w) -> torch.Tensor:
        ct = self._read_chunk(z, y, x, d, h, w)
        if not ct.dtype.isnative:  # e.g. a big-endian zarr; torch needs native
            ct = ct.astype(ct.dtype.newbyteorder("="))
        if ct.dtype == np.uint16:
            ct = ct.astype(np.int32)
        return torch.from_numpy(ct)


def load_unit_image(path, *, contents: bytes | None = None) -> np.ndarray:
    """A label or mask image as float32 in [0, 1].

    0/1 images are kept as they are; 8-bit values (up to 255) are divided by
    255 and 16-bit ones (above 255) by 65535. Every image used to be divided by
    255 when its maximum passed 1, so a 16-bit label (PNG mode I;16, 0/65535)
    reached the BCE and Dice losses as targets of 257, and the Dice
    behind val_bpb summed it unbinarized. Anything still outside [0, 1] is
    refused.
    """
    with Image.open(path if contents is None else BytesIO(contents)) as img:
        values = np.array(img).astype(np.float32)
    peak = float(values.max()) if values.size else 0.0
    if peak > 1.0:
        values /= 255.0 if peak <= 255.0 else 65535.0
    if values.size and (
        not np.isfinite(values).all() or values.min() < 0 or values.max() > 1
    ):
        raise ValueError(
            f"{path}: values must be 0/1, 8-bit or 16-bit; got the range "
            f"{float(np.nanmin(values))}..{float(np.nanmax(values))} after scaling"
        )
    return values


def _read_validation_image(path, expected_sha256) -> np.ndarray | None:
    if path is None:
        if expected_sha256 is not None:
            raise RuntimeError("the selected validation image is missing")
        return None
    _, contents = capture_bytes(path, MAX_VALIDATION_IMAGE_BYTES)
    if hashlib.sha256(contents).hexdigest() != expected_sha256:
        raise RuntimeError(f"validation image changed while read: {path}")
    return load_unit_image(path, contents=contents)


def _read_depth(available, requested, minimum, uri):
    depth = min(available, requested)
    if minimum is not None and depth < minimum:
        raise ValueError(
            f"{uri}: CT read has {depth} slices but requires at least {minimum}"
        )
    return depth


def band_read_range(depth_band, depth_margin, depth, read, uri):
    """[start, end) of the slices reads are drawn from: depth_band widened by
    depth_margin (the context around the model's window), clamped to the volume.
    None for no band (the whole depth)."""
    if depth_band is None:
        return None
    band_start, band_end = int(depth_band[0]), int(depth_band[1])
    if band_start < 0 or band_end > depth:
        raise ValueError(
            f"depth_band {list(depth_band)} lies outside {uri} ({depth} slices)"
        )
    start = max(0, band_start - depth_margin)
    end = min(depth, band_end + depth_margin)
    if end - start < read:
        raise ValueError(
            f"depth_band {list(depth_band)} (with a {depth_margin}-slice "
            f"margin) cannot hold a {read}-slice read of {uri} ({depth} slices)"
        )
    return start, end


def _read_start(rng, depth_range, depth, read):
    """A read's first slice, drawn uniformly so the read lies in depth_range
    (the whole depth when None)."""
    start, end = depth_range or (0, depth)
    spare = end - start - read
    return start + (rng.randint(0, spare + 1) if spare > 0 else 0)


def _lasagna_unavailable_reason(patch):
    """Why the lasagna warp cannot run on this patch, or None if it can.

    uint8 patches go through villa's kernel, which checks that every input is a
    CUDA tensor and the grid is (D, H, W, 3). Patches are read on the CPU, so
    they are refused before the first call JIT-compiles the extension: that
    compile's failure (no nvcc, CUDA_HOME unset) was the only cause ever logged,
    and installing a toolkit would only have moved the failure into the kernel.
    float32 and float64 patches use torch's grid_sample on any device; half
    precision does not (the sampling grid is float32). Other dtypes, including
    int32 (how uint16 volumes are read), have no warp.
    """
    if patch.dtype == torch.uint8:
        if patch.device.type != "cuda":
            return (
                "villa's uint8 grid_sample kernel takes CUDA tensors; "
                f"this patch is on {patch.device.type}"
            )
        return None
    if patch.dtype not in (torch.float32, torch.float64):
        return f"no lasagna warp for {patch.dtype} patches"
    return None


class VesuviusLabeledDataset(torch.utils.data.Dataset):
    """CT patches and labels, with optional preprocessing.

    ``strict_reads=True`` requires requested preprocessing to succeed as well as
    the source read. It is used for measurements: substituted features or an
    unwarped patch cannot represent the requested input configuration. A working
    CPU ridge implementation remains a valid fallback from an unavailable GPU.
    The default permissive mode retains warning-and-fallback behavior.

    Validation supplies expected_image_sha256 for the (labels, mask) pair.
    The image bytes must match before decoding. None represents an absent image.
    A caller can set min_read_depth to require a minimum buffered read.
    Supervised training sets require_input_images to open the selected label
    image and any selected mask, even if a path disappears after selection.

    Coordinate caches identify the effective fitted selection pixels and sampler
    settings. Timestamp-only caches are ignored and preserved. Explicit JSON
    catalogs bypass this cache; it does not hash CT intensities or establish
    label registration or training/validation independence.
    """

    def __init__(
        self,
        volume_uri,
        labels_path,
        mask_path=None,
        patch_size=64,
        num_layers=16,
        seed=None,
        cache_dir=None,
        use_ridges=False,
        ridge_sigma=2.0,
        use_lasagna=False,
        is_unlabeled=False,
        require_ink=False,
        target_fiber_source="sobel_z",
        target_fiber_sigma=2.0,
        min_mask_ratio=0.05,
        min_ink_ratio=0.01,
        patches_json=None,
        jitter=True,
        strict_reads=False,
        depth_band=None,
        depth_margin=0,
        expected_image_sha256: tuple[str | None, str | None] | None = None,
        min_read_depth: int | None = None,
        require_input_images: bool = False,
        read_counts: CTReadCounts | None = None,
    ):
        if not isinstance(strict_reads, bool):
            raise ValueError("strict_reads must be a boolean")
        if require_input_images and not labels_path:
            raise ValueError("supervised training requires a label image path")
        self.volume = FastVesuviusVolume(
            volume_uri,
            cache_dir=cache_dir,
            use_ridges=use_ridges,
            ridge_sigma=ridge_sigma,
            strict_reads=strict_reads,
            read_counts=read_counts,
        )
        self.patch_size = patch_size
        self.shape = self.volume.shape
        self.num_layers = _read_depth(
            self.shape[0], num_layers, min_read_depth, volume_uri
        )
        # depth_band [start, end): the slices the model's window should show;
        # reads are drawn from the band widened by depth_margin (the context
        # around the window), clamped to the volume. None: the whole depth.
        self.depth_range = band_read_range(
            depth_band, depth_margin, self.shape[0], self.num_layers, volume_uri
        )
        # __getitem__ normalises uint8 (/255) and uint16 (read as int32, /65535)
        # and passes floats through; any other dtype reached the model raw.
        # Checked from the array's metadata, without reading CT.
        vol = self.volume.vol
        dtype = getattr(vol, "dtype", None) or getattr(
            getattr(vol, "arr", None), "dtype", None
        )
        dtype = None if dtype is None else np.dtype(dtype)
        if dtype is not None and not (
            (dtype.kind == "u" and dtype.itemsize in (1, 2)) or dtype.kind == "f"
        ):
            raise ValueError(
                f"unsupported CT dtype {dtype} for {volume_uri}; the labeled "
                "dataset normalises uint8 and uint16 volumes and passes floats through"
            )
        self.seed = seed
        self.jitter = jitter
        self.strict_reads = strict_reads
        self.use_ridges = use_ridges
        self.use_lasagna = use_lasagna
        self.is_unlabeled = is_unlabeled
        self.require_ink = require_ink
        self.min_mask_ratio = min_mask_ratio
        self.min_ink_ratio = min_ink_ratio
        # target_fiber_source: "sobel_z" (default: a zero placeholder for the
        # 3rd tuple element) or "frangi" (Frangi vesselness of the CT patch,
        # with skimage on the CPU). train.py asks for the placeholder and
        # computes either target from the batch on its device
        # (train.fiber_target).
        self.target_fiber_source = target_fiber_source
        self.target_fiber_sigma = target_fiber_sigma

        if expected_image_sha256 is not None:
            labels_sha256, mask_sha256 = expected_image_sha256
            self.labels = _read_validation_image(labels_path, labels_sha256)
            self.mask = _read_validation_image(mask_path, mask_sha256)
        else:
            self.labels = (
                load_unit_image(labels_path)
                if labels_path and (require_input_images or os.path.exists(labels_path))
                else None
            )
            self.mask = (
                load_unit_image(mask_path)
                if mask_path and (require_input_images or os.path.exists(mask_path))
                else None
            )

        # Guard: the 2D label/mask must spatially correspond to the volume's
        # (H, W) plane (self.shape == (depth, H, W)). Some fragments store their
        # CT as (H, depth, W) instead, so a naive load silently misaligns labels
        # against transposed CT — the model then trains on garbage and scores
        # ~chance, with the only visible symptom a downstream collate crash. Fail
        # loudly here instead. Exports of the same segment differ by rounding
        # (0-1 px across the registered segments in reports/scorer_vs_labels.json);
        # anything larger is a different crop or scale. The tolerance used to be
        # 20% of each side (~1,600 px on an 8,181 px fragment), which let a
        # misregistered label train and validate silently.
        vol_hw = (self.shape[1], self.shape[2])
        coords_from_json = patches_json is not None
        for _name in ("labels", "mask"):
            _arr = getattr(self, _name)
            if _arr is None or (_name == "mask" and coords_from_json):
                continue  # a mask only places patches; patches.json replaces it
            if _name == "labels" and _arr.ndim != 2:
                # Labels are cut into patches: an RGB(A) PNG passed the old
                # (H, W)-only check and produced [p, p, C] label patches. A mask
                # may keep its channels; villa's patch finder collapses them.
                raise ValueError(
                    f"labels for {volume_uri} must be a single-channel image; "
                    f"got array shape {_arr.shape}"
                )
            lh, lw = _arr.shape[:2]
            if (
                abs(lh - vol_hw[0]) > LABEL_SHAPE_TOLERANCE_PX
                or abs(lw - vol_hw[1]) > LABEL_SHAPE_TOLERANCE_PX
            ):
                raise ValueError(
                    f"{_name} shape {(lh, lw)} does not match volume (H, W)="
                    f"{vol_hw} for {volume_uri} (tolerance "
                    f"{LABEL_SHAPE_TOLERANCE_PX} px). "
                    + _mismatch_hint((lh, lw), tuple(self.shape))
                )
            if (lh, lw) != vol_hw:
                # Within tolerance, put it on the volume grid: crop the extra
                # row/column, or pad a missing one with zeros. A label 1-2 px
                # short otherwise gave edge patches a shorter label than
                # patch_size, and collation failed.
                fitted = np.zeros(vol_hw + _arr.shape[2:], dtype=_arr.dtype)
                h, w = min(lh, vol_hw[0]), min(lw, vol_hw[1])
                fitted[:h, :w] = _arr[:h, :w]
                setattr(self, _name, fitted)

        # Select exactly the array passed to the finder, after fitting it to
        # the volume grid. Timestamps/paths do not identify those pixels.
        if self.require_ink and self.labels is not None:
            target_array, lbl_thresh = self.labels, self.min_ink_ratio
        elif self.mask is not None:
            target_array, lbl_thresh = self.mask, self.min_mask_ratio
        else:
            target_array, lbl_thresh = None, 0.0
        cache_path = (
            None
            if coords_from_json
            else _coordinate_cache_path(
                self.volume.cache_dir,
                volume_uri,
                self.shape,
                self.patch_size,
                target_array,
                self.min_mask_ratio,
                lbl_thresh,
            )
        )
        if cache_path is not None:
            # Match the validated integer in the key: narrow NumPy integers
            # can overflow when the sampler subtracts them from grid sizes.
            self.patch_size = int(self.patch_size)
        cached_coords = (
            None
            if cache_path is None
            else _load_coordinate_cache(cache_path, self.shape, self.patch_size)
        )

        self.patch_catalog_sha256 = None
        if coords_from_json:
            print(f"Loading valid coordinates from JSON patch catalog: {patches_json}")
            coords, self.patch_catalog_sha256 = read_patch_catalog(
                patches_json, self.shape, self.patch_size
            )
            self.valid_coords = np.asarray(coords, dtype=np.int64)
            self.patch_size = int(self.patch_size)
        elif cached_coords is not None:
            self.valid_coords = cached_coords
        else:
            assert cache_path is not None
            print(
                f"Finding valid coordinates (require_ink={require_ink}) for {volume_uri} using Villa find_valid_patches..."
            )

            from .patch_catalog import find_valid_patches

            if target_array is None:
                target_array = np.ones((self.shape[1], self.shape[2]), dtype=np.uint8)

            results = find_valid_patches(
                label_arrays=[target_array],
                label_names=[volume_uri],
                patch_size=(self.patch_size, self.patch_size),
                bbox_threshold=self.min_mask_ratio,
                label_threshold=lbl_thresh,
                valid_patch_find_resolution=0,  # Use full-res in-memory arrays directly
            )

            self.valid_coords = []
            for patch in results["fg_patches"]:
                pos = patch["start_pos"]
                if len(pos) == 3:
                    z, y, x = pos
                    self.valid_coords.append((y, x))
                elif len(pos) == 2:
                    y, x = pos
                    self.valid_coords.append((y, x))

            if not self.valid_coords:
                print(
                    "  WARNING: No patches found. Retrying with any non-zero pixels..."
                )
                results_fallback = find_valid_patches(
                    label_arrays=[target_array],
                    label_names=[volume_uri],
                    patch_size=(self.patch_size, self.patch_size),
                    bbox_threshold=0.01,
                    label_threshold=0.01,
                    valid_patch_find_resolution=0,
                )
                for patch in results_fallback["fg_patches"]:
                    pos = patch["start_pos"]
                    if len(pos) == 3:
                        z, y, x = pos
                        self.valid_coords.append((y, x))
                    elif len(pos) == 2:
                        y, x = pos
                        self.valid_coords.append((y, x))

                # No silent (0, 0) stand-in: it was cached, and 203 logged runs
                # validated (and selected models) on that single corner patch.
                if not self.valid_coords:
                    raise ValueError(
                        f"no {self.patch_size}px patch of {volume_uri} has "
                        f"{'ink' if self.require_ink and self.labels is not None else 'mask'} "
                        "coverage, even at the relaxed 1% thresholds; check the "
                        "label/mask alignment and require_ink"
                    )

            self.valid_coords = np.array(self.valid_coords, dtype=np.int32)
            print(f"  Found {len(self.valid_coords)} valid patches.")
            with atomic_file(cache_path, "wb") as stream:
                np.save(stream, self.valid_coords, allow_pickle=False)

        print(
            f"Initialized Dataset: Volume {self.shape}, Valid Patches {len(self.valid_coords)}, is_unlabeled={self.is_unlabeled}"
        )

    def _apply_lasagna_flattening(self, patch_vol):
        """Per-pixel surface flattening for papyrus CT patches.

        For each (y, x) column, estimate the local Z-position of the
        papyrus surface as a softmax-weighted argmax of intensity along
        Z, smooth the surface, then 3D-grid_sample so every column is
        re-centered on its local surface. This reduces inter-column Z
        misalignment that confuses ink models trained on flat-2D labels.

        Accepts [Z, H, W] (3D) or [C, Z, H, W] (4D) tensors and returns
        the same shape. Falls back to the unmodified patch_vol if
        use_lasagna is False, the volume is too thin (D < 3), or the
        warp raises an exception. Strict reads reject a requested warp that
        cannot run instead of returning an unwarped sample. Which patches can
        be warped: see _lasagna_unavailable_reason. The two warps differ where
        a shifted column leaves the patch: villa's uint8 kernel reads zeros,
        torch's grid_sample repeats the edge slice.
        """
        if not self.use_lasagna:
            return patch_vol
        if patch_vol.shape[-3] < 3:
            if getattr(self, "strict_reads", False):
                raise RuntimeError("Lasagna flattening requires at least 3 slices")
            return patch_vol
        try:
            reason = _lasagna_unavailable_reason(patch_vol)
            if reason:
                raise RuntimeError(reason)
            is_3d = patch_vol.dim() == 3
            vol = patch_vol.unsqueeze(0) if is_3d else patch_vol  # [C, Z, H, W]
            C, Z, H, W = vol.shape
            device, dtype = vol.device, vol.dtype

            # 1. Surface estimation: softmax-weighted Z index, averaged across channels.
            vol_f = vol.float() if dtype == torch.uint8 else vol
            intensity = vol_f.mean(dim=0)  # [Z, H, W]
            z_indices = torch.arange(Z, device=device, dtype=torch.float32).view(
                Z, 1, 1
            )
            weights = torch.nn.functional.softmax(intensity, dim=0)  # [Z, H, W]
            z_surface = (weights * z_indices).sum(dim=0)  # [H, W]

            # Smooth surface to suppress pixel-level noise from CT artifacts.
            z_surface = z_surface.view(1, 1, H, W)
            z_surface = torch.nn.functional.avg_pool2d(
                z_surface, kernel_size=5, stride=1, padding=2
            ).view(H, W)

            z_center = (Z - 1) / 2.0

            if dtype == torch.uint8:
                # By absolute path, not a relative sys.path entry: that only resolved
                # from the repository root (elsewhere the except below silently
                # disabled flattening) and shadowed ~90 generic module names.
                from vesuvius_autoresearch.core.villa_modules import load_villa_leaf

                grid_sample_3d_u8 = load_villa_leaf(
                    "lasagna/grid_sample_3d_u8.py"
                ).grid_sample_3d_u8

                z_offset = z_surface - z_center  # absolute coords
                z_offset = z_offset.unsqueeze(0).expand(Z, -1, -1)  # [Z, H, W]

                z_grid, y_grid, x_grid = torch.meshgrid(
                    torch.arange(Z, device=device, dtype=torch.float32),
                    torch.arange(H, device=device, dtype=torch.float32),
                    torch.arange(W, device=device, dtype=torch.float32),
                    indexing="ij",
                )
                new_z = z_grid + z_offset
                grid = torch.stack([x_grid, y_grid, new_z], dim=-1)  # [Z, H, W, 3]

                offset = torch.tensor(
                    [0.0, 0.0, 0.0], device=device, dtype=torch.float32
                )
                inv_scale = torch.tensor(
                    [1.0, 1.0, 1.0], device=device, dtype=torch.float32
                )

                warped = grid_sample_3d_u8(vol.contiguous(), grid, offset, inv_scale)
            else:
                # 2. Build sampling grid in normalized [-1, 1] coords.
                z_offset = (z_surface - z_center) * (2.0 / max(1, Z - 1))  # [H, W]
                z_offset = z_offset.unsqueeze(0).expand(Z, -1, -1)  # [Z, H, W]

                z_grid, y_grid, x_grid = torch.meshgrid(
                    torch.linspace(-1.0, 1.0, Z, device=device, dtype=dtype),
                    torch.linspace(-1.0, 1.0, H, device=device, dtype=dtype),
                    torch.linspace(-1.0, 1.0, W, device=device, dtype=dtype),
                    indexing="ij",
                )
                new_z = z_grid + z_offset
                # grid_sample expects (x, y, z) order in the last dim.
                grid = torch.stack([x_grid, y_grid, new_z], dim=-1).unsqueeze(
                    0
                )  # [1, Z, H, W, 3]

                warped = torch.nn.functional.grid_sample(
                    vol.unsqueeze(0),
                    grid,
                    mode="bilinear",
                    padding_mode="border",
                    align_corners=True,
                ).squeeze(0)  # [C, Z, H, W]

            if (
                not isinstance(warped, torch.Tensor)
                or warped.shape != vol.shape
                or warped.dtype != vol.dtype
                or warped.device != vol.device
                or not torch.isfinite(warped).all()
            ):
                raise ValueError("Lasagna warp returned invalid shape, dtype or values")
            if is_3d:
                warped = warped.squeeze(0)
            return warped
        except Exception as exc:
            if getattr(self, "strict_reads", False):
                raise RuntimeError(
                    f"Lasagna flattening failed for {self.volume.uri}: {type(exc).__name__}: {exc}"
                ) from exc
            _warn_limited(
                "lasagna_warp_failed",
                f"Lasagna flattening failed for {self.volume.uri}; returning unwarped patch: {type(exc).__name__}: {exc}",
            )
            return patch_vol

    def __len__(self):
        return len(self.valid_coords)

    def get_labeled_unlabeled_patch_indices(self):
        indices = list(range(len(self)))
        if self.is_unlabeled:
            return [], indices
        return indices, []

    def __getitem__(self, idx):
        y0, x0 = self.valid_coords[idx]
        rng = np.random.RandomState(idx + (self.seed or 0))
        if getattr(self, "jitter", True):
            # Large jitter so non-overlapping grid centers from Villa provide continuous coverage
            half_p = self.patch_size // 2
            y0 = max(
                0,
                min(
                    self.shape[1] - self.patch_size,
                    y0 + rng.randint(-half_p, half_p + 1),
                ),
            )
            x0 = max(
                0,
                min(
                    self.shape[2] - self.patch_size,
                    x0 + rng.randint(-half_p, half_p + 1),
                ),
            )

        z_depth = self.shape[0]
        z_request = min(self.num_layers, z_depth)
        # Without a depth range this draws exactly as before (protocol v2).
        z0 = _read_start(rng, getattr(self, "depth_range", None), z_depth, z_request)

        try:
            if isinstance(self.volume, FastVesuviusVolume):
                patch_vol = self.volume.get_raw_patch(
                    z0, y0, x0, z_request, self.patch_size, self.patch_size
                )
            else:
                patch_vol = self.volume[
                    z0 : z0 + z_request,
                    y0 : y0 + self.patch_size,
                    x0 : x0 + self.patch_size,
                ]

            # patch_vol = patch_vol.to(self.device, non_blocking=True)

            # Priority J: Apply Lasagna flattening
            patch_vol = self._apply_lasagna_flattening(patch_vol)

            # Normalize after flattening
            if patch_vol.dtype == torch.uint8:
                patch_vol = patch_vol.float() / 255.0
            elif patch_vol.dtype == torch.int32:  # previously uint16
                patch_vol = patch_vol.float() / 65535.0
            else:
                patch_vol = patch_vol.float()  # floating volumes (checked in __init__)

            if self.use_ridges:
                patch_vol = self._compute_ridges(patch_vol)
            else:
                patch_vol = patch_vol.unsqueeze(0)  # [1, Z, H, W]

            if self.labels is not None and not self.is_unlabeled:
                patch_label = torch.tensor(
                    np.array(
                        self.labels[
                            y0 : y0 + self.patch_size, x0 : x0 + self.patch_size
                        ],
                        copy=False,
                    ),
                    dtype=torch.float32,
                )
            else:
                patch_label = torch.zeros(
                    (self.patch_size, self.patch_size), dtype=torch.float32
                )
            # 3rd return: per-patch fiber target. Always [1, 1, H, W] (z is
            # singleton — train.py expects target_fiber to be z-collapsed to
            # match `torch.mean(out_fiber, dim=2, keepdim=True)`). For
            # source="sobel_z" this is a zero placeholder, which train.py asks
            # for and replaces with either target from the batch. For
            # source="frangi" it is Frangi vesselness of the CT channel
            # (skimage, CPU), z-mean collapsed.
            patch_fiber = self._compute_fiber_target(patch_vol)
            return patch_vol, patch_label, patch_fiber
        except Exception as e:
            if getattr(self, "strict_reads", False):
                raise RuntimeError(
                    f"failed to read labeled patch {idx} from {self.volume.uri}: {e}"
                ) from e
            _warn_limited(
                "labeled_zero_patch",
                f"returning zero labeled patch for sample {idx} from {self.volume.uri}: {type(e).__name__}: {e}",
            )
            c = 2 if self.use_ridges else 1
            return (
                torch.zeros(c, self.num_layers, self.patch_size, self.patch_size),
                torch.zeros(self.patch_size, self.patch_size),
                torch.zeros(1, 1, self.patch_size, self.patch_size),
            )

    def _compute_fiber_target(self, patch_vol):
        """Return [1, 1, H, W] fiber target. Sobel-Z source = zeros; Frangi
        source = on-the-fly Frangi vesselness z-collapsed via mean (skimage,
        CPU). train.py asks for the zeros and computes either target from the
        batch on its device (train.fiber_target, the same Frangi in torch)."""
        if self.target_fiber_source != "frangi":
            return torch.zeros(
                (1, 1, self.patch_size, self.patch_size), dtype=torch.float32
            )
        try:
            # Take CT channel only (index 0): patch_vol is [C, Z, H, W] or [Z, H, W]
            ct = patch_vol[0] if patch_vol.dim() == 4 else patch_vol
            ct_np = ct.detach().cpu().numpy().astype(np.float32)
            v_2d = frangi_vesselness_zcollapsed(ct_np, sigma=self.target_fiber_sigma)
            if (
                v_2d.shape != (self.patch_size, self.patch_size)
                or not np.isfinite(v_2d).all()
            ):
                raise ValueError("Frangi target returned invalid shape or values")
            return torch.from_numpy(v_2d).unsqueeze(0).unsqueeze(0)  # [1, 1, H, W]
        except Exception as exc:
            if getattr(self, "strict_reads", False):
                raise RuntimeError(
                    f"Frangi target compute failed for {self.volume.uri}: {type(exc).__name__}: {exc}"
                ) from exc
            _warn_limited(
                "frangi_target_failed",
                f"Frangi target compute failed for {self.volume.uri}; using zeros: {type(exc).__name__}: {exc}",
            )
            return torch.zeros(
                (1, 1, self.patch_size, self.patch_size), dtype=torch.float32
            )

    def _compute_ridges(self, patch_vol):
        ridges = ridge_channel(
            patch_vol.cpu().numpy(),
            self.volume.ridge_sigma,
            self.volume.uri,
            strict=getattr(self, "strict_reads", False),
        )
        return torch.stack([patch_vol, ridges.to(patch_vol.dtype)], dim=0)


def _grid_starts(length, size, stride):
    """Starts every ``stride`` whose ``size`` window fits in ``length``, ending
    with the one flush with the far edge; none when the window does not fit."""
    starts = list(range(0, length - size + 1, stride))
    if starts and starts[-1] != length - size:
        starts.append(length - size)
    return starts


class VesuviusS3Dataset(torch.utils.data.Dataset):
    """Unlabeled patches, with an optional fail-closed source/feature boundary.

    Strict reads propagate failures with sample context instead of zero patches.
    Lasagna is not implemented here and is refused when strict reads request it.
    A caller can set min_read_depth to require a minimum buffered read.
    """

    def __init__(
        self,
        uri,
        patch_size=32,
        num_layers=16,
        seed=None,
        cache_dir=None,
        use_ridges=False,
        ridge_sigma=2.0,
        use_lasagna=False,
        is_unlabeled=True,
        depth_band=None,
        depth_margin=0,
        strict_reads=False,
        min_read_depth: int | None = None,
        read_counts: CTReadCounts | None = None,
    ):
        if not isinstance(strict_reads, bool):
            raise ValueError("strict_reads must be a boolean")
        if strict_reads and use_lasagna:
            raise ValueError(
                "Lasagna preprocessing is unavailable in VesuviusS3Dataset"
            )
        # use_lasagna accepted for API parity with VesuviusLabeledDataset
        # (train.py's get_dataloader passes it unconditionally). The S3Dataset
        # is used for unlabeled volumes (UA-MT) where surface flattening
        # wasn't wired in. Real Lasagna lives only in the labeled dataset.
        # depth_band and depth_margin bound the reads as in the labeled dataset.
        self.uri = uri
        self.patch_size = patch_size
        self.seed = seed
        self.cache_dir = cache_dir
        self.use_ridges = use_ridges
        self.ridge_sigma = ridge_sigma
        self.use_lasagna = use_lasagna
        self.is_unlabeled = is_unlabeled
        self.strict_reads = strict_reads

        self.volume = FastVesuviusVolume(
            uri,
            cache_dir=cache_dir,
            use_ridges=use_ridges,
            ridge_sigma=ridge_sigma,
            strict_reads=strict_reads,
            read_counts=read_counts,
        )
        self.shape = self.volume.shape
        self.num_layers = _read_depth(self.shape[0], num_layers, min_read_depth, uri)
        self.depth_range = band_read_range(
            depth_band, depth_margin, self.shape[0], self.num_layers, uri
        )

        # Half-overlapping starts up to the far edge, as inference tiles
        # (inference.tile_starts): the range used to stop one stride short and
        # had no edge patch, so the bottom and right strips were never read, and
        # a volume exactly patch_size across gave no patches at all.
        stride = max(1, patch_size // 2)
        self.valid_coords = np.array(
            [
                (y, x)
                for y in _grid_starts(self.shape[1], patch_size, stride)
                for x in _grid_starts(self.shape[2], patch_size, stride)
            ],
            dtype=np.int32,
        ).reshape(-1, 2)
        if not len(self.valid_coords):
            _warn_limited(
                "s3_no_patches",
                f"{uri} ({self.shape[1]} x {self.shape[2]}) is smaller than one "
                f"{patch_size} px patch; it contributes no unlabeled patches",
            )
        print(
            f"Initialized S3 Dataset: Volume {self.shape}, Patches {len(self.valid_coords)}, is_unlabeled={self.is_unlabeled}"
        )

    def __len__(self):
        return len(self.valid_coords)

    def get_labeled_unlabeled_patch_indices(self):
        indices = list(range(len(self)))
        if self.is_unlabeled:
            return [], indices
        return indices, []

    def __getitem__(self, idx):
        y0, x0 = self.valid_coords[idx]
        rng = np.random.RandomState(idx + (self.seed or 0))
        z_depth = self.shape[0]
        strict_reads = getattr(self, "strict_reads", False)
        z_request = min(self.num_layers, z_depth)
        z0 = _read_start(rng, self.depth_range, z_depth, z_request)

        try:
            patch = self.volume[
                z0 : z0 + z_request,
                y0 : y0 + self.patch_size,
                x0 : x0 + self.patch_size,
            ]
            if not self.use_ridges:
                patch = patch.unsqueeze(0)
            expected = (
                2 if self.use_ridges else 1,
                self.num_layers,
                self.patch_size,
                self.patch_size,
            )
            if strict_reads and (
                not isinstance(patch, torch.Tensor)
                or tuple(patch.shape) != expected
                or not patch.is_floating_point()
                or not torch.isfinite(patch).all()
            ):
                raise ValueError(
                    f"unlabeled patch must be finite floating point with shape {expected}"
                )
            return patch, torch.zeros(
                (self.patch_size, self.patch_size), dtype=torch.float32
            )
        except Exception as exc:
            if strict_reads:
                raise RuntimeError(
                    f"failed to read unlabeled patch {idx} from {self.uri}: {exc}"
                ) from exc
            _warn_limited(
                "s3_zero_patch",
                f"returning zero S3 patch for sample {idx} from {self.uri}: {type(exc).__name__}: {exc}",
            )
            c = 2 if self.use_ridges else 1
            return torch.zeros(
                c, self.num_layers, self.patch_size, self.patch_size
            ), torch.zeros(self.patch_size, self.patch_size)
