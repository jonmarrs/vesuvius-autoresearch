"""Opt-in input receipts and read-only context checks for 3D proofreading.

Receipts bind configured inputs, not GUI edits, reviewed patch contents or a
resume position. Keep sources stable and serialize the GUI and verification.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import stat
from pathlib import Path
from tempfile import TemporaryFile

from .file_capture import (
    CAPTURE_BLOCK_BYTES,
    capture_bytes,
    capture_sha256_and_size,
    capture_stream,
)
from .new_artifacts import publish_new_file
from .prediction_artifacts import validate_output_file

RECORD_NAME = "autoresearch_session.json"
PROGRESS_NAME = "progress.json"
DEFAULT_LIMITS = {
    "max_source_bytes": 8 * 1024**3,
    "max_file_bytes": 64 * 1024**2,
    "max_entries": 100_000,
}
JSON_BYTES = 2 * 1024**2
_TIFF_DECODE_MEMORY_LIMIT = 8 * 1024**2
_CROP_COMPARE_BLOCK_VOXELS = 1 << 18
_REGULAR_LABEL_SCAN_EDGE = 64
_REGULAR_LABEL_SCAN_VOXELS = _REGULAR_LABEL_SCAN_EDGE**3


def limits(**values):
    result = DEFAULT_LIMITS | values
    if set(result) != set(DEFAULT_LIMITS) or any(
        type(value) is not int or value < 1 for value in result.values()
    ):
        raise ValueError(
            "session limits must be positive integers with supported names"
        )
    return result


def _state(info):
    return (
        info.st_dev,
        info.st_ino,
        info.st_mode,
        info.st_nlink,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
    )


def _check_source_file(path, info, budget):
    validate_output_file(path, info, label="proofreader source")
    if info.st_size > budget["max_file_bytes"]:
        raise ValueError("proofreader source exceeds max_file_bytes")


def _source_entries(root, budget):
    """Yield source-relative names and stat results from a bounded walk."""
    root = Path(root)
    pending_dirs, count, size = [("", ["."])], 1, 0
    while pending_dirs:
        parent_prefix, siblings = pending_dirs[-1]
        relative = parent_prefix + siblings.pop()
        if not siblings:
            pending_dirs.pop()
        directory = root / relative
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError(
                f"proofreader source must be a nonsymlink directory: {directory}"
            )
        yield relative, info
        prefix = "" if relative == "." else relative + "/"
        child_names = []
        with os.scandir(directory) as entries:
            for entry in entries:
                count += 1
                if count > budget["max_entries"]:
                    raise ValueError("proofreader source exceeds max_entries")
                if entry.is_dir(follow_symlinks=False):
                    child_names.append(entry.name)
                    continue
                info = entry.stat(follow_symlinks=False)
                _check_source_file(entry.path, info, budget)
                size += info.st_size
                if size > budget["max_source_bytes"]:
                    raise ValueError("proofreader source exceeds max_source_bytes")
                yield prefix + entry.name, info
        if child_names:
            # Queued siblings share the parent prefix until each directory is visited.
            pending_dirs.append((prefix, child_names))


def _fingerprint_inventory(root, budget):
    states, size, largest_file_size = {}, 0, 0
    for relative, info in _source_entries(root, budget):
        states[relative] = _state(info)
        if not stat.S_ISDIR(info.st_mode):
            size += info.st_size
            largest_file_size = max(largest_file_size, info.st_size)
    return states, size, largest_file_size


def _entries_match(entries, expected):
    # Complete validation even after a mismatch. The count detects removals.
    count, matches = 0, True
    for count, (name, info) in enumerate(entries, start=1):
        if expected.get(name) != _state(info):
            matches = False
    return matches and count == len(expected)


def _inventory_matches(root, budget, expected):
    return _entries_match(_source_entries(root, budget), expected)


def fingerprint_source(path, budget):
    """Hash every encoded file in a bounded local tree, including Zarr metadata."""
    return _fingerprint_source(path, budget)[0]


def _source_directory(path):
    root = Path(path)
    if not stat.S_ISDIR(root.lstat().st_mode):
        raise ValueError("proofreader source must be a nonsymlink directory")
    return root.resolve()


def _hash_source_files(root, budget, states, size, largest_file_size):
    files = [name for name, state in states.items() if stat.S_ISREG(state[2])]
    # Preserve Path component order. NUL sorts before every filename character.
    if os.name == "posix":
        files.sort(key=lambda name: name.replace("/", "\0"))
    else:
        files.sort(key=Path)
    digest = hashlib.sha256()
    scratch = bytearray(min(CAPTURE_BLOCK_BYTES, largest_file_size + 1))
    for relative in files:
        file_digest, file_size = capture_sha256_and_size(
            root / relative, budget["max_file_bytes"], scratch=scratch
        )
        entry = [relative, file_size, file_digest]
        digest.update(json.dumps(entry, ensure_ascii=True).encode() + b"\n")
    return {
        "path": str(root),
        "file_count": len(files),
        "encoded_bytes": size,
        "tree_sha256": digest.hexdigest(),
    }


def _fingerprint_source(path, budget):
    budget = limits(**budget)
    root = _source_directory(path)
    before, size, largest_file_size = _fingerprint_inventory(root, budget)
    fingerprint = _hash_source_files(root, budget, before, size, largest_file_size)
    if not _inventory_matches(root, budget, before):
        raise ValueError("proofreader source changed while fingerprinting")
    return fingerprint, before


def _recheck_source_states(source_states, budget, stage):
    for role, (path, snapshot) in source_states.items():
        if not _inventory_matches(path, budget, snapshot):
            name = "CT" if role == "ct" else role
            raise ValueError(f"recorded {name} changed during {stage}")


def _label_dtype_fits_uint8(dtype):
    return dtype.kind == "b" or (dtype.kind == "u" and dtype.itemsize == 1)


def _label_values_fit_uint8(values):
    """Check only bounds an integer or Boolean dtype can exceed."""
    dtype = values.dtype
    if dtype.kind == "i" and int(values.min()) < 0:
        return False
    return dtype.itemsize == 1 or int(values.max()) <= 255


def _label_scan_spans(extent, chunk_size, block_size):
    """Keep each read in one storage chunk and let the reader clip volume edges."""
    for chunk_start in range(0, extent, chunk_size):
        chunk_stop = chunk_start + chunk_size
        for start in range(chunk_start, min(chunk_stop, extent), block_size):
            yield start, min(block_size, chunk_stop - start)


def _label_scan_regions(shape, chunks, block_shape):
    z_axis, y_axis, x_axis = zip(shape, chunks, block_shape, strict=True)
    for z, depth in _label_scan_spans(*z_axis):
        for y, height in _label_scan_spans(*y_axis):
            for x, width in _label_scan_spans(*x_axis):
                yield z, y, x, depth, height, width


def _chunk_axis_origin(index, chunk, extent):
    if (
        not index.isascii()
        or not index.isdecimal()
        or (len(index) > 1 and index[0] == "0")
    ):
        return None
    start = int(index) * chunk
    return start if start < extent else None


def _chunk_origin(volume, key):
    parts = key.split(volume.sep)
    if len(parts) != 3:
        return None
    origin = tuple(
        _chunk_axis_origin(index, chunk, extent)
        for index, chunk, extent in zip(parts, volume.chunks, volume.shape, strict=True)
    )
    return origin if None not in origin else None


def _stored_chunk_origins(volume, entries, *, prefix=""):
    for name, state in entries.items():
        _, _, mode, _, _, _, _ = state
        if stat.S_ISREG(mode) and name.startswith(prefix):
            origin = _chunk_origin(volume, name[len(prefix) :])
            if origin is not None:
                yield origin


def _logical_chunk_count(volume):
    return math.prod(
        (extent + chunk - 1) // chunk
        for extent, chunk in zip(volume.shape, volume.chunks, strict=True)
    )


def _has_all_chunks(volume, entries, chunk_count):
    # An inventory entry can account for at most one logical chunk.
    return (
        len(entries) >= chunk_count
        and sum(1 for _ in _stored_chunk_origins(volume, entries)) == chunk_count
    )


def _chunk_key(volume, origin):
    return volume.sep.join(
        str(start // chunk) for start, chunk in zip(origin, volume.chunks, strict=True)
    )


def _expected_chunk_files(volume, *, entries=None, prefix=""):
    chunks = volume.chunks
    for region in _label_scan_regions(volume.shape, chunks, chunks):
        key = _chunk_key(volume, region[:3])
        if entries is None:
            stored = (volume.path / key).is_file()
        else:
            state = entries.get(prefix + key)
            stored = state is not None and stat.S_ISREG(state[2])
        yield region, key, stored


def _check_ct_chunk_coverage(volume, entries, *, prefix=""):
    if volume.fill_value is not None:
        return
    if entries is not None and f"{prefix}.zarray" not in entries:
        entries = None
    if entries is not None and not prefix:
        if not _has_all_chunks(volume, entries, _logical_chunk_count(volume)):
            raise ValueError(
                f"recorded proofreader CT Zarr has missing chunks and undefined fill_value: {volume.path}"
            )
        return
    for _, key, stored in _expected_chunk_files(volume, entries=entries, prefix=prefix):
        if not stored:
            raise ValueError(
                f"proofreader CT Zarr has undefined fill_value and missing chunk {key}: {volume.path}"
            )


def _check_label_chunk_files(labels, fill, *, entries=None, prefix=""):
    for _, key, stored in _expected_chunk_files(labels, entries=entries, prefix=prefix):
        if stored:
            continue
        if fill is None:
            raise ValueError(
                f"proofreader label Zarr has undefined fill_value and missing chunk {key}: "
                f"{labels.path}"
            )
        raise ValueError(
            "proofreader labels must be in 0..255; "
            f"missing chunk {key} uses fill_value={int(fill)}: {labels.path}"
        )


def _slash_axis_entries(directory, chunk, extent):
    try:
        listing = os.scandir(directory)
    except PermissionError:
        # A directory can permit access by name while denying listing.
        parent = Path(directory)
        for index, origin in enumerate(range(0, extent, chunk)):
            yield origin, parent / str(index)
        return
    with listing as entries:
        for entry in entries:
            origin = _chunk_axis_origin(entry.name, chunk, extent)
            if origin is not None:
                yield origin, entry


def _slash_label_origins(directory, axes):
    (chunk, extent), *remaining = axes
    for origin, entry in _slash_axis_entries(directory, chunk, extent):
        if remaining:
            if entry.is_dir():
                for suffix in _slash_label_origins(os.fspath(entry), remaining):
                    yield origin, *suffix
        elif entry.is_file():
            yield (origin,)


def _regular_stored_label_origins(labels):
    try:
        if labels.sep == "/":
            axes = tuple(zip(labels.chunks, labels.shape, strict=True))
            yield from _slash_label_origins(labels.path, axes)
            return
        with os.scandir(labels.path) as entries:
            for entry in entries:
                origin = _chunk_origin(labels, entry.name)
                if origin is not None and entry.is_file():
                    yield origin
    except PermissionError:
        # A chunk can be readable even when its directory cannot be listed.
        for region, _, stored in _expected_chunk_files(labels):
            if stored:
                yield region[:3]


def _regular_label_subdivision(extent, block_shape):
    best_shape = block_shape
    best_count = math.prod(
        (size + step - 1) // step
        for size, step in zip(extent, block_shape, strict=True)
    )
    voxel_count = math.prod(extent)
    # Start with the smallest cross-section, but compare integer slab counts.
    for axis in sorted(range(3), key=extent.__getitem__, reverse=True):
        plane_voxels = voxel_count // extent[axis]
        slab_width = _REGULAR_LABEL_SCAN_VOXELS // plane_voxels
        if slab_width == 0:
            break
        slab_count = (extent[axis] + slab_width - 1) // slab_width
        if slab_count < best_count:
            best_count = slab_count
            best_shape = (*extent[:axis], slab_width, *extent[axis + 1 :])
    return best_shape


def _regular_label_regions(labels, block_shape, *, skip_missing):
    """Plan bounded regular reads within one storage chunk at a time."""
    chunks = labels.chunks
    if skip_missing:
        origins = _regular_stored_label_origins(labels)
    else:
        # Coverage was already checked for fills that cannot stand in for a missing chunk.
        origins = (
            region[:3] for region in _label_scan_regions(labels.shape, chunks, chunks)
        )
    for origin in origins:
        if block_shape == chunks:
            yield *origin, *chunks
            continue
        extent = tuple(
            min(chunk, size - start)
            for chunk, size, start in zip(chunks, labels.shape, origin, strict=True)
        )
        if math.prod(extent) <= _REGULAR_LABEL_SCAN_VOXELS:
            yield *origin, *extent
            continue
        subdivision = _regular_label_subdivision(extent, block_shape)
        z, y, x = origin
        for dz, dy, dx, depth, height, width in _label_scan_regions(
            extent, chunks, subdivision
        ):
            yield z + dz, y + dy, x + dx, depth, height, width


def validate_input_arrays(
    volume,
    labels,
    patch_size,
    *,
    recorded=False,
    max_label_chunk_bytes=None,
    label_entries=None,
    label_entry_prefix="",
    ct_entries=None,
    ct_entry_prefix="",
):
    """Check the pinned proofreader's grid and lossless categorical label contract."""
    if volume.shape != labels.shape:
        raise ValueError("CT and categorical labels must have the same 3D shape/grid")
    if labels.dtype.kind not in "bui":
        raise ValueError(
            "proofreader requires categorical integer labels; probability/entropy maps need conversion"
        )
    if any(size < patch_size for size in volume.shape):
        raise ValueError(
            "patch_size must fit every CT axis; select a smaller cubic patch"
        )
    if volume.path == labels.path:
        raise ValueError("CT and categorical labels must be distinct inputs")
    # Villa saves uint8 labels, so wide or signed labels need a range scan.
    needs_label_scan = not _label_dtype_fits_uint8(labels.dtype)
    block_shape = labels.chunks
    if needs_label_scan and max_label_chunk_bytes is not None:
        chunk_bytes = math.prod(block_shape) * labels.dtype.itemsize
        if chunk_bytes > max_label_chunk_bytes:
            raise ValueError(
                f"decoded label chunk exceeds max_file_bytes={max_label_chunk_bytes}: "
                f"{labels.path} ({chunk_bytes} bytes)"
            )

    _check_ct_chunk_coverage(volume, ct_entries, prefix=ct_entry_prefix)
    chunk_count = None
    fill = labels.fill_value
    fill_in_range = fill is not None and 0 <= int(fill) <= 255
    has_label_inventory = (
        recorded
        and label_entries is not None
        and f"{label_entry_prefix}.zarray" in label_entries
    )
    if has_label_inventory and not label_entry_prefix:
        chunk_count = _logical_chunk_count(labels)
        if fill is None and not _has_all_chunks(labels, label_entries, chunk_count):
            raise ValueError(
                f"recorded proofreader label Zarr has missing chunks and undefined fill_value: {labels.path}"
            )
    elif not fill_in_range:
        _check_label_chunk_files(
            labels,
            fill,
            entries=label_entries if has_label_inventory else None,
            prefix=label_entry_prefix,
        )
    if not needs_label_scan:
        return
    if not recorded and math.prod(block_shape) > _REGULAR_LABEL_SCAN_VOXELS:
        # Subdivide only when a full chunk exceeds the regular scan's returned voxel budget.
        block_shape = tuple(min(_REGULAR_LABEL_SCAN_EDGE, size) for size in block_shape)
    regions = _label_scan_regions(labels.shape, labels.chunks, block_shape)
    if has_label_inventory and fill_in_range:
        regions = (
            (*origin, *labels.chunks)
            for origin in _stored_chunk_origins(
                labels, label_entries, prefix=label_entry_prefix
            )
        )
    elif chunk_count is not None and fill is not None:
        if not _has_all_chunks(labels, label_entries, chunk_count):
            raise ValueError(
                "proofreader labels must be in 0..255; "
                f"missing label chunks use fill_value={int(fill)}"
            )
    elif not recorded:
        regions = _regular_label_regions(
            labels, block_shape, skip_missing=fill_in_range
        )
    for region in regions:
        block = labels.get_chunk(*region)
        if not _label_values_fit_uint8(block):
            raise ValueError(
                "proofreader labels must be in 0..255; pinned Villa saves labels as uint8"
            )
        del block


