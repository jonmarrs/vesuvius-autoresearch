"""Regional exports must keep model/data inputs and every artifact distinct."""

import hashlib
import io
import json
import os
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch
import zarr
from test_volume_inference_contracts import setup_prediction

from scripts.regional_prediction_artifacts import RegionalArtifactPlan


def _tree(root):
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def _change_fixture_weights(path):
    checkpoint = torch.load(path, weights_only=True)
    checkpoint["model_state_dict"]["bias"].fill_(2)
    torch.save(checkpoint, path)


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("collision", ["checkpoint", "ink_array"])
def test_custom_metadata_cannot_replace_an_input_or_prediction(
    tmp_path, monkeypatch, mode, collision
):
    run, argv, models, _, checkpoints = setup_prediction(tmp_path, monkeypatch, mode)
    stem = "region"
    argv.extend(["--artifact_stem", stem])
    target = (
        Path(checkpoints[0])
        if collision == "checkpoint"
        else tmp_path / "out" / f"{stem}_ink.npy"
    )
    argv.extend(["--metadata_out", str(target)])
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="artifact collision"):
        run()
    assert not models
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("metadata_overlaps_checkpoint", [False, True])
def test_prediction_binds_a_retargeted_checkpoint_link_to_loaded_weights(
    tmp_path, monkeypatch, mode, metadata_overlaps_checkpoint
):
    from scripts.inference import ensemble_predict, predict

    configs = None
    if mode == "ensemble":
        configs = [
            {"patch_size": 8, "num_layers": depth, "base_feat": 4} for depth in (2, 3)
        ]
    run, argv, models, _, checkpoints = setup_prediction(
        tmp_path, monkeypatch, mode, configs
    )
    selected_index = 0 if metadata_overlaps_checkpoint else len(checkpoints) - 1
    checkpoint = Path(checkpoints[selected_index])
    original_bytes = checkpoint.read_bytes()
    replacement = tmp_path / "replacement.pt"
    replacement.write_bytes(b"a different checkpoint target")
    link = tmp_path / "current.pt"
    link.symlink_to(checkpoint)
    argv[argv.index(str(checkpoint))] = str(link)
    metadata = checkpoint if metadata_overlaps_checkpoint else tmp_path / "meta.json"
    argv.extend(["--metadata_out", str(metadata)])
    module = predict if mode == "single" else ensemble_predict
    load_checkpoint = module.load_checkpoint
    loaded_count = 0

    def retarget_after_loading(*args, **kwargs):
        nonlocal loaded_count
        loaded = load_checkpoint(*args, **kwargs)
        loaded_count += 1
        if loaded_count == selected_index + 1:
            link.unlink()
            link.symlink_to(replacement)
        return loaded

    monkeypatch.setattr(module, "load_checkpoint", retarget_after_loading)
    if metadata_overlaps_checkpoint:
        with pytest.raises(ValueError, match="artifact collision"):
            run()
        assert not models
        assert not (tmp_path / "out").exists()
    else:
        run()
        record = json.loads(metadata.read_text())
        if mode == "ensemble":
            assert record["ensemble_checkpoints"] == checkpoints
        else:
            assert record["checkpoint_path"] == str(checkpoint)
            assert (
                record["checkpoint_sha256"]
                == hashlib.sha256(original_bytes).hexdigest()
            )
            assert record["resource_plan"]["checkpoint_capture"] == {
                "max_bytes": 4 * 1024**3,
                "sizes_bytes": [len(original_bytes)],
            }
    assert link.resolve() == replacement
    assert checkpoint.read_bytes() == original_bytes
    assert replacement.read_bytes() == b"a different checkpoint target"


def test_single_prediction_records_the_capture_not_a_later_read_of_its_link(
    tmp_path, monkeypatch
):
    # Once captured, the link moves and the old target is rewritten; the record keeps the capture.
    from scripts.inference import predict

    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, "single")
    checkpoint = Path(checkpoints[0])
    original_bytes = checkpoint.read_bytes()
    replacement = tmp_path / "replacement.pt"
    replacement.write_bytes(original_bytes)
    link = tmp_path / "current.pt"
    link.symlink_to(checkpoint)
    argv[argv.index(str(checkpoint))] = str(link)
    metadata = tmp_path / "meta.json"
    argv.extend(["--metadata_out", str(metadata)])
    capture = predict.capture_stream

    @contextmanager
    def retarget_after_capture(*args):
        with capture(*args) as captured:
            link.unlink()
            link.symlink_to(replacement)
            checkpoint.write_bytes(b"rewritten after capture")
            yield captured

    monkeypatch.setattr(predict, "capture_stream", retarget_after_capture)
    run()
    record = json.loads(metadata.read_text())
    assert record["checkpoint_path"] == str(checkpoint)
    assert record["checkpoint_sha256"] == hashlib.sha256(original_bytes).hexdigest()


def test_ensemble_records_the_digest_of_each_loaded_snapshot(tmp_path, monkeypatch):
    config = {"patch_size": 8, "num_layers": 2, "base_feat": 4}
    run, argv, models, _, checkpoints = setup_prediction(
        tmp_path, monkeypatch, "ensemble", [config, config]
    )
    paths = [Path(path) for path in checkpoints]
    load = torch.load
    originals = []
    for index, path in enumerate(paths):
        checkpoint = load(path, weights_only=True)
        checkpoint["model_state_dict"]["bias"].fill_(index)
        if index:
            checkpoint["unused_optimizer"] = torch.zeros(9 * 1024**2, dtype=torch.uint8)
        torch.save(checkpoint, path)
        originals.append(checkpoint)
    digests = [hashlib.sha256(path.read_bytes()).hexdigest() for path in paths]
    sizes = [path.stat().st_size for path in paths]
    argv.extend(["--max_checkpoint_bytes", str(max(sizes))])
    streams = []

    def replace_before_decode(stream, **kwargs):
        index = len(streams)
        if streams:
            assert streams[-1].closed
        streams.append(stream)
        checkpoint = originals[index]
        checkpoint["model_state_dict"]["bias"].fill_(2)
        torch.save(checkpoint, paths[index])
        return load(stream, **kwargs)

    monkeypatch.setattr(torch, "load", replace_before_decode)
    run()

    assert [model.bias.item() for model in models] == [0, 1]
    record = json.loads(next((tmp_path / "out").glob("*_meta.json")).read_text())
    assert record["ensemble_checkpoints"] == checkpoints
    assert record["ensemble_checkpoint_sha256s"] == digests
    assert record["resource_plan"]["checkpoint_capture"] == {
        "max_bytes": max(sizes),
        "sizes_bytes": sizes,
    }
    assert all(
        digest != hashlib.sha256(path.read_bytes()).hexdigest()
        for path, digest in zip(paths, digests, strict=True)
    )
    assert len(streams) == 2 and all(stream.closed for stream in streams)
    assert isinstance(streams[0], io.BytesIO)
    assert not isinstance(streams[1], io.BytesIO)
    assert sizes[0] < 8 * 1024**2 < sizes[1]


