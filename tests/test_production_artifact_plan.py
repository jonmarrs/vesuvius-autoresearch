"""Production artifact paths must not replace model or source-volume inputs."""

import hashlib
import io
import json
import math
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest
import torch
import zarr
from test_production_predict import production_fixture

from scripts import production_artifacts, production_predict as production

BASE = "prod_pred_1_2_3_13x11"


def _tree(root):
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


@pytest.mark.parametrize("source", ["volume", "checkpoint"])
def test_production_refuses_output_paths_that_replace_inputs(
    tmp_path, monkeypatch, source
):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    out.mkdir()
    if source == "volume":
        volume = out / f"{BASE}.zarr"
        group = zarr.open_group(str(volume), mode="w")
        group.create_dataset("0", shape=(5, 20, 24), dtype="u1")[:] = 128
        argv[argv.index("--uri") + 1] = str(volume)
    else:
        checkpoint = out / f"{BASE}_meta.json"
        Path(argv[argv.index("--checkpoint") + 1]).rename(checkpoint)
        argv[argv.index("--checkpoint") + 1] = str(checkpoint)
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="artifact collision"):
        production.production_predict()
    assert _tree(tmp_path) == before
    assert model.batches == []


@pytest.mark.parametrize("large", [False, True])
def test_production_metadata_identifies_the_loaded_checkpoint_bytes(
    tmp_path, monkeypatch, large
):
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    checkpoint = Path(argv[argv.index("--checkpoint") + 1])
    if large:
        saved = torch.load(checkpoint, weights_only=True)
        saved["unused_optimizer"] = torch.zeros(3 * 1024**2)
        torch.save(saved, checkpoint)
    digest = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    load_checkpoint = production.load_checkpoint
    parsed = []

    def observe_snapshot(stream, **kwargs):
        if large:
            assert os.fstat(stream.fileno()).st_size == checkpoint.stat().st_size
        else:
            assert isinstance(stream, io.BytesIO)
        parsed.append(stream)
        return load_checkpoint(stream, **kwargs)

    monkeypatch.setattr(production, "load_checkpoint", observe_snapshot)
    production.production_predict()
    assert len(parsed) == 1 and parsed[0].closed
    metadata = json.loads(next(out.glob("*_meta.json")).read_text())
    assert metadata["checkpoint_sha256"] == digest
    assert metadata["checkpoint_size_bytes"] == checkpoint.stat().st_size


def _set(argv, option, value):
    argv[argv.index(option) + 1] = str(value)


def _ome_volume(path):
    group = zarr.open_group(str(path), mode="w")
    group.create_dataset("0", shape=(5, 20, 24), dtype="u1")[:] = 128


@pytest.mark.parametrize("ome", [False, True])
@pytest.mark.parametrize("profile", [False, True])
def test_dry_run_is_json_without_model_voxel_reads_or_writes(
    tmp_path, monkeypatch, capsys, ome, profile
):
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    if ome:
        source = tmp_path / "ome.zarr"
        _ome_volume(source)
        _set(argv, "--uri", source.as_uri())
    argv.extend(["--dry-run", "--artifact-stem", "comparison"])
    if profile:
        argv.append("--profile-memory")

    def forbidden(*args, **kwargs):
        pytest.fail("dry run must not construct a model, probe CUDA or read voxels")

    monkeypatch.setattr(production, "build_prediction_model", forbidden)
    monkeypatch.setattr(production, "RegionalMemoryProfile", forbidden)
    monkeypatch.setattr(torch.cuda, "is_available", forbidden)
    monkeypatch.setattr(production.FastVesuviusVolume, "read_ct", forbidden)
    monkeypatch.setattr(production.FastVesuviusVolume, "get_raw_patch", forbidden)
    monkeypatch.setattr(production, "iter_tile_starts", forbidden)
    before = _tree(tmp_path)
    result = production.production_predict()
    assert json.loads(capsys.readouterr().out) == result
    assert result["tiles_total"] == 6
    assert result["resource_plan"]["accumulator_bytes"] == 13 * 11 * 8
    selected = zarr.open_array(result["source_array_path"], mode="r")
    chunk = result["resource_plan"]["decoded_ct_chunk"]
    assert chunk["shape_zyx"] == list(selected.chunks)
    assert chunk["dtype"] == "|u1"
    assert chunk["bytes"] == math.prod(selected.chunks)
    assert chunk["max_bytes"] == 64 * 1024**2
    assert result["artifact_stem"] == "comparison"
    assert result["outputs"] == {
        "ink_zarr": str(out / "comparison.zarr"),
        "metadata": str(out / "comparison_meta.json"),
    }
    assert result["source_shape_zyx"] == [5, 20, 24]
    assert result["voxel_size_um"] == 2.0
    assert result["model_config"]["patch_size"] == 8
    assert result["model_weights_verified"] is False
    assert result["voxel_data_verified"] is False
    assert result["inference_performed"] is False
    assert "memory_profile" not in result
    assert _tree(tmp_path) == before
    assert not out.exists()