def recorded_config(volume, labels, output, patch_size):
    """Explicit destinations prevent Villa's filename-based output discovery."""
    if type(patch_size) is not int or patch_size < 1:
        raise ValueError("patch_size must be a positive integer")
    output = Path(output).resolve()
    return {
        "dataset_out_path": str(output),
        "patch_size": patch_size,
        "min_z": 0,
        "min_label_percentage": 1,
        "sampling": "sequence",
        "target_label_value": "",
        "save_progress": True,
        "progress_file": str(output / PROGRESS_NAME),
        "output_label_zarr": str(output / "edited_labels.zarr"),
        "volumes": {
            "Autoresearch_Prediction": {
                "volume_path": str(Path(volume).resolve()),
                "label_path": str(Path(labels).resolve()),
            }
        },
    }


def _file_hash(path):
    validate_output_file(path, label="proofreader record/source")
    _, raw = capture_bytes(path, JSON_BYTES)
    return hashlib.sha256(raw).hexdigest()


def _selected_array_inventory(path, source_state):
    root, entries = source_state
    if path == root:
        return entries, ""
    if path.is_relative_to(root):
        return entries, path.relative_to(root).as_posix() + "/"
    return None, ""


def prepare_record(config, proofreader, budget):
    """Capture and validate the same inputs and serialize the prospective receipt."""
    from volume_cartographer_wrapper.volume import FastLocalVolume

    budget = limits(**budget)
    selected = config["volumes"]["Autoresearch_Prediction"]
    proofreader_sha256 = _file_hash(proofreader)
    source_details, source_states = {}, {}
    for role, key in (("ct", "volume_path"), ("labels", "label_path")):
        path = Path(selected[key])
        root = _source_directory(path)
        snapshot, size, largest_file_size = _fingerprint_inventory(root, budget)
        source_details[role] = (root, size, largest_file_size)
        source_states[role] = (path, snapshot)

    volume = FastLocalVolume(selected["volume_path"])
    labels = FastLocalVolume(selected["label_path"], require_defined_chunks=True)
    ct_entries, ct_entry_prefix = _selected_array_inventory(
        volume.path, source_states["ct"]
    )
    label_entries, label_entry_prefix = _selected_array_inventory(
        labels.path, source_states["labels"]
    )
    validate_input_arrays(
        volume,
        labels,
        config["patch_size"],
        recorded=True,
        max_label_chunk_bytes=budget["max_file_bytes"],
        label_entries=label_entries,
        label_entry_prefix=label_entry_prefix,
        ct_entries=ct_entries,
        ct_entry_prefix=ct_entry_prefix,
    )
    sources = {}
    for role, (_, snapshot) in source_states.items():
        root, size, largest_file_size = source_details[role]
        sources[role] = _hash_source_files(
            root, budget, snapshot, size, largest_file_size
        )
    _recheck_source_states(source_states, budget, "receipt creation")
    if _file_hash(proofreader) != proofreader_sha256:
        raise ValueError("pinned proofreader source changed during receipt creation")

    record = {
        "schema_version": 1,
        "kind": "autoresearch_proofreader_input_record",
        "config": config,
        "shape_zyx": list(volume.shape),
        "proofreader_sha256": proofreader_sha256,
        "limits": budget,
        "sources": sources,
    }
    return json.dumps(record, indent=2, allow_nan=False) + "\n"