def test_ensemble_refuses_a_member_redirected_after_preflight(tmp_path, monkeypatch):
    from scripts.inference import ensemble_predict

    config = {"patch_size": 8, "num_layers": 2, "base_feat": 4}
    run, _, models, _, checkpoints = setup_prediction(
        tmp_path, monkeypatch, "ensemble", [config, config]
    )
    second = Path(checkpoints[1])
    replacement = second.with_name("replacement.pt")
    replacement.write_bytes(second.read_bytes())
    load = ensemble_predict.load_checkpoint

    def redirect_after_decode(*args, **kwargs):
        result = load(*args, **kwargs)
        if not second.is_symlink():
            second.unlink()
            second.symlink_to(replacement)
        return result

    monkeypatch.setattr(ensemble_predict, "load_checkpoint", redirect_after_decode)
    with pytest.raises(RuntimeError, match="ensemble checkpoint selection changed"):
        run()
    assert len(models) == 1
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_prediction_rechecks_the_requested_checkpoint_link_before_writes(
    tmp_path, monkeypatch, mode
):
    from test_volume_inference_contracts import ConstantHeads

    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, mode)
    checkpoint = Path(checkpoints[0])
    link = tmp_path / "current.pt"
    link.symlink_to(checkpoint)
    argv[argv.index(str(checkpoint))] = str(link)
    out = tmp_path / "out"
    out.mkdir()
    canonical = out / "region_meta.json"
    canonical.write_text("previous completed metadata")
    replacement = tmp_path / "replacement.pt"
    replacement.write_bytes(checkpoint.read_bytes())
    argv.extend(["--artifact_stem", "region", "--metadata_out", str(replacement)])
    before = _tree(tmp_path)
    forward = ConstantHeads.forward

    def retarget_during_inference(self, *args, **kwargs):
        if link.resolve() != replacement:
            link.unlink()
            link.symlink_to(replacement)
        return forward(self, *args, **kwargs)

    monkeypatch.setattr(ConstantHeads, "forward", retarget_during_inference)
    with pytest.raises(ValueError, match="artifact collision"):
        run()
    assert link.resolve() == replacement
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("option", ["--metadata_out", "--output_img"])
def test_outputs_cannot_be_written_inside_the_source_volume(
    tmp_path, monkeypatch, mode, option
):
    run, argv, models, volume, _ = setup_prediction(tmp_path, monkeypatch, mode)
    target = volume / "custom.png"
    if option in argv:
        argv[argv.index(option) + 1] = str(target)
    else:
        argv.extend([option, str(target)])
    argv[argv.index("--uri") + 1] = volume.as_uri()
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="artifact collision"):
        run()
    assert _tree(tmp_path) == before
    assert not any(model.inputs for model in models)


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("kind", ["symlink", "hardlink", "fifo", "nested_link"])
def test_existing_unsafe_outputs_are_refused_before_inference(
    tmp_path, monkeypatch, mode, kind
):
    run, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region"])
    external = tmp_path / "unrelated"
    external.write_bytes(b"preserve unrelated bytes")
    dest = tmp_path / "out/region_ink.npy"
    dest.parent.mkdir()
    if kind == "symlink":
        dest.symlink_to(external)
    elif kind == "hardlink":
        os.link(external, dest)
    elif kind == "fifo":
        os.mkfifo(dest)
    else:
        dest = tmp_path / "out/region_ink.zarr/0/chunk"
        dest.parent.mkdir(parents=True)
        dest.symlink_to(external)
    with pytest.raises(ValueError, match="nonsymlink"):
        run()
    assert external.read_bytes() == b"preserve unrelated bytes"
    assert not any(model.inputs for model in models)


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_custom_visualization_cannot_replace_the_ink_preview(
    tmp_path, monkeypatch, mode
):
    run, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region"])
    argv[argv.index("--output_img") + 1] = str(tmp_path / "out/region_ink.png")
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="artifact collision"):
        run()
    assert _tree(tmp_path) == before
    assert not any(model.inputs for model in models)


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_output_plan_is_rechecked_before_invalidating_old_metadata(
    tmp_path, monkeypatch, mode
):
    from test_volume_inference_contracts import ConstantHeads

    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region"])
    output = tmp_path / "out"
    output.mkdir()
    metadata = output / "region_meta.json"
    metadata.write_text("previous completed metadata")
    checkpoint = Path(checkpoints[0])
    before = checkpoint.read_bytes()
    forward = ConstantHeads.forward

    def redirect_during_inference(self, *args, **kwargs):
        target = output / "region_ink.npy"
        if not target.is_symlink():
            target.symlink_to(checkpoint)
        return forward(self, *args, **kwargs)

    monkeypatch.setattr(ConstantHeads, "forward", redirect_during_inference)
    with pytest.raises(ValueError, match="artifact collision"):
        run()
    assert checkpoint.read_bytes() == before
    assert metadata.read_text() == "previous completed metadata"


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("kind", ["ink", "fiber", "weight"])
def test_interrupted_array_save_preserves_the_previous_run(
    tmp_path, monkeypatch, mode, kind
):
    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--num_parts", "2", "--disable_tta"])
    run()
    output = tmp_path / "out"
    before = _tree(output)
    _change_fixture_weights(checkpoints[0])
    assert (output / "region_part0of2_meta.json").is_file()
    order = ("ink", "fiber", "weight")
    save = np.save
    count = 0
    attempts = []

    def fail_after_partial_save(file, array, **kwargs):
        nonlocal count
        count += 1
        if count != order.index(kind) + 1:
            return save(file, array, **kwargs)
        attempts.append(Path(file))
        Path(file).write_bytes(b"partial NPY")
        raise OSError("interrupted array save")

    monkeypatch.setattr(np, "save", fail_after_partial_save)
    with pytest.raises(OSError, match="interrupted array save"):
        run()

    assert len(attempts) == 1 and not attempts[0].exists()
    assert not list(output.glob(".prediction-zarr-*"))
    assert _tree(output) == before


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("kind", ["ink", "fiber"])
def test_interrupted_png_save_preserves_the_previous_run(
    tmp_path, monkeypatch, mode, kind
):
    from PIL import Image

    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    run()
    output = tmp_path / "out"
    before = _tree(output)
    _change_fixture_weights(checkpoints[0])
    assert (output / "region_meta.json").is_file()
    save = Image.Image.save
    grayscale_exports = []

    def fail_after_partial_save(image, file, *args, **kwargs):
        if image.mode == "L" and image.size == (13, 11):
            grayscale_exports.append(Path(file))
            if len(grayscale_exports) == (1 if kind == "ink" else 2):
                Path(file).write_bytes(b"partial PNG")
                raise OSError("interrupted PNG save")
        return save(image, file, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "save", fail_after_partial_save)
    with pytest.raises(OSError, match="interrupted PNG save"):
        run()

    assert all(not path.exists() for path in grayscale_exports)
    assert not list(output.glob(".prediction-zarr-*"))
    assert _tree(output) == before


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("kind", ["ink", "fiber"])
def test_interrupted_zarr_write_preserves_the_previous_run(
    tmp_path, monkeypatch, mode, kind
):
    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    run()
    output = tmp_path / "out"
    before = _tree(output)
    assert (output / "region_meta.json").is_file()
    _change_fixture_weights(checkpoints[0])
    write_chunk = zarr.Array.__setitem__
    writes = []

    def fail_after_changed_chunk(array, key, values):
        if array.shape == (1, 11, 13):
            writes.append(Path(array.store.path))
            if len(writes) == (1 if kind == "ink" else 2):
                write_chunk(array, key, np.full_like(values, 31))
                raise OSError("interrupted Zarr array write")
        return write_chunk(array, key, values)

    monkeypatch.setattr(zarr.Array, "__setitem__", fail_after_changed_chunk)
    with pytest.raises(OSError, match="interrupted Zarr array write"):
        run()

    assert all(not path.exists() for path in writes)
    assert not list(output.glob(".prediction-zarr-*"))
    assert _tree(output) == before


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("stage", ["encode", "write"])
def test_completion_sidecar_preparation_failure_preserves_previous_run(
    tmp_path, monkeypatch, mode, stage
):
    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    run()
    output = tmp_path / "out"
    before = _tree(output)
    assert json.loads(before["region_meta.json"])["prediction_complete"]
    _change_fixture_weights(checkpoints[0])
    dumps = json.dumps
    write_text = Path.write_text

    def fail_to_encode(value, **kwargs):
        if isinstance(value, dict) and "prediction_complete" in value:
            raise TypeError("completion record encoding failed")
        return dumps(value, **kwargs)

    def fail_after_partial_write(path, data, *args, **kwargs):
        if '"prediction_complete"' in data:
            write_text(path, '{"prediction_complete":', *args, **kwargs)
            raise OSError("completion record write failed")
        return write_text(path, data, *args, **kwargs)

    if stage == "encode":
        monkeypatch.setattr(json, "dumps", fail_to_encode)
        with pytest.raises(TypeError, match="completion record encoding failed"):
            run()
    else:
        monkeypatch.setattr(Path, "write_text", fail_after_partial_write)
        with pytest.raises(OSError, match="completion record write failed"):
            run()

    assert _tree(output) == before
    assert not list(output.glob(".*-*"))


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("restore_fails", [False, True])
def test_failure_invalidating_second_sidecar_preserves_previous_run(
    tmp_path, monkeypatch, mode, restore_fails
):
    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    run()

    canonical = tmp_path / "out/region_meta.json"
    selected = tmp_path / "records/other.json"
    selected.parent.mkdir()
    selected.write_bytes(canonical.read_bytes())
    canonical.chmod(0o640)
    selected.chmod(0o600)
    argv.extend(["--metadata_out", str(selected)])
    _change_fixture_weights(checkpoints[0])
    before = _tree(tmp_path)
    attempts = []
    remove = os.remove
    rename = Path.rename

    def check_invalidation(source):
        if Path(source) in (canonical, selected):
            attempts.append(Path(source))
            if len(attempts) == 2:
                raise OSError("second sidecar invalidation failed")

    def checked_remove(source, *args, **kwargs):
        check_invalidation(source)
        return remove(source, *args, **kwargs)

    def checked_rename(source, destination):
        if (
            restore_fails
            and source.name == "previous.json"
            and destination == canonical
        ):
            raise OSError("first sidecar restoration failed")
        check_invalidation(source)
        return rename(source, destination)

    monkeypatch.setattr(os, "remove", checked_remove)
    monkeypatch.setattr(Path, "rename", checked_rename)
    if restore_fails:
        with pytest.raises(RuntimeError, match="previous record retained at") as error:
            run()
        (backup,) = canonical.parent.glob(".prediction-sidecars-*/previous.json")
        assert str(backup) in str(error.value)
        assert backup.parent.stat().st_mode & 0o777 == 0o700
        assert not canonical.exists()
        before[str(backup.relative_to(tmp_path))] = before.pop(
            str(canonical.relative_to(tmp_path))
        )
        retained_record = backup
        assert list(tmp_path.rglob(".*-*/")) == [backup.parent]
    else:
        with pytest.raises(OSError, match="second sidecar invalidation failed"):
            run()
        retained_record = canonical
        assert not list(tmp_path.rglob(".*-*/"))

    assert len(attempts) == 2
    assert _tree(tmp_path) == before
    assert retained_record.stat().st_mode & 0o777 == 0o640
    assert selected.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_shard_keeps_previous_outputs_when_only_the_ct_preview_read_fails(
    tmp_path, monkeypatch, mode
):
    run, argv, models, volume, _ = setup_prediction(tmp_path, monkeypatch, mode)
    zarr.open_array(
        str(volume),
        mode="w",
        shape=(6, 24, 24),
        chunks=(2, 8, 8),
        dtype="u1",
        compressor=None,
        dimension_separator=".",
    )[:] = 128
    argv[argv.index("--width") + 1] = "19"
    argv.extend(["--artifact_stem", "region", "--num_parts", "8", "--disable_tta"])
    run()
    output = tmp_path / "out"
    assert (output / "region_part0of8_meta.json").is_file()
    before = _tree(output)

    # The first tile stops at x=11. Only the full-width preview reaches x=16.
    (volume / "1.0.2").write_bytes(b"short chunk")
    with pytest.raises(ValueError, match="cannot reshape array"):
        run()

    assert len(models[-1].inputs) == 1
    assert _tree(output) == before


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_custom_metadata_and_explicit_canonical_paths_remain_supported(
    tmp_path, monkeypatch, mode
):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region"])
    argv[argv.index("--output_img") + 1] = str(tmp_path / "out/region.png")
    # The extension does not decide an artifact's role: this is a JSON file.
    metadata = tmp_path / "metadata.zarr"
    argv.extend(["--metadata_out", str(metadata)])
    run()
    assert json.loads(metadata.read_text())["prediction_complete"] is True
    run()  # A regular custom file with a .zarr suffix is still replaceable.
    argv[-1] = str(tmp_path / "out/region_meta.json")
    run()
    assert json.loads(Path(argv[-1]).read_text())["prediction_complete"] is True


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_selected_ome_array_outside_the_group_is_protected(tmp_path, monkeypatch, mode):
    run, argv, models, volume, _ = setup_prediction(tmp_path, monkeypatch, mode)
    output = tmp_path / "out"
    output.mkdir()
    array = output / "region_ink.zarr"
    volume.rename(array)
    volume.mkdir()
    (volume / "0").symlink_to(array, target_is_directory=True)
    argv.extend(["--artifact_stem", "region"])
    before = _tree(array)
    with pytest.raises(ValueError, match="artifact collision"):
        run()
    assert _tree(array) == before
    assert not any(model.inputs for model in models)


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("value", [float("nan"), {"non_json"}])
def test_unrecordable_checkpoint_metadata_fails_before_inference(
    tmp_path, monkeypatch, mode, value
):
    run, _, models, _, checkpoints = setup_prediction(tmp_path, monkeypatch, mode)
    checkpoint = torch.load(checkpoints[0], weights_only=False)
    checkpoint["config"]["extra_setting"] = value
    torch.save(checkpoint, checkpoints[0])
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="config cannot be recorded"):
        run()
    assert _tree(tmp_path) == before
    assert not any(model.inputs for model in models)


