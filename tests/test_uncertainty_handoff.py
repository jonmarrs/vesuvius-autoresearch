"""Proofreading masks must identify the current prediction and publish whole."""

import builtins
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import torch
import zarr
from test_volume_inference_contracts import setup_prediction

from scripts import uncertainty_artifacts
from scripts.active_learning_sampler import (
    export_for_proofreader,
    identify_uncertain_patches,
)


def test_export_cannot_silently_discard_channels(tmp_path):
    with pytest.raises(ValueError, match="channel"):
        export_for_proofreader(np.zeros((2, 1, 3, 4), np.float32), tmp_path / "mask")
    assert not (tmp_path / "mask").exists()


def test_failed_chunk_write_preserves_previous_store(tmp_path, monkeypatch):
    path = tmp_path / "mask"
    export_for_proofreader(np.ones((1, 3, 4), np.float32), path)
    write = zarr.Array.__setitem__

    def fail_after_write(self, key, value):
        write(self, key, value)
        raise OSError("simulated chunk write failure")

    monkeypatch.setattr(zarr.Array, "__setitem__", fail_after_write)
    with pytest.raises(OSError, match="chunk write failure"):
        updated = np.ones((1, 3, 4), np.float32)
        updated[:, 0] = 0
        export_for_proofreader(updated, path, overwrite=True)
    np.testing.assert_array_equal(zarr.open(str(path), mode="r")[:], 1)


def test_confident_rerun_cannot_keep_old_uncertainty_mask(tmp_path, monkeypatch):
    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, "single")
    argv.remove("--skip_active_learning")
    run()
    path = tmp_path / "out/pred_1_2_3_13x11_uncertain"
    assert zarr.open(str(path), mode="r")[:].sum() > 0
    checkpoint = torch.load(checkpoints[0], weights_only=False)
    checkpoint["model_state_dict"]["bias"] = torch.full((1,), 20.0)
    torch.save(checkpoint, checkpoints[0])
    run()
    np.testing.assert_array_equal(zarr.open(str(path), mode="r")[:], 0)
    record = json.loads((tmp_path / "out/pred_1_2_3_13x11_meta.json").read_text())
    assert record["uncertainty_export"]["status"] == "EMPTY"
    attrs = zarr.open(str(path), mode="r").attrs.asdict()
    assert attrs["source"]["position_xyz"] == [3, 2, 1]
    assert attrs["source"]["voxel_size_um"] == 2.0
    assert attrs["source"]["checkpoint_sha256"] == record["checkpoint_sha256"]
    assert attrs["source"]["inference_recipe"] == record["inference_recipe"]
    assert attrs["uncertain_voxels"] == 0


@pytest.mark.parametrize("shape", [(3, 4), (2, 3, 4), (1, 2, 3, 4)])
@pytest.mark.parametrize("dtype", [np.bool_, np.uint8, np.float32])
def test_binary_masks_round_trip_with_declared_axes(tmp_path, shape, dtype):
    values = (np.arange(np.prod(shape)).reshape(shape) % 2).astype(dtype)
    path = tmp_path / "mask"
    record = export_for_proofreader(values, path, metadata={"source_uri": "ct.zarr"})
    array = zarr.open(str(path), mode="r")
    expected = values.reshape(record["shape_zyx"])
    np.testing.assert_array_equal(array[:], expected)
    assert array.dtype == np.dtype("f4")
    assert array.chunks == (1, 64, 64)
    assert array.attrs["axes"] == ["z", "y", "x"]
    assert array.attrs["source"] == {"source_uri": "ct.zarr"}
    assert record["uncertain_voxels"] == int(expected.sum())


def test_uint8_255_mask_and_gradient_tensor_are_supported(tmp_path):
    values = np.array([[0, 255], [255, 0]], np.uint8)
    export_for_proofreader(values, tmp_path / "png_mask")
    np.testing.assert_array_equal(
        zarr.open(str(tmp_path / "png_mask"), mode="r")[:], (values > 0)[None]
    )
    tensor = torch.tensor([[0.0, 1.0], [1.0, 0.0]], requires_grad=True)
    export_for_proofreader(tensor, tmp_path / "tensor_mask")
    np.testing.assert_array_equal(
        zarr.open(str(tmp_path / "tensor_mask"), mode="r")[:],
        tensor.detach().numpy()[None],
    )


