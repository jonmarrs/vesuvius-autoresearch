"""Input receipts and actual pinned progress JSON, without importing GUI code."""

import ast
import hashlib
import json
import os
import stat
import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from weakref import ref

import numpy as np
import pytest
import tifffile
import zarr

from scripts import check_proofreader_session as check, launch_proofreader as launcher
from vesuvius_autoresearch.core import file_capture, proofreader_session as sessions

PROOFREADER = launcher.ROOT / "villa/segmentation/vc_proofreader/main.py"


@pytest.fixture
def inputs(tmp_path):
    ct, labels = tmp_path / "ct.zarr", tmp_path / "labels.zarr"
    for path, dtype in ((ct, "u2"), (labels, "u1")):
        array = zarr.open(
            str(path), mode="w", shape=(8, 16, 16), chunks=(4, 8, 8), dtype=dtype
        )
        array[:] = 7 if path == ct else 1
    return ct, labels, tmp_path / "session"


def _launch(inputs, monkeypatch, child=None, extra=(), returncode=0):
    ct, labels, out = inputs
    configs = []

    def run(command, **kwargs):
        config = json.loads(Path(command[command.index("--config") + 1]).read_text())
        configs.append(config)
        if child:
            child(config)
        return SimpleNamespace(returncode=returncode)

    monkeypatch.setattr(launcher.subprocess, "run", run)
    result = launcher.main(
        [
            "--volume",
            str(ct),
            "--predictions",
            str(labels),
            "--patch-size",
            "8",
            "--out-dir",
            str(out),
            "--record-session",
            *extra,
        ]
    )
    return result, configs


def _pinned_function(name, namespace):
    node = next(
        n
        for n in ast.parse(PROOFREADER.read_text()).body
        if isinstance(n, ast.FunctionDef) and n.name == name
    )
    exec(
        compile(ast.Module(body=[node], type_ignores=[]), str(PROOFREADER), "exec"),
        namespace,
    )
    return namespace[name]


def _pinned_progress(
    config,
    *,
    save=False,
    save_edited_labels=False,
    label_value=42,
    approved_origin=(0, 0, 0),
):
    """Exercise the pinned writer/serializer without constructing a viewer."""
    root = Path(config["dataset_out_path"])
    root.mkdir(exist_ok=True)
    selected = config["volumes"]["Autoresearch_Prediction"]
    image = zarr.open(selected["volume_path"], mode="r")
    patch_size = config["patch_size"]
    grid = _pinned_function("generate_patch_coords", {})(
        image.shape, patch_size, "sequence"
    )
    state = {
        "save_progress": True,
        "progress_file": config["progress_file"],
        "patch_size": patch_size,
        "image_zarr": selected["volume_path"],
        "label_zarr": selected["label_path"],
        "image_volume": image,
        "dataset_out_path": str(root),
        "images_out_dir": str(root / "imagesTr"),
        "labels_out_dir": str(root / "labelsTr"),
        "progress_log": [
            {
                "index": grid.index(approved_origin),
                "coords": approved_origin,
                "percentage": 100.0,
                "status": "approved",
            },
            {"index": 1, "coords": (0, 0, 8), "percentage": 100.0, "status": "pending"},
        ],
    }
    namespace = {
        "state": state,
        "json": json,
        "datetime": datetime,
        "init_volume": SimpleNamespace(
            volume_selection=SimpleNamespace(value="Autoresearch_Prediction")
        ),
    }
    if save:
        if save_edited_labels:
            state["output_zarr_array"] = zarr.open_array(
                config["output_label_zarr"],
                mode="w",
                shape=state["image_volume"].shape,
                chunks=(128,) * 3,
                dtype="u1",
                compressor=zarr.Blosc(
                    cname="zstd", clevel=3, shuffle=zarr.Blosc.BITSHUFFLE
                ),
                write_empty_chunks=False,
            )
        Path(state["images_out_dir"]).mkdir()
        Path(state["labels_out_dir"]).mkdir()
        crop = tuple(slice(origin, origin + patch_size) for origin in approved_origin)
        state["current_patch"] = {"coords": approved_origin, "image": image[crop]}
        namespace.update(
            os=os,
            tifffile=tifffile,
            np=np,
            viewer=SimpleNamespace(
                layers={
                    "patch_label": SimpleNamespace(
                        data=np.full((8,) * 3, label_value, "u2")
                    )
                }
            ),
        )
        _pinned_function("save_current_patch", namespace)()
    _pinned_function("update_progress", namespace)()


def _all_bytes(root):
    return {
        str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()
    }


def test_pinned_progress_loader_accepts_wrong_source_but_checker_refuses(
    inputs, monkeypatch
):
    assert _launch(inputs, monkeypatch, _pinned_progress)[0] == 0
    path = inputs[2] / "progress.json"
    progress = json.loads(path.read_text())
    progress["metadata"]["image_zarr"] = "/different/ct.zarr"
    path.write_text(json.dumps(progress))
    state = {"save_progress": True, "progress_file": str(path)}
    namespace = {"state": state, "json": json, "os": os}
    _pinned_function("load_progress", namespace)()
    assert state["progress_log"] == progress["progress_log"]
    assert state["current_index"] == 2
    with pytest.raises(ValueError, match="context differs"):
        sessions.verify_record(inputs[2], PROOFREADER, sessions.DEFAULT_LIMITS)


def test_record_binds_actual_launch_and_verifies_actual_pinned_progress(
    inputs, monkeypatch
):
    before = [_all_bytes(path) for path in inputs[:2]]
    result, configs = _launch(inputs, monkeypatch, _pinned_progress)
    assert result == 0
    config = configs[0]
    record = json.loads((inputs[2] / sessions.RECORD_NAME).read_text())
    assert record["config"] == config
    assert config["progress_file"] == str(inputs[2] / "progress.json")
    assert config["output_label_zarr"] == str(inputs[2] / "edited_labels.zarr")
    all_before = _all_bytes(inputs[2].parent)
    report = sessions.verify_record(inputs[2], PROOFREADER, sessions.DEFAULT_LIMITS)
    assert report["input_record_matches"]
    assert (
        report["input_record_sha256"]
        == hashlib.sha256((inputs[2] / sessions.RECORD_NAME).read_bytes()).hexdigest()
    )
    assert (
        report["progress"]["captured_sha256"]
        == hashlib.sha256((inputs[2] / "progress.json").read_bytes()).hexdigest()
    )
    assert report["progress"]["status_counts"] == {
        "approved": 1,
        "skipped": 0,
        "auto-skipped": 0,
        "pending": 1,
    }
    assert not report["resume_supported"]
    assert not report["approved_patch_files_verified"]
    assert not report["ink_training_ingestion_supported"]
    assert _all_bytes(inputs[2].parent) == all_before
    assert [_all_bytes(path) for path in inputs[:2]] == before


@pytest.mark.parametrize("returncode", [0, 23])
def test_receipt_is_an_initial_record_even_if_gui_has_no_progress(
    inputs, monkeypatch, returncode
):
    result, _ = _launch(inputs, monkeypatch, returncode=returncode)
    assert result == returncode
    report = sessions.verify_record(inputs[2], PROOFREADER, sessions.DEFAULT_LIMITS)
    assert report["progress"] == {"present": False, "status_counts": None}
    assert "completion" not in json.loads(
        (inputs[2] / sessions.RECORD_NAME).read_text()
    )


def test_checker_verifies_pinned_writer_exports_read_only(inputs, monkeypatch, capsys):
    ct, _, root = inputs
    zarr.open(str(ct), mode="r+")[:, :, 8:] = 123  # distinguish the pending crop
    assert (
        _launch(inputs, monkeypatch, lambda c: _pinned_progress(c, save=True))[0] == 0
    )
    before = _all_bytes(root.parent)
    capsys.readouterr()
    assert check.main(["--session", str(root), "--verify-approved-patches"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["approved_patch_files_verified"] is True
    assert report["resume_supported"] is False
    assert report["ink_training_ingestion_supported"] is False
    verified = report["progress"]["approved_exports"]
    assert verified["pairs_verified"] == 1
    pair = verified["pairs"][0]
    assert pair["coords_zyx"] == [0, 0, 0]
    for role in ("image", "label"):
        item = pair[role]
        raw = (root / item["path"]).read_bytes()
        assert item["sha256"] == hashlib.sha256(raw).hexdigest()
        assert item["bytes"] == len(raw)
    assert _all_bytes(root.parent) == before


@pytest.mark.parametrize(
    ("label_value", "failed_write"), [(42, False), (0, False), (42, True)]
)
def test_checker_compares_the_pinned_writers_label_tiff_and_zarr(
    inputs, monkeypatch, capsys, label_value, failed_write
):
    _, _, root = inputs

    def fail_zarr_write(array, selection, value):
        raise OSError("injected edited Zarr write failure")

    def child(config):
        with monkeypatch.context() as gui:
            if failed_write:
                gui.setattr(zarr.Array, "__setitem__", fail_zarr_write)
            _pinned_progress(
                config,
                save=True,
                save_edited_labels=True,
                label_value=label_value,
                approved_origin=(0, 8, 0),
            )

    assert _launch(inputs, monkeypatch, child)[0] == 0
    output = capsys.readouterr().out
    if failed_write:
        assert (
            "Error saving to output zarr: injected edited Zarr write failure" in output
        )
    before = _all_bytes(root.parent)
    tiff_check = sessions.verify_record(
        root, PROOFREADER, sessions.DEFAULT_LIMITS, verify_approved_patches=True
    )
    assert tiff_check["progress"]["approved_exports"]["pairs_verified"] == 1

    exit_code = check.main(["--session", str(root), "--verify-edited-labels"])
    captured = capsys.readouterr()
    if failed_write:
        assert exit_code == 1
        assert (
            "approved label TIFF differs from edited-label Zarr at [0, 8, 0]"
            in captured.err
        )
        assert not captured.out
    else:
        assert exit_code == 0
        report = json.loads(captured.out)
        assert report["approved_patch_files_verified"] is True
        assert report["progress"]["approved_exports"]["pairs"][0]["coords_zyx"] == [
            0,
            8,
            0,
        ]
        assert report["progress"]["approved_exports"]["edited_labels"] == {
            "path": "edited_labels.zarr",
            "shape_zyx": [8, 16, 16],
            "dtype": "uint8",
            "approved_crops_verified": 1,
        }
    assert _all_bytes(root.parent) == before


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("missing", "missing edited-label Zarr"),
        ("linked", "edited-label Zarr must be a nonsymlink directory"),
        ("shape", "must match the CT shape"),
        ("dtype", "with uint8 labels"),
        ("fill_value", "and zero fill"),
        ("order", "invalid Zarr memory order"),
        ("chunks", "decoded edited-label Zarr chunk exceeds max_file_bytes"),
        ("zero_chunk", "invalid edited-label Zarr chunk geometry"),
        ("chunk_rank", "invalid edited-label Zarr chunk geometry"),
        ("missing_chunks", "invalid edited-label Zarr metadata"),
    ],
)
def test_edited_store_preflight_rejects_invalid_layout_and_size(
    inputs, monkeypatch, change, message
):
    root = inputs[2]
    assert (
        _launch(
            inputs,
            monkeypatch,
            lambda config: _pinned_progress(config, save=True, save_edited_labels=True),
        )[0]
        == 0
    )
    edited = root / "edited_labels.zarr"
    if change in {"missing", "linked"}:
        moved = edited.rename(root / "other.zarr")
        if change == "linked":
            edited.symlink_to(moved, target_is_directory=True)
    else:
        metadata = edited / ".zarray"
        header = json.loads(metadata.read_text())
        if change == "missing_chunks":
            del header["chunks"]
        elif change in {"zero_chunk", "chunk_rank"}:
            header["chunks"] = [0, 8, 8] if change == "zero_chunk" else [8, 8]
        else:
            header[change] = {
                "shape": [8, 16, 17],
                "dtype": "<u2",
                "fill_value": 1,
                "order": "A",
                "chunks": [512, 512, 512],
            }[change]
        metadata.write_text(json.dumps(header))

    def no_crop_reads(*args, **kwargs):
        pytest.fail("invalid edited Zarr reached TIFF decoding")

    monkeypatch.setattr(sessions, "_capture_tiff", no_crop_reads)
    with pytest.raises(ValueError, match=message):
        sessions.verify_record(
            root, PROOFREADER, sessions.DEFAULT_LIMITS, verify_edited_labels=True
        )


def test_edited_store_changes_during_crop_verification_are_detected(
    inputs, monkeypatch
):
    root = inputs[2]
    assert (
        _launch(
            inputs,
            monkeypatch,
            lambda config: _pinned_progress(config, save=True, save_edited_labels=True),
        )[0]
        == 0
    )
    capture_tiff = sessions._capture_tiff

    def capture_then_edit_metadata(path, edge, limit, role, **kwargs):
        result = capture_tiff(path, edge, limit, role, **kwargs)
        if role == "label":
            (root / "edited_labels.zarr" / ".zattrs").write_text('{"edited":true}')
        return result

    monkeypatch.setattr(sessions, "_capture_tiff", capture_then_edit_metadata)
    with pytest.raises(
        ValueError, match="edited-label Zarr changed during export verification"
    ):
        sessions.verify_record(
            root, PROOFREADER, sessions.DEFAULT_LIMITS, verify_edited_labels=True
        )


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("missing", "missing approved TIFF"),
        ("orphan", "unlisted proofreader export"),
        ("wrong_crop", "differs from recorded CT"),
        ("float_label", "invalid label TIFF shape or dtype"),
        ("wide_label", "outside 0..255"),
        ("truncated", "incomplete proofreader TIFF"),
        ("short_strip_count", "incomplete proofreader TIFF"),
        ("link", "nonsymlink regular file"),
        ("linked_directory", "directory must not be linked"),
        ("wrong_export", "patch list/count differs"),
        ("duplicate_approval", "duplicate approval"),
    ],
)
def test_export_check_refuses_inconsistent_approval_artifacts(
    inputs, monkeypatch, change, message
):
    ct, _, root = inputs
    volume = zarr.open(str(ct), mode="r+")
    volume[:, :, 8:] = 123
    assert (
        _launch(inputs, monkeypatch, lambda c: _pinned_progress(c, save=True))[0] == 0
    )
    image = root / "imagesTr/z0_y0_x0_0000.tif"
    label = root / "labelsTr/z0_y0_x0.tif"
    if change == "missing":
        label.unlink()
    elif change == "orphan":
        (root / "labelsTr/z0_y0_x8.tif").write_bytes(label.read_bytes())
    elif change == "wrong_crop":
        tifffile.imwrite(image, volume[:8, :8, 8:16])
    elif change == "float_label":
        tifffile.imwrite(label, np.full((8,) * 3, 1, "float32"))
    elif change == "wide_label":
        tifffile.imwrite(label, np.full((8,) * 3, 256, "uint16"))
    elif change == "truncated":
        with tifffile.TiffFile(label) as tiff:
            end = tiff.pages[-1].dataoffsets[-1] + tiff.pages[-1].databytecounts[-1]
        label.write_bytes(label.read_bytes()[: end - 1])
    elif change == "short_strip_count":
        # A contiguous TIFF decode can ignore an incorrect strip byte count.
        with tifffile.TiffFile(label, mode="r+") as tiff:
            tag = tiff.pages[0].tags["StripByteCounts"]
            tag.overwrite((tag.value[0] - 1,))
    elif change == "link":
        moved = label.rename(root / "moved.tif")
        label.symlink_to(moved)
    elif change == "linked_directory":
        moved = label.parent.rename(root / "moved")
        label.parent.symlink_to(moved, target_is_directory=True)
    else:
        path = root / "progress.json"
        progress = json.loads(path.read_bytes())
        if change == "wrong_export":
            progress["approved_patches"][0]["label_filename"] = "../moved.tif"
        else:
            progress["progress_log"].append(progress["progress_log"][0])
        path.write_text(json.dumps(progress))

    assert not sessions.verify_record(root, PROOFREADER, sessions.DEFAULT_LIMITS)[
        "approved_patch_files_verified"
    ]
    with pytest.raises(ValueError, match=message):
        sessions.verify_record(
            root, PROOFREADER, sessions.DEFAULT_LIMITS, verify_approved_patches=True
        )


def test_absent_progress_differs_from_zero_approved_exports(inputs, monkeypatch):
    assert _launch(inputs, monkeypatch)[0] == 0
    root = inputs[2]
    with pytest.raises(ValueError, match="requires progress.json"):
        sessions.verify_record(
            root, PROOFREADER, sessions.DEFAULT_LIMITS, verify_approved_patches=True
        )
    config = json.loads((root / sessions.RECORD_NAME).read_bytes())["config"]
    _pinned_progress(config)
    path = root / "progress.json"
    progress = json.loads(path.read_bytes())
    progress["metadata"]["total_approved"] = 0
    progress["approved_patches"] = []
    progress["progress_log"][0]["status"] = "skipped"
    path.write_text(json.dumps(progress))
    checked = sessions.verify_record(
        root, PROOFREADER, sessions.DEFAULT_LIMITS, verify_approved_patches=True
    )
    assert checked["progress"]["approved_exports"] == {"pairs_verified": 0, "pairs": []}