def _image_destination_writer(mode, plan):
    """Execute only the entry point's savefig statement on a synthetic figure."""
    import ast

    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    from scripts.inference import ensemble_predict, predict

    module = predict if mode == "single" else ensemble_predict
    function = "predict" if mode == "single" else "ensemble_predict"
    tree = ast.parse(Path(module.__file__).read_text())
    entry = next(node for node in tree.body if getattr(node, "name", None) == function)
    (statement,) = [
        node
        for node in ast.walk(entry)
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Attribute)
        and node.value.func.attr == "savefig"
    ]
    figure = Figure(figsize=(1, 1))
    FigureCanvasAgg(figure)
    figure.subplots().plot([0, 1])
    scope = {
        "figure": figure,
        "staging": plan.directory,
        "artifacts": plan,
    }
    exec(
        compile(ast.Module(body=[statement], type_ignores=[]), module.__file__, "exec"),
        scope,
    )


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("collision", ["checkpoint", "ct", "sibling", "symlink"])
def test_image_destination_cannot_hide_a_protected_appended_path(
    tmp_path, mode, collision
):
    from scripts.regional_prediction_artifacts import RegionalArtifactPlan

    source = tmp_path / "ct.zarr"
    source.mkdir()
    checkpoint = tmp_path / "model.png"
    checkpoint.write_bytes(b"disposable protected checkpoint sentinel")
    image = tmp_path / "model"
    if collision == "ct":
        source = tmp_path / "ct.png"
        source.mkdir()
        (source / "sentinel").write_bytes(b"CT sentinel")
        image = tmp_path / "ct"
    elif collision == "sibling":
        image = tmp_path / "region_ink"
        image.with_suffix(".png").write_bytes(b"existing sibling preview")
    elif collision == "symlink":
        image = tmp_path / "alias"
        image.with_suffix(".png").symlink_to(checkpoint)
    before = _tree(tmp_path)
    try:
        plan = RegionalArtifactPlan.create("region", image, None, source, [checkpoint])
        _image_destination_writer(mode, plan)
    except ValueError as exc:
        assert "artifact collision" in str(exc)
    else:
        assert _tree(tmp_path) == before, "savefig replaced a protected appended path"
        pytest.fail("protected image destination was accepted")
    assert _tree(tmp_path) == before


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize(
    ("name", "default_format", "expected"),
    [
        ("view", "png", "view.png"),
        ("view", "svg", "view.svg"),
        ("view...", "png", "view.png"),
        ("...", "png", ".png"),
        ("view.pdf", "png", "view.pdf"),
        ("view.PNG", "svg", "view.PNG"),
    ],
)
def test_image_destination_matches_actual_writer_and_allows_regular_replacement(
    tmp_path, mode, name, default_format, expected
):
    import matplotlib as mpl

    from scripts.regional_prediction_artifacts import RegionalArtifactPlan

    source = tmp_path / "ct.zarr"
    source.mkdir()
    checkpoint = tmp_path / "weights.sentinel"
    checkpoint.write_bytes(b"protected")
    output = tmp_path / expected
    output.write_bytes(b"ordinary replaceable image")
    with mpl.rc_context({"savefig.format": default_format}):
        plan = RegionalArtifactPlan.create(
            "region", tmp_path / name, None, source, [checkpoint]
        )
        assert plan.image == output
        # Changing defaults after planning cannot change the guarded destination.
        with mpl.rc_context({"savefig.format": "svg"}):
            _image_destination_writer(mode, plan)
    assert output.read_bytes() != b"ordinary replaceable image"
    assert checkpoint.read_bytes() == b"protected"
    assert {path.name for path in tmp_path.iterdir()} == {
        "ct.zarr",
        "weights.sentinel",
        expected,
    }


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("use_default_format", [False, True])
def test_unsupported_preview_format_preserves_previous_prediction(
    tmp_path, monkeypatch, mode, use_default_format
):
    import matplotlib as mpl

    run, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    run()
    output = tmp_path / "out"
    assert (output / "region_meta.json").is_file()
    before = _tree(output)
    models.clear()

    extension = "unregistered-preview"
    name = "preview" if use_default_format else f"preview.{extension}"
    argv[argv.index("--output_img") + 1] = str(output / name)
    default_format = extension if use_default_format else "png"
    with mpl.rc_context({"savefig.format": default_format}):
        with pytest.raises(ValueError, match=f"Format '{extension}' is not supported"):
            run()

    assert _tree(output) == before
    assert not models


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("collision", [False, True])
def test_preview_companions_are_published_only_to_distinct_paths(
    tmp_path, monkeypatch, mode, collision
):
    from matplotlib.figure import Figure

    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    run()
    output = tmp_path / "out"
    companion = output / "prediction-img0.png"
    if collision:
        argv.extend(["--metadata_out", str(companion)])
    before = _tree(output)
    savefig = Figure.savefig
    staging_paths = []

    def save_with_companion(figure, destination, **kwargs):
        savefig(figure, destination, **kwargs)
        staging = Path(destination).parent
        staging_paths.append(staging)
        (staging / companion.name).write_bytes(b"renderer companion")

    monkeypatch.setattr(Figure, "savefig", save_with_companion)
    if collision:
        with pytest.raises(ValueError, match="artifact collision"):
            run()
        assert _tree(output) == before
    else:
        run()
        assert companion.read_bytes() == b"renderer companion"
    assert len(staging_paths) == 1 and not staging_paths[0].exists()


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("companion", [False, True])
def test_interrupted_preview_copy_preserves_the_previous_run(
    tmp_path, monkeypatch, mode, companion
):
    from shutil import copyfile

    from matplotlib.figure import Figure

    from scripts.inference import predict

    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    name = "prediction-img0.png" if companion else "prediction.png"
    if companion:
        savefig = Figure.savefig

        def save_with_companion(figure, destination, **kwargs):
            savefig(figure, destination, **kwargs)
            Path(destination).with_name(name).write_bytes(b"renderer companion")

        monkeypatch.setattr(Figure, "savefig", save_with_companion)
    run()
    output = tmp_path / "out"
    before = _tree(output)
    assert name in before
    _change_fixture_weights(checkpoints[0])
    attempts = []

    def fail_after_partial_copy(source, target):
        if Path(source).name != name:
            return copyfile(source, target)
        attempts.append(Path(target))
        Path(target).write_bytes(b"partial preview")
        raise OSError("interrupted preview copy")

    monkeypatch.setattr(predict, "copyfile", fail_after_partial_copy)
    with pytest.raises(OSError, match="interrupted preview copy"):
        run()

    assert len(attempts) == 1 and not attempts[0].exists()
    assert not list(output.glob(".prediction-zarr-*"))
    assert _tree(output) == before


