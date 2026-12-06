"""Preflight refusals occur before voxel reads or replacement of outputs."""

import json
from pathlib import Path

import numpy as np
import pytest
import torch
import zarr
from test_volume_inference_contracts import setup_prediction

from scripts.inference import ensemble_predict as ensemble, predict as single


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_checkpoint_capture_limit_is_checked_before_loading(
    tmp_path, monkeypatch, mode
):
    run, argv, models, _, checkpoints = setup_prediction(tmp_path, monkeypatch, mode)
    checkpoint = Path(checkpoints[0])
    limit = checkpoint.stat().st_size - 1
    argv.extend(["--max_checkpoint_bytes", str(limit)])
    module = single if mode == "single" else ensemble

    def forbidden(*args, **kwargs):
        pytest.fail("oversized checkpoint reached deserialization, CUDA or CT setup")

    monkeypatch.setattr(module, "load_checkpoint", forbidden)
    monkeypatch.setattr(module, "FastVesuviusVolume", forbidden)
    monkeypatch.setattr(torch.cuda, "is_available", forbidden)
    with pytest.raises(ValueError, match=f"input exceeds {limit} bytes") as error:
        run()
    assert str(checkpoint) in str(error.value)
    assert not models and not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    ("axis", "value", "auto_z"), [("x", 23, False), ("x", 23, True), ("z", 5, False)]
)
def test_single_refuses_out_of_bounds_regions_before_building_model(
    tmp_path, monkeypatch, axis, value, auto_z
):
    run, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv[argv.index(f"--{axis}") + 1] = str(value)
    if auto_z:
        start = argv.index("--z")
        del argv[start : start + 2]

    with pytest.raises(ValueError, match="requested region exceeds volume shape"):
        run()

    assert not models
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("retarget", [False, True])
def test_auto_z_uses_one_reader_and_requires_a_stable_array(
    tmp_path, monkeypatch, retarget
):
    run, argv, models, volume, _ = setup_prediction(tmp_path, monkeypatch, "single")
    group = tmp_path / "linked.zarr"
    zarr.open_group(str(group), mode="w")
    level = group / "0"
    level.symlink_to(volume, target_is_directory=True)
    replacement = tmp_path / "replacement.zarr"
    zarr.open_array(str(replacement), mode="w", shape=(8, 24, 24), dtype="u1")[:] = 128
    argv[argv.index("--uri") + 1] = group.as_uri()
    start = argv.index("--z")
    del argv[start : start + 2]
    original = single.FastVesuviusVolume
    opened = []

    def track_open(*args, **kwargs):
        reader = original(*args, **kwargs)
        opened.append(reader.vol.path)
        if retarget and len(opened) == 1:
            level.unlink()
            level.symlink_to(replacement, target_is_directory=True)
        return reader

    monkeypatch.setattr(single, "FastVesuviusVolume", track_open)
    if retarget:
        with pytest.raises(RuntimeError, match="CT source selection changed"):
            run()
        assert not models
        assert not (tmp_path / "out").exists()
    else:
        run()
        assert models
    assert opened == [volume]


def test_auto_z_protects_the_original_group_when_two_groups_share_an_array(
    tmp_path, monkeypatch
):
    run, argv, models, volume, _ = setup_prediction(tmp_path, monkeypatch, "single")
    first, second = tmp_path / "first.zarr", tmp_path / "second.zarr"
    for group in (first, second):
        zarr.open_group(str(group), mode="w").attrs["group_name"] = group.name
        (group / "0").symlink_to(volume, target_is_directory=True)
    link = tmp_path / "current.zarr"
    link.symlink_to(first, target_is_directory=True)
    argv[argv.index("--uri") + 1] = link.as_uri()
    start = argv.index("--z")
    del argv[start : start + 2]
    metadata = first / ".zattrs"
    before = metadata.read_bytes()
    argv.extend(["--metadata_out", str(metadata)])
    original = single.FastVesuviusVolume

    def retarget_after_open(*args, **kwargs):
        reader = original(*args, **kwargs)
        link.unlink()
        link.symlink_to(second, target_is_directory=True)
        return reader

    monkeypatch.setattr(single, "FastVesuviusVolume", retarget_after_open)
    with pytest.raises(RuntimeError, match="CT source selection changed"):
        run()

    assert link.resolve() == second
    assert not models
    assert not (tmp_path / "out").exists()
    assert metadata.read_bytes() == before