@pytest.mark.parametrize("foreground", [1, 255])
def test_proofreader_mask_validates_in_bounded_blocks(
    tmp_path, monkeypatch, foreground
):
    # The stride and byte order exercise buffered iteration without a dense copy.
    backing = np.zeros((1025, 1026), dtype=">f4")
    mask = backing[:, ::2]
    mask[513, 0] = mask[-1, -1] = foreground
    not_equal = np.not_equal
    checked = []

    def track_values(values, encoding, **kwargs):
        if encoding == foreground:
            checked.append(kwargs["out"])
        return not_equal(values, encoding, **kwargs)

    monkeypatch.setattr(np, "not_equal", track_values)
    path = tmp_path / "mask"
    record = export_for_proofreader(mask, path)

    assert [block.size for block in checked] == [262_144, mask.size - 2 * 262_144]
    # Two fresh arrays both have base None, so identity of the bases is not enough.
    # The blocks are views of the one validation buffer allocated for the whole mask.
    shared = checked[0].base
    assert shared is checked[1].base
    assert shared is not None and shared.size == 262_144
    assert record["uncertain_voxels"] == 2
    np.testing.assert_array_equal(zarr.open(str(path), mode="r")[:], (mask != 0)[None])


def test_strided_boolean_mask_is_captured_without_numeric_validation(
    tmp_path, monkeypatch
):
    backing = np.zeros((1, 2, 5, 18), dtype=np.uint8)
    backing[0, 0, 1, 2] = 2
    backing[0, 1, 4, 16] = 255
    mask = backing.view(np.bool_)[:, :, ::-1, ::2]
    expected = backing[0, :, ::-1, ::2] != 0
    write = zarr.Array.__setitem__

    def change_source(array, key, values):
        backing.fill(0)
        return write(array, key, values)

    def reject_numeric_validation(*args, **kwargs):
        pytest.fail("boolean mask was sent through numeric encoding validation")

    monkeypatch.setattr(np, "isin", reject_numeric_validation)
    monkeypatch.setattr(zarr.Array, "__setitem__", change_source)
    path = tmp_path / "mask"
    record = export_for_proofreader(mask, path)

    assert not mask.any()
    assert record["uncertain_voxels"] == 2
    array = zarr.open(str(path), mode="r")
    assert array.dtype == np.dtype("f4")
    np.testing.assert_array_equal(array[:], expected)


@pytest.mark.parametrize("first,last", [(1, 255), (255, 1), (1, np.nan)])
def test_mixed_mask_encodings_across_blocks_preserve_existing_store(
    tmp_path, first, last
):
    path = tmp_path / "mask"
    original = np.ones((2, 3), dtype=np.bool_)
    export_for_proofreader(original, path)
    mixed = np.zeros((513, 513), dtype=np.float32)
    mixed[0, 0], mixed[-1, -1] = first, last

    with pytest.raises(ValueError, match="finite binary"):
        export_for_proofreader(mixed, path, overwrite=True)

    np.testing.assert_array_equal(zarr.open(str(path), mode="r")[:], original[None])
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize(
    "values",
    [
        np.zeros((0, 3, 4)),
        np.zeros((3,)),
        np.zeros((1, 1, 1, 1, 1)),
        np.full((2, 2), np.nan),
        np.full((2, 2), 0.5),
        np.array([[0, 1, 255]]),
        np.ones((2, 2), complex),
    ],
)
def test_invalid_masks_fail_before_creating_output(tmp_path, values):
    path = tmp_path / "new/mask"
    with pytest.raises(ValueError):
        export_for_proofreader(values, path)
    assert not path.parent.exists()


def test_existing_store_requires_explicit_replacement_and_preserves_mode(tmp_path):
    path = tmp_path / "mask"
    # Legacy array with no uncertainty contract metadata remains replaceable.
    array = zarr.open(str(path), mode="w", shape=(1, 3, 4), dtype="f4")
    array[:] = 1
    path.chmod(0o750)
    with pytest.raises(ValueError, match="already exists"):
        export_for_proofreader(np.zeros((3, 4)), path)
    np.testing.assert_array_equal(zarr.open(str(path), mode="r")[:], 1)
    record = export_for_proofreader(np.zeros((3, 4)), path, overwrite=True)
    assert record["status"] == "EMPTY"
    assert path.stat().st_mode & 0o777 == 0o750
    np.testing.assert_array_equal(zarr.open(str(path), mode="r")[:], 0)


