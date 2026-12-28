"""Exercise the production CLI against a real local volume and checkpoint."""

import json
import sys
from pathlib import Path
from weakref import ref

import numpy as np
import pytest
import torch
import zarr

from scripts import production_predict as production
from vesuvius_autoresearch.core import model_wrappers, vesuvius_loader


class ConstantModel(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.bias = torch.nn.Parameter(torch.tensor(0.0))
        self.batches = []

    def forward(self, x):
        assert x.ndim == 5 and x.shape[1:3] == (1, 2)
        assert torch.allclose(x, torch.full_like(x, 128 / 255))
        self.batches.append(len(x))
        return self.bias.expand(x.shape[0], 1, x.shape[-2], x.shape[-1])


def production_fixture(tmp_path, monkeypatch):
    volume = tmp_path / "ct.zarr"
    array = zarr.open(
        str(volume), mode="w", shape=(5, 20, 24), chunks=(2, 8, 8), dtype="u1"
    )
    array[:] = 128
    model = ConstantModel()
    checkpoint = tmp_path / "trained.pt"
    torch.save(
        {
            "config": {
                "architecture": "gated_unet",
                "patch_size": 8,
                "num_layers": 2,
                "base_feat": 4,
                "voxel_size_um": 2.0,
            },
            "model_state_dict": model.state_dict(),
        },
        checkpoint,
    )
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(model_wrappers, "build_inference_model", lambda **kwargs: model)
    # The prediction wrapper imports the same canonical factory at module load.
    monkeypatch.setattr(
        "scripts.inference.predict.build_inference_model", lambda **kwargs: model
    )
    out = tmp_path / "output"
    argv = [
        "production_predict.py",
        "--uri",
        str(volume),
        "--checkpoint",
        str(checkpoint),
        "--x",
        "3",
        "--y",
        "2",
        "--z",
        "1",
        "--width",
        "13",
        "--height",
        "11",
        "--stride",
        "4",
        "--batch-size",
        "4",
        "--out-dir",
        str(out),
    ]
    monkeypatch.setattr(sys, "argv", argv)
    return out, argv, model


def test_production_checkpoint_volume_edges_and_metadata(tmp_path, monkeypatch):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    argv.extend(
        [
            "--max-accumulator-bytes",
            str(13 * 11 * 8),
            "--max-decoded-chunk-bytes",
            "128",
        ]
    )
    read_model_block = production.read_model_block
    origins = []

    def track_block(volume, z, y, x, depth, size):
        origins.append((z, y, x))
        return read_model_block(volume, z, y, x, depth, size)

    monkeypatch.setattr(production, "read_model_block", track_block)
    production.production_predict()
    dest = next(out.glob("*.zarr"))
    result = zarr.open(str(dest / "0"), mode="r")[:]
    assert result.shape == (1, 11, 13)
    np.testing.assert_array_equal(result, np.full((1, 11, 13), 127, np.uint8))
    assert model.batches == [4, 2]  # six tiles, including the remainder batch
    assert origins == [(1, y, x) for y in (2, 5) for x in (3, 7, 8)]
    attrs = json.loads((dest / ".zattrs").read_text())
    transforms = attrs["multiscales"][0]["datasets"][0]["coordinateTransformations"]
    assert transforms[0]["scale"] == [2.0, 2.0, 2.0]
    assert transforms[1]["translation"] == [2.0, 4.0, 6.0]  # z, y, x in micrometers
    metadata = json.loads(next(out.glob("*_meta.json")).read_text())
    assert metadata["patch_size"] == 8
    assert metadata["position_xyz"] == [3, 2, 1]
    assert metadata["output_image_path"] is None
    assert metadata["scale_bar_cm"] is False
    resources = metadata["resource_plan"]
    assert resources["accumulator_dtype"] == "float32"
    assert resources["accumulator_arrays"] == 2
    assert resources["accumulator_bytes"] == resources["max_accumulator_bytes"] == 1144
    assert resources["decoded_ct_chunk"] == {
        "shape_zyx": [2, 8, 8],
        "dtype": "|u1",
        "bytes": 128,
        "max_bytes": 128,
    }


@pytest.mark.parametrize("batch_size, expected_batches", [(4, [4, 2]), (32, [6])])
def test_production_reuses_host_batch_without_retaining_tiles(
    tmp_path, monkeypatch, batch_size, expected_batches
):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    argv[argv.index("--batch-size") + 1] = str(batch_size)
    batch_bytes = max(expected_batches) * 2 * 8 * 8 * 4
    argv.extend(["--max-batch-input-bytes", str(batch_bytes)])
    prepare = production.prepare_volume_input
    normalize = production.normalize_blend
    tiles = []
    batches = []
    observed = []

    def track_tile(*args):
        tile = prepare(*args)
        tiles.append(ref(tile.untyped_storage()))
        return tile

    def track_batch(_model, inputs):
        batch = inputs[0]
        storage = batch.untyped_storage()
        tile_bytes = batch[0].numel() * batch.element_size()
        observed.append(
            (
                sum(tile() is not None for tile in tiles),
                storage.nbytes() // tile_bytes,
                not batches or batches[0]() is storage,
            )
        )
        batches.append(ref(storage))

    def check_release_before_normalization(values, weights, **kwargs):
        assert all(storage() is None for storage in batches)
        return normalize(values, weights, **kwargs)

    monkeypatch.setattr(production, "prepare_volume_input", track_tile)
    monkeypatch.setattr(
        production, "normalize_blend", check_release_before_normalization
    )
    model.register_forward_pre_hook(track_batch)
    production.production_predict()

    assert model.batches == expected_batches
    assert observed == [(0, max(expected_batches), True)] * len(expected_batches)
    metadata = json.loads(next(out.glob("*_meta.json")).read_text())
    assert metadata["resource_plan"]["batch_input"] == {
        "capacity": max(expected_batches),
        "channels": 1,
        "dtype": "float32",
        "bytes": batch_bytes,
        "max_bytes": batch_bytes,
    }
    store = next(out.glob("*.zarr"))
    pixels = zarr.open_group(str(store), mode="r")["0"][:]
    np.testing.assert_array_equal(pixels, np.full((1, 11, 13), 127, np.uint8))


def test_production_batches_place_each_tile_at_its_own_origin(tmp_path, monkeypatch):
    _, argv, model = production_fixture(tmp_path, monkeypatch)
    volume = zarr.open(argv[argv.index("--uri") + 1], mode="r+")
    volume[:] = (np.arange(volume.size).reshape(volume.shape) * 7 % 251).astype("u1")

    def forward(x):
        # Logits follow the input, so a tile in the wrong batch slot moves its
        # prediction to another tile's origin.
        return 8 * x[:, 0].mean(dim=1, keepdim=True) - 4

    monkeypatch.setattr(model, "forward", forward)
    exports = []
    for batch_size in ("1", "4"):
        out = tmp_path / f"output_{batch_size}"
        argv[argv.index("--batch-size") + 1] = batch_size
        argv[argv.index("--out-dir") + 1] = str(out)
        production.production_predict()
        store = next(out.glob("*.zarr"))
        exports.append(zarr.open_group(str(store), mode="r")["0"][:])

    assert len(np.unique(exports[0])) > 1
    np.testing.assert_array_equal(exports[1], exports[0])


@pytest.mark.parametrize("extra_rows", [-1, 1])
def test_production_refuses_logits_for_another_batch_size(
    tmp_path, monkeypatch, extra_rows
):
    out, _, model = production_fixture(tmp_path, monkeypatch)

    def forward(x):
        return torch.zeros((len(x) + extra_rows, 1, *x.shape[-2:]))

    monkeypatch.setattr(model, "forward", forward)
    with pytest.raises(ValueError, match=r"ink logits with shape \(batch, 1"):
        production.production_predict()
    assert not out.exists()


@pytest.mark.parametrize("state_key", ["model_state_dict", "model"])
def test_production_releases_saved_checkpoint_storage(tmp_path, monkeypatch, state_key):
    out, _, model = production_fixture(tmp_path, monkeypatch)
    checkpoint_path = tmp_path / "trained.pt"
    checkpoint = torch.load(checkpoint_path, weights_only=True)
    checkpoint.pop("model_state_dict")
    checkpoint[state_key] = {"bias": torch.tensor(1.0)}
    checkpoint["optimizer"] = {"unused": torch.zeros(64)}
    torch.save(checkpoint, checkpoint_path)

    load = production.load_checkpoint
    open_volume = production.FastVesuviusVolume
    transfer = model.to
    storage = {}
    observed = []

    def track_checkpoint(*args, **kwargs):
        loaded = load(*args, **kwargs)
        storage["weights"] = ref(loaded[state_key]["bias"].untyped_storage())
        storage["optimizer"] = ref(loaded["optimizer"]["unused"].untyped_storage())
        return loaded

    def track_volume(*args, **kwargs):
        observed.append(("open CT", storage["optimizer"]() is None))
        return open_volume(*args, **kwargs)

    def track_transfer(*args, **kwargs):
        observed.append(("transfer model", storage["weights"]() is None))
        return transfer(*args, **kwargs)

    monkeypatch.setattr(production, "load_checkpoint", track_checkpoint)
    monkeypatch.setattr(production, "FastVesuviusVolume", track_volume)
    monkeypatch.setattr(model, "to", track_transfer)
    production.production_predict()

    assert observed == [("open CT", True), ("transfer model", True)]
    assert model.batches == [4, 2]
    store = next(out.glob("*.zarr"))
    pixels = zarr.open_group(str(store), mode="r")["0"][:]
    expected = int(torch.sigmoid(torch.tensor(1.0)).item() * 255)
    np.testing.assert_array_equal(pixels, np.full((1, 11, 13), expected, np.uint8))


def test_production_reuses_blend_values_and_releases_weights(tmp_path, monkeypatch):
    out, _, _ = production_fixture(tmp_path, monkeypatch)
    normalize = production.normalize_blend
    quantize = production.quantize_probabilities
    blend_planes = []
    resident_at_quantization = []
    reused = []

    def remember_blend_planes(values, weights, **kwargs):
        blend_planes.extend((ref(values), ref(weights)))
        normalized = normalize(values, weights, **kwargs)
        reused.append(normalized is values)
        return normalized

    def check_planes_at_quantization(values):
        resident_at_quantization.extend(plane() is not None for plane in blend_planes)
        return quantize(values)

    monkeypatch.setattr(production, "normalize_blend", remember_blend_planes)
    monkeypatch.setattr(
        production, "quantize_probabilities", check_planes_at_quantization
    )
    production.production_predict()

    assert reused == [True]
    assert resident_at_quantization == [False, False]
    store = next(out.glob("*.zarr"))
    pixels = zarr.open_group(str(store), mode="r")["0"][:]
    np.testing.assert_array_equal(pixels, np.full((1, 11, 13), 127, np.uint8))


def test_production_releases_host_arrays_after_their_last_use(tmp_path, monkeypatch):
    out, _, _ = production_fixture(tmp_path, monkeypatch)
    quantize = production.quantize_probabilities
    stage_zarr = production.stage_vc3d_zarr
    stage_metadata = production.stage_prediction_metadata
    arrays = []
    observations = {}

    def trace_quantization(probabilities):
        pixels = quantize(probabilities)
        arrays.extend((ref(probabilities), ref(pixels)))
        return pixels

    def trace_zarr(*args, **kwargs):
        observations["store"] = [array() is not None for array in arrays]
        return stage_zarr(*args, **kwargs)

    def trace_metadata(*args, **kwargs):
        observations["metadata"] = [array() is not None for array in arrays]
        return stage_metadata(*args, **kwargs)

    monkeypatch.setattr(production, "quantize_probabilities", trace_quantization)
    monkeypatch.setattr(production, "stage_vc3d_zarr", trace_zarr)
    monkeypatch.setattr(production, "stage_prediction_metadata", trace_metadata)
    production.production_predict()

    assert observations == {"store": [False, True], "metadata": [False, False]}
    store = next(out.glob("*.zarr"))
    pixels = zarr.open_group(str(store), mode="r")["0"][:]
    np.testing.assert_array_equal(pixels, np.full((1, 11, 13), 127, np.uint8))
    metadata = json.loads(next(out.glob("*_meta.json")).read_text())
    assert metadata["ink_stats"] == {"mean": 0.5, "max": 0.5}


def test_production_releases_model_before_blend_normalization(tmp_path, monkeypatch):
    out, _, _ = production_fixture(tmp_path, monkeypatch)
    normalize = production.normalize_blend
    model_refs = []
    batch_sizes = []
    observed = []

    def build_model(*args, **kwargs):
        model = ConstantModel()
        model_refs.extend((ref(model), ref(model.bias.untyped_storage())))
        model.register_forward_pre_hook(
            lambda _module, inputs: batch_sizes.append(len(inputs[0]))
        )
        return model

    def observe_normalization(*args, **kwargs):
        observed.append([value() is None for value in model_refs])
        return normalize(*args, **kwargs)

    monkeypatch.setattr(production, "build_prediction_model", build_model)
    monkeypatch.setattr(production, "normalize_blend", observe_normalization)
    production.production_predict()

    assert observed == [[True, True]]
    assert batch_sizes == [4, 2]
    store = next(out.glob("*.zarr"))
    pixels = zarr.open_group(str(store), mode="r")["0"][:]
    np.testing.assert_array_equal(pixels, np.full((1, 11, 13), 127, np.uint8))


def test_production_memory_profile_is_opt_in_and_preserves_pixels(
    tmp_path, monkeypatch
):
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    profile_type = production.RegionalMemoryProfile
    monkeypatch.setattr(
        production,
        "RegionalMemoryProfile",
        lambda *args: pytest.fail("profiling enabled by default"),
    )
    production.production_predict()
    sidecar = next(out.glob("*_meta.json"))
    store = next(out.glob("*.zarr"))
    assert "memory_profile" not in json.loads(sidecar.read_text())
    before = zarr.open_group(str(store), mode="r")["0"][:]

    monkeypatch.setattr(production, "RegionalMemoryProfile", profile_type)
    argv.append("--profile-memory")
    production.production_predict()

    profile = json.loads(sidecar.read_text())["memory_profile"]
    assert profile["device"] == "cpu" and profile["units"] == "bytes"
    assert [entry["phase"] for entry in profile["observations"]] == [
        "before_models",
        "models_loaded",
        "inference_complete",
        "metadata_ready",
    ]
    assert all(entry["process_rss_bytes"] > 0 for entry in profile["observations"])
    assert all(entry["cuda"] is None for entry in profile["observations"])
    np.testing.assert_array_equal(zarr.open_group(str(store), mode="r")["0"][:], before)


@pytest.mark.parametrize(
    "option,value",
    [
        ("--width", "4"),
        ("--stride", "9"),
        ("--batch-size", "0"),
        ("--x", "-1"),
        ("--max-decoded-chunk-bytes", "0"),
    ],
)
def test_invalid_prediction_geometry_fails_early(tmp_path, monkeypatch, option, value):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    if option in argv:
        argv[argv.index(option) + 1] = value
    else:
        argv.extend([option, value])
    with pytest.raises((ValueError, SystemExit)):
        production.production_predict()
    assert model.batches == []
    assert not list(out.glob("*.zarr"))


def test_real_resenc_checkpoint_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    config = {
        "architecture": "resenc_unet",
        "patch_size": 8,
        "num_layers": 8,
        "base_feat": 4,
    }
    model = model_wrappers.build_inference_model(**config).eval()
    checkpoint = tmp_path / "model.pt"
    torch.save({"config": config, "model_state_dict": model.state_dict()}, checkpoint)
    data = np.random.default_rng(3).integers(0, 256, (8, 8, 8), dtype=np.uint8)
    volume = tmp_path / "ct.zarr"
    array = zarr.open(str(volume), mode="w", shape=data.shape, dtype="u1")
    array[:] = data
    with torch.no_grad():
        expected = torch.sigmoid(
            model(torch.from_numpy(data.astype(np.float32) / 255)[None, None])
        )
    out = tmp_path / "predictions"
    production.production_predict(
        [
            "--uri",
            str(volume),
            "--checkpoint",
            str(checkpoint),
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
            "--out-dir",
            str(out),
        ]
    )
    actual = zarr.open(str(next(out.glob("*.zarr")) / "0"), mode="r")[:]
    np.testing.assert_allclose(
        actual[0], (expected.numpy()[0, 0] * 255).astype(np.uint8), atol=1
    )


@pytest.mark.parametrize("resize_logits", [False, True])
def test_production_tensor_validation_checks_only_extrema(
    tmp_path, monkeypatch, resize_logits
):
    out, _, model = production_fixture(tmp_path, monkeypatch)
    if resize_logits:
        forward = model.forward
        monkeypatch.setattr(model, "forward", lambda x: forward(x)[..., ::2, ::2])
    isfinite = torch.isfinite
    checked_sizes = []

    def observe_check(tensor):
        checked_sizes.append(tensor.numel())
        return isfinite(tensor)

    monkeypatch.setattr(torch, "isfinite", observe_check)
    production.production_predict()

    assert checked_sizes and max(checked_sizes) <= 2
    assert model.batches == [4, 2]
    pixels = zarr.open(str(next(out.glob("*.zarr")) / "0"), mode="r")[:]
    np.testing.assert_array_equal(pixels, np.full((1, 11, 13), 127, np.uint8))


@pytest.mark.parametrize("bad_logit", [float("inf"), float("-inf"), float("nan")])
def test_production_rejects_nonfinite_logits_before_sigmoid(
    tmp_path, monkeypatch, bad_logit
):
    out, _, model = production_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(
        model, "forward", lambda x: torch.full((len(x), 1, 8, 8), bad_logit)
    )
    with pytest.raises(ValueError, match="finite floating-point ink logits"):
        production.production_predict()
    assert not out.exists()


@pytest.mark.parametrize("dtype", [torch.float32, torch.float16])
def test_production_weights_owned_probabilities_without_losing_precision(
    tmp_path, monkeypatch, dtype
):
    out, _, model = production_fixture(tmp_path, monkeypatch)
    forward = model.forward
    monkeypatch.setattr(model, "forward", lambda x: forward(x).to(dtype) + 1)
    sigmoid = torch.sigmoid
    all_finite = production.all_finite
    logit_refs, probabilities, retained_logits = [], [], []

    def track_sigmoid(logits):
        logit_refs.append(ref(logits.untyped_storage()))
        result = sigmoid(logits)
        probabilities.append((result, result.clone()))
        return result

    def track_validation(tensor):
        if tensor.ndim == 3:
            retained_logits.append(logit_refs[-1]() is not None)
        return all_finite(tensor)

    monkeypatch.setattr(torch, "sigmoid", track_sigmoid)
    monkeypatch.setattr(production, "all_finite", track_validation)
    production.production_predict()

    assert model.batches == [4, 2]
    window = production.hann2d(8, 8)
    for actual, initial in probabilities:
        expected = initial[:, 0] * window if dtype == torch.float32 else initial[:, 0]
        assert torch.equal(actual[:, 0], expected)
    assert retained_logits == [False, False]
    pixels = zarr.open(str(next(out.glob("*.zarr")) / "0"), mode="r")[:]
    np.testing.assert_array_equal(pixels, np.full((1, 11, 13), 186, np.uint8))


def test_production_rejects_nonfinite_probabilities_after_resize(tmp_path, monkeypatch):
    out, _, model = production_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(model, "forward", lambda x: torch.zeros(len(x), 1, 4, 4))
    monkeypatch.setattr(
        production.F,
        "interpolate",
        lambda logits, *, size, **kwargs: logits.new_full(
            (*logits.shape[:2], *size), float("nan")
        ),
    )
    with pytest.raises(ValueError, match="model returned non-finite probabilities"):
        production.production_predict()
    assert not out.exists()


@pytest.mark.parametrize("bad_logit", [float("inf"), float("-inf"), float("nan")])
def test_production_checks_every_logit_in_the_batch(tmp_path, monkeypatch, bad_logit):
    out, _, model = production_fixture(tmp_path, monkeypatch)

    def forward(x):
        # One bad value, in the last row of the last tile: +inf and -inf would
        # otherwise pass sigmoid as 1 and 0, and NaN would get the later message.
        logits = torch.zeros((len(x), 1, *x.shape[-2:]))
        logits[-1, 0, -1, -1] = bad_logit
        return logits

    monkeypatch.setattr(model, "forward", forward)
    with pytest.raises(ValueError, match="finite floating-point ink logits"):
        production.production_predict()
    assert not out.exists()


def test_production_checks_every_probability_in_the_batch(tmp_path, monkeypatch):
    out, _, model = production_fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(model, "forward", lambda x: torch.zeros(len(x), 1, 4, 4))

    def interpolate(logits, *, size, **kwargs):
        resized = logits.new_zeros((*logits.shape[:2], *size))
        resized[-1, 0, -1, -1] = float("nan")
        return resized

    monkeypatch.setattr(production.F, "interpolate", interpolate)
    with pytest.raises(ValueError, match="model returned non-finite probabilities"):
        production.production_predict()
    assert not out.exists()


def test_production_uses_checkpoint_ridge_sigma(tmp_path, monkeypatch):
    out, argv, model = production_fixture(tmp_path, monkeypatch)
    checkpoint_path = argv[argv.index("--checkpoint") + 1]
    checkpoint = torch.load(checkpoint_path, weights_only=False)
    checkpoint["config"].update(use_ridges=True, ridge_sigma=3.0, num_layers=3)
    torch.save(checkpoint, checkpoint_path)
    argv.extend(["--max-tile-input-bytes", "2560"])
    seen = []

    def ridges(ct, *, sigma):
        seen.append((ct.shape, sigma))
        return np.ones_like(ct)

    def forward(x):
        assert x.shape[1:3] == (2, 3)
        torch.testing.assert_close(x[:, 0], torch.full_like(x[:, 0], 128 / 255))
        assert torch.all(x[:, 1] == 1)
        return torch.zeros((len(x), 1, 8, 8))

    monkeypatch.setattr(vesuvius_loader, "detect_ridges", ridges)
    monkeypatch.setattr(model, "forward", forward)
    production.production_predict()
    assert seen and set(seen) == {((5, 8, 8), 3.0)}
    assert next(out.glob("*.zarr")).exists()
    metadata = json.loads(next(out.glob("*_meta.json")).read_text())
    batch_input = metadata["resource_plan"]["batch_input"]
    assert batch_input["channels"] == 2
    assert batch_input["bytes"] == 4 * 2 * 3 * 8 * 8 * 4
    assert metadata["resource_plan"]["tile_input"] == {
        "patch_size": 8,
        "model_layers": 3,
        "context_layers": 5,
        "channels": 2,
        "dtype": "float32",
        "bytes": 2560,
        "max_bytes": 2560,
    }


def test_failed_production_metadata_install_leaves_no_previous_record(
    tmp_path, monkeypatch
):
    out, _, _ = production_fixture(tmp_path, monkeypatch)
    production.production_predict()
    metadata = next(out.glob("*_meta.json"))
    replace = Path.replace

    def stopped(path, target):
        if Path(target) == metadata:
            assert not metadata.exists()
            raise OSError("stopped during metadata installation")
        return replace(path, target)

    monkeypatch.setattr(Path, "replace", stopped)
    with pytest.raises(OSError, match="stopped during metadata installation"):
        production.production_predict()
    assert list(out.glob("*.zarr"))
    assert not metadata.exists()
    assert not list(out.glob(".*-*"))


@pytest.mark.parametrize("artifact", ["zarr", "metadata", "profile"])
def test_failed_production_preparation_preserves_the_previous_run(
    tmp_path, monkeypatch, artifact
):
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    production.production_predict()

    def snapshot():
        return {
            path.relative_to(out): path.read_bytes()
            for path in out.rglob("*")
            if path.is_file()
        }

    before = snapshot()
    assert next(out.glob("*_meta.json")).is_file()
    checkpoint_path = argv[argv.index("--checkpoint") + 1]
    checkpoint = torch.load(checkpoint_path, weights_only=True)
    checkpoint["model_state_dict"]["bias"].fill_(2)
    torch.save(checkpoint, checkpoint_path)
    write_chunk = zarr.Array.__setitem__
    write_text = Path.write_text

    def fail_after_chunk(array, key, values):
        write_chunk(array, key, values)
        if array.chunks == (1, 256, 256):
            raise OSError("stopped during Zarr preparation")

    def fail_after_partial_record(path, data, *args, **kwargs):
        if '"prediction_complete"' in data:
            write_text(path, '{"prediction_complete":', *args, **kwargs)
            raise OSError("stopped during metadata preparation")
        return write_text(path, data, *args, **kwargs)

    sample = production.RegionalMemoryProfile.sample

    def fail_at_metadata_ready(self, phase):
        if phase == "metadata_ready":
            assert list(out.glob(".prediction-zarr-*/new.zarr/0/.zarray"))
            raise OSError("stopped during profile preparation")
        sample(self, phase)

    if artifact == "zarr":
        monkeypatch.setattr(zarr.Array, "__setitem__", fail_after_chunk)
    elif artifact == "metadata":
        monkeypatch.setattr(Path, "write_text", fail_after_partial_record)
    else:
        argv.append("--profile-memory")
        monkeypatch.setattr(
            production.RegionalMemoryProfile, "sample", fail_at_metadata_ready
        )
    with pytest.raises(OSError, match="stopped during .* preparation"):
        production.production_predict()

    assert snapshot() == before
    assert not list(out.glob(".*-*"))


# --- review of #597: the completion record is installed after the store ---
def test_a_failed_store_install_restores_the_store_and_publishes_no_record(
    tmp_path, monkeypatch
):
    """The record is staged before the store is installed, but published after it:
    installed first, a store rollback would leave it describing a store it is not."""
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    production.production_predict()
    store = next(out.glob("*.zarr"))
    metadata = next(out.glob("*_meta.json"))
    previous_store = {
        path.relative_to(store): path.read_bytes()
        for path in store.rglob("*")
        if path.is_file()
    }
    checkpoint_path = argv[argv.index("--checkpoint") + 1]
    checkpoint = torch.load(checkpoint_path, weights_only=True)
    checkpoint["model_state_dict"]["bias"].fill_(2)
    torch.save(checkpoint, checkpoint_path)
    rename = Path.rename

    def fail_store_install(path, target):
        if Path(target) == store and path.name == "new.zarr":
            raise OSError("stopped during store installation")
        return rename(path, target)

    monkeypatch.setattr(Path, "rename", fail_store_install)
    with pytest.raises(OSError, match="stopped during store installation"):
        production.production_predict()

    assert not metadata.exists()
    assert {
        path.relative_to(store): path.read_bytes()
        for path in store.rglob("*")
        if path.is_file()
    } == previous_store
    assert not list(out.glob(".*-*"))


# --- review of #601: each memory observation follows the work its phase names ---
def test_memory_observations_follow_the_work_their_phases_name(tmp_path, monkeypatch):
    """The profile's record says it starts before the first model construction. `models_loaded` follows the weights
    and the move to the device. `inference_complete` follows the last batch and the blend. `metadata_ready` follows the
    store's preparation, which the cleanup test checks."""
    _, argv, model = production_fixture(tmp_path, monkeypatch)
    events = []

    def record(name, call):
        def recorded(*args, **kwargs):
            events.append(name)
            return call(*args, **kwargs)

        return recorded

    sample = production.RegionalMemoryProfile.sample

    def record_sample(self, phase):
        events.append(phase)
        sample(self, phase)

    monkeypatch.setattr(production.RegionalMemoryProfile, "sample", record_sample)
    monkeypatch.setattr(
        production,
        "build_prediction_model",
        record("build", production.build_prediction_model),
    )
    monkeypatch.setattr(
        production, "normalize_blend", record("blend", production.normalize_blend)
    )
    monkeypatch.setattr(
        model, "load_state_dict", record("weights", model.load_state_dict)
    )
    monkeypatch.setattr(model, "to", record("to_device", model.to))
    monkeypatch.setattr(model, "forward", record("batch", model.forward))
    argv.append("--profile-memory")
    production.production_predict()

    assert events == [
        "before_models",
        "build",
        "weights",
        "to_device",
        "models_loaded",
        "batch",
        "batch",
        "blend",
        "inference_complete",
        "metadata_ready",
    ]


# --- review of #602: both blend planes are released before `inference_complete` is sampled ---
def test_both_blend_planes_are_released_before_inference_complete_is_sampled(
    tmp_path, monkeypatch
):
    """`docs/VOLUME_INFERENCE.md` says production releases both blend accumulators before sampling
    `inference_complete`, so that observation does not count them. #602's test checks the planes only at
    quantization, which comes after the sample."""
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    normalize = production.normalize_blend
    sample = production.RegionalMemoryProfile.sample
    blend_planes = []
    resident = {}

    def remember_blend_planes(values, weights, **kwargs):
        blend_planes.extend((ref(values), ref(weights)))
        return normalize(values, weights, **kwargs)

    def check_planes_at_sample(self, phase):
        resident[phase] = [plane() is not None for plane in blend_planes]
        sample(self, phase)

    monkeypatch.setattr(production, "normalize_blend", remember_blend_planes)
    monkeypatch.setattr(
        production.RegionalMemoryProfile, "sample", check_planes_at_sample
    )
    argv.append("--profile-memory")
    production.production_predict()

    assert len(blend_planes) == 2
    assert resident == {
        "before_models": [],
        "models_loaded": [],
        "inference_complete": [False, False],
        "metadata_ready": [False, False],
    }
    store = next(out.glob("*.zarr"))
    pixels = zarr.open_group(str(store), mode="r")["0"][:]
    np.testing.assert_array_equal(pixels, np.full((1, 11, 13), 127, np.uint8))


# --- review of #606: the model is released when no partial batch is left ---
@pytest.mark.parametrize("batch_size", [3, 16])
def test_production_releases_the_model_when_the_last_batch_is_full(
    tmp_path, monkeypatch, batch_size
):
    """#606's test runs four tiles and then two, so the model is always released after a partial flush.
    Six tiles in batches of three, or in one batch clamped to the six tiles, leave no partial batch."""
    out, argv, _ = production_fixture(tmp_path, monkeypatch)
    argv[argv.index("--batch-size") + 1] = str(batch_size)
    normalize = production.normalize_blend
    model_refs = []
    batch_sizes = []
    observed = []

    def build_model(*args, **kwargs):
        model = ConstantModel()
        model_refs.extend((ref(model), ref(model.bias.untyped_storage())))
        model.register_forward_pre_hook(
            lambda _module, inputs: batch_sizes.append(len(inputs[0]))
        )
        return model

    def observe_normalization(*args, **kwargs):
        observed.append([value() is None for value in model_refs])
        return normalize(*args, **kwargs)

    monkeypatch.setattr(production, "build_prediction_model", build_model)
    monkeypatch.setattr(production, "normalize_blend", observe_normalization)
    production.production_predict()

    assert batch_sizes == ([3, 3] if batch_size == 3 else [6])
    assert observed == [[True, True]]
    store = next(out.glob("*.zarr"))
    pixels = zarr.open_group(str(store), mode="r")["0"][:]
    np.testing.assert_array_equal(pixels, np.full((1, 11, 13), 127, np.uint8))


# --- review of #669: a batch is weighted in place exactly when the product keeps the batch's dtype ---


@pytest.mark.parametrize(
    ("logit_dtype", "default_dtype", "in_place"),
    [(torch.float64, torch.float32, True), (torch.float32, torch.float64, False)],
)
def test_production_weights_in_place_by_the_dtype_the_product_keeps(
    tmp_path, monkeypatch, logit_dtype, default_dtype, in_place
):
    """The window takes the default dtype, as the accumulators do. A float64 batch weighted by a float32 window stays
    float64, so it is weighted in place, though the two dtypes differ. A float32 batch weighted by a float64 window
    would round its products if weighted in place, so it is weighted into new tiles instead."""
    out, _, model = production_fixture(tmp_path, monkeypatch)
    forward = model.forward
    monkeypatch.setattr(model, "forward", lambda x: forward(x).to(logit_dtype) + 1)
    sigmoid = torch.sigmoid
    probabilities = []

    def track_sigmoid(logits):
        result = sigmoid(logits)
        probabilities.append((result, result.clone()))
        return result

    monkeypatch.setattr(torch, "sigmoid", track_sigmoid)
    previous = torch.get_default_dtype()
    torch.set_default_dtype(default_dtype)
    try:
        production.production_predict()
        window = production.hann2d(8, 8)
    finally:
        torch.set_default_dtype(previous)

    assert model.batches == [4, 2]
    assert window.dtype == default_dtype
    for actual, initial in probabilities:
        assert actual.dtype == logit_dtype
        expected = initial[:, 0] * window if in_place else initial[:, 0]
        assert torch.equal(actual[:, 0], expected)
    pixels = zarr.open(str(next(out.glob("*.zarr")) / "0"), mode="r")[:]
    np.testing.assert_array_equal(pixels, np.full((1, 11, 13), 186, np.uint8))