@pytest.mark.parametrize(
    ("mode", "stage"),
    [
        ("ensemble", "setup"),
        ("ensemble", "inference"),
        ("single", "opening"),
        ("single", "inference"),
    ],
)
def test_prediction_rechecks_the_planned_ct_before_reading_and_publication(
    tmp_path, monkeypatch, mode, stage
):
    from test_volume_inference_contracts import ConstantHeads

    run, argv, models, volume, _ = setup_prediction(tmp_path, monkeypatch, mode)
    group = tmp_path / "linked.zarr"
    zarr.open_group(str(group), mode="w")
    level = group / "0"
    level.symlink_to(volume, target_is_directory=True)
    argv[argv.index("--uri") + 1] = group.as_uri()
    argv.extend(["--artifact_stem", "region"])
    output = tmp_path / "out"
    output.mkdir()
    metadata = output / "region_meta.json"
    metadata.write_bytes(b"prior metadata")
    export = output / "region_ink.zarr"
    replacement = export / "0"
    zarr.open_group(str(export), mode="w").create_dataset(
        "0", shape=(6, 24, 24), dtype="u1"
    )[:] = 128
    before = {path: path.read_bytes() for path in output.rglob("*") if path.is_file()}

    def retarget(original):
        def call(*args, **kwargs):
            if level.resolve() != replacement:
                level.unlink()
                level.symlink_to(replacement, target_is_directory=True)
            return original(*args, **kwargs)

        return call

    if stage == "setup":
        monkeypatch.setattr(
            ensemble, "build_inference_model", retarget(ensemble.build_inference_model)
        )
        monkeypatch.setattr(
            zarr.Array,
            "__getitem__",
            lambda *a, **k: pytest.fail("CT voxels requested"),
        )
    elif stage == "opening":
        monkeypatch.setattr(
            single, "FastVesuviusVolume", retarget(single.FastVesuviusVolume)
        )
    else:
        monkeypatch.setattr(ConstantHeads, "forward", retarget(ConstantHeads.forward))

    with pytest.raises(RuntimeError, match="CT source selection changed"):
        run()

    assert len(models) == (0 if stage == "opening" else 1)
    assert any(model.inputs for model in models) == (stage == "inference")
    assert level.resolve() == replacement
    after = {path: path.read_bytes() for path in output.rglob("*") if path.is_file()}
    assert after == before


@pytest.mark.parametrize(
    "mode,skip_uncertainty", [("single", False), ("single", True), ("ensemble", True)]
)
@pytest.mark.parametrize("sharded", [False, True])
def test_large_region_is_refused_before_model_or_ct_work(
    tmp_path, monkeypatch, mode, sharded, skip_uncertainty
):
    run, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    if mode == "single" and not skip_uncertainty:
        argv.remove("--skip_active_learning")
    if mode == "single":
        start = argv.index("--z")
        del argv[start : start + 2]
    argv[argv.index("--width") + 1] = "100000"
    argv[argv.index("--height") + 1] = "100000"
    if sharded:
        argv.extend(["--num_parts", "2"])
    output = tmp_path / "out"
    output.mkdir()
    old = output / "region_meta.json"
    old.write_bytes(b"preserve previous record")
    argv.extend(["--artifact_stem", "region"])

    def unexpected_read(*args, **kwargs):
        pytest.fail("over-budget region reached CT metadata/payload reads")

    monkeypatch.setattr(
        single if mode == "single" else ensemble, "FastVesuviusVolume", unexpected_read
    )
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    loaded = []
    load = torch.load

    def cpu_checkpoint(*args, **kwargs):
        assert str(kwargs.get("map_location")) == "cpu"
        loaded.append(True)
        return load(*args, **kwargs)

    monkeypatch.setattr(torch, "load", cpu_checkpoint)
    with pytest.raises(ValueError, match="max_accumulator_bytes"):
        run()
    assert loaded and not models
    assert old.read_bytes() == b"preserve previous record"
    assert list(output.iterdir()) == [old]