@pytest.mark.parametrize("dry_run", [False, True])
def test_accumulator_budget_is_checked_before_opening_ct(
    tmp_path, monkeypatch, capsys, dry_run
):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    _set(argv, "--width", 8193)
    _set(argv, "--height", 8193)
    if dry_run:
        argv.append("--dry-run")

    def forbidden(*args, **kwargs):
        pytest.fail("over-budget geometry reached CT open, CUDA or model construction")

    monkeypatch.setattr(production, "FastVesuviusVolume", forbidden)
    monkeypatch.setattr(production, "build_prediction_model", forbidden)
    monkeypatch.setattr(torch.cuda, "is_available", forbidden)
    with pytest.raises(SystemExit) as exc:
        production.production_predict()
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert "537001992" in captured.err and "536870912" in captured.err
    assert "--max-accumulator-bytes" in captured.err
    assert captured.out == "" and not out.exists() and not model.batches


def test_dry_run_large_geometry_does_not_enumerate_tile_starts(tmp_path, monkeypatch):
    _, argv, _ = production_fixture(tmp_path, monkeypatch)
    _set(argv, "--width", 10**10)
    _set(argv, "--height", 10**10)
    argv.extend(["--dry-run", "--max-accumulator-bytes", str(8 * 10**20)])
    source = Path(argv[argv.index("--uri") + 1])
    zarr.open_array(
        str(source), mode="w", shape=(5, 10**11, 10**11), chunks=(2, 8, 8), dtype="u1"
    )
    monkeypatch.setattr(
        production, "iter_tile_starts", lambda *a: pytest.fail("tile starts")
    )
    result = production.production_predict()
    assert result["tiles_total"] == (2_499_999_999) ** 2
    assert result["resource_plan"]["accumulator_bytes"] == 8 * 10**20


@pytest.mark.parametrize("dry_run", [False, True])
def test_input_batch_budget_rejects_over_budget_before_ct_open(
    tmp_path, monkeypatch, capsys, dry_run
):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    checkpoint = tmp_path / "trained.pt"
    record = torch.load(checkpoint, weights_only=True)
    record["config"].update(patch_size=256, num_layers=64)
    torch.save(record, checkpoint)
    _set(argv, "--width", 1024)
    _set(argv, "--height", 1024)
    _set(argv, "--stride", 128)
    _set(argv, "--batch-size", 64)
    if dry_run:
        argv.append("--dry-run")

    def forbidden(*args, **kwargs):
        pytest.fail(
            "over-budget input batch reached CT open, CUDA or model construction"
        )

    monkeypatch.setattr(production, "FastVesuviusVolume", forbidden)
    monkeypatch.setattr(production, "build_prediction_model", forbidden)
    monkeypatch.setattr(torch.cuda, "is_available", forbidden)
    with pytest.raises(SystemExit) as exc:
        production.production_predict()
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert "822083584" in captured.err and "536870912" in captured.err
    assert "--max-batch-input-bytes" in captured.err
    assert captured.out == "" and not out.exists() and not model.batches