def create_record(config, proofreader, budget):
    """Prepare and publish the initial input receipt."""
    contents = prepare_record(config, proofreader, budget)
    selected = config["volumes"]["Autoresearch_Prediction"]
    path = Path(config["dataset_out_path"]) / RECORD_NAME
    with publish_new_file(
        path, selected["volume_path"], selected["label_path"]
    ) as staging:
        staging.write_text(contents)
    return path


def _json_file(path):
    validate_output_file(path, label="proofreader JSON")
    _, raw = capture_bytes(path, JSON_BYTES)

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"duplicate proofreader JSON key: {key}")
            result[key] = value
        return result

    def constant(value):
        raise ValueError(f"nonfinite proofreader JSON value: {value}")

    return (
        json.loads(raw, object_pairs_hook=pairs, parse_constant=constant),
        hashlib.sha256(raw).hexdigest(),
    )


def _progress_summary(
    root,
    config,
    shape,
    *,
    ct=None,
    ct_inventory=(None, ""),
    budget=None,
    edited_label_path=None,
):
    path = root / PROGRESS_NAME
    if not path.exists() and not path.is_symlink():
        if ct is not None:
            raise ValueError("approved export verification requires progress.json")
        return {"present": False, "status_counts": None}
    progress, captured_sha256 = _json_file(path)
    expected = {
        "patch_size": config["patch_size"],
        "volume_selection": "Autoresearch_Prediction",
        "image_zarr": config["volumes"]["Autoresearch_Prediction"]["volume_path"],
        "label_zarr": config["volumes"]["Autoresearch_Prediction"]["label_path"],
        "volume_shape": shape,
        "coordinate_system": "highest_resolution",
        "dataset_out_path": str(root),
        "images_out_dir": str(root / "imagesTr"),
        "labels_out_dir": str(root / "labelsTr"),
    }
    if not isinstance(progress, dict) or not isinstance(progress.get("metadata"), dict):
        raise ValueError("proofreader progress needs source metadata")
    if any(progress["metadata"].get(key) != value for key, value in expected.items()):
        raise ValueError("proofreader progress context differs from the input record")
    log = progress.get("progress_log")
    if not isinstance(log, list):
        raise ValueError("proofreader progress_log must be a list")
    counts = dict.fromkeys(("approved", "skipped", "auto-skipped", "pending"), 0)
    for entry in log:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("status"), str)
            or entry["status"] not in counts
        ):
            raise ValueError("invalid proofreader progress status")
        coords, index, percent = (
            entry.get("coords"),
            entry.get("index"),
            entry.get("percentage"),
        )
        if (
            not isinstance(coords, list)
            or len(coords) != 3
            or any(
                type(c) is not int or c < 0 or c + config["patch_size"] > n
                for c, n in zip(coords, shape, strict=True)
            )
            or type(index) is not int
            or index < 0
            or index >= math.prod(n // config["patch_size"] for n in shape)
            or type(percent) not in (int, float)
            or not math.isfinite(percent)
            or not 0 <= percent <= 100
        ):
            raise ValueError(
                "invalid proofreader progress coordinates/index/percentage"
            )
        counts[entry["status"]] += 1
    result = {
        "present": True,
        "captured_sha256": captured_sha256,
        "status_counts": counts,
    }
    if ct is not None:
        result["approved_exports"] = _verify_exports(
            root,
            progress,
            ct,
            config,
            budget,
            ct_inventory=ct_inventory,
            edited_label_path=edited_label_path,
        )
        if _file_hash(path) != captured_sha256:
            raise ValueError("proofreader progress changed during export verification")
    return result


def _approved_exports(progress, edge):
    """Validate the pinned writer's export list against the progress log."""
    log = progress["progress_log"]
    seen = set()
    for entry in log:
        if entry["status"] != "approved":
            continue
        coords = tuple(entry["coords"])
        if coords in seen:
            raise ValueError(f"duplicate approval for {coords} shares one TIFF pair")
        seen.add(coords)
    count = len(seen)
    del seen

    total = progress["metadata"].get("total_approved")
    listed = progress.get("approved_patches")
    if (
        type(total) is not int
        or total != count
        or not isinstance(listed, list)
        or len(listed) != count
    ):
        raise ValueError("approved patch list/count differs from progress log")

    approved_log = (entry for entry in log if entry["status"] == "approved")
    for actual, entry in zip(listed, approved_log, strict=True):
        z, y, x = entry["coords"]
        stem = f"z{z}_y{y}_x{x}"
        expected = {
            "volume_index": 0,
            "coords": entry["coords"],
            "percentage": entry["percentage"],
            "index": entry["index"],
            "date_processed": entry.get("date_processed", ""),
            "image_filename": f"{stem}_0000.tif",
            "label_filename": f"{stem}.tif",
            "patch_size": edge,
        }
        # Preserve JSON distinctions such as false vs. 0 and integers vs. floats.
        if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
            raise ValueError("approved patch list/count differs from progress log")
    return listed


def _export_entries(root, approved, budget):
    """Validate export entries and yield their session-relative names and stat results."""
    count, encoded_bytes = 0, 0
    for directory, key in (
        ("imagesTr", "image_filename"),
        ("labelsTr", "label_filename"),
    ):
        path = root / directory
        names = {patch[key] for patch in approved}
        try:
            info = path.lstat()
        except FileNotFoundError as exc:
            if not names:
                continue
            raise ValueError(f"missing approved TIFF directory: {path}") from exc
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"proofreader export directory must not be linked: {path}")
        count += 1
        yield directory, info
        with os.scandir(path) as entries:
            for entry in entries:
                if entry.name not in names:
                    raise ValueError(f"unlisted proofreader export: {entry.path}")
                names.remove(entry.name)
                info = entry.stat(follow_symlinks=False)
                validate_output_file(entry.path, info, label="proofreader export")
                encoded_bytes += info.st_size
                if info.st_size > budget["max_file_bytes"]:
                    raise ValueError(
                        f"proofreader export exceeds max_file_bytes: {entry.path}"
                    )
                if encoded_bytes > budget["max_source_bytes"]:
                    raise ValueError("proofreader exports exceed max_source_bytes")
                count += 1
                yield f"{directory}/{entry.name}", info
        if names:
            raise ValueError(f"missing approved TIFF in {path}: {min(names)}")
    if count > budget["max_entries"]:
        raise ValueError("proofreader exports exceed max_entries")