@pytest.mark.parametrize(
    "mode,auto_z", [("single", False), ("single", True), ("ensemble", False)]
)
def test_oversized_ct_storage_chunk_leaves_prior_outputs_intact(
    tmp_path, monkeypatch, mode, auto_z
):
    run, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    source = tmp_path / "input.zarr"
    group = zarr.open_group(str(source), mode="w")
    group.create_dataset("0", shape=(6, 24, 24), chunks=(6, 2048, 3072), dtype=">u2")
    argv[argv.index("--uri") + 1] = source.as_uri()
    if auto_z:
        start = argv.index("--z")
        del argv[start : start + 2]
    argv.extend(["--artifact_stem", "region"])
    output = tmp_path / "out"
    output.mkdir()
    previous = output / "region_meta.json"
    previous.write_bytes(b"previous prediction")

    def unexpected_read(*args, **kwargs):
        pytest.fail("over-budget CT chunk reached voxel reads")

    monkeypatch.setattr(zarr.Array, "__getitem__", unexpected_read)
    if mode == "ensemble":
        monkeypatch.setattr(
            torch.cuda,
            "is_available",
            lambda: pytest.fail("CUDA probed before CT preflight"),
        )
    with pytest.raises(
        ValueError, match="75497472.*--max_decoded_chunk_bytes=67108864"
    ) as exc:
        run()

    assert str(source / "0") in str(exc.value)
    assert not models
    assert previous.read_bytes() == b"previous prediction"
    assert list(output.iterdir()) == [previous]


@pytest.mark.parametrize(
    ("mode", "use_ridges", "layers", "volume_depth", "required_bytes"),
    [("single", False, 129, 129, 541065216), ("ensemble", True, 64, 72, 603979776)],
)
def test_oversized_tile_is_refused_before_model_build_or_voxel_reads(
    tmp_path, monkeypatch, mode, use_ridges, layers, volume_depth, required_bytes
):
    config = {
        "patch_size": 1024,
        "num_layers": layers,
        "base_feat": 4,
        "use_ridges": use_ridges,
    }
    run, argv, models, source, _ = setup_prediction(
        tmp_path, monkeypatch, mode, [config]
    )
    zarr.open_array(
        str(source),
        mode="w",
        shape=(volume_depth, 1024, 1024),
        chunks=(2, 8, 8),
        dtype="u1",
    )
    for flag, value in (
        ("--width", "1024"),
        ("--height", "1024"),
        ("--z", "0"),
        ("--y", "0"),
        ("--x", "0"),
    ):
        argv[argv.index(flag) + 1] = value

    def forbidden(*args, **kwargs):
        pytest.fail("oversized input reached CUDA or voxel reads")

    monkeypatch.setattr(torch.cuda, "is_available", forbidden)
    monkeypatch.setattr(zarr.Array, "__getitem__", forbidden)
    with pytest.raises(
        ValueError, match=rf"{required_bytes}.*--max_tile_input_bytes=536870912"
    ):
        run()
    assert not models and not (tmp_path / "out").exists()


def test_ensemble_rechecks_tile_input_when_a_later_member_enables_ridges(
    tmp_path, monkeypatch
):
    config = {"patch_size": 8, "num_layers": 2, "base_feat": 4}
    other = config | {"num_layers": 4, "use_ridges": True}
    run, argv, models, _, _ = setup_prediction(
        tmp_path, monkeypatch, "ensemble", [config, other]
    )
    argv.extend(["--max_tile_input_bytes", "3071"])
    with pytest.raises(ValueError, match=r"3072.*--max_tile_input_bytes=3071"):
        run()
    assert [model.layers for model in models] == [2] and not models[0].inputs
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_explicit_budget_is_recorded_and_allocations_are_float32(
    tmp_path, monkeypatch, mode
):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--max_accumulator_bytes", "1716", "--artifact_stem", "region"])
    argv.extend(["--max_decoded_chunk_bytes", "128"])
    argv.extend(["--max_tile_input_bytes", "512"])
    previous = torch.get_default_dtype()
    try:
        torch.set_default_dtype(torch.float64)
        run()
    finally:
        torch.set_default_dtype(previous)
    metadata = json.loads((tmp_path / "out/region_meta.json").read_text())
    assert metadata["resource_plan"]["accumulator_bytes"] == 1716
    assert metadata["resource_plan"]["max_accumulator_bytes"] == 1716
    assert not metadata["resource_plan"]["whole_process_peak_estimated"]
    assert metadata["resource_plan"]["decoded_ct_chunk"] == {
        "shape_zyx": [2, 8, 8],
        "dtype": "|u1",
        "bytes": 128,
        "max_bytes": 128,
    }
    assert metadata["resource_plan"]["tile_input"] == {
        "patch_size": 8,
        "model_layers": 2,
        "context_layers": 2,
        "channels": 1,
        "dtype": "float32",
        "bytes": 512,
        "max_bytes": 512,
    }
    for name in ("ink", "fiber"):
        array = np.load(tmp_path / f"out/region_{name}.npy")
        assert array.dtype == np.float32
        np.testing.assert_allclose(array, 0.5)


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_default_region_budget_uses_the_checkpoint_patch(tmp_path, monkeypatch, mode):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    for option in ("--width", "--height"):
        start = argv.index(option)
        del argv[start : start + 2]
    argv.extend(["--max_accumulator_bytes", "768", "--artifact_stem", "region"])
    run()
    record = json.loads((tmp_path / "out/region_meta.json").read_text())
    assert record["resource_plan"]["width"] == 8
    assert record["resource_plan"]["height"] == 8
    assert record["resource_plan"]["accumulator_bytes"] == 768