@pytest.mark.parametrize("dry_run", [False, True])
def test_decoded_ct_chunk_budget_rejects_before_model_or_read(
    tmp_path, monkeypatch, capsys, dry_run
):
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    source = tmp_path / "ome.zarr"
    group = zarr.open_group(str(source), mode="w")
    # The padded chunk needs 72 MiB even though the entire volume has 4,800 bytes.
    group.create_dataset("0", shape=(5, 20, 24), chunks=(2, 3072, 6144), dtype=">u2")
    _set(argv, "--uri", source.as_uri())
    if dry_run:
        argv.append("--dry-run")

    def forbidden(*args, **kwargs):
        pytest.fail("oversized chunk reached CUDA, model construction or voxel reads")

    monkeypatch.setattr(torch.cuda, "is_available", forbidden)
    monkeypatch.setattr(production, "build_prediction_model", forbidden)
    monkeypatch.setattr(zarr.Array, "__getitem__", forbidden)
    with pytest.raises(SystemExit) as exc:
        production.production_predict()
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert "75497472" in captured.err
    assert "--max-decoded-chunk-bytes=67108864" in captured.err
    assert str(source / "0") in captured.err
    assert captured.out == "" and not out.exists()


@pytest.mark.parametrize("dry_run", [False, True])
def test_production_tile_limit_counts_ridge_context_separately(
    tmp_path, monkeypatch, capsys, dry_run
):
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    source = argv[argv.index("--uri") + 1]
    zarr.open_array(
        source, mode="w", shape=(72, 1024, 1024), chunks=(2, 8, 8), dtype="u1"
    )
    checkpoint = tmp_path / "trained.pt"
    record = torch.load(checkpoint, weights_only=True)
    record["config"].update(patch_size=1024, num_layers=64, use_ridges=True)
    torch.save(record, checkpoint)
    for option, value in (
        ("--width", 1024),
        ("--height", 1024),
        ("--x", 0),
        ("--y", 0),
        ("--z", 0),
    ):
        _set(argv, option, value)
    if dry_run:
        argv.append("--dry-run")

    def forbidden(*args, **kwargs):
        pytest.fail("oversized tile reached CUDA, model construction or voxel reads")

    monkeypatch.setattr(torch.cuda, "is_available", forbidden)
    monkeypatch.setattr(production, "build_prediction_model", forbidden)
    monkeypatch.setattr(zarr.Array, "__getitem__", forbidden)
    with pytest.raises(SystemExit) as exc:
        production.production_predict()
    assert exc.value.code == 2
    captured = capsys.readouterr()
    assert "603979776" in captured.err
    assert "--max-tile-input-bytes=536870912" in captured.err
    assert captured.out == "" and not out.exists()

    if dry_run:
        argv.extend(["--max-tile-input-bytes", "603979776"])
        plan = production.production_predict()
        assert plan["tiles_total"] == 1
        resources = plan["resource_plan"]
        assert resources["batch_input"]["bytes"] == 536870912
        assert resources["tile_input"] == {
            "patch_size": 1024,
            "model_layers": 64,
            "context_layers": 72,
            "channels": 2,
            "dtype": "float32",
            "bytes": 603979776,
            "max_bytes": 603979776,
        }
        assert not out.exists()


def test_artifact_stems_keep_comparisons_separate(tmp_path, monkeypatch):
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    production.production_predict()
    before = _tree(out)
    argv.extend(["--artifact-stem", "candidate"])
    production.production_predict()
    assert (out / "candidate.zarr" / "0").is_dir()
    metadata = json.loads((out / "candidate_meta.json").read_text())
    assert metadata["artifact_stem"] == "candidate"
    for path, data in before.items():
        assert (out / path).read_bytes() == data


@pytest.mark.parametrize("stem", ["../ct", "nested/name", "", "bad\nname"])
def test_bad_stem_fails_before_checkpoint_load(tmp_path, monkeypatch, stem):
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    argv.extend(["--artifact-stem", stem])
    monkeypatch.setattr(torch, "load", lambda *a, **k: pytest.fail("checkpoint load"))
    with pytest.raises(ValueError, match="artifact_stem"):
        production.production_predict()
    assert not out.exists()