def test_failed_install_restores_previous_directory(tmp_path, monkeypatch):
    path = tmp_path / "mask"
    export_for_proofreader(np.ones((3, 4)), path)
    rename = Path.rename

    def fail(self, target):
        if self.name == "new.zarr" and Path(target) == path:
            raise OSError("install failed")
        return rename(self, target)

    monkeypatch.setattr(Path, "rename", fail)
    with pytest.raises(OSError, match="install failed"):
        export_for_proofreader(np.zeros((3, 4)), path, overwrite=True)
    np.testing.assert_array_equal(zarr.open(str(path), mode="r")[:], 1)
    assert not list(tmp_path.glob(".uncertainty-*"))


@pytest.mark.parametrize(
    "damage",
    ["root_symlink", "chunk_symlink", "chunk_hardlink", "file", "unrelated_directory"],
)
def test_unsafe_existing_destinations_are_refused(tmp_path, damage):
    path = tmp_path / "mask"
    outside = tmp_path / "external"
    outside.write_bytes(b"source must survive")
    if damage in {"chunk_symlink", "chunk_hardlink"}:
        export_for_proofreader(np.ones((3, 4)), path)
        chunk = path / "0.0.0"
        if damage == "chunk_symlink":
            chunk.unlink()
            chunk.symlink_to(outside)
        else:
            os.link(chunk, tmp_path / "linked_chunk")
    elif damage == "root_symlink":
        path.symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    elif damage == "file":
        path.write_bytes(b"unrelated")
    else:
        path.mkdir()
        (path / "notes.txt").write_text("unrelated")
    with pytest.raises(ValueError):
        export_for_proofreader(np.zeros((3, 4)), path, overwrite=True)
    assert outside.read_bytes() == b"source must survive"
    assert not list(tmp_path.glob(".uncertainty-*"))


def test_source_overlap_and_late_alias_block_publication(tmp_path, monkeypatch):
    source = tmp_path / "ct.zarr"
    source.mkdir()
    with pytest.raises(ValueError, match="collision"):
        export_for_proofreader(np.ones((3, 4)), source / "mask", sources=[source])
    path = tmp_path / "mask"
    write = zarr.Array.__setitem__

    def swap(self, key, values):
        write(self, key, values)
        path.symlink_to(source, target_is_directory=True)

    monkeypatch.setattr(zarr.Array, "__setitem__", swap)
    with pytest.raises(ValueError, match="collision"):
        export_for_proofreader(np.ones((3, 4)), path, overwrite=True, sources=[source])
    assert path.is_symlink()
    assert not list(source.iterdir())


@pytest.mark.parametrize(
    "metadata", [{"bad": float("nan")}, {"bad": object()}, ["not", "an", "object"]]
)
def test_invalid_metadata_leaves_no_output(tmp_path, metadata):
    with pytest.raises(ValueError, match="JSON"):
        export_for_proofreader(
            np.ones((3, 4)), tmp_path / "new/mask", metadata=metadata
        )
    assert not (tmp_path / "new").exists()


def test_budget_applies_before_a_tensor_is_copied_to_cpu(tmp_path, monkeypatch):
    def unexpected(*args):
        raise AssertionError("oversized mask must fail before CPU copy")

    monkeypatch.setattr(torch.Tensor, "cpu", unexpected)
    with pytest.raises(ValueError, match="max_voxels"):
        export_for_proofreader(torch.zeros((3, 4)), tmp_path / "mask", max_voxels=11)
    assert not (tmp_path / "mask").exists()


@pytest.mark.parametrize("threshold", [-0.1, 1.1, np.nan, np.inf, True, "bad"])
def test_invalid_normalized_entropy_thresholds_fail(threshold):
    with pytest.raises(ValueError, match="threshold"):
        identify_uncertain_patches(torch.ones((3, 4)), threshold=threshold)