def _has_complete_tiff_strips(page, encoded_size):
    """Check the declared strip tables before decoding an uncompressed page."""
    planes, depth, rows, width, samples = page.shaped
    # tifffile substitutes the image length for a multivalued RowsPerStrip tag.
    rows_tag = page.tags.get("RowsPerStrip")
    if rows_tag is not None and rows_tag.count != 1:
        return False
    strip_rows = page.rowsperstrip
    if not 0 < strip_rows <= rows:
        return False
    strips_per_plane = (rows + strip_rows - 1) // strip_rows
    strip_count = planes * depth * strips_per_plane
    # Use the declared tables because tifffile may truncate extra entries.
    counts = page.tags.valueof("StripByteCounts", ())
    offsets = page.tags.valueof("StripOffsets", ())
    if len(counts) != strip_count or len(offsets) != strip_count:
        return False
    # Packed Boolean scanlines are padded to a whole byte.
    row_bytes = (width * samples * page.bitspersample + 7) // 8
    full_size = strip_rows * row_bytes
    last_size = (rows - (strips_per_plane - 1) * strip_rows) * row_bytes
    return all(
        count == (last_size if index % strips_per_plane == 0 else full_size)
        and 0 < offset <= encoded_size - count
        for index, (offset, count) in enumerate(zip(offsets, counts, strict=True), 1)
    )