def test_the_reader_that_supplies_the_voxels_must_be_the_planned_array(
    tmp_path, monkeypatch
):
    """With --z given, the CT is opened once, from the planned array's resolved path. If that path is swapped for a
    link while it opens and put back after, the plan and a fresh selection both still name the planned array. Only
    the reader's own path shows it opened another, so that check alone refuses before any model is built."""
    run, argv, models, volume, _ = setup_prediction(tmp_path, monkeypatch, "single")
    replacement = tmp_path / "replacement.zarr"
    zarr.open_array(str(replacement), mode="w", shape=(6, 24, 24), dtype="u1")[:] = 128
    held = tmp_path / "held.zarr"
    original = single.FastVesuviusVolume

    def swap_while_opening(*args, **kwargs):
        volume.rename(held)
        volume.symlink_to(replacement, target_is_directory=True)
        try:
            return original(*args, **kwargs)
        finally:
            volume.unlink()
            held.rename(volume)

    monkeypatch.setattr(single, "FastVesuviusVolume", swap_while_opening)
    with pytest.raises(RuntimeError, match="changed while opening the regional volume"):
        run()
    assert not models
    assert not (tmp_path / "out").exists()


def test_auto_z_opens_the_selected_array_not_the_link_again(tmp_path, monkeypatch):
    """Automatic depth selection resolves the level-0 link once and opens that array by its own path. A link
    pointed elsewhere only while the reader opens, then back, does not move the reader or stop the run."""
    run, argv, models, volume, _ = setup_prediction(tmp_path, monkeypatch, "single")
    group = tmp_path / "linked.zarr"
    zarr.open_group(str(group), mode="w")
    level = group / "0"
    level.symlink_to(volume, target_is_directory=True)
    replacement = tmp_path / "replacement.zarr"
    zarr.open_array(str(replacement), mode="w", shape=(8, 24, 24), dtype="u1")[:] = 128
    argv[argv.index("--uri") + 1] = group.as_uri()
    start = argv.index("--z")
    del argv[start : start + 2]
    original = single.FastVesuviusVolume
    opened = []

    def flip_while_opening(*args, **kwargs):
        level.unlink()
        level.symlink_to(replacement, target_is_directory=True)
        try:
            reader = original(*args, **kwargs)
        finally:
            level.unlink()
            level.symlink_to(volume, target_is_directory=True)
        opened.append(reader.vol.path)
        return reader

    monkeypatch.setattr(single, "FastVesuviusVolume", flip_while_opening)
    run()
    assert models
    assert opened == [volume]


# --- review of #570: the ensemble's bounds, reader and source checks, each on its own ----------------------------


def _ensemble_run(tmp_path, monkeypatch, depths=(2, 3)):
    configs = [
        {"patch_size": 8, "num_layers": depth, "base_feat": 4} for depth in depths
    ]
    return setup_prediction(tmp_path, monkeypatch, "ensemble", configs)