def test_entropy_mask_shapes_endpoints_and_no_input_mutation():
    probabilities = torch.tensor([[0.0, 0.5, 1.0]], dtype=torch.float16)
    original = probabilities.clone()
    np.testing.assert_array_equal(
        identify_uncertain_patches(probabilities, threshold=0.2), [[0, 1, 0]]
    )
    assert identify_uncertain_patches(probabilities, threshold=1).sum() == 0
    torch.testing.assert_close(probabilities, original)
    with pytest.raises(ValueError, match="H/W"):
        identify_uncertain_patches(torch.zeros((1, 1, 3, 4)))
    with pytest.raises(ValueError, match="real"):
        identify_uncertain_patches(torch.ones((3, 4), dtype=torch.complex64))


@pytest.mark.parametrize("as_bool", [False, True])
def test_large_regional_uncertainty_bounds_entropy_scratch(monkeypatch, as_bool):
    probabilities = torch.rand((513, 512), generator=torch.Generator().manual_seed(7))
    probabilities[-1, :3] = torch.tensor([0.0, 0.5, 1.0])
    original = probabilities.clone()
    # A strided view retains the general path for the reference.
    strided = probabilities.T.contiguous().T
    expected = identify_uncertain_patches(strided, threshold=0.2)
    xlogy = torch.xlogy
    block_sizes = []

    def observe_entropy(left, right):
        block_sizes.append(left.numel())
        return xlogy(left, right)

    monkeypatch.setattr(torch, "xlogy", observe_entropy)
    actual = identify_uncertain_patches(probabilities, threshold=0.2, as_bool=as_bool)

    assert block_sizes == [262_144, 262_144, 512, 512]
    assert actual.is_contiguous()
    assert expected.dtype == torch.float32
    assert actual.dtype == (torch.bool if as_bool else torch.float32)
    torch.testing.assert_close(actual.float(), expected, rtol=0, atol=0)
    torch.testing.assert_close(probabilities, original, rtol=0, atol=0)
    probabilities[-1, -1] = float("nan")
    block_sizes.clear()
    with pytest.raises(ValueError, match="probabilities must be finite"):
        identify_uncertain_patches(probabilities)
    assert not block_sizes


def test_skipped_export_is_not_advertised_as_current(tmp_path, monkeypatch):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv.remove("--skip_active_learning")
    run()
    argv.append("--skip_active_learning")
    run()
    record = json.loads((tmp_path / "out/pred_1_2_3_13x11_meta.json").read_text())[
        "uncertainty_export"
    ]
    assert record["status"] == "SKIPPED" and record["path"] is None


def test_partial_shards_do_not_export_uncertainty_as_complete(tmp_path, monkeypatch):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv.remove("--skip_active_learning")
    argv.extend(["--num_parts", "2", "--part_id", "0"])
    run()
    record = json.loads(
        (tmp_path / "out/pred_1_2_3_13x11_part0of2_meta.json").read_text()
    )["uncertainty_export"]
    assert record["status"] == "INCOMPLETE" and record["path"] is None
    assert not list((tmp_path / "out").glob("*_uncertain"))


def test_invalid_uncertainty_destination_fails_before_model_work(tmp_path, monkeypatch):
    run, argv, created, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv.remove("--skip_active_learning")
    path = tmp_path / "out/pred_1_2_3_13x11_uncertain"
    path.parent.mkdir()
    path.symlink_to(tmp_path / "unrelated", target_is_directory=True)
    with pytest.raises(ValueError, match="directory"):
        run()
    assert not created
    assert not list(path.parent.glob("*.npy"))


def test_missing_optional_exporter_is_recorded(tmp_path, monkeypatch):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv.remove("--skip_active_learning")
    original_import = builtins.__import__

    def missing(name, *args, **kwargs):
        if name == "scripts.active_learning_sampler":
            raise ImportError("optional exporter unavailable")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", missing)
    run()
    record = json.loads((tmp_path / "out/pred_1_2_3_13x11_meta.json").read_text())[
        "uncertainty_export"
    ]
    assert record["status"] == "UNAVAILABLE" and record["path"] is None
    assert "optional exporter unavailable" in record["reason"]