@pytest.mark.parametrize("alias", ["file_uri", "source_symlink", "output_symlink"])
def test_volume_aliases_cannot_hide_an_output_collision(tmp_path, monkeypatch, alias):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    out.mkdir()
    source = out / f"{BASE}.zarr"
    _ome_volume(source)
    if alias == "file_uri":
        _set(argv, "--uri", source.as_uri())
    elif alias == "source_symlink":
        link = tmp_path / "ct_alias.zarr"
        link.symlink_to(source, target_is_directory=True)
        _set(argv, "--uri", link)
    else:
        actual_source = Path(argv[argv.index("--uri") + 1])
        # The output root itself aliases an input volume; no traversal is needed.
        _set(argv, "--uri", source)
        _set(argv, "--out-dir", actual_source)
        (actual_source / f"{BASE}.zarr").symlink_to(source, target_is_directory=True)
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="artifact collision"):
        production.production_predict()
    assert _tree(tmp_path) == before
    assert not model.batches


def test_external_ome_level_cannot_alias_an_output_array(tmp_path, monkeypatch):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    source = Path(argv[argv.index("--uri") + 1])
    dest = out / f"{BASE}.zarr"
    dest.mkdir(parents=True)
    source.rename(dest / "0")
    source.mkdir()
    (source / "0").symlink_to(dest / "0", target_is_directory=True)
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="artifact collision"):
        production.production_predict()
    assert _tree(tmp_path) == before
    assert not model.batches


def test_outputs_cannot_be_written_inside_the_source_volume_group(
    tmp_path, monkeypatch
):
    # The outputs miss the selected level-0 array but would still be written
    # into the CT group, so only the source root's own protection refuses them.
    _, argv, model = production_fixture(tmp_path, monkeypatch)
    source = tmp_path / "ome.zarr"
    _ome_volume(source)
    _set(argv, "--uri", source)
    _set(argv, "--out-dir", source)
    monkeypatch.setattr(torch, "load", lambda *a, **k: pytest.fail("checkpoint load"))
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="overlaps CT source"):
        production.production_predict()
    assert _tree(tmp_path) == before
    assert not model.batches


def test_an_output_directory_that_is_a_file_fails_before_checkpoint_load(
    tmp_path, monkeypatch
):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    out.write_bytes(b"not a directory")
    monkeypatch.setattr(torch, "load", lambda *a, **k: pytest.fail("checkpoint load"))
    with pytest.raises(ValueError, match="output directory must be"):
        production.production_predict()
    assert out.read_bytes() == b"not a directory"
    assert not model.batches


@pytest.mark.parametrize(
    "target,kind",
    [
        ("metadata", "symlink"),
        ("metadata", "hardlink"),
        ("zarr", "symlink"),
        ("nested", "symlink"),
        ("nested", "hardlink"),
        ("nested", "fifo"),
    ],
)
def test_existing_output_links_and_special_entries_fail_before_inference(
    tmp_path, monkeypatch, target, kind
):
    out, _, model = production_fixture(tmp_path, monkeypatch)
    out.mkdir()
    unrelated = tmp_path / "unrelated"
    unrelated.write_bytes(b"preserve this file")
    dest = out / f"{BASE}_meta.json"
    if target in {"zarr", "nested"}:
        dest = out / f"{BASE}.zarr"
        if target == "nested":
            dest = dest / "0" / "chunk"
            dest.parent.mkdir(parents=True)
    if kind == "symlink":
        dest.symlink_to(unrelated)
    elif kind == "hardlink":
        os.link(unrelated, dest)
    else:
        os.mkfifo(dest)
    with pytest.raises(ValueError, match="nonsymlink"):
        production.production_predict()
    assert unrelated.read_bytes() == b"preserve this file"
    assert not model.batches