@pytest.mark.parametrize(
    ("depths", "option", "value", "built_depths"),
    [
        ((2, 3), "--x", "12", []),
        ((3, 2), "--z", "4", []),
        ((2, 3), "--z", "4", [2]),
    ],
)
def test_the_ensemble_checks_each_members_volume_bounds_before_building_it(
    tmp_path, monkeypatch, depths, option, value, built_depths
):
    """At z 4, two layers fit in the six-slice volume and three do not."""
    run, argv, models, _, _ = _ensemble_run(tmp_path, monkeypatch, depths)
    argv[argv.index(option) + 1] = value
    with pytest.raises(
        ValueError, match=r"requested region exceeds volume shape \(6, 24, 24\)"
    ):
        run()
    assert [model.layers for model in models] == built_depths
    assert not any(model.inputs for model in models)
    assert not (tmp_path / "out").exists()


def test_the_ensemble_refuses_a_volume_replaced_as_it_is_opened(tmp_path, monkeypatch):
    run, _, models, volume, _ = _ensemble_run(tmp_path, monkeypatch)
    replacement = tmp_path / "replacement.zarr"
    zarr.open_array(str(replacement), mode="w", shape=(6, 24, 24), dtype="u1")[:] = 128
    reader = ensemble.FastVesuviusVolume

    def replace_then_open(*args, **kwargs):
        volume.rename(tmp_path / "original.zarr")
        volume.symlink_to(replacement, target_is_directory=True)
        return reader(*args, **kwargs)

    monkeypatch.setattr(ensemble, "FastVesuviusVolume", replace_then_open)
    with pytest.raises(
        RuntimeError,
        match="CT source selection changed while opening the ensemble volume",
    ):
        run()
    assert not models
    assert not (tmp_path / "out").exists()


def _linked_level(tmp_path, argv, volume):
    """Point the run at an OME group whose level 0 links to the volume, beside a prior record; return a function that
    moves that link to a replacement array, and the record."""
    group = tmp_path / "linked.zarr"
    zarr.open_group(str(group), mode="w")
    level = group / "0"
    level.symlink_to(volume, target_is_directory=True)
    replacement = tmp_path / "replacement.zarr"
    zarr.open_array(str(replacement), mode="w", shape=(6, 24, 24), dtype="u1")[:] = 128
    argv[argv.index("--uri") + 1] = group.as_uri()
    argv.extend(["--artifact_stem", "region"])
    output = tmp_path / "out"
    output.mkdir()
    metadata = output / "region_meta.json"
    metadata.write_bytes(b"prior metadata")

    def retarget():
        if level.resolve() != replacement:
            level.unlink()
            level.symlink_to(replacement, target_is_directory=True)

    return retarget, metadata


def test_the_ensemble_rechecks_the_ct_after_inference_before_any_output_is_staged(
    tmp_path, monkeypatch
):
    from test_volume_inference_contracts import ConstantHeads

    run, argv, models, volume, _ = _ensemble_run(tmp_path, monkeypatch)
    retarget, metadata = _linked_level(tmp_path, argv, volume)
    forward = ConstantHeads.forward

    def retarget_during_inference(self, *args, **kwargs):
        retarget()
        return forward(self, *args, **kwargs)

    stage = ensemble.stage_regional_outputs
    staged = []

    def recording_stage(*args, **kwargs):
        staged.append(args[0])
        return stage(*args, **kwargs)

    monkeypatch.setattr(ConstantHeads, "forward", retarget_during_inference)
    monkeypatch.setattr(ensemble, "stage_regional_outputs", recording_stage)
    with pytest.raises(
        RuntimeError, match="CT source selection changed after regional output planning"
    ):
        run()
    assert all(model.inputs for model in models) and staged == []
    assert (
        list(metadata.parent.iterdir()) == [metadata]
        and metadata.read_bytes() == b"prior metadata"
    )


def test_the_ensemble_rechecks_the_ct_after_staging_before_anything_is_published(
    tmp_path, monkeypatch
):
    run, argv, _, volume, _ = _ensemble_run(tmp_path, monkeypatch)
    retarget, metadata = _linked_level(tmp_path, argv, volume)
    stats = ensemble.probability_stats

    def retarget_while_staging(*args, **kwargs):
        retarget()
        return stats(*args, **kwargs)

    monkeypatch.setattr(ensemble, "probability_stats", retarget_while_staging)
    with pytest.raises(
        RuntimeError, match="CT source selection changed after regional output planning"
    ):
        run()
    assert (
        list(metadata.parent.iterdir()) == [metadata]
        and metadata.read_bytes() == b"prior metadata"
    )