@pytest.mark.parametrize("stage", ["chunks", "attributes"])
def test_prediction_mask_preparation_failure_preserves_previous_run(
    tmp_path, monkeypatch, stage
):
    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, "single")
    argv.remove("--skip_active_learning")
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    run()
    output = tmp_path / "out"
    assert (output / "region_meta.json").is_file()
    assert zarr.open(str(output / "region_uncertain"), mode="r")[:].sum() > 0

    def snapshot():
        return {
            str(path.relative_to(output)): path.read_bytes()
            for path in output.rglob("*")
            if path.is_file()
        }

    before = snapshot()
    checkpoint = torch.load(checkpoints[0], weights_only=True)
    checkpoint["model_state_dict"]["bias"].fill_(2)
    torch.save(checkpoint, checkpoints[0])
    write = zarr.Array.__setitem__
    update = zarr.attrs.Attributes.update

    def fail_after_chunk(array, key, values):
        write(array, key, values)
        if array.chunks == (1, 64, 64):
            raise OSError("mask storage failed")

    def fail_after_attributes(attributes, values):
        update(attributes, values)
        if "uncertainty_mask_contract" in values:
            raise OSError("mask storage failed")

    if stage == "chunks":
        monkeypatch.setattr(zarr.Array, "__setitem__", fail_after_chunk)
    else:
        monkeypatch.setattr(zarr.attrs.Attributes, "update", fail_after_attributes)
    with pytest.raises(OSError, match="mask storage failed"):
        run()

    assert snapshot() == before
    assert not list(output.glob(".*-*/"))


def test_long_regional_stem_can_publish_its_proofreader_mask(tmp_path, monkeypatch):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv.remove("--skip_active_learning")
    stem = "r" * 239
    argv.extend(["--artifact_stem", stem, "--disable_tta"])
    run()

    output = tmp_path / "out"
    record = json.loads((output / f"{stem}_meta.json").read_text())
    assert record["uncertainty_export"]["status"] == "EXPORTED"
    path = output / f"{stem}_uncertain"
    assert record["uncertainty_export"]["path"] == str(path)
    np.testing.assert_array_equal(zarr.open(str(path), mode="r")[:], 1)
    assert not list(output.glob(".*-*/"))


@pytest.mark.parametrize(
    "module", ["scripts.active_learning_sampler", "scripts.inference.predict"]
)
def test_module_launch_uses_its_own_core_with_a_foreign_editable_install(
    tmp_path, module
):
    foreign = tmp_path / "other/src/vesuvius_autoresearch/core"
    foreign.mkdir(parents=True)
    (foreign / "__init__.py").write_text(
        "raise RuntimeError('foreign checkout imported')\n"
    )
    repo = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-m", module, "--help"],
        cwd=repo,
        env={
            **os.environ,
            "PYTHONPATH": str(tmp_path / "other/src"),
            "CUDA_VISIBLE_DEVICES": "",
        },
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout.lower()


@pytest.mark.parametrize("path", ["", " ", "s3://bucket/mask", "file:///tmp/mask"])
def test_export_destinations_are_explicit_local_paths(tmp_path, monkeypatch, path):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match="local filesystem"):
        export_for_proofreader(np.ones((3, 4)), path)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("overwrite", ["False", 1, None])
def test_replacement_requires_a_boolean_flag(tmp_path, overwrite):
    with pytest.raises(ValueError, match="boolean"):
        export_for_proofreader(np.ones((3, 4)), tmp_path / "mask", overwrite=overwrite)
    assert not list(tmp_path.iterdir())


def test_a_single_source_path_cannot_be_misread_as_characters(tmp_path):
    with pytest.raises(ValueError, match="sequence"):
        export_for_proofreader(
            np.ones((3, 4)), tmp_path / "mask", sources=str(tmp_path / "ct.zarr")
        )
    assert not list(tmp_path.iterdir())


def test_replacement_is_refused_by_name_for_anything_but_a_mask_store(tmp_path):
    """overwrite=True replaces a bare 3D Zarr array only; anything else is named and left as it was."""
    plain, group, flat = tmp_path / "plain", tmp_path / "group", tmp_path / "flat"
    plain.mkdir()
    (plain / "notes.txt").write_text("keep")
    zarr.open_group(str(group), mode="w").attrs["kind"] = "group"
    zarr.open(str(flat), mode="w", shape=(3, 4), dtype="f4")
    before = {p: sorted(q.name for q in p.iterdir()) for p in (plain, group, flat)}
    for path in before:
        with pytest.raises(ValueError, match="bare 3D Zarr array"):
            uncertainty_artifacts.publish_mask(np.ones((3, 4)), path, overwrite=True)
    assert {p: sorted(q.name for q in p.iterdir()) for p in before} == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["flat", "group", "plain"]