def _decode_tiff(series, decoded_size):
    if decoded_size <= _TIFF_DECODE_MEMORY_LIMIT or not hasattr(os, "posix_fallocate"):
        return series.asarray()

    import numpy as np

    try:
        with TemporaryFile() as backing:
            # Reserve the disk blocks before the decoder writes through the mapping.
            os.posix_fallocate(backing.fileno(), 0, decoded_size)
            output = np.memmap(
                backing, mode="r+", dtype=series.dtype, shape=series.shape
            )
    except OSError:
        return series.asarray()
    values = series.asarray(out=output)
    values.setflags(write=False)
    return values


def _capture_tiff(path, edge, limit, role, *, expected_dtype=None):
    import tifffile

    try:
        # A disk-backed snapshot can have a numeric file descriptor as its name.
        with (
            capture_stream(path, limit) as (_, snapshot, digest, encoded_size),
            tifffile.TiffFile(snapshot, name=Path(path).name, _multifile=False) as tiff,
        ):
            if len(tiff.series) != 1:
                raise ValueError(f"expected one TIFF series: {path}")
            series = tiff.series[0]
            shape, dtype = (edge,) * 3, series.dtype
            if series.shape != shape or dtype.kind not in (
                "bui" if role == "label" else "buif"
            ):
                raise ValueError(f"invalid {role} TIFF shape or dtype: {path}")
            decoded_size = edge**3 * dtype.itemsize
            if decoded_size > limit:
                raise ValueError(f"decoded TIFF exceeds max_file_bytes: {path}")
            if expected_dtype is not None and dtype.newbyteorder(
                "="
            ) != expected_dtype.newbyteorder("="):
                raise ValueError(
                    f"approved image TIFF differs from recorded CT dtype at {path} "
                    f"(TIFF {dtype}, CT {expected_dtype})"
                )
            pixels = 0
            for entry in tiff.pages:
                page = entry.aspage()
                if (
                    page.dtype != dtype
                    or page.compression != 1
                    or page.is_tiled
                    or not _has_complete_tiff_strips(page, encoded_size)
                ):
                    raise ValueError(
                        f"invalid or incomplete proofreader TIFF data: {path}"
                    )
                pixels += page.size
            if pixels != edge**3:
                raise ValueError(f"incomplete proofreader TIFF patch: {path}")
            # Map the captured file directly when tifffile can use its original
            # voxel bytes. Packed or noncontiguous layouts still need decoding.
            offset = series.dataoffset
            if (
                offset is not None
                and offset + decoded_size <= encoded_size
                and series.keyframe.is_memmappable
                and series.transform is None
            ):
                values = series.asarray(out="memmap")
            else:
                values = _decode_tiff(series, decoded_size)
    except tifffile.TiffFileError as exc:
        # a structure tifffile cannot parse is refused as the other malformed exports are
        raise ValueError(f"unreadable proofreader TIFF: {path}: {exc}") from exc
    return values, {"bytes": encoded_size, "sha256": digest}