def test_existing_output_inspection_has_an_entry_limit(tmp_path, monkeypatch):
    out, _, model = production_fixture(tmp_path, monkeypatch)
    dest = out / f"{BASE}.zarr"
    dest.mkdir(parents=True)
    for name in ("one", "two"):
        (dest / name).write_bytes(b"original")
    monkeypatch.setattr(production_artifacts, "MAX_OUTPUT_ENTRIES", 1)
    before = _tree(tmp_path)
    with pytest.raises(ValueError, match="exceeds 1 entries"):
        production.production_predict()
    assert _tree(tmp_path) == before
    assert not model.batches


def test_output_plan_is_rechecked_after_inference(tmp_path, monkeypatch):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    source = Path(argv[argv.index("--uri") + 1])
    original_forward = model.forward

    def changed(x):
        out.mkdir(exist_ok=True)
        dest = out / f"{BASE}.zarr"
        if not dest.is_symlink():
            dest.symlink_to(source, target_is_directory=True)
        return original_forward(x)

    monkeypatch.setattr(model, "forward", changed)
    before = _tree(source)
    with pytest.raises(ValueError, match="artifact collision"):
        production.production_predict()
    assert _tree(source) == before
    assert model.batches
    assert not (out / f"{BASE}_meta.json").exists()


@pytest.mark.parametrize("alias", ["ct_group", "ct_level", "checkpoint"])
def test_production_rechecks_requested_input_links_after_staging(
    tmp_path, monkeypatch, alias
):
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    store = out / f"{BASE}.zarr"
    metadata = out / f"{BASE}_meta.json"
    if alias == "checkpoint":
        option = "--checkpoint"
        requested = link = tmp_path / "selected.pt"
        target = metadata
    elif alias == "ct_group":
        option = "--uri"
        requested = link = tmp_path / "selected.zarr"
        target = store
    else:
        option = "--uri"
        requested = tmp_path / "selected.zarr"
        requested.mkdir()
        link = requested / "0"
        target = store / "0"
    input_path = Path(argv[argv.index(option) + 1])
    link.symlink_to(input_path, target_is_directory=alias != "checkpoint")
    _set(argv, option, requested)
    production.production_predict()
    before = _tree(out)
    assert metadata.is_file()
    write = zarr.Array.__setitem__

    def repoint_while_staging(array, key, values):
        write(array, key, values)
        if array.chunks == (1, 256, 256):
            link.unlink()
            link.symlink_to(target, target_is_directory=alias != "checkpoint")

    monkeypatch.setattr(zarr.Array, "__setitem__", repoint_while_staging)
    if alias == "checkpoint":
        with pytest.raises(ValueError, match="artifact collision"):
            production.production_predict()
    else:
        with pytest.raises(RuntimeError, match="CT source selection changed"):
            production.production_predict()
    assert link.resolve() == target
    assert _tree(out) == before
    assert not list(out.glob(".*-*"))


def test_metadata_hash_describes_captured_checkpoint_despite_later_replacement(
    tmp_path, monkeypatch
):
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    checkpoint = Path(argv[argv.index("--checkpoint") + 1])
    original = checkpoint.read_bytes()
    load = torch.load

    def replace_after_capture(*args, **kwargs):
        checkpoint.write_bytes(b"later checkpoint bytes")
        return load(*args, **kwargs)

    monkeypatch.setattr(torch, "load", replace_after_capture)
    production.production_predict()
    metadata = json.loads((out / f"{BASE}_meta.json").read_text())
    assert metadata["checkpoint_sha256"] == hashlib.sha256(original).hexdigest()
    assert metadata["checkpoint_size_bytes"] == len(original)