def test_the_voxel_limit_admits_a_mask_of_exactly_that_size(tmp_path):
    mask = np.ones((1, 2, 2), np.uint8)
    record = uncertainty_artifacts.publish_mask(mask, tmp_path / "at", max_voxels=4)
    assert record["mask_voxels"] == 4 and record["status"] == "EXPORTED"
    with pytest.raises(ValueError, match="max_voxels=3"):
        uncertainty_artifacts.publish_mask(mask, tmp_path / "over", max_voxels=3)
    assert not (tmp_path / "over").exists()


@pytest.mark.parametrize("limit", [0, -1, True, 4.0, "4", None])
def test_the_voxel_limit_must_be_a_positive_integer(tmp_path, limit):
    with pytest.raises(ValueError, match="positive integer"):
        uncertainty_artifacts.publish_mask(
            np.ones((2, 2)), tmp_path / "mask", max_voxels=limit
        )
    assert not list(tmp_path.iterdir())


def test_a_masked_array_is_refused(tmp_path):
    """A masked array's hidden entries have no binary value to publish."""
    hidden = np.eye(3, 4, dtype=bool)
    masked = np.ma.masked_array(np.ones((3, 4), np.uint8), mask=hidden)
    with pytest.raises(ValueError, match="NumPy array"):
        uncertainty_artifacts.publish_mask(masked, tmp_path / "mask")
    assert not list(tmp_path.iterdir())


# --- review of #586: what a staged mask records, how it is stored, and its sources checked at publication --------


def test_a_sparse_mask_records_its_sizes_and_resolved_path_and_stores_only_uncertain_chunks(
    tmp_path,
):
    """A mask written through a linked folder is recorded at its resolved path, with every voxel counted apart from
    the uncertain ones. Only the chunks that hold an uncertain voxel are written; the rest stay at the fill of 0."""
    real = tmp_path / "real"
    real.mkdir()
    (tmp_path / "linked").symlink_to(real, target_is_directory=True)
    mask = np.zeros((2, 70, 130), dtype=bool)
    mask[1, 65:67, 3:5] = True
    record = uncertainty_artifacts.publish_mask(mask, tmp_path / "linked" / "mask")
    stored = (real / "mask").resolve()
    assert record == {
        "status": "EXPORTED",
        "path": str(stored),
        "shape_zyx": [2, 70, 130],
        "uncertain_voxels": 4,
        "mask_voxels": 2 * 70 * 130,
    }
    assert sorted(path.name for path in stored.iterdir()) == [
        ".zarray",
        ".zattrs",
        "1.1.0",
    ]
    np.testing.assert_array_equal(zarr.open(str(stored), mode="r")[:], mask)


def test_the_regional_mask_records_the_run_that_made_it(tmp_path, monkeypatch):
    """The single command stages its mask with the run's provenance, and records the scoring threshold with the
    export. Each value matches the completion record."""
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv.remove("--skip_active_learning")
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    run()
    output = tmp_path / "out"
    record = json.loads((output / "region_meta.json").read_text())
    export = record["uncertainty_export"]
    assert export["status"] == "EXPORTED"
    assert export["normalized_entropy_threshold"] == 0.2
    source = zarr.open(str(output / "region_uncertain"), mode="r").attrs["source"]
    assert source["artifact_stem"] == "region"
    assert source["coverage_fraction"] == record["coverage_fraction"] == 1.0
    assert source["normalized_entropy_threshold"] == 0.2
    assert source["score_kind"] == "normalized_binary_entropy"
    assert source["source_uri"] == argv[argv.index("--uri") + 1]