def test_preview_format_registered_when_active_backend_loads(tmp_path, monkeypatch):
    from matplotlib import backend_bases
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.backends.registry import backend_registry

    # Simulate a backend that registers an alternate format when imported.
    formats = backend_bases.FigureCanvasBase.get_supported_filetypes().copy()
    monkeypatch.setattr(backend_bases.FigureCanvasBase, "filetypes", formats)
    monkeypatch.setattr(backend_bases, "_default_filetypes", formats)
    monkeypatch.setattr(
        backend_bases, "_default_backends", backend_bases._default_backends.copy()
    )

    class PreviewCanvas(FigureCanvasAgg):
        print_auditpreview = FigureCanvasAgg.print_png

    def load_backend(_name):
        backend_bases.register_backend("auditpreview", PreviewCanvas)
        return SimpleNamespace(FigureCanvas=FigureCanvasAgg)

    with monkeypatch.context() as patch:
        patch.setattr(backend_registry, "load_backend_module", load_backend)
        plan = RegionalArtifactPlan.create(
            "region", tmp_path / "view.auditpreview", None, tmp_path / "ct.zarr", []
        )
    _image_destination_writer("single", plan)
    assert plan.image.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_image_destination_preflight_in_both_entrypoints_without_loading_models(
    tmp_path, monkeypatch, mode
):
    import sys

    from scripts.inference import ensemble_predict, predict
    from scripts.regional_prediction_artifacts import RegionalArtifactPlan

    checkpoint = tmp_path / "model.png"
    # A zip header, so the load gate reaches the stub. The stub never unpickles it.
    checkpoint.write_bytes(b"PK\x03\x04plain sentinel, never deserialized")
    source = tmp_path / "ct.zarr"
    source.mkdir()
    config = {"patch_size": 8, "num_layers": 2, "base_feat": 4, "voxel_size_um": 2}
    # No serialized bytes or actual model are interpreted or executed.
    monkeypatch.setattr(
        torch, "load", lambda *a, **k: {"config": config, "model_state_dict": {}}
    )
    dummy = SimpleNamespace(task_heads=frozenset({"fiber"}))
    dummy.to = lambda *a, **k: dummy
    dummy.eval = lambda: dummy
    dummy.load_state_dict = lambda *a, **k: None
    monkeypatch.setattr(ensemble_predict, "build_inference_model", lambda **k: dummy)
    monkeypatch.setattr(
        predict, "build_prediction_model", lambda *a: pytest.fail("model constructed")
    )
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    original = RegionalArtifactPlan.create

    def capture(*args, **kwargs):
        plan = original(*args, **kwargs)
        pytest.fail(f"unsafe raw image path reached inference planning: {plan.image}")

    monkeypatch.setattr(RegionalArtifactPlan, "create", capture)
    argv = [
        mode,
        "--uri",
        str(source),
        "--x",
        "0",
        "--y",
        "0",
        "--z",
        "0",
        "--width",
        "8",
        "--height",
        "8",
        "--output_img",
        str(tmp_path / "model"),
        "--artifact_stem",
        "region",
    ]
    argv += (
        ["--checkpoint", str(checkpoint)]
        if mode == "single"
        else ["--checkpoints", str(checkpoint)]
    )
    monkeypatch.setattr(sys, "argv", argv)
    runner = predict.predict if mode == "single" else ensemble_predict.ensemble_predict
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="artifact collision"):
        runner()
    assert _tree(tmp_path) == before