def _open_edited_labels(path, shape, budget):
    import numpy as np
    import zarr

    from volume_cartographer_wrapper.volume import (
        validate_zarr_memory_order,
        zarr_chunk_separator,
    )

    try:
        info = path.lstat()
    except FileNotFoundError as exc:
        raise ValueError(f"missing edited-label Zarr: {path}") from exc
    if not stat.S_ISDIR(info.st_mode):
        raise ValueError(f"edited-label Zarr must be a nonsymlink directory: {path}")
    metadata = path / ".zarray"
    try:
        metadata_info = metadata.lstat()
    except FileNotFoundError as exc:
        raise ValueError(
            f"edited-label Zarr must be a bare Zarr v2 array: {path}"
        ) from exc
    _check_source_file(metadata, metadata_info, budget)
    if metadata_info.st_size > budget["max_source_bytes"]:
        raise ValueError("proofreader source exceeds max_source_bytes")
    try:
        array = zarr.open_array(str(path), mode="r")
    # A .zarray that is not JSON, or not a JSON object, raises the parser's or an attribute error: name the store
    # either way, and never let an AttributeError past the checker's command line.
    except (
        zarr.errors.MetadataError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
    ) as exc:
        raise ValueError(f"invalid edited-label Zarr metadata: {path}") from exc
    if (
        array.shape != shape
        or any(type(n) is not int for n in array.shape)
        or array.dtype != np.dtype("uint8")
        or array.fill_value != 0
    ):
        raise ValueError(
            f"edited-label Zarr must match the CT shape with uint8 labels and zero fill: {path}"
        )
    chunks = array.chunks
    if len(chunks) != len(shape) or any(type(n) is not int or n < 1 for n in chunks):
        raise ValueError(f"invalid edited-label Zarr chunk geometry: {path}")
    zarr_chunk_separator(array, path)
    validate_zarr_memory_order(array, path)
    if math.prod(chunks) > budget["max_file_bytes"]:
        raise ValueError(
            f"decoded edited-label Zarr chunk exceeds max_file_bytes: {path}"
        )
    states = {
        name: _state(entry_info) for name, entry_info in _source_entries(path, budget)
    }
    # Bind the opened metadata to the inventory used for the final recheck.
    if states.get(".") != _state(info) or states.get(".zarray") != _state(
        metadata_info
    ):
        raise ValueError(f"edited-label Zarr changed during preflight: {path}")
    return array, states