@pytest.mark.parametrize(
    ("source", "check_edited_labels", "diagnostic"),
    [(0, False, "recorded CT changed"), (1, True, "recorded labels changed")],
)
def test_input_mutation_during_export_read_refuses_verification(
    inputs, monkeypatch, source, check_edited_labels, diagnostic
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    assert (
        _launch(
            inputs,
            monkeypatch,
            lambda c: _pinned_progress(
                c, save=True, save_edited_labels=check_edited_labels
            ),
        )[0]
        == 0
    )
    original = FastLocalVolume.get_chunk

    def change_after_read(self, *args):
        values = original(self, *args)
        zarr.open(str(inputs[source]), mode="r+")[0, 0, 0] = 22
        return values

    monkeypatch.setattr(FastLocalVolume, "get_chunk", change_after_read)
    with pytest.raises(ValueError, match=diagnostic):
        sessions.verify_record(
            inputs[2],
            PROOFREADER,
            sessions.DEFAULT_LIMITS,
            verify_approved_patches=not check_edited_labels,
            verify_edited_labels=check_edited_labels,
        )


def test_export_check_bounds_decoded_ct_chunks_before_read(inputs, monkeypatch):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, _, root = inputs
    zarr.open(str(ct), mode="w", shape=(8, 16, 16), chunks=(16, 32, 32), dtype="u2")[
        :
    ] = 7
    assert (
        _launch(inputs, monkeypatch, lambda c: _pinned_progress(c, save=True))[0] == 0
    )
    monkeypatch.setattr(
        FastLocalVolume,
        "get_chunk",
        lambda *a: pytest.fail("decoded an over-budget chunk"),
    )
    with pytest.raises(ValueError, match="decoded CT patch or chunk exceeds"):
        sessions.verify_record(
            root,
            PROOFREADER,
            sessions.limits(max_file_bytes=8 * 1024),
            verify_approved_patches=True,
        )


def test_progress_hash_and_counts_use_the_same_captured_bytes(inputs, monkeypatch):
    assert _launch(inputs, monkeypatch, _pinned_progress)[0] == 0
    path = inputs[2] / "progress.json"
    before = path.read_bytes()
    original = sessions.capture_bytes

    def capture(source, limit):
        result = original(source, limit)
        if Path(source) == path:
            changed = json.loads(before)
            changed["progress_log"][0]["status"] = "skipped"
            path.write_text(json.dumps(changed))
        return result

    monkeypatch.setattr(sessions, "capture_bytes", capture)
    report = sessions.verify_record(inputs[2], PROOFREADER, sessions.DEFAULT_LIMITS)
    assert report["progress"]["captured_sha256"] == hashlib.sha256(before).hexdigest()
    assert (
        report["progress"]["captured_sha256"]
        != hashlib.sha256(path.read_bytes()).hexdigest()
    )
    assert report["progress"]["status_counts"]["approved"] == 1


@pytest.mark.parametrize(("role", "name"), [(0, "CT"), (1, "labels")])
def test_default_check_rejects_a_source_changed_after_hashing(
    inputs, monkeypatch, capsys, role, name
):
    assert _launch(inputs, monkeypatch, _pinned_progress)[0] == 0
    root = inputs[2]
    original = sessions.capture_bytes

    def capture(source, limit):
        result = original(source, limit)
        if Path(source) == root / sessions.PROGRESS_NAME:
            zarr.open(str(inputs[role]), mode="r+")[0, 0, 0] = 22
        return result

    monkeypatch.setattr(sessions, "capture_bytes", capture)
    capsys.readouterr()
    assert check.main(["--session", str(root)]) == 1
    stdout, stderr = capsys.readouterr()
    assert not stdout
    assert f"recorded {name} changed during session verification" in stderr


@pytest.mark.parametrize("role", [0, 1])
@pytest.mark.parametrize("change", ["chunk", "metadata", "add", "remove"])
def test_changed_source_bytes_or_inventory_refuse_verification(
    inputs, monkeypatch, role, change
):
    assert _launch(inputs, monkeypatch)[0] == 0
    root = inputs[role]
    if change == "chunk":
        zarr.open(str(root), mode="r+")[0, 0, 0] = 19
    elif change == "metadata":
        zarr.open(str(root), mode="r+").attrs["origin"] = [1, 2, 3]
    elif change == "add":
        (root / "new_metadata").write_text("new")
    else:
        (root / "0.0.0").unlink()
    with pytest.raises(ValueError, match="source differs"):
        sessions.verify_record(inputs[2], PROOFREADER, sessions.DEFAULT_LIMITS)


@pytest.mark.parametrize(
    "field,value",
    [
        ("patch_size", 4),
        ("image_zarr", "/other.zarr"),
        ("volume_shape", [8, 16, 15]),
        ("coordinate_system", "other"),
        ("dataset_out_path", "/other"),
    ],
)
def test_wrong_progress_context_is_not_accepted(inputs, monkeypatch, field, value):
    assert _launch(inputs, monkeypatch, _pinned_progress)[0] == 0
    path = inputs[2] / "progress.json"
    progress = json.loads(path.read_text())
    progress["metadata"][field] = value
    path.write_text(json.dumps(progress))
    with pytest.raises(ValueError, match="context differs"):
        sessions.verify_record(inputs[2], PROOFREADER, sessions.DEFAULT_LIMITS)


@pytest.mark.parametrize(
    "field,value",
    [
        ("coords", [-1, 0, 0]),
        ("coords", [0, 0, 16]),
        ("index", True),
        ("index", 4),
        ("percentage", 101),
        ("status", "unknown"),
    ],
)
def test_invalid_progress_entries_fail_closed(inputs, monkeypatch, field, value):
    assert _launch(inputs, monkeypatch, _pinned_progress)[0] == 0
    path = inputs[2] / "progress.json"
    progress = json.loads(path.read_text())
    progress["progress_log"][0][field] = value
    path.write_text(json.dumps(progress))
    with pytest.raises(ValueError, match="invalid proofreader progress"):
        sessions.verify_record(inputs[2], PROOFREADER, sessions.DEFAULT_LIMITS)


@pytest.mark.parametrize(
    "extra",
    [
        ("--max-source-bytes", "1"),
        ("--max-file-bytes", "1"),
        ("--max-entries", "1"),
        ("--max-entries", "0"),
    ],
)
def test_source_budgets_fail_before_receipt_or_gui(inputs, monkeypatch, extra):
    result, configs = _launch(inputs, monkeypatch, extra=extra)
    assert result == 1 and not configs and not inputs[2].exists()


@pytest.mark.parametrize("kind", ["symlink", "directory_link", "hardlink", "fifo"])
def test_links_and_special_sources_are_not_followed(inputs, monkeypatch, kind):
    ct, _, out = inputs
    target = ct / "extra"
    if kind == "symlink":
        target.symlink_to(ct / "0.0.0")
    elif kind == "directory_link":
        target.symlink_to(inputs[1], target_is_directory=True)
    elif kind == "hardlink":
        os.link(ct / "0.0.0", target)
    elif not hasattr(os, "mkfifo"):
        pytest.skip("FIFO unavailable")
    else:
        os.mkfifo(target)
    result, configs = _launch(inputs, monkeypatch)
    assert result == 1 and not configs and not out.exists()


def test_source_fingerprint_streams_files_and_keeps_the_receipt_format(
    tmp_path, monkeypatch
):
    root = tmp_path / "ct.zarr"
    root.mkdir()
    files = {
        ".zarray": b"{}",
        "0.0.0": b"\xa3" * (2 * 1024**2 + 17),
        "0/0/0": b"nested",
        "empty": b"",
    }
    expected = hashlib.sha256()
    for name in sorted(files, key=Path):
        raw = files[name]
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(raw)
        entry = [name, len(raw), hashlib.sha256(raw).hexdigest()]
        expected.update(json.dumps(entry, ensure_ascii=True).encode() + b"\n")

    monkeypatch.setattr(
        sessions,
        "capture_bytes",
        lambda *args: pytest.fail("source fingerprint buffered a whole file"),
    )
    buffers = []
    read_blocks = file_capture._read_blocks

    def record_buffers(*args, **kwargs):
        for block in read_blocks(*args, **kwargs):
            buffers.append(block.obj)
            yield block

    monkeypatch.setattr(file_capture, "_read_blocks", record_buffers)
    assert sessions.fingerprint_source(root, sessions.DEFAULT_LIMITS) == {
        "path": str(root.resolve()),
        "file_count": len(files),
        "encoded_bytes": sum(map(len, files.values())),
        "tree_sha256": expected.hexdigest(),
    }
    assert len(buffers) > 1
    assert all(buffer is buffers[0] for buffer in buffers)
    assert len(buffers[0]) == 1 << 20


def test_source_fingerprint_rechecks_without_retaining_duplicate_states(
    tmp_path, monkeypatch
):
    root = tmp_path / "ct.zarr"
    root.mkdir()
    for index in range(32):
        (root / f"{index}.0.0").write_bytes(b"")
    states = []
    peak = 0
    capture_state = sessions._state

    class TrackedState:
        def __init__(self, value):
            self.value = value

        def __eq__(self, other):
            return isinstance(other, TrackedState) and self.value == other.value

        def __getitem__(self, index):
            return self.value[index]

    def track_state(info):
        nonlocal peak
        result = TrackedState(capture_state(info))
        states.append(ref(result))
        peak = max(peak, sum(state() is not None for state in states))
        return result

    monkeypatch.setattr(sessions, "_state", track_state)
    report = sessions.fingerprint_source(root, sessions.DEFAULT_LIMITS)

    entries = 1 + report["file_count"]
    assert entries == 33
    assert len(states) == 2 * entries
    assert peak <= entries + 1
    assert all(state() is None for state in states)


def test_source_fingerprint_inventory_retains_only_states_and_sizes(tmp_path):
    (tmp_path / "chunks").mkdir()
    (tmp_path / "chunks" / "0").write_bytes(b"a")
    (tmp_path / "chunks.0").write_bytes(b"b")

    states, size, largest_file = sessions._fingerprint_inventory(
        tmp_path, sessions.DEFAULT_LIMITS
    )

    assert set(states) == {".", "chunks", "chunks/0", "chunks.0"}
    assert stat.S_ISDIR(states["chunks"][2])
    assert stat.S_ISREG(states["chunks/0"][2])
    assert size == 2
    assert largest_file == 1


def test_source_recheck_validates_files_as_directory_entries_are_read(
    tmp_path, monkeypatch
):
    for index in range(8):
        (tmp_path / f"{index}.0.0").write_bytes(b"voxels")
    _, snapshot = sessions._fingerprint_source(tmp_path, sessions.DEFAULT_LIMITS)
    validated = set()
    scan = os.scandir
    validate = sessions.validate_output_file

    @contextmanager
    def track_scan(path):
        with scan(path) as entries:

            def tracked_entries():
                for entry in entries:
                    yield entry
                    assert entry.path in validated

            yield tracked_entries()

    def track_validation(path, *args, **kwargs):
        validate(path, *args, **kwargs)
        validated.add(os.fspath(path))

    with monkeypatch.context() as patch:
        patch.setattr(os, "scandir", track_scan)
        patch.setattr(sessions, "validate_output_file", track_validation)
        assert sessions._inventory_matches(tmp_path, sessions.DEFAULT_LIMITS, snapshot)
    assert len(validated) == 8


def test_source_walk_queues_relative_directory_names_and_opens_them_on_visit(
    tmp_path, monkeypatch
):
    parent = tmp_path / "group"
    parent.mkdir()
    children = {str(index) for index in range(8)}
    for child in children:
        (parent / child).mkdir()
        (parent / child / "0").write_bytes(b"voxels")
    visited = []
    scan = os.scandir
    scanning = False

    class DirectoryName(str):
        def __radd__(self, prefix):
            assert not scanning, "directory path assembled while still queuing children"
            return prefix + str(self)

    @contextmanager
    def track_scan(path):
        nonlocal scanning
        visited.append(Path(path))
        with scan(path) as entries:
            scanning = True
            try:
                yield (
                    SimpleNamespace(name=DirectoryName(entry.name), is_dir=entry.is_dir)
                    if entry.is_dir(follow_symlinks=False)
                    else entry
                    for entry in entries
                )
            finally:
                scanning = False

    with monkeypatch.context() as patch:
        patch.setattr(os, "scandir", track_scan)
        entries = sessions._source_entries(tmp_path, sessions.DEFAULT_LIMITS)
        try:
            assert next(entries)[0] == "."
            assert visited == []
            assert next(entries)[0] == "group"
            assert visited == [tmp_path]
            first_directory, _ = next(entries)
            assert visited == [tmp_path, parent]
            assert next(entries)[0] == f"{first_directory}/0"
            assert visited == [tmp_path, parent, tmp_path / first_directory]
            remaining = {f"group/{child}" for child in children} - {first_directory}
            assert {name for name, _ in entries} == remaining | {
                f"{child}/0" for child in remaining
            }
            assert set(visited[2:]) == {parent / child for child in children}
        finally:
            entries.close()


def test_source_change_during_capture_refuses_publication(inputs, monkeypatch):
    original = sessions.capture_sha256_and_size

    def capture(path, limit, *, scratch=None):
        result = original(path, limit, scratch=scratch)
        if Path(path) == inputs[0] / ".zarray":
            (inputs[0] / "new").write_text("mutation")
        return result

    monkeypatch.setattr(sessions, "capture_sha256_and_size", capture)
    result, configs = _launch(inputs, monkeypatch)
    assert result == 1 and not configs and not inputs[2].exists()


def test_recorded_launch_rejects_ct_changed_during_label_capture(
    inputs, monkeypatch, capsys
):
    ct, labels, output = inputs
    original = sessions.capture_sha256_and_size

    def capture(path, limit, *, scratch=None):
        result = original(path, limit, scratch=scratch)
        if Path(path) == labels / ".zarray":
            zarr.open(str(ct), mode="r+")[0, 0, 0] = 19
        return result

    monkeypatch.setattr(sessions, "capture_sha256_and_size", capture)
    result, configs = _launch(inputs, monkeypatch)
    assert result == 1 and not configs and not output.exists()
    assert "recorded CT changed during receipt creation" in capsys.readouterr().err


def test_recorded_launch_rejects_out_of_range_labels_in_captured_source(
    inputs, monkeypatch, capsys
):
    _, labels, output = inputs
    array = zarr.open(
        str(labels), mode="w", shape=(8, 16, 16), chunks=(4, 8, 8), dtype="u2"
    )
    array[:] = 1
    original = sessions.capture_bytes

    def capture(path, limit):
        result = original(path, limit)
        if Path(path) == PROOFREADER:
            array[0, 0, 0] = 300
        return result

    monkeypatch.setattr(sessions, "capture_bytes", capture)
    result, configs = _launch(inputs, monkeypatch)
    assert result == 1 and not configs and not output.exists()
    assert "labels must be in 0..255" in capsys.readouterr().err


def test_recorded_launch_bounds_metadata_before_opening_arrays(
    inputs, monkeypatch, capsys
):
    from volume_cartographer_wrapper import volume

    metadata_cap = 64
    assert (inputs[0] / ".zarray").stat().st_size > metadata_cap
    original = volume.FastLocalVolume
    opened = []

    def open_volume(path):
        opened.append(path)
        return original(path)

    monkeypatch.setattr(volume, "FastLocalVolume", open_volume)
    result, configs = _launch(
        inputs, monkeypatch, extra=("--max-file-bytes", str(metadata_cap))
    )
    assert result == 1 and not configs and not inputs[2].exists()
    assert "proofreader source exceeds max_file_bytes" in capsys.readouterr().err
    assert not opened


@pytest.mark.parametrize(
    ("dtype", "limit", "expected_status", "expected_reads"),
    [("u2", 4096, 1, 0), ("u2", 16384, 0, 1), ("u1", 4096, 0, 0)],
)
def test_recorded_launch_bounds_decoded_label_range_scan(
    inputs, monkeypatch, capsys, dtype, limit, expected_status, expected_reads
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    _, labels, output = inputs
    array = zarr.open(
        str(labels), mode="w", shape=(8, 16, 16), chunks=(8, 32, 32), dtype=dtype
    )
    array[:] = 1
    assert (labels / "0.0.0").stat().st_size < limit
    reads = []
    get_chunk = FastLocalVolume.get_chunk

    def track_read(self, *args, **kwargs):
        reads.append(self.path)
        return get_chunk(self, *args, **kwargs)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
    status, configs = _launch(
        inputs, monkeypatch, extra=("--max-file-bytes", str(limit))
    )
    assert status == expected_status
    assert reads == [labels.resolve()] * expected_reads
    if expected_status:
        assert not configs and not output.exists()
        assert "decoded label chunk exceeds max_file_bytes" in capsys.readouterr().err
    else:
        assert configs and (output / sessions.RECORD_NAME).is_file()


@pytest.mark.parametrize("last_label", [255, 256])
def test_recorded_range_scan_reads_each_storage_chunk_once(
    inputs, monkeypatch, capsys, last_label
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, labels, output = inputs
    shape, chunks = (129, 8, 8), (80, 8, 8)
    zarr.open(str(ct), mode="w", shape=shape, chunks=chunks, dtype="u1")
    array = zarr.open(str(labels), mode="w", shape=shape, chunks=chunks, dtype="u2")
    array[:] = 1
    array[-1, -1, -1] = last_label
    reads, buffers = [], []
    get_chunk = FastLocalVolume.get_chunk

    def track_read(self, *args):
        reads.append((args, any(buffer() is not None for buffer in buffers)))
        values = get_chunk(self, *args)
        buffers.append(ref(values))
        return values

    monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
    status, configs = _launch(inputs, monkeypatch)

    expected_reads = [((0, 0, 0, *chunks), False), ((80, 0, 0, *chunks), False)]
    assert all(buffer() is None for buffer in buffers)
    if last_label == 256:
        assert reads in (expected_reads, expected_reads[-1:])
        assert status == 1 and not configs and not output.exists()
        assert "proofreader labels must be in 0..255" in capsys.readouterr().err
    else:
        assert sorted(reads) == expected_reads
        assert status == 0 and configs and (output / sessions.RECORD_NAME).is_file()


@pytest.mark.parametrize("max_label_chunk_bytes", [None, 1024])
def test_label_scan_reads_before_planning_later_blocks(
    inputs, monkeypatch, max_label_chunk_bytes
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, labels, _ = inputs
    shape, chunks = (8, 16, 16), (1, 8, 8)
    array = zarr.open_array(
        str(labels), mode="w", shape=shape, chunks=chunks, dtype="u2"
    )
    array[0, 7, 7] = 256
    scan_spans = sessions._label_scan_spans

    def track_spans(*args):
        for origin, size in scan_spans(*args):
            assert origin == 0, "planned a later span before rejecting the first block"
            yield origin, size

    monkeypatch.setattr(sessions, "_label_scan_spans", track_spans)
    with pytest.raises(ValueError, match="proofreader labels must be in 0..255"):
        sessions.validate_input_arrays(
            FastLocalVolume(ct),
            FastLocalVolume(labels),
            8,
            recorded=max_label_chunk_bytes is not None,
            max_label_chunk_bytes=max_label_chunk_bytes,
        )


@pytest.mark.parametrize(
    ("separator", "fill", "last_label", "expected"),
    [
        (".", 3, 255, [0, 64]),
        ("/", 0, 255, [0, 64]),
        ("/", 3, 256, [0, 64]),
        (".", 256, 255, []),
        ("/", -1, 255, []),
    ],
)
def test_recorded_sparse_label_scan_uses_the_declared_fill(
    inputs, monkeypatch, capsys, separator, fill, last_label, expected
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, labels, output = inputs
    shape, chunks = (65, 8, 8), (1, 8, 8)
    zarr.open_array(str(ct), mode="w", shape=shape, chunks=chunks, dtype="u1")
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=shape,
        chunks=chunks,
        dtype="i2" if fill < 0 else "u2",
        fill_value=fill,
        dimension_separator=separator,
    )
    array[0] = 42
    array[-1] = last_label
    noncanonical = labels / separator.join(("00", "0", "0"))
    noncanonical.parent.mkdir(parents=True, exist_ok=True)
    noncanonical.write_bytes(b"not a chunk used by Zarr")

    get_chunk = FastLocalVolume.get_chunk
    reads = []

    def track_read(self, *args):
        reads.append(args)
        return get_chunk(self, *args)

    capture = sessions.capture_sha256_and_size
    hashed = []

    def track_hash(path, *args, **kwargs):
        hashed.append(path)
        return capture(path, *args, **kwargs)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
    monkeypatch.setattr(sessions, "capture_sha256_and_size", track_hash)
    status, configs = _launch(inputs, monkeypatch)
    expected_reads = [(origin, 0, 0, *chunks) for origin in expected]
    if last_label > 255:
        assert reads in (expected_reads, expected_reads[-1:])
    else:
        assert sorted(reads) == expected_reads
    if 0 <= fill <= 255 and last_label <= 255:
        assert status == 0 and configs and (output / sessions.RECORD_NAME).is_file()
        assert set(hashed) == {
            path
            for source in (ct, labels)
            for path in source.rglob("*")
            if path.is_file()
        }
    else:
        assert status == 1 and not configs and not output.exists()
        assert hashed == []
        diagnostic = capsys.readouterr().err
        assert "proofreader labels must be in 0..255" in diagnostic
        if not expected:
            assert f"missing label chunks use fill_value={fill}" in diagnostic


@pytest.mark.parametrize("separator", [".", "/"])
def test_recorded_scan_skips_missing_chunks_when_inventory_covers_grid_count(
    inputs, monkeypatch, separator
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, labels, output = inputs
    shape, chunks = (17, 8, 8), (8, 8, 8)
    zarr.open_array(str(ct), mode="w", shape=shape, chunks=chunks, dtype="u1")
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=shape,
        chunks=chunks,
        dtype="u2",
        fill_value=3,
        dimension_separator=separator,
    )
    array[0] = 42
    array[-1] = 255
    decoy = labels / separator.join(("01", "0", "0"))
    decoy.parent.mkdir(parents=True, exist_ok=True)
    decoy.write_bytes(b"unused chunk key")
    assert sum(1 for _ in labels.rglob("*")) >= 3

    get_chunk = FastLocalVolume.get_chunk
    reads = []

    def track_read(self, *args):
        reads.append(args)
        return get_chunk(self, *args)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
    status, configs = _launch(inputs, monkeypatch)
    assert status == 0 and configs and (output / sessions.RECORD_NAME).is_file()
    assert sorted(reads) == [(0, 0, 0, *chunks), (16, 0, 0, *chunks)]


@pytest.mark.parametrize(
    ("separator", "dtype", "fill"), [(".", "i2", -1), ("/", "u2", 256)]
)
@pytest.mark.parametrize("missing_chunk", [False, True])
def test_recorded_out_of_range_fill_requires_all_label_chunks(
    inputs, monkeypatch, capsys, separator, dtype, fill, missing_chunk
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    _, labels, output = inputs
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=(8, 16, 16),
        chunks=(4, 8, 8),
        dtype=dtype,
        fill_value=fill,
        dimension_separator=separator,
    )
    array[:] = 255
    if missing_chunk:
        missing = labels / separator.join(("1", "1", "1"))
        missing.unlink()
        missing.mkdir()
        for index in ("01", "2"):
            decoy = labels / separator.join((index, "1", "1"))
            decoy.parent.mkdir(parents=True, exist_ok=True)
            decoy.write_bytes(b"unused chunk key")
        assert sum(1 for _ in labels.rglob("*")) >= 8

    get_chunk = FastLocalVolume.get_chunk
    reads = []

    def track_read(self, *args):
        reads.append(args)
        return get_chunk(self, *args)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
    status, configs = _launch(inputs, monkeypatch)
    if missing_chunk:
        assert not reads, (
            f"label chunks read before rejecting invalid fill: {len(reads)}"
        )
        assert status == 1 and not configs and not output.exists()
        assert f"missing label chunks use fill_value={fill}" in capsys.readouterr().err
    else:
        assert len(reads) == 8
        assert status == 0 and configs and (output / sessions.RECORD_NAME).is_file()


@pytest.mark.parametrize(("separator", "dtype"), [(".", "u1"), ("/", "i2")])
@pytest.mark.parametrize("missing_chunk", [False, True])
def test_recorded_labels_with_undefined_fill_require_all_chunks(
    inputs, monkeypatch, capsys, separator, dtype, missing_chunk
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    _, labels, output = inputs
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=(8, 16, 16),
        chunks=(4, 8, 8),
        dtype=dtype,
        fill_value=None,
        dimension_separator=separator,
    )
    array[:] = 42
    if missing_chunk:
        missing = labels / separator.join(("1", "1", "1"))
        missing.unlink()
        missing.mkdir()
        noncanonical = labels / separator.join(("01", "1", "1"))
        noncanonical.parent.mkdir(parents=True, exist_ok=True)
        noncanonical.write_bytes(b"outside the chunk key convention")
        monkeypatch.setattr(
            FastLocalVolume,
            "get_chunk",
            lambda *args: pytest.fail("attempted a label read with undefined fill"),
        )

    status, configs = _launch(inputs, monkeypatch)
    if missing_chunk:
        assert status == 1 and not configs and not output.exists()
        assert "missing chunks and undefined fill_value" in capsys.readouterr().err
    else:
        assert status == 0 and configs and (output / sessions.RECORD_NAME).is_file()


def test_recorded_sparse_scan_rechecks_chunks_added_during_validation(
    inputs, monkeypatch, capsys
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    _, labels, output = inputs
    array = zarr.open_array(
        str(labels), mode="w", shape=(8, 16, 16), chunks=(1, 8, 8), dtype="u2"
    )
    array[0, 0, 0] = 42
    get_chunk = FastLocalVolume.get_chunk

    def read_then_add_chunk(self, *args):
        values = get_chunk(self, *args)
        array[-1, -1, -1] = 256
        return values

    monkeypatch.setattr(FastLocalVolume, "get_chunk", read_then_add_chunk)
    status, configs = _launch(inputs, monkeypatch)
    assert status == 1 and not configs and not output.exists()
    assert "recorded labels changed during receipt creation" in capsys.readouterr().err


def test_recorded_launch_keeps_the_selected_ome_level_zero(tmp_path, monkeypatch):
    ct, labels = tmp_path / "ct.zarr", tmp_path / "labels.zarr"
    for path, dtype in ((ct, "u2"), (labels, "u1")):
        group = zarr.open_group(str(path), mode="w")
        group.create_dataset("0", shape=(8, 16, 16), dtype=dtype)
        group.create_dataset("1", shape=(4, 8, 8), dtype=dtype)
    root = tmp_path / "session"
    result, configs = _launch((ct, labels, root), monkeypatch)
    assert result == 0
    selected = configs[0]["volumes"]["Autoresearch_Prediction"]
    assert selected["volume_path"] == str(ct / "0")
    assert selected["label_path"] == str(labels / "0")
    assert sessions.verify_record(root, PROOFREADER, sessions.DEFAULT_LIMITS)[
        "input_record_matches"
    ]


@pytest.mark.parametrize("separator", [".", "/"])
@pytest.mark.parametrize("final_chunk", ["complete", "missing", "directory"])
def test_grouped_receipt_checks_ct_coverage_from_the_inventory(
    inputs, monkeypatch, separator, final_chunk
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, labels, output = inputs
    group = zarr.open_group(str(ct), mode="w")
    for level in ("0", "1"):
        group.create_dataset(
            level,
            shape=(8, 16, 16),
            chunks=(5, 8, 8),
            dtype="u2",
            fill_value=None,
            dimension_separator=separator,
        )[:] = 42

    key = separator.join(("1", "1", "1"))
    if final_chunk != "complete":
        path = ct / "0" / key
        path.unlink()
        if final_chunk == "directory":
            path.mkdir()

    check_coverage = sessions._check_ct_chunk_coverage
    is_file = Path.is_file
    probes = []

    def track_file(path):
        probes.append(path)
        return is_file(path)

    def track_coverage(*args, **kwargs):
        with monkeypatch.context() as patch:
            patch.setattr(Path, "is_file", track_file)
            return check_coverage(*args, **kwargs)

    monkeypatch.setattr(sessions, "_check_ct_chunk_coverage", track_coverage)
    monkeypatch.setattr(
        FastLocalVolume,
        "get_chunk",
        lambda *args: pytest.fail("receipt coverage attempted a voxel read"),
    )
    config = sessions.recorded_config(ct, labels, output, 8)
    if final_chunk == "complete":
        receipt = sessions.create_record(config, PROOFREADER, sessions.DEFAULT_LIMITS)
        record = json.loads(receipt.read_bytes())
        assert record["sources"]["ct"]["path"] == str(ct)
        assert sessions.verify_record(output, PROOFREADER, sessions.DEFAULT_LIMITS)[
            "input_record_matches"
        ]
    else:
        with pytest.raises(ValueError) as raised:
            sessions.create_record(config, PROOFREADER, sessions.DEFAULT_LIMITS)
        assert f"undefined fill_value and missing chunk {key}: {ct / '0'}" in str(
            raised.value
        )
        assert not output.exists()
    assert probes == []


@pytest.mark.parametrize("separator", [".", "/"])
@pytest.mark.parametrize(("dtype", "fill"), [("u1", None), ("u2", 256)])
@pytest.mark.parametrize("missing_chunk", [False, True])
def test_grouped_receipt_checks_label_coverage_before_voxel_reads(
    inputs, monkeypatch, separator, dtype, fill, missing_chunk
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, labels, output = inputs
    group = zarr.open_group(str(labels), mode="w")
    level = group.create_dataset(
        "0",
        shape=(8, 16, 16),
        chunks=(4, 8, 8),
        dtype=dtype,
        fill_value=fill,
        dimension_separator=separator,
    )
    level[:] = 42
    group.create_dataset(
        "1",
        shape=level.shape,
        chunks=level.chunks,
        dtype="u1",
        dimension_separator=separator,
    )[:] = 1
    key = separator.join(("1", "1", "1"))
    config = sessions.recorded_config(ct, labels, output, 8)
    probes = []
    is_file = Path.is_file
    check_files = sessions._check_label_chunk_files

    def track_probe(path):
        probes.append(path)
        return is_file(path)

    def track_coverage(*args, **kwargs):
        with monkeypatch.context() as patch:
            patch.setattr(Path, "is_file", track_probe)
            return check_files(*args, **kwargs)

    monkeypatch.setattr(sessions, "_check_label_chunk_files", track_coverage)
    if missing_chunk:
        missing = labels / "0" / key
        missing.unlink()
        missing.mkdir()
        reads = []
        get_chunk = FastLocalVolume.get_chunk

        def track_read(self, *args):
            reads.append(self.path)
            return get_chunk(self, *args)

        monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
        with pytest.raises(ValueError) as raised:
            sessions.create_record(config, PROOFREADER, sessions.DEFAULT_LIMITS)
        assert reads == []
        message = str(raised.value)
        assert f"missing chunk {key}" in message and str(labels / "0") in message
        expected_fill = "undefined fill_value" if fill is None else "fill_value=256"
        assert expected_fill in message
        assert not output.exists()
    else:
        receipt = sessions.create_record(config, PROOFREADER, sessions.DEFAULT_LIMITS)
        record = json.loads(receipt.read_bytes())
        assert record["sources"]["labels"]["path"] == str(labels)
        assert sessions.verify_record(output, PROOFREADER, sessions.DEFAULT_LIMITS)[
            "input_record_matches"
        ]
    assert probes == []


@pytest.mark.parametrize("separator", [".", "/"])
@pytest.mark.parametrize("last_label", [255, 256])
def test_grouped_receipt_scans_only_stored_level_zero_chunks(
    tmp_path, monkeypatch, separator, last_label
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    shape, chunks = (257, 8, 8), (4, 8, 8)
    ct = tmp_path / "ct.zarr"
    labels = tmp_path / "labels.zarr"
    output = tmp_path / "session"
    zarr.open_array(str(ct), mode="w", shape=shape, chunks=chunks, dtype="u1")
    group = zarr.open_group(str(labels), mode="w")
    level = group.create_dataset(
        "0",
        shape=shape,
        chunks=chunks,
        dtype="u2",
        fill_value=7,
        dimension_separator=separator,
    )
    level[:4] = 12
    level[-1] = last_label
    other = group.create_dataset(
        "1",
        shape=(129, 4, 4),
        chunks=(4, 4, 4),
        dtype="u2",
        dimension_separator=separator,
    )
    other[4] = 300
    decoy = labels / "0" / separator.join(("01", "0", "0"))
    decoy.parent.mkdir(parents=True, exist_ok=True)
    decoy.write_bytes(b"not a canonical chunk")
    reads = []
    get_chunk = FastLocalVolume.get_chunk

    def track_read(self, *args):
        assert self.path == labels / "0"
        reads.append(args)
        return get_chunk(self, *args)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
    config = sessions.recorded_config(ct, labels, output, 8)
    expected = [(0, 0, 0, *chunks), (256, 0, 0, *chunks)]
    if last_label == 256:
        with pytest.raises(ValueError, match="labels must be in 0..255"):
            sessions.create_record(config, PROOFREADER, sessions.DEFAULT_LIMITS)
        assert sorted(reads) in (expected, expected[-1:])
        assert not output.exists()
    else:
        receipt = sessions.create_record(config, PROOFREADER, sessions.DEFAULT_LIMITS)
        assert sorted(reads) == expected
        assert json.loads(receipt.read_bytes())["sources"]["labels"]["path"] == str(
            labels
        )


def test_record_cannot_raise_checker_limits_or_change_pinned_code(
    inputs, monkeypatch, tmp_path
):
    assert _launch(inputs, monkeypatch)[0] == 0
    with pytest.raises(ValueError, match="max_source_bytes"):
        sessions.verify_record(
            inputs[2], PROOFREADER, sessions.DEFAULT_LIMITS | {"max_source_bytes": 1}
        )
    other = tmp_path / "other.py"
    other.write_text("# changed source")
    with pytest.raises(ValueError, match="pinned proofreader source differs"):
        sessions.verify_record(inputs[2], other, sessions.DEFAULT_LIMITS)


@pytest.mark.parametrize(
    "replacement",
    ['{"schema_version":1,"schema_version":1}', '{"schema_version":NaN}', "[]"],
)
def test_malformed_receipt_is_rejected(inputs, monkeypatch, replacement):
    assert _launch(inputs, monkeypatch)[0] == 0
    (inputs[2] / sessions.RECORD_NAME).write_text(replacement)
    with pytest.raises(ValueError):
        sessions.verify_record(inputs[2], PROOFREADER, sessions.DEFAULT_LIMITS)


def test_checker_cli_reports_missing_and_matching_records(inputs, monkeypatch, capsys):
    assert check.main(["--session", str(inputs[2])]) == 1
    assert "check failed" in capsys.readouterr().err
    assert _launch(inputs, monkeypatch)[0] == 0
    capsys.readouterr()
    assert check.main(["--session", str(inputs[2])]) == 0
    assert json.loads(capsys.readouterr().out)["input_record_matches"]


def test_recorded_session_still_cannot_resume_or_overwrite(inputs, monkeypatch):
    assert _launch(inputs, monkeypatch)[0] == 0
    before = _all_bytes(inputs[2])
    result, configs = _launch(inputs, monkeypatch)
    assert result == 1 and not configs and _all_bytes(inputs[2]) == before


def test_checker_help_without_scientific_or_gui_dependencies(tmp_path):
    result = subprocess.run(
        [sys.executable, "-S", str(Path(check.__file__).resolve()), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0 and "Read-only" in result.stdout


# --- the approved-export check on its own, without the pinned proofreader -------------------------------------------
# The tests above reach the export check through villa's pinned proofreader; these call it directly, on TIFF pairs
# written as the pinned writer writes them (uncompressed, one page per slice), against an in-memory CT.

EDGE = 8


class _CT:
    """In-memory CT test source with a defined fill value."""

    fill_value = 0

    def __init__(self, data, chunks=(8, 8, 8)):
        self.data, self.shape, self.dtype, self.chunks = (
            data,
            data.shape,
            data.dtype,
            chunks,
        )

    def get_chunk(self, z, y, x, dz, dy, dx):
        return self.data[z : z + dz, y : y + dy, x : x + dx]


def _ct():
    return _CT(np.random.default_rng(5).integers(0, 255, (16, 16, 16), dtype=np.uint8))


def _exports(root: Path, ct, coords=((0, 0, 0), (8, 8, 0)), statuses=None, label=None):
    """Approved TIFF pairs for `coords` and the progress log that lists them."""
    (root / "imagesTr").mkdir(parents=True, exist_ok=True)
    (root / "labelsTr").mkdir(exist_ok=True)
    log, approved = [], []
    for index, (z, y, x) in enumerate(coords):
        status = statuses[index] if statuses else "approved"
        entry = {"status": status, "coords": [z, y, x], "percentage": 50.0, "index": index,
                 "date_processed": "2026-11-17"}  # fmt: skip
        log.append(entry)
        if status != "approved":
            continue
        stem = f"z{z}_y{y}_x{x}"
        tifffile.imwrite(
            root / "imagesTr" / f"{stem}_0000.tif",
            ct.get_chunk(z, y, x, EDGE, EDGE, EDGE),
        )
        values = np.ones((EDGE,) * 3, np.uint8) if label is None else label
        tifffile.imwrite(root / "labelsTr" / f"{stem}.tif", values)
        approved.append({"volume_index": 0, "coords": [z, y, x], "percentage": 50.0, "index": index,
                         "date_processed": "2026-11-17", "image_filename": f"{stem}_0000.tif",
                         "label_filename": f"{stem}.tif", "patch_size": EDGE})  # fmt: skip
    return {
        "progress_log": log,
        "metadata": {"total_approved": len(approved)},
        "approved_patches": approved,
    }


def _verify(root, progress, ct, **budget):
    return sessions._verify_exports(
        root, progress, ct, {"patch_size": EDGE}, sessions.limits(**budget)
    )


def test_approved_pairs_equal_to_the_recorded_ct_are_verified_and_hashed(
    tmp_path, monkeypatch
):
    ct = _ct()
    progress = _exports(tmp_path, ct, coords=((0, 0, 0), (8, 8, 0), (8, 0, 8)),
                        statuses=["approved", "skipped", "approved"])  # fmt: skip
    entries_match = sessions._entries_match

    def check_export_inventory(entries, expected):
        assert set(expected) == {
            "imagesTr",
            "imagesTr/z0_y0_x0_0000.tif",
            "imagesTr/z8_y0_x8_0000.tif",
            "labelsTr",
            "labelsTr/z0_y0_x0.tif",
            "labelsTr/z8_y0_x8.tif",
        }
        return entries_match(entries, expected)

    monkeypatch.setattr(sessions, "_entries_match", check_export_inventory)
    report = _verify(tmp_path, progress, ct)
    assert report["pairs_verified"] == 2
    first = report["pairs"][0]
    assert (
        first["coords_zyx"] == [0, 0, 0]
        and first["image"]["path"] == "imagesTr/z0_y0_x0_0000.tif"
    )
    raw = (tmp_path / "labelsTr" / "z0_y0_x0.tif").read_bytes()
    assert first["label"] == {"path": "labelsTr/z0_y0_x0.tif", "bytes": len(raw),
                              "sha256": hashlib.sha256(raw).hexdigest()}  # fmt: skip


def test_ct_crop_is_compared_one_storage_chunk_at_a_time(tmp_path, monkeypatch):
    ct = _ct()
    coords = (5, 6, 7)
    progress = _exports(tmp_path, ct, coords=(coords,))
    requests, buffers = [], []
    get_chunk = ct.get_chunk

    def track_ct(*args):
        requests.append(args)
        assert all(buffer() is None for buffer in buffers)
        values = get_chunk(*args)
        buffers.append(ref(values))
        return values

    monkeypatch.setattr(ct, "get_chunk", track_ct)
    report = _verify(tmp_path, progress, ct)
    assert report["pairs_verified"] == 1
    assert report["pairs"][0]["coords_zyx"] == list(coords)
    assert requests == [
        (5, 6, 7, 3, 2, 1),
        (5, 6, 8, 3, 2, 7),
        (5, 8, 7, 3, 6, 1),
        (5, 8, 8, 3, 6, 7),
        (8, 6, 7, 5, 2, 1),
        (8, 6, 8, 5, 2, 7),
        (8, 8, 7, 5, 6, 1),
        (8, 8, 8, 5, 6, 7),
    ]
    assert all(buffer() is None for buffer in buffers)

    ct.data[12, 13, 14] ^= 1
    with pytest.raises(
        ValueError, match="approved image TIFF differs from recorded CT"
    ):
        _verify(tmp_path, progress, ct)


@pytest.mark.parametrize("coverage", [False, True])
def test_crop_traversal_plans_only_the_first_intersection_on_early_failure(
    tmp_path, monkeypatch, coverage
):
    shape, origin = (16, 16, 16), (5, 6, 7)
    ct = SimpleNamespace(
        shape=shape, chunks=(2, 2, 2), fill_value=None, sep=".", path=tmp_path
    )
    starts = sessions._crop_axis_chunk_starts
    visited = []

    def track_starts(*args):
        for start in starts(*args):
            visited.append(start)
            yield start

    monkeypatch.setattr(sessions, "_crop_axis_chunk_starts", track_starts)
    if coverage:
        with pytest.raises(ValueError, match=r"missing chunk 2\.3\.3"):
            sessions._check_approved_ct_coverage(ct, [{"coords": origin}], 8, ({}, ""))
    else:
        crop = np.zeros((8, 8, 8), dtype="u1")

        def different(selection):
            assert selection == (slice(5, 6), slice(6, 8), slice(7, 8))
            return np.ones((1, 2, 1), dtype=crop.dtype)

        assert not sessions._zarr_crop_matches(
            ct, crop, origin, different, match_dtype=True
        )
    assert visited == [4, 6, 6]


def test_no_approvals_and_no_export_folders_verify_nothing(tmp_path):
    progress = {
        "progress_log": [],
        "metadata": {"total_approved": 0},
        "approved_patches": [],
    }
    assert _verify(tmp_path, progress, _ct()) == {"pairs_verified": 0, "pairs": []}


@pytest.mark.parametrize(
    "change",
    ["one_voxel", "another_dtype"],
)
def test_an_image_that_is_not_the_recorded_ct_is_refused(tmp_path, change):
    ct = _ct()
    progress = _exports(tmp_path, ct, coords=((0, 0, 0),))
    image = ct.get_chunk(0, 0, 0, EDGE, EDGE, EDGE)
    image = image.astype(np.uint16) if change == "another_dtype" else image.copy()
    if change == "one_voxel":
        image[3, 3, 3] ^= 1
    tifffile.imwrite(tmp_path / "imagesTr" / "z0_y0_x0_0000.tif", image)
    with pytest.raises(ValueError, match="differs from recorded CT"):
        _verify(tmp_path, progress, ct)


@pytest.mark.parametrize(
    ("dtype", "last_label", "expected"),
    [
        (np.bool_, 1, []),
        (np.uint8, 255, []),
        (np.int8, 127, ["min"]),
        (np.uint16, 255, ["max"]),
        (np.int16, 255, ["min", "max"]),
    ],
)
def test_approved_labels_scan_only_bounds_the_dtype_can_exceed(
    tmp_path, monkeypatch, dtype, last_label, expected
):
    label = np.zeros((EDGE,) * 3, dtype)
    label[-1, -1, -1] = last_label
    ct = _ct()
    progress = _exports(tmp_path, ct, coords=((0, 0, 0),), label=label)
    capture = sessions._capture_tiff
    scans = []

    class CountedLabel(np.ndarray):
        def min(self, *args, **kwargs):
            scans.append("min")
            return super().min(*args, **kwargs)

        def max(self, *args, **kwargs):
            scans.append("max")
            return super().max(*args, **kwargs)

    def capture_label(path, edge, limit, role, **kwargs):
        values, identity = capture(path, edge, limit, role, **kwargs)
        if role == "label":
            assert values.dtype == np.dtype(dtype)
            values = values.view(CountedLabel)
        return values, identity

    monkeypatch.setattr(sessions, "_capture_tiff", capture_label)
    assert _verify(tmp_path, progress, ct)["pairs_verified"] == 1
    assert scans == expected


@pytest.mark.parametrize(
    ("dtype", "value"),
    [(np.int8, -1), (np.int16, -1), (np.int16, 256), (np.uint16, 256)],
)
def test_a_label_outside_0_to_255_is_refused(tmp_path, dtype, value):
    label = np.zeros((EDGE,) * 3, dtype)
    label[-1, -1, -1] = value
    ct = _ct()
    progress = _exports(tmp_path, ct, coords=((0, 0, 0),), label=label)
    with pytest.raises(ValueError, match="outside 0..255"):
        _verify(tmp_path, progress, ct)


def test_labels_at_0_and_255_are_in_range(tmp_path):
    label = np.zeros((EDGE,) * 3, np.int16)
    label[0, 0, 0] = 255
    assert (
        _verify(
            tmp_path, _exports(tmp_path, _ct(), coords=((0, 0, 0),), label=label), _ct()
        )["pairs_verified"]
        == 1
    )


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (
            lambda p: p["progress_log"].append(dict(p["progress_log"][0], index=9)),
            "duplicate approval",
        ),
        (lambda p: p["metadata"].update(total_approved=3), "differs from progress log"),
        (
            lambda p: p["metadata"].update(total_approved=True),
            "differs from progress log",
        ),
        (
            lambda p: p["approved_patches"][0].update(date_processed="2026-11-18"),
            "differs from progress log",
        ),
        (lambda p: p["approved_patches"].pop(), "differs from progress log"),
        (lambda p: p["approved_patches"].reverse(), "differs from progress log"),
        (
            lambda p: p["approved_patches"][0].update(volume_index=False),
            "differs from progress log",
        ),
        (
            lambda p: p["approved_patches"][0].update(percentage=50),
            "differs from progress log",
        ),
    ],
    ids=[
        "duplicate",
        "count",
        "count_not_int",
        "listed_field",
        "listed_missing",
        "listed_order",
        "boolean_instead_of_integer",
        "integer_instead_of_float",
    ],
)
def test_the_approved_list_must_be_the_one_the_log_implies(tmp_path, edit, message):
    ct = _ct()
    progress = _exports(tmp_path, ct)
    edit(progress)
    with pytest.raises(ValueError, match=message):
        _verify(tmp_path, progress, ct)


def test_approval_comparison_encodes_one_record_at_a_time_and_reuses_the_list(
    tmp_path, monkeypatch
):
    progress = _exports(tmp_path, _ct())

    def encode(record, **kwargs):
        assert isinstance(record, dict)
        return json.dumps(record, **kwargs)

    monkeypatch.setattr(sessions, "json", SimpleNamespace(dumps=encode))
    assert sessions._approved_exports(progress, EDGE) is progress["approved_patches"]


def test_duplicate_approval_is_reported_after_a_record_mismatch(tmp_path):
    ct = _ct()
    progress = _exports(tmp_path, ct)
    progress["approved_patches"][0]["percentage"] = 0.0
    progress["progress_log"].append(progress["progress_log"][0].copy())

    with pytest.raises(ValueError, match="duplicate approval"):
        _verify(tmp_path, progress, ct)


def test_an_approval_logged_without_a_date_is_listed_with_an_empty_one(tmp_path):
    ct = _ct()
    progress = _exports(tmp_path, ct, coords=((0, 0, 0),))
    del progress["progress_log"][0]["date_processed"]
    progress["approved_patches"][0]["date_processed"] = ""
    assert _verify(tmp_path, progress, ct)["pairs_verified"] == 1


@pytest.mark.parametrize(
    ("arrange", "message"),
    [
        (
            lambda r: (r / "imagesTr" / "stray.tif").write_bytes(b"x"),
            "unlisted proofreader export",
        ),
        (
            lambda r: (r / "labelsTr" / "z8_y8_x0.tif").unlink(),
            "missing approved TIFF in",
        ),
        (
            lambda r: __import__("shutil").rmtree(r / "labelsTr"),
            "missing approved TIFF directory",
        ),
        (
            lambda r: os.link(r / "imagesTr" / "z0_y0_x0_0000.tif", r / "hardlink"),
            "without hard links",
        ),
    ],
    ids=["unlisted", "missing_file", "missing_folder", "hard_link"],
)
def test_the_export_folders_hold_exactly_the_approved_files(tmp_path, arrange, message):
    ct = _ct()
    progress = _exports(tmp_path, ct)
    arrange(tmp_path)
    with pytest.raises(ValueError, match=message):
        _verify(tmp_path, progress, ct)


def test_a_linked_export_folder_or_file_is_refused(tmp_path):
    ct = _ct()
    progress = _exports(tmp_path / "real", ct)
    (tmp_path / "linked").mkdir()
    (tmp_path / "linked" / "imagesTr").symlink_to(tmp_path / "real" / "imagesTr")
    (tmp_path / "linked" / "labelsTr").mkdir()
    with pytest.raises(ValueError, match="must not be linked"):
        _verify(tmp_path / "linked", progress, ct)
    label = tmp_path / "real" / "labelsTr" / "z0_y0_x0.tif"
    moved = tmp_path / "elsewhere.tif"
    label.rename(moved)
    label.symlink_to(moved)
    with pytest.raises(ValueError, match="nonsymlink regular file"):
        _verify(tmp_path / "real", progress, ct)


def test_the_budgets_bound_files_bytes_entries_and_decoded_chunks(tmp_path):
    ct = _ct()
    progress = _exports(tmp_path, ct)
    size = (tmp_path / "imagesTr" / "z0_y0_x0_0000.tif").stat().st_size
    with pytest.raises(ValueError, match="exceeds max_file_bytes"):
        _verify(tmp_path, progress, ct, max_file_bytes=size - 1)
    total = sum(p.stat().st_size for p in tmp_path.rglob("*.tif"))
    with pytest.raises(ValueError, match="exceed max_source_bytes"):
        _verify(tmp_path, progress, ct, max_source_bytes=total - 1)
    with pytest.raises(ValueError, match="exceed max_entries"):
        _verify(
            tmp_path, progress, ct, max_entries=5
        )  # two pairs need 2 * 2 + 2 entries
    assert _verify(tmp_path, progress, ct, max_entries=6)["pairs_verified"] == 2
    with pytest.raises(ValueError, match="decoded CT patch or chunk"):
        _verify(
            tmp_path,
            progress,
            _CT(ct.data, chunks=(16, 16, 16)),
            max_file_bytes=16**3 - 1,
        )


@pytest.mark.parametrize(
    ("write", "message"),
    [
        (
            lambda p, a: tifffile.imwrite(p, a, compression="zlib"),
            "invalid or incomplete",
        ),
        (lambda p, a: tifffile.imwrite(p, a, tile=(16, 16)), "invalid or incomplete"),
        (lambda p, a: tifffile.imwrite(p, a[:-1]), "invalid image TIFF shape"),
        (
            lambda p, a: tifffile.imwrite(p, a.astype(np.complex64)),
            "invalid image TIFF shape or dtype",
        ),
    ],
    ids=["compressed", "tiled", "short", "complex"],
)
def test_an_image_tiff_the_pinned_writer_would_not_write_is_refused(
    tmp_path, write, message
):
    ct = _ct()
    progress = _exports(tmp_path, ct, coords=((0, 0, 0),))
    path = tmp_path / "imagesTr" / "z0_y0_x0_0000.tif"
    write(path, ct.get_chunk(0, 0, 0, EDGE, EDGE, EDGE))
    with pytest.raises(ValueError, match=message):
        _verify(tmp_path, progress, ct)


def test_a_float_label_is_refused_where_a_float_image_may_pass_the_type_check(tmp_path):
    ct = _ct()
    progress = _exports(
        tmp_path, ct, coords=((0, 0, 0),), label=np.ones((EDGE,) * 3, np.float32)
    )
    with pytest.raises(ValueError, match="invalid label TIFF shape or dtype"):
        _verify(tmp_path, progress, ct)


@pytest.mark.parametrize(
    ("cut", "message"),
    [
        ("structure", "unreadable proofreader TIFF"),
        ("strip", "incomplete proofreader TIFF"),
    ],
)
def test_a_cut_short_tiff_is_refused_with_its_reason(tmp_path, cut, message):
    # cut through the last page's structure, tifffile cannot parse the file at all; cut through the last strip, the
    # last page is lost and the patch is short
    ct = _ct()
    progress = _exports(tmp_path, ct, coords=((0, 0, 0),))
    path = tmp_path / "labelsTr" / "z0_y0_x0.tif"
    raw = path.read_bytes()
    if cut == "structure":
        path.write_bytes(raw[: len(raw) - 40])
    else:
        with tifffile.TiffFile(path) as tiff:
            end = tiff.pages[-1].dataoffsets[-1] + tiff.pages[-1].databytecounts[-1]
        path.write_bytes(raw[: end - 1])
    with pytest.raises(ValueError, match=message):
        _verify(tmp_path, progress, ct)


@pytest.mark.parametrize(
    ("add_stray", "message"),
    [(False, "changed during verification"), (True, "unlisted proofreader export")],
)
def test_an_export_changed_while_it_is_read_is_refused(
    tmp_path, monkeypatch, add_stray, message
):
    ct = _ct()
    progress = _exports(tmp_path, ct, coords=((0, 0, 0),))
    capture = sessions._capture_tiff

    def capture_then_change(path, edge, limit, role, **kwargs):
        result = capture(path, edge, limit, role, **kwargs)
        os.utime(path, ns=(1, 1))  # same bytes, a new modification time
        if add_stray and role == "label":
            (path.parent / "stray.tif").write_bytes(b"unlisted")
        return result

    monkeypatch.setattr(sessions, "_capture_tiff", capture_then_change)
    with pytest.raises(ValueError, match=message):
        _verify(tmp_path, progress, ct)


@pytest.mark.parametrize(
    ("edge", "dtype", "mapped"), [(8, "u2", False), (176, ">u2", True)]
)
def test_tiff_samples_and_digest_share_a_bounded_snapshot(
    tmp_path, monkeypatch, edge, dtype, mapped
):
    path = tmp_path / "crop.tif"
    expected = np.arange(edge**3, dtype=dtype).reshape((edge,) * 3)
    tifffile.imwrite(path, expected, photometric="minisblack")
    raw = path.read_bytes()
    fingerprint = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    open_tiff = tifffile.TiffFile
    streams = []

    def open_snapshot(stream, **kwargs):
        streams.append(stream)
        path.write_bytes(b"changed after capture")
        return open_tiff(stream, **kwargs)

    monkeypatch.setattr(tifffile, "TiffFile", open_snapshot)
    values, record = sessions._capture_tiff(
        path, edge, sessions.DEFAULT_LIMITS["max_file_bytes"], "image"
    )

    assert record == fingerprint
    assert len(streams) == 1
    assert isinstance(streams[0], BytesIO) == (len(raw) <= 8 * 1024**2)
    assert streams[0].closed
    assert isinstance(values, np.memmap) == mapped
    if mapped:
        assert not values.flags.writeable
    np.testing.assert_array_equal(values, expected)


@pytest.mark.parametrize("packed", [False, True])
@pytest.mark.parametrize("layout", ["valid", "wrong_sizes", "extra_strip"])
def test_tiff_strip_sizes_follow_rows_per_strip(tmp_path, packed, layout):
    path = tmp_path / "crop.tif"
    edge = 9
    expected = np.arange(edge**3, dtype=np.uint16).reshape((edge,) * 3)
    if packed:
        expected = expected % 3 == 0
    tifffile.imwrite(path, expected, photometric="minisblack", rowsperstrip=4)
    limit = sessions.DEFAULT_LIMITS["max_file_bytes"]
    if layout != "valid":
        with tifffile.TiffFile(path, mode="r+") as tiff:
            page = tiff.pages[0]
            counts, offsets = page.databytecounts, page.dataoffsets
            if layout == "wrong_sizes":
                # Keep the payload contiguous and its byte count unchanged.
                first, second, last = counts
                start, middle, end = offsets
                counts = (first - 1, second + 1, last)
                offsets = (start, middle - 1, end)
            else:
                # tifffile trims extras from its parsed tables.
                counts = (*counts, counts[-1])
                offsets = (*offsets, offsets[-1])
            page.tags["StripByteCounts"].overwrite(counts)
            page.tags["StripOffsets"].overwrite(offsets)
        with pytest.raises(
            ValueError, match="invalid or incomplete proofreader TIFF data"
        ):
            sessions._capture_tiff(path, edge, limit, "image")
    else:
        decoded, _ = sessions._capture_tiff(path, edge, limit, "image")
        np.testing.assert_array_equal(decoded, expected)


@pytest.mark.parametrize("packed", [False, True])
@pytest.mark.parametrize("page_index", [0, -1])
def test_tiff_refuses_a_multivalued_rows_per_strip_tag(
    tmp_path, monkeypatch, packed, page_index
):
    path = tmp_path / "crop.tif"
    expected = np.arange(EDGE**3, dtype=np.uint16).reshape((EDGE,) * 3)
    if packed:
        expected = expected % 3 == 0
    tifffile.imwrite(path, expected, photometric="minisblack")
    with tifffile.TiffFile(path, mode="r+") as tiff:
        tiff.pages[page_index].tags["RowsPerStrip"].overwrite((EDGE, EDGE))
    with tifffile.TiffFile(path) as tiff:
        assert tiff.pages[page_index].tags["RowsPerStrip"].count == 2
        assert tiff.pages[page_index].rowsperstrip == EDGE
        np.testing.assert_array_equal(tiff.asarray(), expected)

    def unexpected_decode(*args, **kwargs):
        pytest.fail("malformed RowsPerStrip reached TIFF decode")

    monkeypatch.setattr(tifffile.TiffPageSeries, "asarray", unexpected_decode)
    with pytest.raises(ValueError, match="invalid or incomplete proofreader TIFF data"):
        sessions._capture_tiff(
            path, EDGE, sessions.DEFAULT_LIMITS["max_file_bytes"], "label"
        )


@pytest.mark.parametrize("packed", [False, True])
@pytest.mark.parametrize("storage", ["small", "mapped", "unavailable"])
def test_nonmappable_tiff_decodes_with_bounded_heap_storage(
    tmp_path, monkeypatch, packed, storage
):
    from vesuvius_autoresearch.core import file_capture

    path = tmp_path / "crop.tif"
    edge = EDGE if storage == "small" else 208
    values = np.arange(edge**3, dtype=np.uint16).reshape((edge,) * 3)
    if packed:
        values = values % 3 == 0
        tifffile.imwrite(path, values, photometric="minisblack")
    else:
        with tifffile.TiffWriter(path, byteorder=">") as writer:
            for plane in values:
                writer.write(plane, photometric="minisblack", metadata=None)
    if storage == "small":
        monkeypatch.setattr(file_capture, "_CAPTURE_MEMORY_LIMIT", 1)
    elif storage == "unavailable" and hasattr(os, "posix_fallocate"):

        def no_disk_blocks(*args):
            raise OSError("cannot reserve decoded TIFF storage")

        monkeypatch.setattr(os, "posix_fallocate", no_disk_blocks)
    decoded, identity = sessions._capture_tiff(
        path, edge, sessions.DEFAULT_LIMITS["max_file_bytes"], "label"
    )

    mapped = storage == "mapped" and hasattr(os, "posix_fallocate")
    assert isinstance(decoded, np.memmap) == mapped
    if mapped:
        assert not decoded.flags.writeable
    np.testing.assert_array_equal(decoded, values)
    assert identity == {
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def test_an_approved_count_of_true_is_not_the_number_one(tmp_path):
    ct = _ct()
    progress = _exports(tmp_path, ct, coords=((0, 0, 0),))
    progress["metadata"]["total_approved"] = (
        True  # equal to 1, but not an integer count
    )
    with pytest.raises(ValueError, match="differs from progress log"):
        _verify(tmp_path, progress, ct)


def test_a_tiled_page_is_refused_even_when_one_tile_is_the_whole_page(tmp_path):
    # 16-pixel tiles on a 16-pixel patch: the tile's bytes match an untiled page's, so only the tiling tells
    edge = 16
    ct = _CT(
        np.random.default_rng(6).integers(0, 255, (16, 16, 16), dtype=np.uint8),
        chunks=(16, 16, 16),
    )
    (tmp_path / "imagesTr").mkdir()
    (tmp_path / "labelsTr").mkdir()
    tifffile.imwrite(
        tmp_path / "imagesTr" / "z0_y0_x0_0000.tif", ct.data, tile=(16, 16)
    )
    tifffile.imwrite(
        tmp_path / "labelsTr" / "z0_y0_x0.tif", np.ones((edge,) * 3, np.uint8)
    )
    entry = {
        "status": "approved",
        "coords": [0, 0, 0],
        "percentage": 50.0,
        "index": 0,
        "date_processed": "d",
    }
    listed = {"volume_index": 0, "coords": [0, 0, 0], "percentage": 50.0, "index": 0, "date_processed": "d",
              "image_filename": "z0_y0_x0_0000.tif", "label_filename": "z0_y0_x0.tif", "patch_size": edge}  # fmt: skip
    progress = {
        "progress_log": [entry],
        "metadata": {"total_approved": 1},
        "approved_patches": [listed],
    }
    with pytest.raises(ValueError, match="invalid or incomplete proofreader TIFF data"):
        sessions._verify_exports(
            tmp_path, progress, ct, {"patch_size": edge}, sessions.limits()
        )


# --- the edited-label Zarr check without Villa: _verify_exports directly, and verify_record on a session written here
# with a stand-in proofreader file. The tests above that run the pinned writer need Villa's source.


def _edited_store(
    root, ct, crops=((0, 0, 0), (8, 8, 0)), value=1, chunk_shape=(8, 8, 8), **header
):
    """An edited-label Zarr holding `value` in each approved crop, then `header` written into its .zarray."""
    path = root / "edited_labels.zarr"
    array = zarr.open_array(
        str(path),
        mode="w",
        shape=ct.shape,
        chunks=chunk_shape,
        dtype="u1",
        fill_value=0,
    )
    for z, y, x in crops:
        array[z : z + EDGE, y : y + EDGE, x : x + EDGE] = value
    if header:
        meta = json.loads((path / ".zarray").read_text())
        for key, new in header.items():
            if new is None:
                del meta[key]
            else:
                meta[key] = new
        (path / ".zarray").write_text(json.dumps(meta))
    return path


def _verify_edited(root, progress, ct, path, **budget):
    return sessions._verify_exports(
        root,
        progress,
        ct,
        {"patch_size": EDGE},
        sessions.limits(**budget),
        edited_label_path=path,
    )


def test_approved_labels_equal_to_the_edited_zarr_crops_are_reported(
    tmp_path, monkeypatch
):
    ct = _ct()
    progress = _exports(tmp_path, ct)
    monkeypatch.setattr(
        sessions,
        "sorted",
        lambda *args, **kwargs: pytest.fail(
            "edited-label preflight sorted source paths"
        ),
        raising=False,
    )
    report = _verify_edited(tmp_path, progress, ct, _edited_store(tmp_path, ct))
    assert report["pairs_verified"] == 2
    assert report["edited_labels"] == {
        "path": "edited_labels.zarr", "shape_zyx": [16, 16, 16], "dtype": "uint8", "approved_crops_verified": 2,
    }  # fmt: skip


def test_edited_crop_is_compared_one_storage_chunk_at_a_time(tmp_path, monkeypatch):
    ct = _CT(_ct().data, chunks=(16, 16, 16))
    coords = (5, 6, 7)
    label = (np.arange(EDGE**3, dtype=np.uint16) % 256).reshape((EDGE,) * 3)
    progress = _exports(tmp_path, ct, coords=(coords,), label=label)
    edited = _edited_store(tmp_path, ct, crops=(coords,), value=label)
    requests, buffers = [], []
    getitem = zarr.Array.__getitem__

    def track_read(array, selection):
        assert all(buffer() is None for buffer in buffers)
        requests.append(tuple((axis.start, axis.stop) for axis in selection))
        result = getitem(array, selection)
        buffers.append(ref(result))
        return result

    monkeypatch.setattr(zarr.Array, "__getitem__", track_read)
    report = _verify_edited(tmp_path, progress, ct, edited)
    assert report["edited_labels"]["approved_crops_verified"] == 1
    assert requests == [
        ((5, 8), (6, 8), (7, 8)),
        ((5, 8), (6, 8), (8, 15)),
        ((5, 8), (8, 14), (7, 8)),
        ((5, 8), (8, 14), (8, 15)),
        ((8, 13), (6, 8), (7, 8)),
        ((8, 13), (6, 8), (8, 15)),
        ((8, 13), (8, 14), (7, 8)),
        ((8, 13), (8, 14), (8, 15)),
    ]
    assert all(buffer() is None for buffer in buffers)

    zarr.open_array(str(edited), mode="r+")[12, 13, 14] = int(label[-1, -1, -1]) ^ 1
    with pytest.raises(
        ValueError, match="approved label TIFF differs from edited-label"
    ):
        _verify_edited(tmp_path, progress, ct, edited)


@pytest.mark.parametrize("compare_edited", [False, True])
def test_approved_crops_are_released_before_the_next_tiff_decode(
    tmp_path, monkeypatch, compare_edited
):
    ct = _ct()
    progress = _exports(tmp_path, ct)
    edited = _edited_store(tmp_path, ct) if compare_edited else None
    capture = sessions._capture_tiff
    get_chunk = ct.get_chunk
    crops = []

    def track_tiff(*args, **kwargs):
        assert all(crop() is None for crop in crops), "previous crop still live"
        values, identity = capture(*args, **kwargs)
        crops.append(ref(values))
        return values, identity

    def track_ct(*args):
        values = get_chunk(*args)
        crops.append(ref(values))
        return values

    monkeypatch.setattr(sessions, "_capture_tiff", track_tiff)
    monkeypatch.setattr(ct, "get_chunk", track_ct)
    report = sessions._verify_exports(
        tmp_path,
        progress,
        ct,
        {"patch_size": EDGE},
        sessions.limits(),
        edited_label_path=edited,
    )

    assert report["pairs_verified"] == 2
    assert len(crops) == 6 and all(crop() is None for crop in crops)


def test_approved_image_and_label_comparisons_use_bounded_blocks(tmp_path, monkeypatch):
    chunk_shape = (4, 4, 4)
    ct = _CT(np.arange(16**3, dtype=">u2").reshape((16,) * 3), chunks=chunk_shape)
    coords = ((0, 0, 0),)
    progress = _exports(
        tmp_path, ct, coords=coords, label=np.ones((EDGE,) * 3, dtype=np.int16)
    )
    edited = _edited_store(tmp_path, ct, crops=coords, chunk_shape=chunk_shape)
    block_limit = 32
    monkeypatch.setattr(
        sessions, "_CROP_COMPARE_BLOCK_VOXELS", block_limit, raising=False
    )
    equal = np.equal
    sizes, buffers = [], []

    def track_comparison(left, right, *args, **kwargs):
        out = kwargs.get("out")
        if out is not None:
            sizes.append(left.size)
            assert left.size <= block_limit
            buffers.append(out.base)
        return equal(left, right, *args, **kwargs)

    monkeypatch.setattr(np, "equal", track_comparison)
    assert _verify_edited(tmp_path, progress, ct, edited)["pairs_verified"] == 1
    assert sum(sizes) == 2 * EDGE**3
    assert len({id(buffer) for buffer in buffers}) == 2
    assert all(buffer is not None and buffer.size == block_limit for buffer in buffers)

    zarr.open_array(str(edited), mode="r+")[EDGE - 1, EDGE - 1, EDGE - 1] = 2
    with pytest.raises(
        ValueError, match="approved label TIFF differs from edited-label"
    ):
        _verify_edited(tmp_path, progress, ct, edited)


def test_invalid_edited_separator_cannot_hide_stored_labels(tmp_path):
    ct = _ct()
    progress = _exports(tmp_path, ct, label=np.zeros((EDGE,) * 3, dtype=np.uint8))
    path = _edited_store(tmp_path, ct, value=42, dimension_separator="_")
    with pytest.raises(ValueError, match="invalid Zarr chunk separator") as error:
        _verify_edited(tmp_path, progress, ct, path)
    assert str(path) in str(error.value)


@pytest.mark.parametrize(
    ("crops", "flip", "where"),
    [
        (
            ((0, 0, 0), (8, 8, 0)),
            (15, 15, 7),
            "[8, 8, 0]",
        ),  # one voxel of the second crop differs
        (
            ((0, 0, 0), (0, 8, 8)),
            None,
            "[8, 8, 0]",
        ),  # the store holds the crop at Z and X swapped
    ],
)
def test_an_approved_label_that_differs_from_the_edited_zarr_at_its_logged_coordinates_is_refused(
    tmp_path, crops, flip, where
):
    ct = _ct()
    progress = _exports(tmp_path, ct)
    path = _edited_store(tmp_path, ct, crops=crops)
    if flip:
        zarr.open_array(str(path), mode="r+")[flip] = 2
    with pytest.raises(ValueError) as refused:
        _verify_edited(tmp_path, progress, ct, path)
    assert (
        str(refused.value)
        == f"approved label TIFF differs from edited-label Zarr at {where}"
    )


@pytest.mark.parametrize(
    ("arrange", "budget", "message"),
    [
        ("missing", {}, "missing edited-label Zarr"),
        ("linked", {}, "edited-label Zarr must be a nonsymlink directory"),
        ("group", {}, "edited-label Zarr must be a bare Zarr v2 array"),
        ("no_chunks", {}, "invalid edited-label Zarr metadata"),
        ("shape", {}, "must match the CT shape"),
        ("dtype", {}, "with uint8 labels"),
        ("fill_value", {}, "and zero fill"),
        ("chunk_rank", {}, "invalid edited-label Zarr chunk geometry"),
        ("zero_chunk", {}, "invalid edited-label Zarr chunk geometry"),
        (
            "big_chunks",
            {"max_file_bytes": 16**3 - 1},
            "decoded edited-label Zarr chunk exceeds max_file_bytes",
        ),
        (
            "many_files",
            {"max_entries": 6},
            "proofreader source exceeds max_entries",
        ),  # the exports need just 6
    ],
)
def test_an_edited_zarr_that_is_not_a_bounded_bare_uint8_array_of_the_ct_shape_is_refused_before_any_crop(
    tmp_path, monkeypatch, arrange, budget, message
):
    ct = _ct()
    progress = _exports(tmp_path, ct)
    path = tmp_path / "edited_labels.zarr"
    if arrange == "linked":
        _edited_store(tmp_path / "elsewhere", ct)
        path.symlink_to(
            tmp_path / "elsewhere" / "edited_labels.zarr", target_is_directory=True
        )
    elif arrange == "group":
        zarr.open_group(str(path), mode="w").create_dataset(
            "0", shape=ct.shape, chunks=(8, 8, 8), dtype="u1"
        )
    elif arrange != "missing":
        header = {"no_chunks": {"chunks": None}, "shape": {"shape": [16, 16, 17]}, "dtype": {"dtype": "<u2"},
                  "fill_value": {"fill_value": 1}, "chunk_rank": {"chunks": [8, 8]},
                  "zero_chunk": {"chunks": [0, 8, 8]}}.get(arrange, {})  # fmt: skip
        every = [
            (z, y, x) for z in (0, 8) for y in (0, 8) for x in (0, 8)
        ]  # a chunk file for each crop
        _edited_store(tmp_path, ct, crops=every if arrange == "many_files" else ((0, 0, 0), (8, 8, 0)),
                      chunk_shape=(16, 16, 16) if arrange == "big_chunks" else (8, 8, 8), **header)  # fmt: skip
    monkeypatch.setattr(
        sessions, "_capture_tiff", lambda *a: pytest.fail("a crop was read")
    )
    with pytest.raises(ValueError, match=message):
        _verify_edited(tmp_path, progress, ct, path, **budget)


def test_an_edited_chunk_exactly_at_the_file_limit_is_read(tmp_path):
    ct = _ct()
    progress = _exports(tmp_path, ct)
    path = _edited_store(tmp_path, ct, chunk_shape=(16, 16, 16))
    assert (
        _verify_edited(tmp_path, progress, ct, path, max_file_bytes=16**3)[
            "pairs_verified"
        ]
        == 2
    )


def test_oversized_edited_chunk_is_refused_before_inventory(tmp_path, monkeypatch):
    ct = _ct()
    path = _edited_store(tmp_path, ct, crops=(), chunk_shape=(32, 32, 32))

    def unexpected_walk(*args, **kwargs):
        pytest.fail("oversized decoded chunk reached the inventory walk")

    monkeypatch.setattr(sessions, "_source_entries", unexpected_walk)
    with pytest.raises(ValueError, match="decoded edited-label Zarr chunk exceeds"):
        sessions._open_edited_labels(
            path, ct.shape, sessions.limits(max_file_bytes=32**3 - 1)
        )


@pytest.mark.parametrize("limit", ["max_file_bytes", "max_source_bytes"])
def test_edited_metadata_byte_limit_applies_before_open(tmp_path, monkeypatch, limit):
    ct = _ct()
    path = _edited_store(tmp_path, ct, crops=())
    budget = sessions.limits(**{limit: (path / ".zarray").stat().st_size - 1})

    def unexpected_open(*args, **kwargs):
        pytest.fail("over-budget metadata reached the Zarr opener")

    monkeypatch.setattr(zarr, "open_array", unexpected_open)
    with pytest.raises(ValueError, match=f"proofreader source exceeds {limit}"):
        sessions._open_edited_labels(path, ct.shape, budget)


def test_edited_metadata_changed_during_inventory_is_refused(tmp_path, monkeypatch):
    ct = _ct()
    path = _edited_store(tmp_path, ct, crops=())
    entries = sessions._source_entries

    def change_before_walk(root, budget):
        metadata = root / ".zarray"
        metadata.write_bytes(metadata.read_bytes() + b" ")
        yield from entries(root, budget)

    monkeypatch.setattr(sessions, "_source_entries", change_before_walk)
    with pytest.raises(ValueError, match="edited-label Zarr changed during preflight"):
        sessions._open_edited_labels(path, ct.shape, sessions.DEFAULT_LIMITS)


def test_a_log_with_no_approvals_still_needs_a_compatible_edited_zarr(tmp_path):
    ct = _ct()
    progress = {
        "progress_log": [],
        "metadata": {"total_approved": 0},
        "approved_patches": [],
    }
    with pytest.raises(ValueError, match="missing edited-label Zarr"):
        _verify_edited(tmp_path, progress, ct, tmp_path / "edited_labels.zarr")
    path = _edited_store(tmp_path, ct, crops=())
    assert (
        _verify_edited(tmp_path, progress, ct, path)["edited_labels"][
            "approved_crops_verified"
        ]
        == 0
    )


@pytest.mark.parametrize("order", ["A", "c", 1, None])
def test_empty_approval_log_refuses_an_invalid_edited_memory_order(tmp_path, order):
    ct = _ct()
    progress = {
        "progress_log": [],
        "metadata": {"total_approved": 0},
        "approved_patches": [],
    }
    path = _edited_store(tmp_path, ct, crops=())
    metadata = path / ".zarray"
    header = json.loads(metadata.read_text())
    header["order"] = order
    metadata.write_text(json.dumps(header))

    with pytest.raises(ValueError, match="invalid Zarr memory order") as refused:
        _verify_edited(tmp_path, progress, ct, path)
    assert str(path) in str(refused.value)


def test_fortran_order_edited_labels_match_an_approved_tiff(tmp_path):
    ct = _ct()
    origin = (5, 6, 7)
    labels = np.arange(EDGE**3, dtype=np.uint16).reshape((EDGE,) * 3) % 255
    progress = _exports(tmp_path, ct, coords=(origin,), label=labels)
    path = tmp_path / "edited_labels.zarr"
    edited = zarr.open_array(
        str(path), mode="w", shape=ct.shape, chunks=(8, 8, 8), dtype="u1", order="F"
    )
    edited[5:13, 6:14, 7:15] = labels

    assert _verify_edited(tmp_path, progress, ct, path)["pairs_verified"] == 1


def test_an_edited_zarr_that_changes_while_its_crops_are_read_is_refused(
    tmp_path, monkeypatch
):
    ct = _ct()
    progress = _exports(tmp_path, ct)
    path = _edited_store(tmp_path, ct)
    capture = sessions._capture_tiff

    def capture_then_edit(file, edge, limit, role, **kwargs):
        result = capture(file, edge, limit, role, **kwargs)
        if role == "label":
            (path / ".zattrs").write_text('{"edited": true}')
        return result

    monkeypatch.setattr(sessions, "_capture_tiff", capture_then_edit)
    with pytest.raises(
        ValueError, match="edited-label Zarr changed during export verification"
    ):
        _verify_edited(tmp_path, progress, ct, path)


def _session_without_villa(tmp_path, *, ct_separator=".", ct_fill=0, ct_group=False):
    """A receipt bound to a stand-in proofreader file, one approved pair at (0, 8, 0) and the edited store."""
    ct, labels = tmp_path / "ct.zarr", tmp_path / "labels.zarr"
    ct_array = ct / "0" if ct_group else ct
    if ct_group:
        zarr.open_group(str(ct), mode="w").create_dataset(
            "1",
            shape=(8, 16, 16),
            chunks=(4, 8, 8),
            dtype="u2",
            dimension_separator=ct_separator,
        )[:] = 99
    for path, dtype, value in ((ct_array, "u2", 7), (labels, "u1", 1)):
        zarr.open(
            str(path),
            mode="w",
            shape=(8, 16, 16),
            chunks=(4, 8, 8),
            dtype=dtype,
            dimension_separator=ct_separator if path == ct_array else ".",
            fill_value=ct_fill if path == ct_array else 0,
        )[:] = value
    proofreader = tmp_path / "pinned_proofreader.txt"
    proofreader.write_text("a stand-in for the pinned source")
    root = (tmp_path / "session").resolve()
    root.mkdir()
    config = sessions.recorded_config(ct, labels, root, EDGE)
    sessions.create_record(config, proofreader, sessions.DEFAULT_LIMITS)
    (root / "imagesTr").mkdir()
    (root / "labelsTr").mkdir()
    tifffile.imwrite(
        root / "imagesTr" / "z0_y8_x0_0000.tif", np.full((EDGE,) * 3, 7, np.uint16)
    )
    tifffile.imwrite(
        root / "labelsTr" / "z0_y8_x0.tif", np.full((EDGE,) * 3, 42, np.uint8)
    )
    edited = zarr.open_array(
        config["output_label_zarr"],
        mode="w",
        shape=(8, 16, 16),
        chunks=(8, 8, 8),
        dtype="u1",
    )
    edited[0:8, 8:16, 0:8] = 42
    entry = {
        "index": 2,
        "coords": [0, 8, 0],
        "percentage": 100.0,
        "status": "approved",
        "date_processed": "d",
    }
    selected = config["volumes"]["Autoresearch_Prediction"]
    progress = {
        "metadata": {"patch_size": EDGE, "volume_selection": "Autoresearch_Prediction",
                     "image_zarr": selected["volume_path"], "label_zarr": selected["label_path"],
                     "volume_shape": [8, 16, 16], "coordinate_system": "highest_resolution",
                     "dataset_out_path": str(root), "images_out_dir": str(root / "imagesTr"),
                     "labels_out_dir": str(root / "labelsTr"), "total_approved": 1},
        "progress_log": [entry],
        "approved_patches": [{"volume_index": 0, "coords": [0, 8, 0], "percentage": 100.0, "index": 2,
                              "date_processed": "d", "image_filename": "z0_y8_x0_0000.tif",
                              "label_filename": "z0_y8_x0.tif", "patch_size": EDGE}],
    }  # fmt: skip
    (root / "progress.json").write_text(json.dumps(progress))
    return root, proofreader, labels


@pytest.mark.parametrize("check_edited_labels", [False, True])
@pytest.mark.parametrize("missing_in_crop", [False, True])
@pytest.mark.parametrize("separator", [".", "/"])
@pytest.mark.parametrize("ct_group", [False, True])
def test_historical_export_requires_defined_ct_for_approved_crop(
    tmp_path, monkeypatch, check_edited_labels, missing_in_crop, separator, ct_group
):
    root, proofreader, _ = _session_without_villa(
        tmp_path, ct_separator=separator, ct_group=ct_group
    )
    receipt_path = root / sessions.RECORD_NAME
    receipt = json.loads(receipt_path.read_bytes())
    ct_source = Path(receipt["sources"]["ct"]["path"])
    ct = ct_source / "0" if ct_group else ct_source
    metadata_path = ct / ".zarray"
    metadata = json.loads(metadata_path.read_bytes())
    metadata["fill_value"] = None
    metadata_path.write_text(json.dumps(metadata))
    key = separator.join(("1", "1", "0" if missing_in_crop else "1"))
    (ct / key).unlink()
    if separator == "/":
        # A directory at the expected leaf must not count as a stored chunk.
        (ct / key).mkdir()
    # Match the bytes an older launcher could have recorded.
    receipt["sources"]["ct"] = sessions.fingerprint_source(
        ct_source, sessions.DEFAULT_LIMITS
    )
    receipt_path.write_text(json.dumps(receipt))
    assert sessions.verify_record(root, proofreader, sessions.DEFAULT_LIMITS)[
        "input_record_matches"
    ]

    get_selection = zarr.Array._get_selection
    capture_tiff = sessions._capture_tiff
    check_coverage = sessions._check_approved_ct_coverage
    is_file = Path.is_file
    ct_reads, tiff_reads = [], []
    probes = []

    def track_file(path):
        probes.append(path)
        return is_file(path)

    def track_coverage(*args, **kwargs):
        with monkeypatch.context() as patch:
            patch.setattr(Path, "is_file", track_file)
            return check_coverage(*args, **kwargs)

    def read_into_seeded_buffer(array, indexer, out=None, fields=None):
        if out is None and array.store.path == str(ct):
            ct_reads.append(indexer.shape)
            out = np.full(indexer.shape, 7, dtype=array.dtype)
        return get_selection(array, indexer, out=out, fields=fields)

    def track_tiff(path, *args, **kwargs):
        tiff_reads.append(path.name)
        return capture_tiff(path, *args, **kwargs)

    monkeypatch.setattr(zarr.Array, "_get_selection", read_into_seeded_buffer)
    monkeypatch.setattr(sessions, "_capture_tiff", track_tiff)
    monkeypatch.setattr(sessions, "_check_approved_ct_coverage", track_coverage)
    options = {
        "verify_approved_patches": not check_edited_labels,
        "verify_edited_labels": check_edited_labels,
    }
    if missing_in_crop:
        with pytest.raises(
            ValueError, match="undefined fill_value.*missing chunk"
        ) as raised:
            sessions.verify_record(
                root, proofreader, sessions.DEFAULT_LIMITS, **options
            )
        assert f"missing chunk {key}:" in str(raised.value)
        assert (tiff_reads, ct_reads) == ([], [])
    else:
        report = sessions.verify_record(
            root, proofreader, sessions.DEFAULT_LIMITS, **options
        )
        assert report["progress"]["approved_exports"]["pairs_verified"] == 1
    assert probes == []


@pytest.mark.parametrize("check_edited_labels", [False, True])
def test_export_refuses_image_dtype_mismatch_before_strip_validation(
    tmp_path, monkeypatch, check_edited_labels
):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    root, proofreader, _ = _session_without_villa(tmp_path)
    image = root / "imagesTr" / "z0_y8_x0_0000.tif"
    tifffile.imwrite(
        image, np.full((EDGE,) * 3, 7, dtype="u1"), photometric="minisblack"
    )
    asarray = tifffile.TiffPageSeries.asarray
    get_chunk = FastLocalVolume.get_chunk
    check_strips = sessions._has_complete_tiff_strips
    strip_checks, tiff_reads, ct_reads = [], [], []

    def inspect_strips(page, size):
        strip_checks.append(page.index)
        return check_strips(page, size)

    def read_tiff(series, *args, **kwargs):
        tiff_reads.append(series.dtype)
        return asarray(series, *args, **kwargs)

    def read_ct(volume, *args):
        ct_reads.append(volume.path)
        return get_chunk(volume, *args)

    monkeypatch.setattr(tifffile.TiffPageSeries, "asarray", read_tiff)
    monkeypatch.setattr(FastLocalVolume, "get_chunk", read_ct)
    monkeypatch.setattr(sessions, "_has_complete_tiff_strips", inspect_strips)
    with pytest.raises(ValueError, match="differs from recorded CT"):
        sessions.verify_record(
            root,
            proofreader,
            sessions.DEFAULT_LIMITS,
            verify_approved_patches=not check_edited_labels,
            verify_edited_labels=check_edited_labels,
        )
    assert (strip_checks, tiff_reads, ct_reads) == ([], [], [])


@pytest.mark.parametrize("check_edited_labels", [False, True])
@pytest.mark.parametrize("separator", [".", "/"])
@pytest.mark.parametrize("ct_group", [False, True])
def test_export_refuses_ct_chunk_removed_during_fetch(
    tmp_path, monkeypatch, check_edited_labels, separator, ct_group
):
    root, proofreader, _ = _session_without_villa(
        tmp_path, ct_separator=separator, ct_fill=None, ct_group=ct_group
    )
    ct = tmp_path / "ct.zarr" / "0" if ct_group else tmp_path / "ct.zarr"
    key = separator.join(("1", "1", "0"))
    missing = ct / key
    get_selection = zarr.Array._get_selection
    capture_tiff = sessions._capture_tiff
    ct_reads, tiff_reads = [], []

    def remove_at_fetch(array, indexer, out=None, fields=None):
        if array.store.path == str(ct):
            ct_reads.append(indexer.shape)
            if len(ct_reads) == 2:
                missing.unlink()
                # An undefined missing chunk otherwise leaves these values in place.
                out = np.full(indexer.shape, 7, dtype=array.dtype)
        return get_selection(array, indexer, out=out, fields=fields)

    def track_tiff(path, edge, limit, role, **kwargs):
        tiff_reads.append(role)
        return capture_tiff(path, edge, limit, role, **kwargs)

    monkeypatch.setattr(zarr.Array, "_get_selection", remove_at_fetch)
    monkeypatch.setattr(sessions, "_capture_tiff", track_tiff)
    with pytest.raises(
        ValueError, match="undefined fill_value.*missing chunk"
    ) as raised:
        sessions.verify_record(
            root,
            proofreader,
            sessions.DEFAULT_LIMITS,
            verify_approved_patches=not check_edited_labels,
            verify_edited_labels=check_edited_labels,
        )
    assert f"missing chunk {key}" in str(raised.value)
    assert not missing.exists()
    assert ct_reads == [(4, 8, 8), (4, 8, 8)]
    assert tiff_reads == ["image"]


@pytest.mark.parametrize("peak_rss", [12 * 1024**2, None])
def test_checker_profiles_resources_without_changing_the_report(
    tmp_path, monkeypatch, capsys, peak_rss
):
    from vesuvius_autoresearch.core import regional_memory

    root, proofreader, _ = _session_without_villa(tmp_path)
    pinned = tmp_path / "villa/segmentation/vc_proofreader/main.py"
    pinned.parent.mkdir(parents=True)
    pinned.write_bytes(proofreader.read_bytes())
    monkeypatch.setattr(check, "ROOT", tmp_path)
    times = iter((10.0, 10.25, 11.0))
    monkeypatch.setattr(check, "perf_counter", lambda: next(times))
    monkeypatch.setattr(
        regional_memory, "process_lifetime_peak_rss_bytes", lambda: peak_rss
    )
    argv = ["--session", str(root), "--verify-edited-labels"]

    assert check.main(argv) == 0
    default = capsys.readouterr()
    assert not default.err
    assert (
        json.loads(default.out)["progress"]["approved_exports"]["pairs_verified"] == 1
    )

    assert check.main([*argv, "--profile-resources"]) == 0
    profiled = capsys.readouterr()
    assert profiled.out == default.out
    assert json.loads(profiled.err) == {
        "elapsed_seconds": 0.25,
        "process_lifetime_peak_rss_bytes": peak_rss,
    }

    (root / "labelsTr" / "stray.tif").write_bytes(b"unlisted")
    assert check.main([*argv, "--profile-resources"]) == 1
    failed = capsys.readouterr()
    assert not failed.out
    assert failed.err.startswith("Proofreader session check failed: unlisted")
    assert len(failed.err.splitlines()) == 1


@pytest.mark.parametrize("verify_exports", [False, True])
@pytest.mark.parametrize("file", ["receipt", "proofreader"])
def test_late_receipt_or_proofreader_change_refuses_verification(
    tmp_path, monkeypatch, verify_exports, file
):
    root, proofreader, _ = _session_without_villa(tmp_path)
    changed = root / sessions.RECORD_NAME if file == "receipt" else proofreader
    original = sessions.capture_bytes

    def capture(path, limit):
        result = original(path, limit)
        if Path(path) == root / sessions.PROGRESS_NAME:
            changed.write_bytes(changed.read_bytes() + b"\n")
        return result

    monkeypatch.setattr(sessions, "capture_bytes", capture)
    diagnostic = (
        "proofreader input record" if file == "receipt" else "pinned proofreader source"
    )
    with pytest.raises(ValueError, match=f"{diagnostic} changed during"):
        sessions.verify_record(
            root,
            proofreader,
            sessions.DEFAULT_LIMITS,
            verify_approved_patches=verify_exports,
        )


@pytest.mark.parametrize(("patches", "edited"), [(False, True), (True, False)])
def test_the_edited_label_check_alone_also_checks_the_pairs_and_says_so_in_its_scope(
    tmp_path, patches, edited
):
    root, proofreader, _ = _session_without_villa(tmp_path)
    report = sessions.verify_record(root, proofreader, sessions.DEFAULT_LIMITS, verify_approved_patches=patches,
                                    verify_edited_labels=edited)  # fmt: skip
    exports = report["progress"]["approved_exports"]
    assert (
        report["approved_patch_files_verified"] is True
        and exports["pairs_verified"] == 1
    )
    assert ("edited_labels" in exports) is edited
    assert (
        report["scope"].endswith(
            " Edited-label Zarr values match within approved crops."
        )
        is edited
    )
    if edited:
        assert exports["edited_labels"]["approved_crops_verified"] == 1


@pytest.mark.parametrize("role", ["ct", "labels"])
def test_a_source_that_changes_while_the_edited_crops_are_read_is_named(
    tmp_path, monkeypatch, role
):
    root, proofreader, labels = _session_without_villa(tmp_path)
    source = tmp_path / ("ct.zarr" if role == "ct" else "labels.zarr")
    capture = sessions._capture_tiff

    def capture_then_touch(file, edge, limit, kind, **kwargs):
        result = capture(file, edge, limit, kind, **kwargs)
        if kind == "label":
            (source / ".zattrs").write_text('{"touched": true}')
        return result

    monkeypatch.setattr(sessions, "_capture_tiff", capture_then_touch)
    name = "CT" if role == "ct" else "labels"
    with pytest.raises(
        ValueError, match=f"recorded {name} changed during export verification"
    ):
        sessions.verify_record(
            root, proofreader, sessions.DEFAULT_LIMITS, verify_edited_labels=True
        )


@pytest.mark.parametrize(
    "text", ["{not json", "[]", "null", '{"zarr_format": 2, "shape": "x"}']
)
def test_unreadable_edited_zarr_metadata_is_refused_with_the_checkers_own_error(
    tmp_path, monkeypatch, text
):
    """A .zarray that is not JSON, or not a JSON object, is refused as invalid metadata with its path: never an
    AttributeError, which the checker's command line does not catch, nor a parser message without the path."""
    ct = _ct()
    progress = _exports(tmp_path, ct)
    path = _edited_store(tmp_path, ct)
    (path / ".zarray").write_text(text)
    monkeypatch.setattr(
        sessions, "_capture_tiff", lambda *a: pytest.fail("a crop was read")
    )
    with pytest.raises(ValueError) as refused:
        _verify_edited(tmp_path, progress, ct, path)
    assert str(refused.value) == f"invalid edited-label Zarr metadata: {path}"


@pytest.mark.parametrize(("role", "name"), [("ct", "CT"), ("labels", "labels")])
def test_the_default_check_names_a_source_changed_while_progress_is_read(
    tmp_path, monkeypatch, role, name
):
    """#549's default-mode recheck, without villa: a voxel rewritten after its source was hashed, while the progress
    log is read, is refused as a change during session verification. The file list is unchanged; only the chunk's
    own state is."""
    root, proofreader, _ = _session_without_villa(tmp_path)
    source = tmp_path / f"{role}.zarr"
    files = sorted(p for p in source.rglob("*") if p.is_file())
    original = sessions.capture_bytes

    def capture(path, limit):
        result = original(path, limit)
        if Path(path) == root / sessions.PROGRESS_NAME:
            zarr.open(str(source), mode="r+")[0, 0, 0] = 22
        return result

    monkeypatch.setattr(sessions, "capture_bytes", capture)
    with pytest.raises(ValueError) as refused:
        sessions.verify_record(root, proofreader, sessions.DEFAULT_LIMITS)
    assert str(refused.value) == f"recorded {name} changed during session verification"
    assert sorted(p for p in source.rglob("*") if p.is_file()) == files


def test_the_default_check_reports_inputs_and_progress_without_reading_an_export(
    tmp_path, monkeypatch
):
    """With neither export check asked for, no approved TIFF is read and the report says so: the receipt's own
    hash, no export results and the narrower scope."""
    root, proofreader, _ = _session_without_villa(tmp_path)
    monkeypatch.setattr(
        sessions, "_capture_tiff", lambda *a: pytest.fail("an approved TIFF was read")
    )
    report = sessions.verify_record(root, proofreader, sessions.DEFAULT_LIMITS)
    receipt = (root / sessions.RECORD_NAME).read_bytes()
    assert report["input_record_matches"] is True
    assert report["input_record_sha256"] == hashlib.sha256(receipt).hexdigest()
    assert report["approved_patch_files_verified"] is False
    assert "approved_exports" not in report["progress"]
    assert report["scope"].startswith("Configured input bytes and logged context only;")


def test_the_late_source_recheck_stops_at_the_stricter_entry_limit(
    tmp_path, monkeypatch
):
    """The recheck walks each source within the stricter of the caller's and the receipt's limits, as the
    fingerprint did: a CT that gains an entry past that limit while progress is read is refused for its size."""
    root, proofreader, _ = _session_without_villa(tmp_path)
    ct, labels = tmp_path / "ct.zarr", tmp_path / "labels.zarr"
    entries = 1 + len(list(ct.rglob("*")))
    assert entries == 1 + len(list(labels.rglob("*")))
    original = sessions.capture_bytes

    def capture(path, limit):
        result = original(path, limit)
        if Path(path) == root / sessions.PROGRESS_NAME:
            (ct / "extra").write_bytes(b"")
        return result

    monkeypatch.setattr(sessions, "capture_bytes", capture)
    budget = dict(sessions.DEFAULT_LIMITS, max_entries=entries)
    with pytest.raises(ValueError, match="^proofreader source exceeds max_entries$"):
        sessions.verify_record(root, proofreader, budget)
    assert (ct / "extra").exists()


def _receipt_inputs(tmp_path, label_dtype="u1"):
    """Bare CT and label arrays, a stand-in pinned proofreader file and an empty session directory."""
    ct, labels = tmp_path / "ct.zarr", tmp_path / "labels.zarr"
    for path, dtype, value in ((ct, "u2", 7), (labels, label_dtype, 1)):
        zarr.open(
            str(path), mode="w", shape=(8, 16, 16), chunks=(4, 8, 8), dtype=dtype
        )[:] = value
    proofreader = tmp_path / "pinned_proofreader.txt"
    proofreader.write_text("a stand-in for the pinned source")
    root = (tmp_path / "session").resolve()
    root.mkdir()
    return ct, labels, proofreader, root


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("shape", "CT and categorical labels must have the same 3D shape/grid"),
        ("float", "proofreader requires categorical integer labels"),
        ("patch", "patch_size must fit every CT axis"),
        ("same", "CT and categorical labels must be distinct inputs"),
        ("minus_one", "proofreader labels must be in 0..255"),
        ("256", "proofreader labels must be in 0..255"),
        ("accepted", None),
    ],
)
def test_the_input_arrays_must_suit_the_pinned_proofreader(tmp_path, case, message):
    """#551 moved these checks from the launcher. A patch may equal an axis, and signed labels may hold 0 and
    255; -1 and 256 are refused."""
    from volume_cartographer_wrapper.volume import FastLocalVolume

    dtype = {"float": "f4", "minus_one": "i2", "256": "u2", "accepted": "i2"}
    ct, labels, _, _ = _receipt_inputs(tmp_path, dtype.get(case, "u1"))
    if case == "shape":
        zarr.open(str(labels), mode="w", shape=(8, 16, 8), dtype="u1")
    if case in ("minus_one", "256", "accepted"):
        array = zarr.open(str(labels), mode="r+")
        array[0, 0, 0] = {"minus_one": -1, "256": 256, "accepted": 0}[case]
        array[-1, -1, -1] = 255
    volume = FastLocalVolume(ct)
    label_volume = volume if case == "same" else FastLocalVolume(labels)
    patch = 9 if case == "patch" else 8
    if message is None:
        assert sessions.validate_input_arrays(volume, label_volume, patch) is None
    else:
        with pytest.raises(ValueError) as refused:
            sessions.validate_input_arrays(volume, label_volume, patch)
        assert str(refused.value).startswith(message)


@pytest.mark.parametrize(
    ("patch", "dtype", "message"),
    [
        (8, "u2", "proofreader labels must be in 0..255"),
        (9, "u1", "patch_size must fit every CT axis"),
    ],
)
def test_receipt_creation_refuses_inputs_the_pinned_proofreader_cannot_use(
    tmp_path, patch, dtype, message
):
    """A recorded launch's array checks run in receipt creation, with the config's own patch size."""
    ct, labels, proofreader, root = _receipt_inputs(tmp_path, dtype)
    if dtype == "u2":
        zarr.open(str(labels), mode="r+")[0, 0, 0] = 300
    config = sessions.recorded_config(ct, labels, root, patch)
    with pytest.raises(ValueError) as refused:
        sessions.create_record(config, proofreader, sessions.DEFAULT_LIMITS)
    assert str(refused.value).startswith(message)
    assert not (root / sessions.RECORD_NAME).exists()


def test_receipt_creation_opens_no_array_until_both_sources_are_within_their_limits(
    tmp_path, monkeypatch
):
    """The source limits come first: an over-limit metadata file is refused before either array is opened."""
    from volume_cartographer_wrapper import volume

    ct, labels, proofreader, root = _receipt_inputs(tmp_path)
    assert (labels / ".zarray").stat().st_size > 64
    original, opened = volume.FastLocalVolume, []

    def open_volume(path):
        opened.append(path)
        return original(path)

    monkeypatch.setattr(volume, "FastLocalVolume", open_volume)
    config = sessions.recorded_config(ct, labels, root, 8)
    budget = dict(sessions.DEFAULT_LIMITS, max_file_bytes=64)
    with pytest.raises(ValueError, match="^proofreader source exceeds max_file_bytes$"):
        sessions.create_record(config, proofreader, budget)
    assert not opened
    assert not (root / sessions.RECORD_NAME).exists()


@pytest.mark.parametrize(
    ("changed", "message"),
    [
        ("ct", "recorded CT changed during receipt creation"),
        ("labels", "recorded labels changed during receipt creation"),
        ("proofreader", "pinned proofreader source changed during receipt creation"),
    ],
)
def test_receipt_creation_refuses_an_input_changed_while_the_arrays_are_checked(
    tmp_path, monkeypatch, changed, message
):
    """A source change during array validation leaves no receipt."""
    ct, labels, proofreader, root = _receipt_inputs(tmp_path)
    original = sessions.validate_input_arrays

    def check_then_change(volume, label_volume, patch_size, **kwargs):
        original(volume, label_volume, patch_size, **kwargs)
        if changed == "proofreader":
            proofreader.write_text("another source")
        else:
            zarr.open(str(ct if changed == "ct" else labels), mode="r+")[0, 0, 0] = 2

    monkeypatch.setattr(sessions, "validate_input_arrays", check_then_change)
    config = sessions.recorded_config(ct, labels, root, 8)
    with pytest.raises(ValueError) as refused:
        sessions.create_record(config, proofreader, sessions.DEFAULT_LIMITS)
    assert str(refused.value) == message
    assert not (root / sessions.RECORD_NAME).exists()


# --- review of #906: a refused receipt hashes nothing, and the sources are rechecked after hashing, without Villa
@pytest.mark.parametrize(
    ("patch", "dtype", "message"),
    [
        (8, "u2", "proofreader labels must be in 0..255"),
        (9, "u1", "patch_size must fit every CT axis"),
    ],
)
def test_a_refused_receipt_hashes_no_source_file(
    tmp_path, monkeypatch, patch, dtype, message
):
    """Receipt creation checks the arrays before it hashes either source, so a refused launch reads no source file
    in full."""
    ct, labels, proofreader, root = _receipt_inputs(tmp_path, dtype)
    if dtype == "u2":
        zarr.open(str(labels), mode="r+")[0, 0, 0] = 300
    hash_source_files, hashed = sessions._hash_source_files, []

    def record_hashing(source, *args):
        hashed.append(source)
        return hash_source_files(source, *args)

    monkeypatch.setattr(sessions, "_hash_source_files", record_hashing)
    config = sessions.recorded_config(ct, labels, root, patch)
    with pytest.raises(ValueError) as refused:
        sessions.create_record(config, proofreader, sessions.DEFAULT_LIMITS)
    assert str(refused.value).startswith(message)
    assert hashed == []
    assert not (root / sessions.RECORD_NAME).exists()


@pytest.mark.parametrize(
    ("changed", "message"),
    [
        ("ct", "recorded CT changed during receipt creation"),
        ("labels", "recorded labels changed during receipt creation"),
    ],
)
def test_a_source_changed_after_it_is_hashed_leaves_no_receipt(
    tmp_path, monkeypatch, changed, message
):
    """The sources are rechecked after both are hashed, so a change that lands once a source's hash is taken leaves no
    receipt."""
    ct, labels, proofreader, root = _receipt_inputs(tmp_path)
    target = (ct if changed == "ct" else labels).resolve()
    hash_source_files, hashed = sessions._hash_source_files, []

    def hash_then_change(source, *args):
        fingerprint = hash_source_files(source, *args)
        hashed.append(source)
        if source == target:
            zarr.open(str(target), mode="r+")[0, 0, 0] = 2
        return fingerprint

    monkeypatch.setattr(sessions, "_hash_source_files", hash_then_change)
    config = sessions.recorded_config(ct, labels, root, 8)
    with pytest.raises(ValueError) as refused:
        sessions.create_record(config, proofreader, sessions.DEFAULT_LIMITS)
    assert str(refused.value) == message
    assert hashed == [ct.resolve(), labels.resolve()]
    assert not (root / sessions.RECORD_NAME).exists()


# --- review of #675: a TIFF is refused from its own captured size before decoding or parsing ---


@pytest.mark.parametrize("missing", [0, 1])
def test_a_tiff_cut_inside_its_last_strip_is_refused_before_decoding(
    tmp_path, monkeypatch, missing
):
    """Written page by page, each page's strip follows its directory, so the last strip ends the file. Cut one byte
    short, the last strip table reaches past the captured bytes, and the checker refuses the file from the table,
    without decoding it. Whole, the file decodes to its planes."""
    path = tmp_path / "crop.tif"
    edge = 8
    expected = np.arange(edge**3, dtype=np.uint16).reshape((edge,) * 3)
    with tifffile.TiffWriter(path) as tiff:
        for plane in expected:
            tiff.write(plane, photometric="minisblack", metadata=None, contiguous=False)
    raw = path.read_bytes()
    with tifffile.TiffFile(path) as tiff:
        (offset,), (count,) = tiff.pages[-1].dataoffsets, tiff.pages[-1].databytecounts
    assert offset + count == len(raw)
    path.write_bytes(raw[: len(raw) - missing])
    limit = sessions.DEFAULT_LIMITS["max_file_bytes"]
    if missing:
        monkeypatch.setattr(
            sessions,
            "_decode_tiff",
            lambda *args: pytest.fail("decoded a TIFF cut short"),
        )
        with pytest.raises(
            ValueError, match="invalid or incomplete proofreader TIFF data"
        ):
            sessions._capture_tiff(path, edge, limit, "image")
    else:
        values, record = sessions._capture_tiff(path, edge, limit, "image")
        np.testing.assert_array_equal(values, expected)
        assert record == {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def test_a_tiff_over_the_byte_limit_is_refused_before_it_is_parsed(
    tmp_path, monkeypatch
):
    """The limit bounds the encoded file, not only its decoded voxels. A small crop with a long description is
    refused once the file exceeds the limit, before tifffile opens the snapshot, and accepted at its exact size."""
    path = tmp_path / "crop.tif"
    edge = 8
    expected = np.zeros((edge,) * 3, np.uint16)
    tifffile.imwrite(path, expected, photometric="minisblack", description="x" * 4096)
    size = path.stat().st_size
    assert expected.nbytes < size - 1
    with monkeypatch.context() as patch:
        patch.setattr(
            tifffile,
            "TiffFile",
            lambda *args, **kwargs: pytest.fail("parsed a TIFF over the limit"),
        )
        with pytest.raises(ValueError, match=f"input exceeds {size - 1} bytes"):
            sessions._capture_tiff(path, edge, size - 1, "image")
    values, record = sessions._capture_tiff(path, edge, size, "image")
    np.testing.assert_array_equal(values, expected)
    assert record["bytes"] == size


# --- review of #680: crops are compared in bounded blocks whatever their layout ---


def test_a_crop_on_one_storage_chunk_is_still_compared_in_bounded_blocks(
    tmp_path, monkeypatch
):
    """On one storage chunk, the label TIFF and the edited-label read are each one contiguous array, which an
    unbuffered loop would hand over whole. Each comparison still goes in blocks no larger than the scratch buffer."""
    ct = _CT(np.arange(16**3, dtype=">u2").reshape((16,) * 3))
    coords = ((0, 0, 0),)
    progress = _exports(
        tmp_path, ct, coords=coords, label=np.ones((EDGE,) * 3, dtype=np.int16)
    )
    edited = _edited_store(tmp_path, ct, crops=coords)
    block_limit = 32
    monkeypatch.setattr(sessions, "_CROP_COMPARE_BLOCK_VOXELS", block_limit)
    equal = np.equal
    sizes = []

    def track_comparison(left, right, *args, **kwargs):
        if kwargs.get("out") is not None:
            sizes.append(left.size)
        return equal(left, right, *args, **kwargs)

    monkeypatch.setattr(np, "equal", track_comparison)
    assert _verify_edited(tmp_path, progress, ct, edited)["pairs_verified"] == 1
    assert max(sizes) == block_limit and sum(sizes) == 2 * EDGE**3

    zarr.open_array(str(edited), mode="r+")[EDGE - 1, EDGE - 1, EDGE - 1] = 2
    with pytest.raises(
        ValueError, match="approved label TIFF differs from edited-label"
    ):
        _verify_edited(tmp_path, progress, ct, edited)


def test_comparisons_go_in_blocks_of_262144_voxels(monkeypatch):
    """docs/PROOFREADER_SESSION_RECORDS.md says comparisons operate on blocks of up to 262,144 voxels: two contiguous
    regions of twice that are compared in two such blocks, each within a scratch buffer of that size."""
    left = np.zeros((2, 512, 512), np.uint8)
    right = left.copy()
    equal = np.equal
    sizes = []

    def track_comparison(a, b, *args, **kwargs):
        sizes.append(a.size)
        return equal(a, b, *args, **kwargs)

    monkeypatch.setattr(np, "equal", track_comparison)
    assert sessions._crop_arrays_equal(left, right, np.empty(262_144, bool))
    assert sizes == [262_144, 262_144]


def test_a_region_of_another_shape_never_matches():
    """A region of another shape is a mismatch, whether or not it would broadcast to the crop."""
    crop = np.zeros((4, 4, 4), np.uint8)
    scratch = np.empty(64, bool)
    assert sessions._crop_arrays_equal(crop, crop.copy(), scratch)
    assert not sessions._crop_arrays_equal(crop, np.zeros((1, 4, 4), np.uint8), scratch)
    assert not sessions._crop_arrays_equal(crop, np.zeros((4, 4, 3), np.uint8), scratch)


# --- review of #682: signed byte labels are bounded before their scan, Boolean labels need no bound ---


@pytest.mark.parametrize(("dtype", "expected_status"), [("i1", 1), ("bool", 0)])
def test_recorded_launch_bounds_signed_byte_labels_but_not_boolean_ones(
    inputs, monkeypatch, capsys, dtype, expected_status
):
    """An int8 label can hold values below 0, so its range is scanned, and its 8 KiB decoded chunk is refused at a
    4 KiB limit before any read. A Boolean label cannot leave 0..255: it is neither scanned nor bounded."""
    from volume_cartographer_wrapper.volume import FastLocalVolume

    _, labels, output = inputs
    array = zarr.open(
        str(labels), mode="w", shape=(8, 16, 16), chunks=(8, 32, 32), dtype=dtype
    )
    array[:] = 1
    reads = []
    get_chunk = FastLocalVolume.get_chunk

    def track_read(self, *args, **kwargs):
        reads.append(self.path)
        return get_chunk(self, *args, **kwargs)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
    status, configs = _launch(inputs, monkeypatch, extra=("--max-file-bytes", "4096"))
    assert status == expected_status and reads == []
    if expected_status:
        assert not configs and not output.exists()
        assert "decoded label chunk exceeds max_file_bytes" in capsys.readouterr().err
    else:
        assert configs and (output / sessions.RECORD_NAME).is_file()


# --- review of #684: a recorded scan reads each storage chunk in one request, however large ---


@pytest.mark.parametrize("fill", [None, 300])
def test_recorded_scan_reads_a_chunk_over_the_regular_block_in_one_request(
    inputs, monkeypatch, fill
):
    """A regular preflight splits a storage chunk of more than 64**3 voxels into smaller reads. A recorded launch reads
    each chunk whole, as the doc says, also when every chunk must be scanned because the fill is undefined or out of
    range."""
    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, labels, output = inputs
    shape = (8, 8, 4100)  # one storage chunk of 262,400 voxels, just over 64**3
    zarr.open(str(ct), mode="w", shape=shape, chunks=shape, dtype="u1")
    array = zarr.open_array(
        str(labels), mode="w", shape=shape, chunks=shape, dtype="u2", fill_value=fill
    )
    array[:] = 1
    reads = []
    get_chunk = FastLocalVolume.get_chunk

    def track_read(self, *args):
        reads.append((self.path, args))
        return get_chunk(self, *args)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
    status, configs = _launch(inputs, monkeypatch)
    assert status == 0 and configs and (output / sessions.RECORD_NAME).is_file()
    assert reads == [(labels.resolve(), (0, 0, 0, *shape))]


# --- review of #685: the CT comparison is type-strict on its own ---


def test_a_ct_read_of_another_type_does_not_match_even_with_equal_values():
    """The CT comparison refuses a storage chunk read in another type, in either byte order the same type passes, and
    the edited-label comparison compares values across types. The TIFF capture checks the type too; this check does
    not rely on it."""
    crop = np.arange(8, dtype=np.uint16).reshape((2, 2, 2))
    volume = SimpleNamespace(shape=crop.shape, chunks=crop.shape)

    def wider(slices):
        return crop.astype(np.int32)[slices]

    def big_endian(slices):
        return crop.astype(">u2")[slices]

    matches, origin = sessions._zarr_crop_matches, (0, 0, 0)
    assert not matches(volume, crop, origin, wider, match_dtype=True)
    assert matches(volume, crop, origin, wider, match_dtype=False)
    assert matches(volume, crop, origin, big_endian, match_dtype=True)


# --- review of #691: a contiguous TIFF on disk is mapped, and only a decode is sized in bytes ---


@pytest.mark.parametrize("layout", ["pages", "separate_planes"])
def test_a_contiguous_tiff_on_disk_is_read_through_its_snapshot(
    tmp_path, monkeypatch, layout
):
    """A contiguous TIFF on disk is read through a read-only mapping of its snapshot and is never decoded, also when
    its voxels end the file, as one page of separate planes does. Larger decodes also return a read-only mapping, so
    only the decoder's absence tells the two apart."""
    path = tmp_path / "crop.tif"
    expected = np.arange(EDGE**3, dtype=">u2").reshape((EDGE,) * 3)
    planes = {"planarconfig": "separate"} if layout == "separate_planes" else {}
    tifffile.imwrite(path, expected, photometric="minisblack", **planes)
    with tifffile.TiffFile(path) as tiff:
        data_end = tiff.series[0].dataoffset + expected.nbytes
    assert (data_end == path.stat().st_size) == (layout == "separate_planes")

    def decode(*args):
        raise AssertionError("a mappable TIFF was decoded")

    monkeypatch.setattr(file_capture, "_CAPTURE_MEMORY_LIMIT", 1)
    monkeypatch.setattr(sessions, "_decode_tiff", decode)
    values, _ = sessions._capture_tiff(
        path, EDGE, sessions.DEFAULT_LIMITS["max_file_bytes"], "image"
    )
    assert isinstance(values, np.memmap) and not values.flags.writeable
    np.testing.assert_array_equal(values, expected)


@pytest.mark.parametrize("over", [False, True])
def test_the_decode_threshold_counts_bytes_not_voxels(tmp_path, monkeypatch, over):
    """A TIFF that must be decoded goes to the reserved temporary mapping once its decoded bytes pass the threshold.
    Here the 16-bit voxels stay under the threshold, and their bytes pass it only when `over` is set."""
    path = tmp_path / "crop.tif"
    expected = np.arange(EDGE**3, dtype=np.uint16).reshape((EDGE,) * 3)
    with tifffile.TiffWriter(path) as writer:
        for plane in expected:
            writer.write(plane, photometric="minisblack", metadata=None)
    threshold = expected.nbytes - 1 if over else expected.nbytes
    assert expected.size < threshold
    monkeypatch.setattr(sessions, "_TIFF_DECODE_MEMORY_LIMIT", threshold)
    values, _ = sessions._capture_tiff(
        path, EDGE, sessions.DEFAULT_LIMITS["max_file_bytes"], "label"
    )
    assert isinstance(values, np.memmap) == (over and hasattr(os, "posix_fallocate"))
    np.testing.assert_array_equal(values, expected)


# --- review of #693: a source recheck counts the entries it walks, so a lost entry is not missed ---


def test_a_source_recheck_refuses_a_tree_that_lost_an_entry_its_parent_does_not_show(
    tmp_path,
):
    """Removing a file updates its directory's times, but within one coarse timestamp tick it need not. Then every
    entry walked still matches the saved inventory, and only their count shows that one of them is gone."""
    for name in ("0.0.0", "0.0.1"):
        (tmp_path / name).write_bytes(b"voxels")
    _, snapshot = sessions._fingerprint_source(tmp_path, sessions.DEFAULT_LIMITS)
    assert sessions._inventory_matches(tmp_path, sessions.DEFAULT_LIMITS, snapshot)
    saved = dict(snapshot, **{"0.0.2": snapshot["0.0.1"]})

    assert not sessions._inventory_matches(tmp_path, sessions.DEFAULT_LIMITS, saved)
    with pytest.raises(
        ValueError, match="^recorded CT changed during receipt creation$"
    ):
        sessions._recheck_source_states(
            {"ct": (tmp_path, saved)}, sessions.DEFAULT_LIMITS, "receipt creation"
        )


# --- review of #695: links are never walked, and each byte limit admits a source that meets it ---


@pytest.mark.parametrize("linked", ["before_listing", "after_listing"])
def test_a_directory_link_in_a_source_is_never_walked(tmp_path, monkeypatch, linked):
    """A link listed in a source directory is refused as a file, since the walk queues only directories. A directory
    swapped for a link after its parent was listed is refused when the walk reaches it. Neither link is listed."""
    root, outside = tmp_path / "ct.zarr", tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (outside / "0.0").write_bytes(b"voxels")
    if linked == "before_listing":
        (root / "0").symlink_to(outside, target_is_directory=True)
    else:
        (root / "0").mkdir()
    root, scanned, scan = root.resolve(), [], os.scandir

    @contextmanager
    def track_scan(path):
        scanned.append(Path(path))
        with scan(path) as entries:
            yield entries
        if Path(path) == root and not (root / "0").is_symlink():
            (root / "0").rmdir()
            (root / "0").symlink_to(outside, target_is_directory=True)

    with monkeypatch.context() as patch:
        patch.setattr(os, "scandir", track_scan)
        with pytest.raises(ValueError) as refused:
            sessions._fingerprint_source(root, sessions.DEFAULT_LIMITS)

    if linked == "before_listing":
        kind = "output must be a nonsymlink regular file without hard links"
    else:
        kind = "must be a nonsymlink directory"
    assert str(refused.value) == f"proofreader source {kind}: {root / '0'}"
    assert scanned == [root]


@pytest.mark.parametrize("limit", ["max_file_bytes", "max_source_bytes"])
def test_a_source_that_meets_a_byte_limit_is_fingerprinted(tmp_path, limit):
    (tmp_path / ".zarray").write_bytes(b"{}")
    (tmp_path / "0.0.0").write_bytes(b"voxels")
    meets = 6 if limit == "max_file_bytes" else 8

    report, _ = sessions._fingerprint_source(
        tmp_path, sessions.limits(**{limit: meets})
    )
    assert (report["file_count"], report["encoded_bytes"]) == (2, 8)
    with pytest.raises(ValueError, match=f"^proofreader source exceeds {limit}$"):
        sessions._fingerprint_source(tmp_path, sessions.limits(**{limit: meets - 1}))


# --- review of #698: an edited-label Zarr with nested chunk files is inventoried in full ---


def _nested_edited_store(root, ct):
    path = root / "edited_labels.zarr"
    array = zarr.open_array(
        str(path),
        mode="w",
        shape=ct.shape,
        chunks=(8, 8, 8),
        dtype="u1",
        fill_value=0,
        dimension_separator="/",
    )
    for z, y, x in ((0, 0, 0), (8, 8, 0)):
        array[z : z + EDGE, y : y + EDGE, x : x + EDGE] = 1
    assert (path / "1" / "1" / "0").is_file()
    return path


def test_an_edited_zarr_with_nested_chunk_files_is_verified(tmp_path):
    ct = _ct()
    progress = _exports(tmp_path, ct)
    report = _verify_edited(tmp_path, progress, ct, _nested_edited_store(tmp_path, ct))
    assert report["pairs_verified"] == 2
    assert report["edited_labels"]["approved_crops_verified"] == 2


def test_a_nested_edited_chunk_touched_during_verification_is_detected(
    tmp_path, monkeypatch
):
    ct = _ct()
    progress = _exports(tmp_path, ct)
    path = _nested_edited_store(tmp_path, ct)
    chunk = path / "1" / "1" / "0"
    capture_tiff = sessions._capture_tiff

    def capture_then_touch(file, edge, limit, role, **kwargs):
        result = capture_tiff(file, edge, limit, role, **kwargs)
        if role == "label":
            info = chunk.stat()
            os.utime(chunk, ns=(info.st_atime_ns, info.st_mtime_ns + 10**9))
        return result

    monkeypatch.setattr(sessions, "_capture_tiff", capture_then_touch)
    with pytest.raises(
        ValueError, match="^edited-label Zarr changed during export verification$"
    ):
        _verify_edited(tmp_path, progress, ct, path)


# --- review of #700: both export directories count against the entry limit, even with nothing approved ---


def test_export_directories_count_as_entries_when_nothing_is_approved(tmp_path):
    ct = _ct()
    progress = _exports(tmp_path, ct, coords=())
    assert _verify(tmp_path, progress, ct, max_entries=2)["pairs_verified"] == 0
    with pytest.raises(ValueError, match="^proofreader exports exceed max_entries$"):
        _verify(tmp_path, progress, ct, max_entries=1)


# --- review of #706: the launch's range scan checks only the bounds the dtype can exceed ---


@pytest.mark.parametrize(
    ("dtype", "expected"), [("i1", ["min"]), ("u2", ["max"]), ("i2", ["min", "max"])]
)
def test_the_launch_scans_only_label_bounds_the_dtype_can_exceed(
    tmp_path, monkeypatch, dtype, expected
):
    """A signed byte cannot exceed 255 and an unsigned label cannot fall below 0, so each of the eight label
    chunks is scanned only for the bound its dtype can leave, as the approved TIFF check does."""
    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, labels, _, _ = _receipt_inputs(tmp_path, dtype)
    scans = []

    class CountedBlock(np.ndarray):
        def min(self, *args, **kwargs):
            scans.append("min")
            return super().min(*args, **kwargs)

        def max(self, *args, **kwargs):
            scans.append("max")
            return super().max(*args, **kwargs)

    get_chunk = FastLocalVolume.get_chunk

    def counted_read(self, *args, **kwargs):
        return get_chunk(self, *args, **kwargs).view(CountedBlock)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", counted_read)
    volume, label_volume = FastLocalVolume(ct), FastLocalVolume(labels)
    assert sessions.validate_input_arrays(volume, label_volume, 8) is None
    assert scans == expected * 8


# --- review of #708: the checker's clock spans verification and the report ---


def test_checker_clock_spans_verification_and_the_report(monkeypatch, capsys):
    """The profile's elapsed time starts before verification starts and stops only
    after the verification report is serialized, as the session records say."""
    from vesuvius_autoresearch.core import regional_memory

    events = []
    ticks = iter((3.0, 5.5))

    def clock():
        events.append("clock")
        return next(ticks)

    def verify(*args, **kwargs):
        events.append("verify")
        return {"ok": True}

    def dumps(value, **kwargs):
        events.append("dump")
        return json.dumps(value, **kwargs)

    monkeypatch.setattr(check, "perf_counter", clock)
    monkeypatch.setattr(sessions, "verify_record", verify)
    monkeypatch.setattr(check, "json", SimpleNamespace(dumps=dumps))
    monkeypatch.setattr(regional_memory, "process_lifetime_peak_rss_bytes", lambda: 7)

    assert check.main(["--session", "unused", "--profile-resources"]) == 0
    assert events == ["clock", "verify", "dump", "clock", "dump"]
    streams = capsys.readouterr()
    assert json.loads(streams.out) == {"ok": True}
    assert json.loads(streams.err) == {
        "elapsed_seconds": 2.5,
        "process_lifetime_peak_rss_bytes": 7,
    }


# --- review of #710: the regular launch also reads before planning later chunks ---


@pytest.mark.parametrize(
    ("fill", "planner"),
    [(0, "_regular_stored_label_origins"), (None, "_label_scan_regions")],
)
def test_regular_label_scan_reads_before_planning_later_chunks(
    inputs, monkeypatch, fill, planner
):
    """Every stored chunk is out of range, so the first read rejects the labels. A
    regular launch lists stored chunks when a missing one would read as an in-range
    fill, and otherwise plans the whole grid after checking that every chunk exists."""
    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, labels, _ = inputs
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=(8, 16, 16),
        chunks=(1, 8, 8),
        dtype="u2",
        fill_value=fill,
    )
    array[:] = 256
    plan = getattr(sessions, planner)
    drawn = []

    def counted(*args, **kwargs):
        drawn.append(0)
        for item in plan(*args, **kwargs):
            drawn[-1] += 1
            yield item

    monkeypatch.setattr(sessions, planner, counted)
    with pytest.raises(ValueError, match="proofreader labels must be in 0..255"):
        sessions.validate_input_arrays(FastLocalVolume(ct), FastLocalVolume(labels), 8)
    assert drawn[-1] == 1


# --- review of #712: only keys Zarr would read count as stored chunks ---


def _check_recorded_inputs(ct, labels):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    budget = sessions.limits(**sessions.DEFAULT_LIMITS)
    sessions.validate_input_arrays(
        FastLocalVolume(ct),
        FastLocalVolume(labels, require_defined_chunks=True),
        8,
        recorded=True,
        max_label_chunk_bytes=budget["max_file_bytes"],
        label_entries=sessions._fingerprint_inventory(labels, budget)[0],
        ct_entries=sessions._fingerprint_inventory(ct, budget)[0],
    )


@pytest.mark.parametrize("role", ["ct", "labels"])
def test_recorded_coverage_ignores_keys_in_other_decimal_digits(
    inputs, monkeypatch, role
):
    """Python reads Arabic-Indic one as a decimal digit, but Zarr never opens that file."""
    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, labels, _ = inputs
    path = ct if role == "ct" else labels
    array = zarr.open_array(
        str(path),
        mode="w",
        shape=(8, 16, 16),
        chunks=(4, 8, 8),
        dtype="u2",
        fill_value=None,
    )
    array[:] = 1
    (path / "1.1.1").unlink()
    (path / "\u0661.1.1").write_bytes(b"not a chunk key Zarr reads")
    monkeypatch.setattr(
        FastLocalVolume,
        "get_chunk",
        lambda *args: pytest.fail("read labels with a chunk missing"),
    )
    with pytest.raises(ValueError, match="missing chunks and undefined fill_value"):
        _check_recorded_inputs(ct, labels)


def test_recorded_sparse_scan_ignores_a_leftover_partial_write(inputs, monkeypatch):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, labels, _ = inputs
    array = zarr.open_array(
        str(labels), mode="w", shape=(8, 16, 16), chunks=(4, 8, 8), dtype="u2"
    )
    array[0, 0, 0] = 255
    # Zarr 2 writes each chunk through a file named after its key, a hex string and .partial.
    (labels / "1.1.1.3f2a.partial").write_bytes(b"an interrupted write")
    get_chunk = FastLocalVolume.get_chunk
    reads = []

    def track_read(self, *args):
        reads.append(args)
        return get_chunk(self, *args)

    monkeypatch.setattr(FastLocalVolume, "get_chunk", track_read)
    assert _check_recorded_inputs(ct, labels) is None
    assert reads == [(0, 0, 0, 4, 8, 8)]


# --- review of #726: the recorded stored-chunk scan streams its origins ---


def test_recorded_stored_chunk_scan_reads_before_listing_later_chunks(
    inputs, monkeypatch
):
    ct, labels, _ = inputs
    array = zarr.open_array(
        str(labels), mode="w", shape=(8, 16, 16), chunks=(4, 8, 8), dtype="u2"
    )
    array[:] = 256
    stored, listed = sessions._stored_chunk_origins, []

    def track(volume, entries, **kwargs):
        for origin in stored(volume, entries, **kwargs):
            listed.append(volume.path)
            yield origin

    monkeypatch.setattr(sessions, "_stored_chunk_origins", track)
    with pytest.raises(ValueError, match="proofreader labels must be in 0..255"):
        _check_recorded_inputs(ct, labels)
    # Sorting the origins first would list all eight chunks before the first read fails.
    assert listed == [labels.resolve()]


# --- review of #730: only an in-range fill lets a regular scan skip missing chunks ---


@pytest.mark.parametrize(("dtype", "fill"), [("i2", -1), ("u2", 256)])
def test_regular_scan_with_an_out_of_range_fill_plans_the_grid(
    inputs, monkeypatch, dtype, fill
):
    """A missing chunk would read as an invalid fill, so coverage is checked first and the
    scan then plans the grid, as for an undefined fill, rather than listing stored chunks."""
    from volume_cartographer_wrapper.volume import FastLocalVolume

    ct, labels, _ = inputs
    array = zarr.open_array(
        str(labels),
        mode="w",
        shape=(8, 16, 16),
        chunks=(1, 8, 8),
        dtype=dtype,
        fill_value=fill,
    )
    array[:] = 256
    plan = sessions._label_scan_regions
    drawn = []

    def counted(*args, **kwargs):
        drawn.append(0)
        for item in plan(*args, **kwargs):
            drawn[-1] += 1
            yield item

    monkeypatch.setattr(sessions, "_label_scan_regions", counted)
    with pytest.raises(ValueError, match="proofreader labels must be in 0..255"):
        sessions.validate_input_arrays(FastLocalVolume(ct), FastLocalVolume(labels), 8)
    # The coverage walk visits all 32 chunks. The scan's own plan stops at its first block.
    assert drawn == [32, 1]


# --- review of #736: a chunk too wide for any slab keeps the block grid ---
def test_a_chunk_too_wide_for_any_slab_keeps_the_block_grid():
    """With every in-bounds axis over 512 voxels, no one-axis slab fits 64³ voxels."""
    labels = SimpleNamespace(shape=(513, 513, 513), chunks=(513, 513, 513))
    regions = list(
        sessions._regular_label_regions(labels, (64, 64, 64), skip_missing=False)
    )
    assert len(regions) == 9**3
    assert {size for region in regions for size in region[3:]} == {1, 64}
    assert regions[-1] == (512, 512, 512, 1, 1, 1)


# --- review of #740: slab axes are tried from the longest, and ties keep the first ---
@pytest.mark.parametrize("thin_axis", [0, 1, 2])
def test_a_thin_chunk_is_read_in_slabs_along_its_first_long_axis(thin_axis):
    """The thin axis allows no slab within 64³ voxels, so trying it first would stop the search."""
    extent = tuple(7 if axis == thin_axis else 600 for axis in range(3))
    labels = SimpleNamespace(shape=extent, chunks=extent)
    block_shape = tuple(min(64, size) for size in extent)
    regions = list(
        sessions._regular_label_regions(labels, block_shape, skip_missing=False)
    )
    slab_axis = 1 if thin_axis == 0 else 0
    assert [region[slab_axis] for region in regions] == list(range(0, 600, 62))
    for region in regions:
        for axis in range(3):
            if axis != slab_axis:
                assert region[axis] == 0 and region[3 + axis] == extent[axis]


# --- review of #744: a preflight prepares the bytes that publication writes ---
def test_the_published_receipt_holds_the_prepared_bytes(tmp_path):
    """Preparing writes nothing; publishing writes the same indented JSON with a final newline."""
    ct, labels, proofreader, root = _receipt_inputs(tmp_path)
    config = sessions.recorded_config(ct, labels, root, 8)
    prepared = sessions.prepare_record(config, proofreader, sessions.DEFAULT_LIMITS)
    assert not any(root.iterdir())
    receipt = sessions.create_record(config, proofreader, sessions.DEFAULT_LIMITS)
    raw = receipt.read_text()
    assert raw == prepared
    assert raw == json.dumps(json.loads(raw), indent=2, allow_nan=False) + "\n"


@pytest.mark.parametrize("source", ["ct", "labels"])
def test_a_receipt_inside_an_input_source_is_refused(tmp_path, source):
    """Publication keeps the receipt out of both hashed sources."""
    ct, labels, proofreader, _ = _receipt_inputs(tmp_path)
    root = (ct if source == "ct" else labels) / "session"
    config = sessions.recorded_config(ct, labels, root, 8)
    with pytest.raises(ValueError, match="source and output paths must not overlap"):
        sessions.create_record(config, proofreader, sessions.DEFAULT_LIMITS)
    assert not root.exists()


# --- review of #748: strips one byte off, one table too long, and other valid layouts ---
def _edit_first_page(path, edit):
    with tifffile.TiffFile(path, mode="r+") as tiff:
        page = tiff.pages[0]
        counts, offsets = list(page.databytecounts), list(page.dataoffsets)
        tag, values = edit(counts, offsets)
        page.tags[tag].overwrite(values)


@pytest.mark.parametrize(
    "edit",
    [
        lambda c, o: ("StripByteCounts", (*c[:-1], c[-1] + 1)),
        lambda c, o: ("StripByteCounts", (*c[:-1], c[-1] - 1)),
        lambda c, o: ("StripByteCounts", (*c, c[-1])),
        lambda c, o: ("StripOffsets", (*o, o[-1])),
        lambda c, o: ("StripOffsets", (0, *o[1:])),
        lambda c, o: ("RowsPerStrip", 0),
    ],
    ids=[
        "last_strip_long",
        "last_strip_short",
        "extra_count",
        "extra_offset",
        "offset_zero",
        "zero_rows",
    ],
)
def test_each_strip_table_entry_must_match_the_page(tmp_path, edit):
    path = tmp_path / "crop.tif"
    edge = 9
    values = np.arange(edge**3, dtype=np.uint16).reshape((edge,) * 3)
    tifffile.imwrite(path, values, photometric="minisblack", rowsperstrip=4)
    _edit_first_page(path, edit)
    limit = sessions.DEFAULT_LIMITS["max_file_bytes"]
    with pytest.raises(ValueError, match="invalid or incomplete proofreader TIFF data"):
        sessions._capture_tiff(path, edge, limit, "image")


@pytest.mark.parametrize(
    "layout",
    [
        {"volumetric": True},
        {"planarconfig": "separate"},
        {"planarconfig": "contig"},
        {"ome": True},
    ],
    ids=["volumetric", "separate_planes", "contiguous_samples", "ome_frames"],
)
def test_strips_of_other_valid_cube_layouts_are_accepted(tmp_path, layout):
    path = tmp_path / "crop.tif"
    edge = 9
    expected = np.arange(edge**3, dtype=np.uint16).reshape((edge,) * 3)
    tifffile.imwrite(path, expected, photometric="minisblack", rowsperstrip=4, **layout)
    limit = sessions.DEFAULT_LIMITS["max_file_bytes"]
    decoded, _ = sessions._capture_tiff(path, edge, limit, "image")
    np.testing.assert_array_equal(decoded, expected)


# --- review of #749: crop ends inside a chunk, more than one crop, and stale inventories ---
def _undefined_ct(path, chunks):
    return SimpleNamespace(
        shape=(16, 16, 16), chunks=chunks, fill_value=None, sep=".", path=path
    )


def _stored(*keys):
    return {key: (0, 0, stat.S_IFREG | 0o644) for key in keys}, ""


def test_a_crop_ending_one_voxel_into_a_chunk_needs_that_chunk(tmp_path):
    ct = _undefined_ct(tmp_path, (8, 8, 8))
    every = [f"{z}.{y}.{x}" for z in (0, 1) for y in (0, 1) for x in (0, 1)]
    sessions._check_approved_ct_coverage(
        ct, [{"coords": (0, 0, 0)}], 9, _stored(*every)
    )
    with pytest.raises(ValueError, match=r"missing chunk 1\.1\.1"):
        sessions._check_approved_ct_coverage(
            ct, [{"coords": (0, 0, 0)}], 9, _stored(*every[:-1])
        )
    # The last voxel of the crop is compared too.
    expected = np.zeros((9, 9, 9), dtype="u1")
    stored = expected.copy()
    stored[8, 8, 8] = 1
    assert not sessions._zarr_crop_matches(
        ct, expected, (0, 0, 0), lambda selection: stored[selection], match_dtype=True
    )


def test_every_approved_crop_is_covered_before_any_is_read(tmp_path):
    ct = _undefined_ct(tmp_path, (8, 8, 8))
    approved = [{"coords": (0, 0, 0)}, {"coords": (8, 8, 8)}]
    with pytest.raises(ValueError, match=r"missing chunk 1\.1\.1"):
        sessions._check_approved_ct_coverage(ct, approved, 8, _stored("0.0.0"))


def test_without_an_inventory_a_directory_is_not_a_chunk(tmp_path):
    ct = _undefined_ct(tmp_path, (16, 16, 16))
    (tmp_path / "0.0.0").mkdir()
    with pytest.raises(ValueError, match=r"missing chunk 0\.0\.0"):
        sessions._check_approved_ct_coverage(ct, [{"coords": (0, 0, 0)}], 8, (None, ""))
    (tmp_path / "0.0.0").rmdir()
    (tmp_path / "0.0.0").write_bytes(b"")
    sessions._check_approved_ct_coverage(ct, [{"coords": (0, 0, 0)}], 8, (None, ""))


def test_a_chunk_removed_after_the_coverage_check_is_refused_when_read(tmp_path):
    from volume_cartographer_wrapper.volume import FastLocalVolume

    path = tmp_path / "ct.zarr"
    values = np.arange(8**3, dtype="u2").reshape((8, 8, 8))
    array = zarr.open(
        str(path), mode="w", shape=(8, 8, 8), chunks=(4, 4, 4), dtype="u2"
    )
    array[:] = values
    metadata = json.loads((path / ".zarray").read_bytes())
    metadata["fill_value"] = None
    (path / ".zarray").write_text(json.dumps(metadata))
    ct = FastLocalVolume(path)
    assert sessions._ct_crop_matches(ct, values, (0, 0, 0))
    (path / "1.1.1").unlink()
    with pytest.raises(
        ValueError, match=r"undefined fill_value and missing chunk 1\.1\.1"
    ):
        sessions._ct_crop_matches(ct, values, (0, 0, 0))