def _plan(tmp_path, **changes):
    """The plan alone, without a model: an OME group whose array is level 0, and one checkpoint."""
    volume = tmp_path / "ct.zarr"
    (volume / "0").mkdir(parents=True, exist_ok=True)
    (volume / "0" / ".zarray").write_text("{}")
    checkpoint = tmp_path / "model.pt"
    checkpoint.write_bytes(b"weights")
    options = {
        "image": tmp_path / "out" / "region.png",
        "metadata": None,
        "uri": str(volume),
        "checkpoints": [checkpoint],
        **changes,
    }
    return RegionalArtifactPlan.create("region", **options)


def test_the_plan_alone_accepts_a_new_output_directory(tmp_path):
    plan = _plan(tmp_path)
    assert plan.image == tmp_path / "out" / "region.png" and plan.image_format == "png"
    assert plan.metadata == tmp_path / "out" / "region_meta.json"
    assert plan.source == tmp_path / "ct.zarr"
    assert plan.source_array == tmp_path / "ct.zarr" / "0"
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "option, value",
    [
        ("image", ""),
        ("image", " "),
        ("image", "s3://bucket/region.png"),
        # an empty metadata path selects the default name, so it is not a case here
        ("metadata", " "),
        ("metadata", "s3://bucket/region_meta.json"),
    ],
)
def test_an_output_must_be_a_nonempty_local_path(tmp_path, option, value):
    with pytest.raises(ValueError, match="nonempty local path"):
        _plan(tmp_path, **{option: value})


def test_an_output_inside_an_ome_group_but_outside_its_array_is_refused(tmp_path):
    """The whole source is protected, not only the level the reader selects."""
    with pytest.raises(ValueError, match="artifact collision"):
        _plan(tmp_path, image=tmp_path / "ct.zarr" / "preview.png")


def test_an_output_directory_that_links_into_the_source_is_refused(tmp_path):
    _plan(tmp_path)
    (tmp_path / "alias").symlink_to(tmp_path / "ct.zarr", target_is_directory=True)
    with pytest.raises(ValueError, match="artifact collision"):
        _plan(tmp_path, image=tmp_path / "alias" / "preview.png")


def test_a_source_named_through_a_link_protects_the_real_volume(tmp_path):
    _plan(tmp_path)
    (tmp_path / "alias.zarr").symlink_to(tmp_path / "ct.zarr", target_is_directory=True)
    linked = _plan(tmp_path, uri=str(tmp_path / "alias.zarr"))
    assert linked.source == tmp_path / "ct.zarr"
    assert linked.source_array == tmp_path / "ct.zarr" / "0"
    with pytest.raises(ValueError, match="artifact collision"):
        _plan(
            tmp_path,
            uri=str(tmp_path / "alias.zarr"),
            image=tmp_path / "ct.zarr" / "preview.png",
        )


def test_a_checkpoint_named_through_a_link_protects_the_real_file(tmp_path):
    _plan(tmp_path)
    (tmp_path / "linked.pt").symlink_to(tmp_path / "model.pt")
    linked = _plan(tmp_path, checkpoints=[tmp_path / "linked.pt"])
    assert linked.checkpoints == (tmp_path / "model.pt",)
    with pytest.raises(ValueError, match="artifact collision"):
        _plan(
            tmp_path,
            checkpoints=[tmp_path / "linked.pt"],
            metadata=tmp_path / "model.pt",
        )


def test_an_output_directory_that_is_a_file_is_refused(tmp_path):
    (tmp_path / "out").write_bytes(b"not a directory")
    with pytest.raises(ValueError, match="nonsymlink directory"):
        _plan(tmp_path)
    assert (tmp_path / "out").read_bytes() == b"not a directory"


def test_existing_outputs_keep_their_kinds(tmp_path):
    """The two arrays and the uncertainty mask are trees; every other artifact is a file."""
    out = tmp_path / "out"
    for name in ("region_ink.zarr", "region_fiber.zarr", "region_uncertain"):
        (out / name).mkdir(parents=True)
    (out / "region_ink.npy").write_bytes(b"old")
    _plan(tmp_path)
    (out / "region_ink.npy").unlink()
    (out / "region_ink.npy").mkdir()
    with pytest.raises(ValueError):
        _plan(tmp_path)


# --- review of #567: a single prediction's checkpoint link, at each of its checks ---------------------------------


def _linked_single(tmp_path, monkeypatch):
    """A single prediction run on a link to its checkpoint, with its record aimed at another file, and a function that
    retargets the link onto that file."""
    run, argv, models, _, checkpoints = setup_prediction(
        tmp_path, monkeypatch, "single"
    )
    checkpoint = Path(checkpoints[0])
    link = tmp_path / "current.pt"
    link.symlink_to(checkpoint)
    argv[argv.index(str(checkpoint))] = str(link)
    replacement = tmp_path / "replacement.pt"
    replacement.write_bytes(checkpoint.read_bytes())
    argv.extend(["--artifact_stem", "region", "--metadata_out", str(replacement)])

    def retarget():
        if link.resolve() != replacement:
            link.unlink()
            link.symlink_to(replacement)

    return run, models, retarget


def test_a_link_retargeted_before_planning_is_refused_before_any_model_is_built(
    tmp_path, monkeypatch
):
    from scripts.inference import predict

    run, models, retarget = _linked_single(tmp_path, monkeypatch)
    load = predict.load_checkpoint

    def load_then_retarget(*args, **kwargs):
        loaded = load(*args, **kwargs)
        retarget()
        return loaded

    monkeypatch.setattr(predict, "load_checkpoint", load_then_retarget)
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="artifact collision"):
        run()
    assert not models
    assert _tree(tmp_path) == before