def test_the_plan_refuses_another_group_even_with_the_same_level_zero(tmp_path):
    """Two OME groups whose level 0 is the same array: the plan names the group it planned, so moving the requested
    link to the other group is a change of source, though the array read would be the same."""
    from scripts.regional_prediction_artifacts import RegionalArtifactPlan

    array = tmp_path / "ct.zarr"
    zarr.open_array(str(array), mode="w", shape=(6, 24, 24), dtype="u1")
    groups = []
    for name in ("a.zarr", "b.zarr"):
        group = tmp_path / name
        zarr.open_group(str(group), mode="w")
        (group / "0").symlink_to(array, target_is_directory=True)
        groups.append(group)
    link = tmp_path / "current.zarr"
    link.symlink_to(groups[0], target_is_directory=True)
    plan = RegionalArtifactPlan.create(
        "region", tmp_path / "out" / "region.png", None, str(link), []
    )
    plan.validate_source_selection(str(link))
    link.unlink()
    link.symlink_to(groups[1], target_is_directory=True)
    with pytest.raises(
        RuntimeError, match="CT source selection changed after regional output planning"
    ):
        plan.validate_source_selection(str(link))


# --- review of #571: a single prediction's CT checks, each on its own --------------------------------------------


@pytest.mark.parametrize("spelling", ["relative", "link"])
def test_automatic_depth_accepts_a_ct_named_by_a_relative_path_or_a_link(
    tmp_path, monkeypatch, spelling
):
    """The CT chosen for automatic depth is compared with the plan's resolved CT, so a relative or linked name of the
    same volume is the same choice. With no depth band, a 6-slice volume and 2 layers start at z 2."""
    run, argv, models, volume, _ = setup_prediction(tmp_path, monkeypatch, "single")
    if spelling == "link":
        (tmp_path / "current.zarr").symlink_to(volume, target_is_directory=True)
    argv[argv.index("--uri") + 1] = (
        "current.zarr" if spelling == "link" else volume.name
    )
    start = argv.index("--z")
    del argv[start : start + 2]
    run()
    assert len(models) == 1 and models[0].inputs
    record = json.loads(next((tmp_path / "out").glob("*_meta.json")).read_text())
    assert record["z"] == 2 and record["position_xyz"] == [3, 2, 2]


def test_a_single_prediction_rechecks_the_ct_after_inference_before_any_output_is_staged(
    tmp_path, monkeypatch
):
    from test_volume_inference_contracts import ConstantHeads

    run, argv, models, volume, _ = setup_prediction(tmp_path, monkeypatch, "single")
    retarget, metadata = _linked_level(tmp_path, argv, volume)
    forward = ConstantHeads.forward

    def retarget_during_inference(self, *args, **kwargs):
        retarget()
        return forward(self, *args, **kwargs)

    stage = single.stage_regional_outputs
    staged = []

    def recording_stage(*args, **kwargs):
        staged.append(args[0])
        return stage(*args, **kwargs)

    monkeypatch.setattr(ConstantHeads, "forward", retarget_during_inference)
    monkeypatch.setattr(single, "stage_regional_outputs", recording_stage)
    with pytest.raises(
        RuntimeError, match="CT source selection changed after regional output planning"
    ):
        run()
    assert len(models) == 1 and models[0].inputs and staged == []
    assert (
        list(metadata.parent.iterdir()) == [metadata]
        and metadata.read_bytes() == b"prior metadata"
    )


def test_a_single_prediction_rechecks_the_ct_after_staging_before_anything_is_published(
    tmp_path, monkeypatch
):
    run, argv, _, volume, _ = setup_prediction(tmp_path, monkeypatch, "single")
    retarget, metadata = _linked_level(tmp_path, argv, volume)
    stats = single.probability_stats

    def retarget_while_staging(*args, **kwargs):
        retarget()
        return stats(*args, **kwargs)

    monkeypatch.setattr(single, "probability_stats", retarget_while_staging)
    with pytest.raises(
        RuntimeError, match="CT source selection changed after regional output planning"
    ):
        run()
    assert (
        list(metadata.parent.iterdir()) == [metadata]
        and metadata.read_bytes() == b"prior metadata"
    )