def test_the_recorded_digest_is_computed_from_the_captured_bytes(tmp_path, monkeypatch):
    # Replace the checkpoint as soon as it is captured: a digest recomputed from
    # the path, rather than from the captured bytes, would describe other bytes.
    _, argv, _ = production_fixture(tmp_path, monkeypatch)
    checkpoint = Path(argv[argv.index("--checkpoint") + 1])
    original = checkpoint.read_bytes()
    capture = production.capture_stream

    @contextmanager
    def replace_after_capture(*args):
        with capture(*args) as captured:
            checkpoint.write_bytes(b"later checkpoint bytes")
            yield captured

    monkeypatch.setattr(production, "capture_stream", replace_after_capture)
    result = production.production_predict([*argv[1:], "--dry-run"])
    assert result["checkpoint_sha256"] == hashlib.sha256(original).hexdigest()
    assert result["checkpoint_size_bytes"] == len(original)


def test_a_linked_checkpoint_is_reported_by_the_file_whose_bytes_were_hashed(
    tmp_path, monkeypatch
):
    # The link moves once its target is captured; the record names the captured file.
    _, argv, _ = production_fixture(tmp_path, monkeypatch)
    checkpoint = Path(argv[argv.index("--checkpoint") + 1])
    other = tmp_path / "other.pt"
    other.write_bytes(checkpoint.read_bytes() + b"\0")
    link = tmp_path / "selected.pt"
    link.symlink_to(checkpoint)
    _set(argv, "--checkpoint", link)
    capture = production.capture_stream

    @contextmanager
    def repoint_after_capture(*args):
        with capture(*args) as captured:
            link.unlink()
            link.symlink_to(other)
            yield captured

    monkeypatch.setattr(production, "capture_stream", repoint_after_capture)
    result = production.production_predict([*argv[1:], "--dry-run"])
    assert result["checkpoint_path"] == str(checkpoint.resolve())
    assert (
        result["checkpoint_sha256"]
        == hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    )


def test_the_run_reads_the_array_its_plan_protected(tmp_path, monkeypatch):
    # The plan protects the resolved level-0 array. Repointing the group's level
    # link after planning must not redirect the read to an array it never checked.
    _, argv, _ = production_fixture(tmp_path, monkeypatch)
    planned, other = tmp_path / "planned.zarr", tmp_path / "other.zarr"
    zarr.open(str(planned), mode="w", shape=(5, 20, 24), dtype="u1")
    zarr.open(str(other), mode="w", shape=(5, 20, 32), dtype="u1")
    group = tmp_path / "ome.zarr"
    group.mkdir()
    (group / "0").symlink_to(planned, target_is_directory=True)
    _set(argv, "--uri", group)
    capture = production.capture_stream

    @contextmanager
    def repoint_after_planning(*args):
        with capture(*args) as captured:
            (group / "0").unlink()
            (group / "0").symlink_to(other, target_is_directory=True)
            yield captured

    monkeypatch.setattr(production, "capture_stream", repoint_after_planning)
    result = production.production_predict([*argv[1:], "--dry-run"])
    assert result["source_array_path"] == str(planned.resolve())
    assert result["source_shape_zyx"] == [5, 20, 24]


@pytest.mark.parametrize("dry_run", [False, True])
def test_production_refuses_a_reader_for_a_different_ct_array(
    tmp_path, monkeypatch, dry_run
):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    production.production_predict()
    before = _tree(out)
    model.batches.clear()
    source = Path(argv[argv.index("--uri") + 1])
    other = tmp_path / "other.zarr"
    zarr.open(str(other), mode="w", shape=(5, 20, 32), dtype="u1")[:] = 128
    open_volume = production.FastVesuviusVolume

    def open_other(requested, **kwargs):
        assert Path(requested) == source
        return open_volume(other, **kwargs)

    monkeypatch.setattr(production, "FastVesuviusVolume", open_other)
    if dry_run:
        argv.append("--dry-run")
    with pytest.raises(RuntimeError, match="CT source selection changed while opening"):
        production.production_predict()
    assert not model.batches
    assert _tree(out) == before