def test_a_link_retargeted_during_inference_is_refused_before_any_output_is_staged(
    tmp_path, monkeypatch
):
    from test_volume_inference_contracts import ConstantHeads

    from scripts.inference import predict

    run, models, retarget = _linked_single(tmp_path, monkeypatch)
    forward = ConstantHeads.forward

    def retarget_during_inference(self, *args, **kwargs):
        retarget()
        return forward(self, *args, **kwargs)

    stage = predict.stage_regional_outputs
    staged = []

    def recording_stage(*args, **kwargs):
        staged.append(args[0])
        return stage(*args, **kwargs)

    monkeypatch.setattr(ConstantHeads, "forward", retarget_during_inference)
    monkeypatch.setattr(predict, "stage_regional_outputs", recording_stage)
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="current checkpoint target"):
        run()
    assert models and staged == []
    assert _tree(tmp_path) == before


def test_a_link_retargeted_after_staging_is_refused_before_anything_is_published(
    tmp_path, monkeypatch
):
    from scripts.inference import predict

    run, models, retarget = _linked_single(tmp_path, monkeypatch)
    stats = predict.probability_stats

    def retarget_while_staging(*args, **kwargs):
        retarget()
        return stats(*args, **kwargs)

    monkeypatch.setattr(predict, "probability_stats", retarget_while_staging)
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="current checkpoint target"):
        run()
    assert models
    assert _tree(tmp_path) == before


def test_a_standalone_record_names_the_file_a_checkpoint_link_points_to(tmp_path):
    from argparse import Namespace

    from scripts.inference.predict import write_prediction_metadata

    target = tmp_path / "model.pt"
    target.write_bytes(b"weights")
    link = tmp_path / "current.pt"
    link.symlink_to(target)
    base = {"uri": "local_data/scroll/0", "x": 10, "y": 20, "z": 30, "width": 64, "height": 64, "patch_size": 64,
            "voxel_size_um": 7.91}  # fmt: skip
    for name, extra, expected in (
        ("linked", {"checkpoint": str(link)}, str(target.resolve())),
        ("none", {}, None),
    ):
        path = tmp_path / f"{name}.json"
        write_prediction_metadata(
            path,
            Namespace(**base, **extra),
            {"patch_size": 64},
            "ink.zarr",
            "prediction.png",
            {"mean": 0.1, "std": 0.2, "max": 0.3},
        )
        assert json.loads(path.read_text())["checkpoint_path"] == expected


def test_the_uncertainty_mask_s_sources_name_the_link_and_the_file_it_read(tmp_path):
    from scripts.inference import predict

    args = SimpleNamespace(
        checkpoint="current.pt",
        resolved_checkpoint_path=str(tmp_path / "model.pt"),
        metadata_out=None,
        uri=str(tmp_path / "ct.zarr"),
    )
    out = tmp_path / "out"
    target, sources = predict._uncertainty_sources(
        args, "region", str(out), str(out / "region.png")
    )
    assert target == out / "region_uncertain"
    assert sources[:3] == [
        "current.pt",
        str(tmp_path / "model.pt"),
        str(out / "region.png"),
    ]


# --- review of #569: an ensemble's member paths and links, at each of their checks -------------------------------


def _ensemble(tmp_path, monkeypatch):
    configs = [
        {"patch_size": 8, "num_layers": depth, "base_feat": 4} for depth in (2, 3)
    ]
    return setup_prediction(tmp_path, monkeypatch, "ensemble", configs)


def _linked_ensemble(tmp_path, monkeypatch):
    """An ensemble whose first member is named through a link, with its record aimed at another file, and a function
    that retargets the link onto that file."""
    run, argv, models, _, checkpoints = _ensemble(tmp_path, monkeypatch)
    first = Path(checkpoints[0])
    link = tmp_path / "current.pt"
    link.symlink_to(first)
    argv[argv.index(str(first))] = str(link)
    replacement = tmp_path / "replacement.pt"
    replacement.write_bytes(first.read_bytes())
    argv.extend(["--artifact_stem", "region", "--metadata_out", str(replacement)])

    def retarget():
        if link.resolve() != replacement:
            link.unlink()
            link.symlink_to(replacement)

    return run, models, retarget


def test_an_ensemble_link_retargeted_before_planning_is_refused_before_any_model_is_built(
    tmp_path, monkeypatch
):
    from scripts.inference import ensemble_predict

    run, models, retarget = _linked_ensemble(tmp_path, monkeypatch)
    load = ensemble_predict.load_checkpoint

    def load_then_retarget(*args, **kwargs):
        loaded = load(*args, **kwargs)
        retarget()
        return loaded

    monkeypatch.setattr(ensemble_predict, "load_checkpoint", load_then_retarget)
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="artifact collision"):
        run()
    assert not models
    assert _tree(tmp_path) == before


def test_an_ensemble_link_retargeted_during_inference_is_refused_before_any_output_is_staged(
    tmp_path, monkeypatch
):
    from test_volume_inference_contracts import ConstantHeads

    from scripts.inference import ensemble_predict

    run, models, retarget = _linked_ensemble(tmp_path, monkeypatch)
    forward = ConstantHeads.forward

    def retarget_during_inference(self, *args, **kwargs):
        retarget()
        return forward(self, *args, **kwargs)

    stage = ensemble_predict.stage_regional_outputs
    staged = []

    def recording_stage(*args, **kwargs):
        staged.append(args[0])
        return stage(*args, **kwargs)

    monkeypatch.setattr(ConstantHeads, "forward", retarget_during_inference)
    monkeypatch.setattr(ensemble_predict, "stage_regional_outputs", recording_stage)
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="current checkpoint target"):
        run()
    assert len(models) == 2 and staged == []
    assert _tree(tmp_path) == before


def test_an_ensemble_link_retargeted_after_staging_is_refused_before_anything_is_published(
    tmp_path, monkeypatch
):
    from scripts.inference import ensemble_predict

    run, models, retarget = _linked_ensemble(tmp_path, monkeypatch)
    stats = ensemble_predict.probability_stats

    def retarget_while_staging(*args, **kwargs):
        retarget()
        return stats(*args, **kwargs)

    monkeypatch.setattr(ensemble_predict, "probability_stats", retarget_while_staging)
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="current checkpoint target"):
        run()
    assert len(models) == 2
    assert _tree(tmp_path) == before


def test_an_ensemble_member_spelled_as_a_url_is_refused_before_it_is_resolved(
    tmp_path, monkeypatch
):
    """`s3:model.pt` is a local file here, but a loader would read that spelling as a URL. The check runs on the
    spelling given, before `resolve()` turns it into an absolute path that no longer looks like one."""
    run, argv, models, _, checkpoints = _ensemble(tmp_path, monkeypatch)
    spelled = tmp_path / "s3:model.pt"
    spelled.write_bytes(Path(checkpoints[0]).read_bytes())
    argv[argv.index(checkpoints[0])] = "s3:model.pt"
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="refusing a checkpoint URL"):
        run()
    assert not models
    assert _tree(tmp_path) == before


def test_an_ensemble_member_that_is_a_folder_is_not_found(tmp_path, monkeypatch):
    run, argv, models, _, checkpoints = _ensemble(tmp_path, monkeypatch)
    folder = tmp_path / "member.pt"
    folder.mkdir()
    argv[argv.index(checkpoints[1])] = str(folder)
    with pytest.raises(
        FileNotFoundError, match="requested ensemble checkpoint not found"
    ):
        run()
    assert not models