def test_a_checkpoint_link_retargeted_into_the_mask_while_installing_is_refused(
    tmp_path, monkeypatch
):
    """The mask is published after the other outputs are installed, and checks its destination against its sources
    once more. A checkpoint link retargeted into the mask while the preview is installed is refused there, so the
    mask, and the file the link now names, are left as they were."""
    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, "single")
    checkpoint = Path(checkpoints[0])
    link = tmp_path / "current.pt"
    link.symlink_to(checkpoint)
    argv[argv.index(str(checkpoint))] = str(link)
    argv.remove("--skip_active_learning")
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    run()
    mask = tmp_path / "out" / "region_uncertain"

    def snapshot():
        return {
            str(path.relative_to(mask)): path.read_bytes()
            for path in mask.rglob("*")
            if path.is_file()
        }

    before = snapshot()
    replace = Path.replace

    def retarget_while_installing(source, target):
        result = replace(source, target)
        if Path(target).name == "prediction.png" and link.resolve() == checkpoint:
            link.unlink()
            link.symlink_to(mask / ".zarray")
        return result

    monkeypatch.setattr(Path, "replace", retarget_while_installing)
    with pytest.raises(ValueError, match="artifact collision"):
        run()
    assert link.resolve() == (mask / ".zarray").resolve()
    assert snapshot() == before


# --- review of #608: the encoding is checked on the values that were converted, even for a direct view ---
def test_a_value_changed_after_conversion_is_still_validated_as_converted(
    tmp_path, monkeypatch
):
    """A native, contiguous mask is read through a direct view of the caller's array, not an iterator buffer. #608
    validates and converts one captured copy of each block, so a value changed after conversion cannot pass
    validation in place of the one that was converted and published."""
    path = tmp_path / "mask"
    original = np.ones((2, 3), dtype=np.bool_)
    export_for_proofreader(original, path)
    mask = np.zeros((4, 5), dtype=np.uint8)
    mask[1, 2] = 7
    not_equal = np.not_equal
    converted = []

    def change_after_conversion(values, encoding, **kwargs):
        result = not_equal(values, encoding, **kwargs)
        if encoding == 0 and not converted:
            converted.append(int(np.count_nonzero(result)))
            mask[1, 2] = 1
        return result

    monkeypatch.setattr(np, "not_equal", change_after_conversion)
    with pytest.raises(ValueError, match="finite binary"):
        export_for_proofreader(mask, path, overwrite=True)

    assert converted == [1]
    np.testing.assert_array_equal(zarr.open(str(path), mode="r")[:], original[None])
    assert list(tmp_path.iterdir()) == [path]


# --- review of #636: large maps keep the threshold, and only contiguous float32 H/W maps take the blocks ---
@pytest.mark.parametrize(
    "shape,dtype,threshold",
    [
        ((513, 512), torch.float32, 0.05),
        ((513, 512), torch.float32, 0.6),
        ((2, 513, 512), torch.float32, 0.2),
        ((513, 512), torch.float16, 0.2),
    ],
)
def test_large_uncertainty_maps_score_as_the_general_path(shape, dtype, threshold):
    """Each map exceeds one block. A float32 H/W map is scored in blocks and must keep the caller's threshold; a
    C/H/W map averages its channels and a float16 map is promoted, so neither may take the blocks."""
    generator = torch.Generator().manual_seed(11)
    probabilities = torch.rand(shape, generator=generator).to(dtype)
    # Reversing the last two axes twice gives a strided copy, which only the general path accepts.
    strided = probabilities.transpose(-1, -2).contiguous().transpose(-1, -2)
    expected = identify_uncertain_patches(strided, threshold=threshold)

    actual = identify_uncertain_patches(probabilities, threshold=threshold)

    assert actual.shape == shape[-2:]
    assert 0 < int(expected.sum()) < expected.numel()
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)


def test_entropy_is_scaled_to_one_bit_and_averaged_over_channels():
    """Scaled by ln 2, p = 0.03 scores 0.194 and p = 0.04 scores 0.242, either side of 0.2; unscaled, both fall
    below it. Channels of 0.5 and 0 average to 0.5, below 0.6, though one of them alone would exceed it."""
    pair = identify_uncertain_patches(torch.tensor([[0.03, 0.04]]), threshold=0.2)
    torch.testing.assert_close(pair, torch.tensor([[0.0, 1.0]]), rtol=0, atol=0)
    channels = torch.tensor([[[0.5]], [[0.0]]])
    assert identify_uncertain_patches(channels, threshold=0.6).tolist() == [[0.0]]
    assert identify_uncertain_patches(channels, threshold=0.4).tolist() == [[1.0]]