def test_production_refuses_a_checkpoint_captured_from_a_different_path(
    tmp_path, monkeypatch
):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    production.production_predict()
    before = _tree(out)
    model.batches.clear()
    checkpoint = Path(argv[argv.index("--checkpoint") + 1])
    other = tmp_path / "other.pt"
    other.write_bytes(checkpoint.read_bytes())
    capture = production.capture_stream

    def capture_other(requested, limit):
        assert requested == checkpoint
        return capture(other, limit)

    monkeypatch.setattr(production, "capture_stream", capture_other)
    with pytest.raises(RuntimeError, match="checkpoint path changed while capturing"):
        production.production_predict()
    assert not model.batches
    assert _tree(out) == before


@pytest.mark.parametrize("kind", ["oversize", "fifo"])
def test_checkpoint_capture_fails_before_torch_load(tmp_path, monkeypatch, kind):
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    if kind == "oversize":
        argv.extend(["--max-checkpoint-bytes", "1"])
    else:
        fifo = tmp_path / "checkpoint.fifo"
        os.mkfifo(fifo)
        _set(argv, "--checkpoint", fifo)
    monkeypatch.setattr(torch, "load", lambda *a, **k: pytest.fail("checkpoint load"))
    with pytest.raises(ValueError, match="exceeds|regular file"):
        production.production_predict()
    assert not out.exists()


@pytest.mark.parametrize("value", ["0", "-1", str(sys.maxsize)])
def test_invalid_capture_limits_fail_as_usage_errors(tmp_path, monkeypatch, value):
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    argv.extend(["--max-checkpoint-bytes", value])
    with pytest.raises(SystemExit) as exc:
        production.production_predict()
    assert exc.value.code == 2
    assert not out.exists()


@pytest.mark.parametrize("value", [float("nan"), {"not", "json"}])
def test_config_metadata_must_be_serializable_before_model_work(
    tmp_path, monkeypatch, value
):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    checkpoint = argv[argv.index("--checkpoint") + 1]
    saved = torch.load(checkpoint, weights_only=False)
    saved["config"]["unrelated_setting"] = value
    torch.save(saved, checkpoint)
    with pytest.raises(ValueError, match="config cannot be recorded as JSON"):
        production.production_predict()
    assert not model.batches
    assert not out.exists()