# --- review of #575: the regional preview's CT slice, read once from the region's middle ---------------------------


@pytest.mark.parametrize(
    ("mode", "depths", "z_mid"), [("single", (2,), 2), ("ensemble", (4, 2), 3)]
)
def test_the_preview_reads_one_ct_slice_at_the_middle_of_the_deepest_member(
    tmp_path, monkeypatch, mode, depths, z_mid
):
    """The region starts at z 1 and is 13 wide by 11 high. Its preview reads one slice, the whole region's, at z 1 plus
    half the deepest member's layers: 2 for the single model's 2 layers, 3 for the ensemble's 4 then 2 (its last member
    would give 2). The CT panel is titled with that slice."""
    from contextlib import contextmanager

    from scripts.inference import ensemble_predict, predict
    from vesuvius_autoresearch.core import vesuvius_loader

    configs = [
        {"patch_size": 8, "num_layers": depth, "base_feat": 4} for depth in depths
    ]
    run, _, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode, configs)
    read = vesuvius_loader.FastVesuviusVolume.read_ct
    previews = []

    def recording_read(self, z, y, x, d, h, w):
        values = read(self, z, y, x, d, h, w)
        if d == 1:
            previews.append(((z, y, x, d, h, w), values.shape))
        return values

    module = predict if mode == "single" else ensemble_predict
    figure = module.regional_preview_figure
    titles = []

    @contextmanager
    def recording_figure():
        with figure() as (fig, axes):
            yield fig, axes
            titles.append([axis.get_title() for axis in axes])

    monkeypatch.setattr(vesuvius_loader.FastVesuviusVolume, "read_ct", recording_read)
    monkeypatch.setattr(module, "regional_preview_figure", recording_figure)
    run()
    assert len(models) == len(depths)
    assert previews == [((z_mid, 2, 3, 1, 11, 13), (1, 11, 13))]
    assert len(titles) == 1 and titles[0][0] == f"CT Slice (Z={z_mid})"


# --- review of #576: a writer only the canvas knows, a default in capitals, and the refusal's list ---------------


def test_a_format_the_active_canvas_can_print_is_accepted_though_never_registered(
    tmp_path, monkeypatch
):
    """The active backend's canvas can have a print method for a format no backend registered. The plan accepts it
    by that method, as savefig would use it."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.backends.registry import backend_registry

    class PreviewCanvas(FigureCanvasAgg):
        print_canvasonly = FigureCanvasAgg.print_png

    monkeypatch.setattr(
        backend_registry,
        "load_backend_module",
        lambda _name: SimpleNamespace(FigureCanvas=PreviewCanvas),
    )
    plan = _plan(tmp_path, image=tmp_path / "out" / "view.canvasonly")
    assert (
        plan.image == tmp_path / "out" / "view.canvasonly"
        and plan.image_format == "canvasonly"
    )


def test_a_default_format_in_capitals_names_the_file_as_given_and_writes_its_lowercase_format(
    tmp_path,
):
    import matplotlib as mpl

    with mpl.rc_context({"savefig.format": "PNG"}):
        plan = _plan(tmp_path, image=tmp_path / "out" / "view")
    assert plan.image == tmp_path / "out" / "view.PNG" and plan.image_format == "png"


def test_an_unsupported_format_is_refused_with_the_registered_formats(tmp_path):
    from matplotlib.backend_bases import FigureCanvasBase

    with pytest.raises(ValueError) as refused:
        _plan(tmp_path, image=tmp_path / "out" / "view.unregistered-preview")
    formats = ", ".join(sorted(FigureCanvasBase.get_supported_filetypes()))
    assert str(refused.value) == (
        f"Format 'unregistered-preview' is not supported for --output_img (registered formats: {formats})"
    )
    assert not (tmp_path / "out").exists()


# --- review of #578: the staged preview's files, and each check that reads them ----------------------------------


def _staged_preview(tmp_path):
    staging = tmp_path / "staging"
    staging.mkdir()
    (staging / "region.png").write_bytes(b"preview")
    return staging


def test_staged_preview_files_map_by_name_and_need_the_planned_image(tmp_path):
    plan = _plan(tmp_path)
    staging = _staged_preview(tmp_path)
    (staging / "region-img0.png").write_bytes(b"companion")
    assert plan.preview_files(staging) == {
        plan.directory / "region.png": staging / "region.png",
        plan.directory / "region-img0.png": staging / "region-img0.png",
    }
    (staging / "region.png").unlink()
    with pytest.raises(
        ValueError, match="preview renderer did not produce the planned image"
    ):
        plan.preview_files(staging)


@pytest.mark.parametrize("kind", ["symlink", "hardlink"])
def test_a_staged_preview_file_that_is_a_link_is_refused(tmp_path, kind):
    plan = _plan(tmp_path)
    staging = _staged_preview(tmp_path)
    target = tmp_path / "elsewhere.png"
    target.write_bytes(b"not the renderer's")
    companion = staging / "region-img0.png"
    if kind == "symlink":
        companion.symlink_to(target)
    else:
        os.link(target, companion)
    with pytest.raises(
        ValueError, match="staged preview output must be a nonsymlink regular file"
    ):
        plan.preview_files(staging)
    assert target.read_bytes() == b"not the renderer's"


def _companion_run(tmp_path, monkeypatch, mode):
    """A prediction whose renderer also writes a companion beside its preview, as some writers do."""
    from matplotlib.figure import Figure

    from scripts.inference import ensemble_predict, predict

    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    companion = tmp_path / "out" / "prediction-img0.png"
    savefig = Figure.savefig

    def save_with_companion(figure, destination, **kwargs):
        savefig(figure, destination, **kwargs)
        (Path(destination).parent / companion.name).write_bytes(b"renderer companion")

    monkeypatch.setattr(Figure, "savefig", save_with_companion)
    return run, argv, companion, predict if mode == "single" else ensemble_predict


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_a_companion_aliasing_the_record_is_refused_before_any_output_is_staged(
    tmp_path, monkeypatch, mode
):
    run, argv, companion, module = _companion_run(tmp_path, monkeypatch, mode)
    argv.extend(["--metadata_out", str(companion)])
    stage = module.stage_regional_outputs
    staged = []

    def recording_stage(*args, **kwargs):
        staged.append(args[0])
        return stage(*args, **kwargs)

    monkeypatch.setattr(module, "stage_regional_outputs", recording_stage)
    with pytest.raises(ValueError, match="artifact collision"):
        run()
    assert staged == [] and not companion.exists()


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_a_companion_destination_linked_while_staging_is_refused_before_publishing(
    tmp_path, monkeypatch, mode
):
    run, _, companion, module = _companion_run(tmp_path, monkeypatch, mode)
    run()
    output = companion.parent
    companion.unlink()
    before = _tree(output)
    elsewhere = tmp_path / "elsewhere.png"
    elsewhere.write_bytes(b"not an output")
    stats = module.probability_stats

    def link_while_staging(*args, **kwargs):
        if not companion.is_symlink():
            companion.symlink_to(elsewhere)
        return stats(*args, **kwargs)

    monkeypatch.setattr(module, "probability_stats", link_while_staging)
    with pytest.raises(ValueError, match="nonsymlink regular file"):
        run()
    assert companion.is_symlink() and elsewhere.read_bytes() == b"not an output"
    companion.unlink()
    assert _tree(output) == before


# --- review of #582: each grayscale PNG is a PNG of the quantized probabilities ----------------------------------


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_each_grayscale_png_is_a_png_of_the_quantized_probabilities(
    tmp_path, monkeypatch, mode
):
    """The grayscale PNG is staged in a sibling without an extension, so its format is named to Pillow. The published
    file is an 8-bit grayscale PNG whose pixels are the quantized probabilities of the run's NPY, the right way up.
    A shard is used, since its uncovered pixels stay at 0 and so tell an inverted or flipped image apart."""
    from PIL import Image

    from vesuvius_autoresearch.core.inference import quantize_probabilities

    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--num_parts", "2", "--disable_tta"])
    run()
    for kind in ("ink", "fiber"):
        base = tmp_path / "out" / f"region_part0of2_{kind}"
        expected = quantize_probabilities(np.load(f"{base}.npy"))
        assert set(np.unique(expected)) == {0, 127}
        with Image.open(f"{base}.png") as image:
            assert (image.format, image.mode) == ("PNG", "L")
            np.testing.assert_array_equal(np.asarray(image), expected, strict=True)


# --- review of #584: what the stores record, and the mask's destination checked again before publishing --------


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_each_regional_store_names_its_prediction_and_its_ct_source(
    tmp_path, monkeypatch, mode
):
    """Each command passes its own label and the CT source to the store it stages. Both reach the store's OME
    multiscale name, its VC3D `meta.json` name and that file's `source_uri`."""
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    run()
    names = {
        "single": {"ink": "Ink Prediction region", "fiber": "Fiber Prediction region"},
        "ensemble": {"ink": "Ensemble ink", "fiber": "Ensemble fiber"},
    }[mode]
    for kind, name in names.items():
        store = tmp_path / "out" / f"region_{kind}.zarr"
        meta = json.loads((store / "meta.json").read_text())
        zattrs = json.loads((store / ".zattrs").read_text())
        assert meta["name"] == zattrs["multiscales"][0]["name"] == name
        assert meta["source_uri"] == argv[argv.index("--uri") + 1]