def _crop_arrays_equal(left, right, scratch):
    """Compare numeric regions in bounded blocks using caller-owned scratch."""
    import numpy as np

    if left.shape != right.shape:
        return False
    with np.nditer(
        (left, right),
        flags=["buffered", "external_loop", "zerosize_ok"],
        op_flags=[["readonly"], ["readonly"]],
        buffersize=_CROP_COMPARE_BLOCK_VOXELS,
    ) as blocks:
        for a, b in blocks:
            if not np.equal(a, b, out=scratch[:a.size]).all():
                return False
    return True


def _crop_axis_chunk_starts(origin, size, chunk):
    return range(origin // chunk * chunk, origin + size, chunk)


def _crop_chunk_origins(coords, shape, chunks):
    z_starts, y_starts, x_starts = (
        _crop_axis_chunk_starts(origin, size, chunk)
        for origin, size, chunk in zip(coords, shape, chunks, strict=True)
    )
    for z in z_starts:
        for y in y_starts:
            for x in x_starts:
                yield z, y, x


def _zarr_crop_matches(volume, crop, coords, read, *, match_dtype):
    """Compare each storage-chunk intersection with its TIFF region."""
    import numpy as np

    if any(
        origin < 0 or origin + size > extent
        for origin, size, extent in zip(coords, crop.shape, volume.shape, strict=True)
    ):
        return False

    stops = tuple(
        origin + size for origin, size in zip(coords, crop.shape, strict=True)
    )
    dtype = crop.dtype.newbyteorder("=")
    scratch = None
    for chunk_origin in _crop_chunk_origins(coords, crop.shape, volume.chunks):
        source_slices = tuple(
            slice(max(origin, start), min(stop, start + chunk))
            for origin, stop, start, chunk in zip(
                coords, stops, chunk_origin, volume.chunks, strict=True
            )
        )
        source = read(source_slices)
        if match_dtype and source.dtype.newbyteorder("=") != dtype:
            return False
        crop_slices = tuple(
            slice(axis.start - origin, axis.stop - origin)
            for axis, origin in zip(source_slices, coords, strict=True)
        )
        expected = crop[crop_slices]
        capacity = min(expected.size, _CROP_COMPARE_BLOCK_VOXELS)
        if scratch is None or scratch.size < capacity:
            scratch = np.empty(capacity, dtype=bool)
        if not _crop_arrays_equal(expected, source, scratch):
            return False
        del source
    return True


def _require_ct_chunk(ct, origin, inventory=(None, "")):
    key = _chunk_key(ct, origin)
    entries, prefix = inventory
    if entries is None:
        present = (ct.path / key).is_file()
    else:
        state = entries.get(prefix + key)
        present = state is not None and stat.S_ISREG(state[2])
    if not present:
        raise ValueError(
            f"recorded CT Zarr has undefined fill_value and missing chunk {key}: "
            f"{ct.path}"
        )


def _check_approved_ct_coverage(ct, approved, edge, inventory):
    if ct.fill_value is not None:
        return
    shape = (edge, edge, edge)
    for patch in approved:
        for chunk_origin in _crop_chunk_origins(patch["coords"], shape, ct.chunks):
            _require_ct_chunk(ct, chunk_origin, inventory)


def _ct_crop_matches(ct, image, coords):
    def read(slices):
        origin = tuple(axis.start for axis in slices)
        if ct.fill_value is None:
            # The captured inventory can become stale before a chunk is read.
            _require_ct_chunk(ct, origin)
        return ct.get_chunk(
            *origin,
            *(axis.stop - axis.start for axis in slices),
        )

    return _zarr_crop_matches(ct, image, coords, read, match_dtype=True)


def _verify_exports(
    root,
    progress,
    ct,
    config,
    budget,
    *,
    ct_inventory=(None, ""),
    edited_label_path=None,
):
    edge = config["patch_size"]
    approved = _approved_exports(progress, edge)
    if approved and 2 * len(approved) + 2 > budget["max_entries"]:
        raise ValueError("proofreader exports exceed max_entries")
    before = {
        name: _state(info) for name, info in _export_entries(root, approved, budget)
    }
    limit = budget["max_file_bytes"]
    if approved and max(edge**3, math.prod(ct.chunks)) * ct.dtype.itemsize > limit:
        raise ValueError("decoded CT patch or chunk exceeds max_file_bytes")
    _check_approved_ct_coverage(ct, approved, edge, ct_inventory)
    edited, edited_state = None, None
    if edited_label_path is not None:
        edited, edited_state = _open_edited_labels(edited_label_path, ct.shape, budget)
    pairs = []
    for patch in approved:
        image, image_id = _capture_tiff(
            root / "imagesTr" / patch["image_filename"],
            edge,
            limit,
            "image",
            expected_dtype=ct.dtype,
        )
        coords = patch["coords"]
        if not _ct_crop_matches(ct, image, coords):
            raise ValueError(
                f"approved image TIFF differs from recorded CT at {coords}"
            )
        del image

        label, label_id = _capture_tiff(
            root / "labelsTr" / patch["label_filename"], edge, limit, "label"
        )
        if not _label_values_fit_uint8(label):
            raise ValueError(f"approved categorical label outside 0..255 at {coords}")
        if edited is not None and not _zarr_crop_matches(
            edited, label, coords, edited.__getitem__, match_dtype=False
        ):
            raise ValueError(
                f"approved label TIFF differs from edited-label Zarr at {coords}"
            )
        del label
        pairs.append(
            {
                "coords_zyx": coords,
                "image": {"path": "imagesTr/" + patch["image_filename"], **image_id},
                "label": {"path": "labelsTr/" + patch["label_filename"], **label_id},
            }
        )
    if not _entries_match(_export_entries(root, approved, budget), before):
        raise ValueError("proofreader exports changed during verification")
    report = {"pairs_verified": len(pairs), "pairs": pairs}
    if edited_label_path is not None:
        if not _inventory_matches(edited_label_path, budget, edited_state):
            raise ValueError("edited-label Zarr changed during export verification")
        report["edited_labels"] = {
            "path": edited_label_path.name,
            "shape_zyx": list(edited.shape),
            "dtype": str(edited.dtype),
            "approved_crops_verified": len(pairs),
        }
    return report


def verify_record(
    output,
    proofreader,
    budget,
    *,
    verify_approved_patches=False,
    verify_edited_labels=False,
):
    """Rehash sources, check progress and optionally verify saved TIFFs and Zarr."""
    from volume_cartographer_wrapper.volume import FastLocalVolume

    root = Path(output).resolve()
    record_path = root / RECORD_NAME
    record, record_sha256 = _json_file(record_path)
    if (
        not isinstance(record, dict)
        or type(record.get("schema_version")) is not int
        or record["schema_version"] != 1
        or record.get("kind") != "autoresearch_proofreader_input_record"
        or set(record)
        != {
            "schema_version",
            "kind",
            "config",
            "shape_zyx",
            "proofreader_sha256",
            "limits",
            "sources",
        }
    ):
        raise ValueError("unsupported proofreader input record")
    config, sources = record["config"], record["sources"]
    if (
        not isinstance(config, dict)
        or not isinstance(sources, dict)
        or set(sources) != {"ct", "labels"}
    ):
        raise ValueError("invalid proofreader input record config/sources")
    if any(
        not isinstance(sources[role], dict)
        or not isinstance(sources[role].get("path"), str)
        for role in sources
    ):
        raise ValueError("invalid proofreader source record")
    expected = recorded_config(
        sources["ct"]["path"], sources["labels"]["path"], root, config.get("patch_size")
    )
    if config != expected:
        raise ValueError(
            "proofreader config differs from the supported recorded settings"
        )
    shape = record["shape_zyx"]
    if (
        not isinstance(shape, list)
        or len(shape) != 3
        or any(type(n) is not int or n < config["patch_size"] for n in shape)
    ):
        raise ValueError("invalid proofreader recorded shape")
    if not isinstance(record["limits"], dict) or set(record["limits"]) != set(
        DEFAULT_LIMITS
    ):
        raise ValueError("invalid proofreader recorded limits")
    own, saved = limits(**budget), limits(**record["limits"])
    effective = {key: min(own[key], saved[key]) for key in own}
    if _file_hash(proofreader) != record["proofreader_sha256"]:
        raise ValueError("pinned proofreader source differs from the input record")
    check_exports = verify_approved_patches or verify_edited_labels
    ct, ct_inventory, source_states = None, (None, ""), {}
    for role, source in sources.items():
        fingerprint, snapshot = _fingerprint_source(source["path"], effective)
        if fingerprint != source:
            raise ValueError(f"{role} source differs from the proofreader input record")
        read_ct = check_exports and role == "ct"
        volume = FastLocalVolume(source["path"], require_defined_chunks=read_ct)
        if list(volume.shape) != shape:
            raise ValueError(
                f"{role} source shape differs from the proofreader input record"
            )
        path = Path(source["path"])
        source_states[role] = (path, snapshot)
        if read_ct:
            ct = volume
            ct_inventory = _selected_array_inventory(volume.path, source_states[role])
    progress = _progress_summary(
        root,
        config,
        shape,
        ct=ct,
        ct_inventory=ct_inventory,
        budget=effective,
        edited_label_path=Path(config["output_label_zarr"])
        if verify_edited_labels
        else None,
    )
    stage = "export verification" if check_exports else "session verification"
    _recheck_source_states(source_states, effective, stage)
    if _file_hash(record_path) != record_sha256:
        raise ValueError(f"proofreader input record changed during {stage}")
    if _file_hash(proofreader) != record["proofreader_sha256"]:
        raise ValueError(f"pinned proofreader source changed during {stage}")
    report = {
        "input_record_matches": True,
        "input_record_sha256": record_sha256,
        "progress": progress,
        "resume_supported": False,
        "approved_patch_files_verified": ct is not None,
        "ink_training_ingestion_supported": False,
        "scope": "Configured input bytes, logged context and saved TIFF pair consistency with CT. Label values are checked for categorical range."
        if ct is not None
        else "Configured input bytes and logged context only; not GUI-setting history, approval provenance, physical registration or patch contents.",
    }
    if verify_edited_labels:
        report["scope"] += " Edited-label Zarr values match within approved crops."
    return report