def test_direct_cli_dry_run_from_external_directory(tmp_path, monkeypatch):
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    result = subprocess.run(
        [
            sys.executable,
            str(Path(production.__file__).resolve()),
            *argv[1:],
            "--dry-run",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
        timeout=45,
    )
    plan = json.loads(result.stdout)
    assert plan["status"] == "PLANNED"
    assert plan["tiles_total"] == 6
    assert not out.exists()


# --- review of #599: the requested inputs are rechecked before staging, and the group beside its array ---


def _retargetable_input(tmp_path, argv, out, alias):
    """Request the fixture's input through a link, as the staging test above does. Return the link, the output it
    will be retargeted at, and the error that must follow."""
    store, metadata = out / f"{BASE}.zarr", out / f"{BASE}_meta.json"
    if alias == "checkpoint":
        option, requested = "--checkpoint", tmp_path / "selected.pt"
        link, target = requested, metadata
        error = (ValueError, "artifact collision")
    elif alias == "ct_group":
        option, requested = "--uri", tmp_path / "selected.zarr"
        link, target = requested, store
        error = (RuntimeError, "CT source selection changed")
    else:
        option, requested = "--uri", tmp_path / "selected.zarr"
        requested.mkdir()
        link, target = requested / "0", store / "0"
        error = (RuntimeError, "CT source selection changed")
    link.symlink_to(
        Path(argv[argv.index(option) + 1]), target_is_directory=alias != "checkpoint"
    )
    _set(argv, option, requested)
    return link, target, error


@pytest.mark.parametrize("alias", ["ct_group", "ct_level", "checkpoint"])
def test_production_rechecks_requested_input_links_before_staging(
    tmp_path, monkeypatch, alias
):
    """VOLUME_INFERENCE.md: the input checks run before staging as well as after it. A requested input retargeted
    during inference is refused before any store is staged."""
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    link, target, (error, message) = _retargetable_input(tmp_path, argv, out, alias)
    production.production_predict()
    before = _tree(out)
    forward = model.forward
    stage = production.stage_vc3d_zarr
    staged = []

    def retarget_during_inference(x):
        if link.resolve() != target:
            link.unlink()
            link.symlink_to(target, target_is_directory=alias != "checkpoint")
        return forward(x)

    def record_staging(path, *args, **kwargs):
        staged.append(path)
        return stage(path, *args, **kwargs)

    monkeypatch.setattr(model, "forward", retarget_during_inference)
    monkeypatch.setattr(production, "stage_vc3d_zarr", record_staging)
    with pytest.raises(error, match=message):
        production.production_predict()
    assert link.resolve() == target
    assert not staged
    assert _tree(out) == before
    assert not list(out.glob(".*-*"))


def test_a_ct_group_retargeted_to_one_with_the_same_level_0_is_refused(
    tmp_path, monkeypatch
):
    """The recheck compares the requested group as well as the array it selects. Retargeted to another group whose
    level 0 is the same array, the request no longer names the group the run planned."""
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    array = Path(argv[argv.index("--uri") + 1]).resolve()
    planned, other = tmp_path / "planned.zarr", tmp_path / "other.zarr"
    for group in (planned, other):
        group.mkdir()
        (group / "0").symlink_to(array, target_is_directory=True)
    link = tmp_path / "selected.zarr"
    link.symlink_to(planned, target_is_directory=True)
    _set(argv, "--uri", link)
    production.production_predict()
    before = _tree(out)
    write = zarr.Array.__setitem__

    def retarget_while_staging(staged, key, values):
        write(staged, key, values)
        if staged.chunks == (1, 256, 256) and link.resolve() != other:
            link.unlink()
            link.symlink_to(other, target_is_directory=True)

    monkeypatch.setattr(zarr.Array, "__setitem__", retarget_while_staging)
    with pytest.raises(RuntimeError, match="CT source selection changed"):
        production.production_predict()
    assert link.resolve() == other
    assert production_artifacts.local_volume_array_path(link) == array
    assert _tree(out) == before
    assert not list(out.glob(".*-*"))


def test_a_checkpoint_from_another_path_is_refused_before_it_is_decoded(
    tmp_path, monkeypatch
):
    """#600 compares the captured checkpoint path before decoding. Bytes captured from another file never reach the
    checkpoint loader."""
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    production.production_predict()
    before = _tree(out)
    model.batches.clear()
    checkpoint = Path(argv[argv.index("--checkpoint") + 1])
    other = tmp_path / "other.pt"
    other.write_bytes(checkpoint.read_bytes())
    capture, load = production.capture_stream, production.load_checkpoint
    decoded = []

    def capture_other(requested, limit):
        return capture(other, limit)

    def record_decoding(*args, **kwargs):
        decoded.append(args)
        return load(*args, **kwargs)

    monkeypatch.setattr(production, "capture_stream", capture_other)
    monkeypatch.setattr(production, "load_checkpoint", record_decoding)
    with pytest.raises(RuntimeError, match="checkpoint path changed while capturing"):
        production.production_predict()
    assert not decoded
    assert not model.batches
    assert _tree(out) == before


@pytest.mark.parametrize("dry_run", [False, True])
def test_a_reader_for_a_smaller_ct_array_is_refused_before_its_shape_is_used(
    tmp_path, monkeypatch, dry_run
):
    """#600 checks the opened CT array before its geometry. A reader for an array too small for the requested region
    reports the changed selection, not that array's shape."""
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    production.production_predict()
    before = _tree(out)
    model.batches.clear()
    other = tmp_path / "other.zarr"
    zarr.open(str(other), mode="w", shape=(5, 12, 15), dtype="u1")[:] = 128
    open_volume = production.FastVesuviusVolume

    def open_other(requested, **kwargs):
        return open_volume(other, **kwargs)

    monkeypatch.setattr(production, "FastVesuviusVolume", open_other)
    if dry_run:
        argv.append("--dry-run")
    with pytest.raises(RuntimeError, match="CT source selection changed while opening"):
        production.production_predict()
    assert not model.batches
    assert _tree(out) == before