def test_a_mask_replaced_while_staging_is_refused_before_anything_else_is_replaced(
    tmp_path, monkeypatch
):
    """The single command checks the uncertainty mask's destination again after every output is staged, before the
    previous record is invalidated. Only that check requires an existing mask to be a bare 3D Zarr array; the plan's
    own check sees a valid tree. The mask's check on publication comes only after the numeric files, the stores and
    the previews are installed, so it alone cannot keep the previous run."""
    import shutil

    from scripts.inference import predict

    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, "single")
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    argv.remove("--skip_active_learning")
    run()
    output = tmp_path / "out"
    record = json.loads((output / "region_meta.json").read_text())
    assert record["uncertainty_export"]["status"] == "EXPORTED"
    before = _tree(output)
    _change_fixture_weights(checkpoints[0])
    mask = output / "region_uncertain"
    stage = predict.stage_prediction_metadata

    def replace_the_mask_while_staging(*args, **kwargs):
        if zarr.open(str(mask), mode="r").ndim == 3:
            shutil.rmtree(mask)
            zarr.open(str(mask), mode="w", shape=(11, 13), dtype="f4")
        return stage(*args, **kwargs)

    def beside_the_mask(tree):
        return {
            name: data for name, data in tree.items() if not name.startswith(mask.name)
        }

    monkeypatch.setattr(
        predict, "stage_prediction_metadata", replace_the_mask_while_staging
    )
    with pytest.raises(ValueError, match="bare 3D Zarr array"):
        run()
    assert zarr.open(str(mask), mode="r").ndim == 2
    assert not list(output.glob(".prediction-*"))
    assert not list(output.glob(".uncertainty-*"))
    assert beside_the_mask(_tree(output)) == beside_the_mask(before)


# --- review of #585: the order in which a run's prepared outputs are installed --------------------------------------


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_prepared_outputs_are_installed_numeric_files_first_and_the_record_last(
    tmp_path, monkeypatch, mode
):
    """Every regional output is prepared before any is installed, and the installs follow `stage_regional_outputs`'
    stated order: the NPY and grayscale PNG files, then the stores, then the previews, and the record last. The
    files are renamed with `Path.replace` and the stores with `Path.rename`, so both are watched."""
    run, argv, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--num_parts", "2", "--disable_tta"])
    run()
    output = tmp_path / "out"
    _change_fixture_weights(checkpoints[0])
    replace, rename = Path.replace, Path.rename
    installed = []

    def record(target):
        target = Path(target)
        if target.parent == output:
            installed.append(target.name)

    def watched_replace(source, target):
        result = replace(source, target)
        record(target)
        return result

    def watched_rename(source, target):
        result = rename(source, target)
        record(target)
        return result

    monkeypatch.setattr(Path, "replace", watched_replace)
    monkeypatch.setattr(Path, "rename", watched_rename)
    run()

    stem = "region_part0of2"
    groups = [
        {
            f"{stem}_{kind}.{suffix}"
            for kind in ("ink", "fiber")
            for suffix in ("npy", "png")
        }
        | {f"{stem}_weight.npy"},
        {f"{stem}_ink.zarr", f"{stem}_fiber.zarr"},
        {"prediction.png"},
        {f"{stem}_meta.json"},
    ]
    assert sorted(installed) == sorted(set().union(*groups))
    order = [
        next(i for i, group in enumerate(groups) if name in group) for name in installed
    ]
    assert order == sorted(order)


# --- review of #587: the record staged with the outputs, installed after the mask and rewritten with a score ----


@pytest.mark.parametrize("score", [0.25, float("nan")])
def test_a_coherence_score_rewrites_the_published_record_or_leaves_it(
    tmp_path, monkeypatch, score
):
    """With `--compute_coherence`, the single command publishes its record with the outputs, then stages and
    installs it again with the score. A score the record cannot hold, such as NaN, fails while the new record is
    staged, so the published record and no staged copy remain. Villa's scorer is replaced by a stand-in module, so
    the rewrite is tested where the pinned source is absent."""
    import sys
    from types import ModuleType

    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv.extend(["--artifact_stem", "region", "--disable_tta", "--compute_coherence"])
    scored = []

    def compute_coherence(ct, device):
        scored.append(device)
        return score

    scorer = ModuleType("scripts.compute_fiber_coherence")
    scorer.compute_coherence = compute_coherence
    monkeypatch.setitem(sys.modules, "scripts.compute_fiber_coherence", scorer)
    run()
    output = tmp_path / "out"
    record = json.loads((output / "region_meta.json").read_text())
    assert scored == ["cpu"]
    assert record["prediction_complete"] is True
    assert record["fiber_coherence"] == (0.25 if score == 0.25 else None)
    assert not list(output.glob(".region_meta-*"))


def test_the_record_is_installed_after_the_proofreader_mask(tmp_path, monkeypatch):
    """The single command's record is staged in the outermost stack, so it is installed last, after the mask as
    well as the other outputs. A record installed before the mask would describe a mask not yet in place."""
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv.remove("--skip_active_learning")
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    run()
    output = tmp_path / "out"
    installed = []

    def watched(method):
        def install(source, target):
            result = method(source, target)
            if Path(target).parent == output:
                installed.append(Path(target).name)
            return result

        return install

    monkeypatch.setattr(Path, "replace", watched(Path.replace))
    monkeypatch.setattr(Path, "rename", watched(Path.rename))
    run()
    assert installed[-2:] == ["region_uncertain", "region_meta.json"]