# --- review of #642: a boolean mask skips the numeric block loop, which since #645 no longer calls np.isin ---
@pytest.mark.parametrize("shape", [(70, 130), (1, 3, 70, 130)])
def test_boolean_mask_is_captured_without_the_numeric_block_loop(
    tmp_path, monkeypatch, shape
):
    """The numeric path validates 0/1 and 0/255 in blocks through np.nditer; a boolean mask needs no check and is
    captured in one pass, as #642 intended. #642's own test rejects np.isin, which #645 took out of that loop."""
    mask = np.zeros(shape, dtype=np.bool_)
    mask.reshape(-1)[[3, 7_000, mask.size - 1]] = True
    expected = mask.reshape(-1, *shape[-2:]).copy()

    def reject_block_loop(*args, **kwargs):
        pytest.fail("boolean mask was sent through the numeric block loop")

    with monkeypatch.context() as patched:
        patched.setattr(np, "nditer", reject_block_loop)
        record = export_for_proofreader(mask, tmp_path / "mask")

    assert record["uncertain_voxels"] == 3
    np.testing.assert_array_equal(
        zarr.open(str(tmp_path / "mask"), mode="r")[:], expected
    )


def test_boolean_snapshot_allocates_only_its_own_mask_sized_array():
    """#642 writes a boolean mask straight into the one preallocated snapshot. A copy of the source or a second
    result array would double the peak, which #642's audit entry measured at 16 MiB for a 4096 x 4096 mask."""
    import tracemalloc

    mask = np.zeros((2, 512, 1024), dtype=np.bool_)
    mask[1, 7, 9] = True
    tracemalloc.start()
    try:
        values = uncertainty_artifacts._binary_mask_snapshot(mask, mask.shape)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert not np.shares_memory(values, mask)
    np.testing.assert_array_equal(values, mask)
    assert mask.nbytes <= peak < 1.5 * mask.nbytes


# --- review of #645: one capture block and one comparison block, and only the capture is read ---
@pytest.mark.parametrize(
    "dtype,size,foreground",
    [
        (np.uint8, 3 * 262_144, 255),
        (np.float32, 3 * 262_144, 1),
        (np.float64, 1_000, 1),
    ],
)
def test_numeric_snapshot_allocates_one_block_of_each_buffer_sized_to_the_mask(
    dtype, size, foreground
):
    """#645 reuses one capture block in the mask's dtype and one boolean comparison block across all blocks, each no
    larger than the mask. A copy per block or a float64 capture adds at least a quarter MiB on a three-block mask, and
    full-size blocks for a small mask add over 2 MiB."""
    import tracemalloc

    mask = np.zeros((1, 1, size), dtype=dtype)
    mask[0, 0, [5, size // 2, size - 1]] = foreground
    block = min(size, 262_144)
    tracemalloc.start()
    try:
        values = uncertainty_artifacts._binary_mask_snapshot(mask, mask.shape)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    np.testing.assert_array_equal(values, mask != 0)
    buffers = values.nbytes + block * (mask.itemsize + 1)
    assert buffers <= peak < buffers + 65_536


def test_a_value_changed_to_an_invalid_one_after_conversion_is_not_read_back(
    tmp_path, monkeypatch
):
    """The mirror of #608's case: the encoding is read from the captured block, so a valid value the caller changes
    after conversion neither fails the check nor reaches the store."""
    mask = np.zeros((4, 5), dtype=np.uint8)
    mask[1, 2] = 1
    not_equal = np.not_equal
    converted = []

    def change_after_conversion(values, encoding, **kwargs):
        result = not_equal(values, encoding, **kwargs)
        if encoding == 0 and not converted:
            converted.append(int(np.count_nonzero(result)))
            mask[1, 2] = 7
        return result

    monkeypatch.setattr(np, "not_equal", change_after_conversion)
    record = export_for_proofreader(mask, tmp_path / "mask")

    assert converted == [1] and mask[1, 2] == 7
    assert record["uncertain_voxels"] == 1
    expected = np.zeros((1, 4, 5), dtype=np.float32)
    expected[0, 1, 2] = 1
    np.testing.assert_array_equal(
        zarr.open(str(tmp_path / "mask"), mode="r")[:], expected
    )
