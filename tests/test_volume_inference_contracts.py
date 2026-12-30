"""Regional CT inference must preserve geometry, features, and export provenance."""

import importlib.util
import json
import subprocess
import sys
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from weakref import ref

import numpy as np
import pytest
import torch
import zarr

from scripts.inference import ensemble_predict as ensemble, predict as single
from scripts.validate_prize_artifact import validate
from vesuvius_autoresearch.core import (
    inference as inference_helpers,
    model_wrappers,
    tensor_validation,
    vesuvius_loader,
)
from vesuvius_autoresearch.core.inference import (
    multitask_inference_recipe,
    multitask_probabilities,
)


@pytest.mark.parametrize("complete", [True, False])
def test_blend_normalization_avoids_full_size_fallbacks(monkeypatch, complete):
    weights = torch.tensor([[0.25, 0.75, 0.125], [0.5, 1.25, 1.0]]).T
    if not complete:
        weights[0, 0] = 0
        weights[2, 1] = -0.25
    values = torch.arange(6, dtype=torch.float32).reshape(weights.shape) / 16
    original_weights = weights.clone()
    original_values = values.clone()
    where = torch.where
    expected = values / where(weights > 0, weights, torch.ones_like(weights))
    fallbacks = []

    def observe_fallback(condition, covered, other):
        fallbacks.append((other.shape, other.dtype, other.device))
        return where(condition, covered, other)

    monkeypatch.setattr(torch, "where", observe_fallback)
    actual = inference_helpers.normalize_blend(values, weights, complete)

    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    torch.testing.assert_close(weights, original_weights, rtol=0, atol=0)
    torch.testing.assert_close(values, original_values, rtol=0, atol=0)
    expected_fallbacks = (
        [] if complete else [(torch.Size([]), weights.dtype, weights.device)]
    )
    assert fallbacks == expected_fallbacks


@pytest.mark.parametrize(
    "dtype", [torch.float16, torch.bfloat16, torch.float32, torch.float64]
)
@pytest.mark.parametrize("complete", [True, False])
def test_blend_normalization_checks_only_extrema(monkeypatch, dtype, complete):
    values = torch.full((16, 32), 0.25, dtype=dtype).T
    weights = torch.full_like(values, 0.5)
    if not complete:
        weights[0, 0] = 0
    isfinite = torch.isfinite
    aminmax = torch.aminmax
    checked_sizes = []

    def observe_check(plane):
        checked_sizes.append(plane.numel())
        return isfinite(plane)

    def avoid_strided_copy(plane):
        assert plane.is_contiguous()
        return aminmax(plane)

    monkeypatch.setattr(torch, "isfinite", observe_check)
    monkeypatch.setattr(torch, "aminmax", avoid_strided_copy)
    actual = inference_helpers.normalize_blend(values, weights, complete)
    assert checked_sizes == [2, 2]
    expected = values / torch.where(weights > 0, weights, torch.ones_like(weights))
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)


@pytest.mark.parametrize("nonfinite", [float("nan"), float("inf"), -float("inf")])
@pytest.mark.parametrize("field", ["values", "weights"])
@pytest.mark.parametrize("complete", [True, False])
def test_blend_normalization_rejects_nonfinite_samples(nonfinite, field, complete):
    values = torch.ones((4, 8)).T
    weights = torch.ones_like(values)
    weights[0, 0] = 0
    (values if field == "values" else weights)[-1, -1] = nonfinite

    with pytest.raises(ValueError, match="blend must be finite"):
        inference_helpers.normalize_blend(values, weights, complete)


@pytest.mark.parametrize("uncovered", [-0.5, -0.0, 0.0])
@pytest.mark.parametrize("reuse_values", [False, True])
def test_complete_blend_rejects_nonpositive_weights(uncovered, reuse_values):
    values = torch.ones(2)
    weights = torch.tensor([0.5, uncovered])

    with pytest.raises(ValueError, match="complete prediction has uncovered pixels"):
        inference_helpers.normalize_blend(values, weights, reuse_values=reuse_values)
    torch.testing.assert_close(values, torch.ones_like(values), rtol=0, atol=0)


def test_blend_normalization_preserves_empty_and_nonreal_inputs():
    empty = torch.empty(0)
    assert inference_helpers.normalize_blend(empty, empty).numel() == 0
    values = torch.tensor([1 + 2j, 3 - 4j])
    weights = torch.tensor([1, 2])
    torch.testing.assert_close(
        inference_helpers.normalize_blend(values, weights), values / weights
    )


@pytest.mark.parametrize(
    "make",
    [
        pytest.param(lambda: torch.ones((2, 2)).to_sparse(), id="sparse"),
        pytest.param(lambda: torch.empty(3, device="meta"), id="meta"),
        pytest.param(lambda: torch.tensor([1, 2]), id="int64"),
        pytest.param(lambda: torch.tensor([True, False]), id="bool"),
        pytest.param(lambda: torch.tensor([1 + 2j]), id="complex"),
        pytest.param(lambda: torch.empty(0), id="empty"),
    ],
)
def test_validation_extent_returns_other_tensors_for_a_direct_check(make):
    # Only dense, nonempty floating-point tensors on CPU or CUDA reduce to extrema.
    tensor = make()
    assert tensor_validation.validation_extent(tensor) is tensor


def test_float32_shard_reuses_denominator_storage(monkeypatch):
    values = torch.tensor([[0.2, 0.75, 0.0], [0.4, 0.7, 0.0]])
    weights = torch.tensor([[0.3, 1.5, -0.0], [-0.5, 1.25, 0.0]])
    before = (values.clone(), weights.clone())
    where = torch.where
    expected = values / where(weights > 0, weights, weights.new_ones(()))
    denominators = []

    def observe_denominator(*args):
        denominator = where(*args)
        denominators.append(denominator)
        return denominator

    monkeypatch.setattr(torch, "where", observe_denominator)
    actual = inference_helpers.normalize_blend(values, weights, complete=False)

    assert len(denominators) == 1 and actual is denominators[0]
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    torch.testing.assert_close((values, weights), before, rtol=0, atol=0)


@pytest.mark.parametrize("grad_field", ["values", "weights"])
def test_shard_normalization_preserves_gradients(grad_field):
    values = torch.tensor([[0.2, 0.75]], requires_grad=grad_field == "values")
    weights = torch.tensor([[0.3, 0.0]], requires_grad=grad_field == "weights")
    operand = values if grad_field == "values" else weights
    expected = values / torch.where(weights > 0, weights, weights.new_ones(()))
    actual = inference_helpers.normalize_blend(
        values, weights, complete=False, reuse_values=True
    )
    assert actual is not values
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    torch.testing.assert_close(
        torch.autograd.grad(actual.sum(), operand),
        torch.autograd.grad(expected.sum(), operand),
        rtol=0,
        atol=0,
    )


@pytest.mark.parametrize("width", [0, 4])
def test_shard_normalization_preserves_forward_gradient(width):
    values = torch.arange(2 * width, dtype=torch.float32).reshape(2, width)
    weights = torch.full_like(values, 0.5)
    weights[:, ::2] = 0
    forward_ad = torch.autograd.forward_ad
    with forward_ad.dual_level():
        values = forward_ad.make_dual(values, torch.ones_like(values))
        weights = forward_ad.make_dual(weights, torch.ones_like(weights))
        expected = values / torch.where(weights > 0, weights, weights.new_ones(()))
        actual = inference_helpers.normalize_blend(
            values, weights, complete=False, reuse_values=True
        )
        assert actual is not values
        torch.testing.assert_close(
            forward_ad.unpack_dual(actual),
            forward_ad.unpack_dual(expected),
            rtol=0,
            atol=0,
        )


@pytest.mark.parametrize("cast_values", [False, True])
def test_shard_normalization_preserves_broadcast_and_promotion(cast_values):
    values = torch.tensor([[0.2, 0.75], [0.4, 0.5]])
    weights = torch.tensor([[0.3, 0.0]])
    if cast_values:
        values = values.double()
        weights = weights.repeat(2, 1)
    expected = values / torch.where(weights > 0, weights, weights.new_ones(()))
    actual = inference_helpers.normalize_blend(
        values, weights, complete=False, reuse_values=True
    )
    assert actual is not values
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)


@pytest.mark.parametrize("weight_dtype", [torch.float64, torch.float16])
@pytest.mark.parametrize("reuse_values", [False, True])
def test_float32_shard_promotes_over_other_weight_dtypes(weight_dtype, reuse_values):
    # Neither plane is reused unless both are float32, so the quotient keeps its promotion.
    values = torch.tensor([[0.2, 0.75], [0.4, 0.5]])
    weights = torch.tensor([[0.3, 0.0], [0.7, -0.5]], dtype=weight_dtype)
    before = (values.clone(), weights.clone())
    expected = values / torch.where(weights > 0, weights, weights.new_ones(()))
    actual = inference_helpers.normalize_blend(
        values, weights, complete=False, reuse_values=reuse_values
    )

    assert actual is not values
    assert (
        actual.dtype
        == expected.dtype
        == torch.promote_types(torch.float32, weight_dtype)
    )
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    torch.testing.assert_close((values, weights), before, rtol=0, atol=0)


@pytest.mark.parametrize("transposed", ["values", "weights"])
@pytest.mark.parametrize("reuse_values", [False, True])
def test_strided_shard_keeps_the_plain_quotient_layout(transposed, reuse_values):
    # Reuse is storage only. A strided plane gets the layout of plain division.
    values = torch.tensor([[0.2, 0.75], [0.4, 0.5]])
    weights = torch.tensor([[0.3, 0.0], [0.7, -0.5]])
    if transposed == "values":
        values = values.t()
    else:
        weights = weights.t()
    before = (values.clone(), weights.clone())
    expected = values / torch.where(weights > 0, weights, weights.new_ones(()))
    actual = inference_helpers.normalize_blend(
        values, weights, complete=False, reuse_values=reuse_values
    )

    assert actual is not values
    assert actual.stride() == expected.stride() == values.stride()
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    torch.testing.assert_close((values, weights), before, rtol=0, atol=0)


@pytest.mark.parametrize("reuse_values", [False, True])
def test_shard_normalization_reuses_one_bounded_mask(monkeypatch, reuse_values):
    weights = torch.arange(1025 * 2048, dtype=torch.float32).reshape(1025, 2048)
    weights.remainder_(7).sub_(3)
    values = torch.randn(weights.shape, generator=torch.Generator().manual_seed(7))
    before = (values.clone(), weights.clone())
    where = torch.where
    expected = values / where(weights > 0, weights, weights.new_ones(()))
    masks = []
    selections = []

    def observe_selection(mask, covered, fallback, **kwargs):
        masks.append(mask)
        result = where(mask, covered, fallback, **kwargs)
        selections.append(result)
        return result

    monkeypatch.setattr(torch, "where", observe_selection)
    actual = inference_helpers.normalize_blend(
        values, weights, complete=False, reuse_values=reuse_values
    )

    assert [mask.numel() for mask in masks] == [1024**2, 1024**2, 2048]
    assert all(mask.untyped_storage() is masks[0].untyped_storage() for mask in masks)
    storage = selections[0].untyped_storage()
    assert all(block.untyped_storage() is storage for block in selections)
    assert (actual is values) == reuse_values
    assert storage.nbytes() == (
        1024**2 * values.element_size() if reuse_values else values.nbytes
    )
    assert (storage is actual.untyped_storage()) != reuse_values
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    torch.testing.assert_close(weights, before[1], rtol=0, atol=0)
    if reuse_values:
        values.copy_(before[0])
        weights[-1, -1] = float("nan")
        with pytest.raises(ValueError, match="blend must be finite"):
            inference_helpers.normalize_blend(
                values, weights, complete=False, reuse_values=True
            )
    torch.testing.assert_close(values, before[0], rtol=0, atol=0)


def test_shard_coverage_counts_positive_weights_in_bounded_blocks(monkeypatch):
    weights = torch.arange(1025 * 2048, dtype=torch.float32).reshape(1025, 2048)
    weights.remainder_(7).sub_(3)
    count_nonzero = torch.count_nonzero
    expected = int(count_nonzero(weights > 0).item()) / weights.numel()
    counted_masks = []

    def observe_mask(mask):
        counted_masks.append(mask)
        return count_nonzero(mask)

    monkeypatch.setattr(torch, "count_nonzero", observe_mask)
    actual = inference_helpers.blend_coverage_fraction(weights, complete=False)

    assert actual == expected
    assert sum(mask.numel() for mask in counted_masks) == weights.numel()
    assert max(mask.numel() for mask in counted_masks) <= 1024**2
    storage = counted_masks[0].untyped_storage()
    assert all(mask.untyped_storage() is storage for mask in counted_masks)


@pytest.mark.parametrize("plane", ["transposed", "dual"])
def test_shard_coverage_counts_strided_and_dual_planes(plane):
    weights = torch.arange(1025 * 2048, dtype=torch.float32).reshape(1025, 2048)
    weights.remainder_(7).sub_(3)
    expected = int(torch.count_nonzero(weights > 0).item()) / weights.numel()
    forward_ad = torch.autograd.forward_ad
    with forward_ad.dual_level():
        if plane == "transposed":
            # A strided plane cannot be viewed flat, so it is counted whole.
            weights = weights.t()
        else:
            # Blocks compare detached weights, since out= takes no forward gradient.
            weights = forward_ad.make_dual(weights, torch.ones_like(weights))
        actual = inference_helpers.blend_coverage_fraction(weights, complete=False)

    assert actual == expected


@pytest.mark.parametrize("shape", [(3, 5), (1025, 2048)])
def test_shard_coverage_masks_are_boolean_and_no_larger_than_the_plane(
    monkeypatch, shape
):
    weights = torch.arange(shape[0] * shape[1], dtype=torch.float32).reshape(shape)
    weights.remainder_(7).sub_(3)
    count_nonzero = torch.count_nonzero
    expected = int(count_nonzero(weights > 0).item()) / weights.numel()
    counted_masks = []

    def observe_mask(mask):
        counted_masks.append(mask)
        return count_nonzero(mask)

    monkeypatch.setattr(torch, "count_nonzero", observe_mask)
    actual = inference_helpers.blend_coverage_fraction(weights, complete=False)

    # A small plane is counted whole; a large one through one bounded block mask.
    assert actual == expected
    assert counted_masks and all(mask.dtype == torch.bool for mask in counted_masks)
    bound = min(weights.numel(), 1024**2)
    assert all(mask.untyped_storage().nbytes() <= bound for mask in counted_masks)


@pytest.mark.parametrize("strided", [False, True])
def test_export_quantization_preserves_pixels_in_bounded_blocks(monkeypatch, strided):
    values = np.linspace(-0.25, 1.25, 1025 * 1024, dtype=np.float32).reshape(1025, 1024)
    if strided:
        values = values[::2, ::-1]
    before = values.copy()
    clip = np.clip
    expected = (clip(values, 0, 1) * 255).astype(np.uint8)
    sizes = []
    scratch = []

    def track_blocks(block, *args, **kwargs):
        sizes.append(block.size)
        scratch.append(kwargs.get("out"))
        return clip(block, *args, **kwargs)

    values.setflags(write=False)
    monkeypatch.setattr(np, "clip", track_blocks)
    actual = inference_helpers.quantize_probabilities(values)

    np.testing.assert_array_equal(actual, expected)
    np.testing.assert_array_equal(values, before)
    assert actual.dtype == np.uint8
    assert sum(sizes) == values.size
    assert max(sizes) <= 262144
    assert all(block is not None for block in scratch)
    assert all(np.shares_memory(block, scratch[0]) for block in scratch)


def _fresh_coherence():
    path = Path(__file__).resolve().parents[1] / "scripts/compute_fiber_coherence.py"
    spec = importlib.util.spec_from_file_location("_coherence_source_probe", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_coherence_source_is_this_checkouts_villa_without_import_pollution(monkeypatch):
    name = "vesuvius.image_proc.geometry.structure_tensor"
    installed = ModuleType(name)

    class WrongComputer:
        def __init__(self, **kwargs):
            pytest.fail("coherence used an unrelated installed vesuvius module")

    installed.StructureTensorComputer = WrongComputer
    installed.eigendecompose = lambda *args: pytest.fail(
        "wrong eigendecomposition source"
    )
    monkeypatch.setitem(sys.modules, name, installed)
    before = list(sys.path)
    coherence = _fresh_coherence()
    assert coherence.compute_coherence(np.ones((16, 24)), device="cpu") == 0
    source = Path(sys.modules[coherence.StructureTensorComputer.__module__].__file__)
    assert (
        source.resolve()
        == (
            Path(__file__).resolve().parents[1]
            / "villa/vesuvius/src/vesuvius/image_proc/geometry/structure_tensor.py"
        ).resolve()
    )
    assert sys.modules[name] is installed
    assert sys.path == before


def test_coherence_requires_its_pinned_source_even_with_an_installed_package(
    tmp_path, monkeypatch
):
    from vesuvius_autoresearch.core import villa_modules

    monkeypatch.setattr(villa_modules, "VILLA_ROOT", tmp_path / "missing-villa")
    with pytest.raises(ImportError, match="pinned.*[Vv]illa"):
        _fresh_coherence()


def test_coherence_cli_can_run_on_cpu_from_another_directory(tmp_path):
    volume = tmp_path / "field.zarr"
    zarr.open(str(volume), mode="w", shape=(16, 24), dtype="f4")[:] = np.indices(
        (16, 24)
    )[1]
    script = Path(__file__).resolve().parents[1] / "scripts/compute_fiber_coherence.py"
    process = subprocess.run(
        [sys.executable, "-I", str(script), "--input", str(volume), "--device", "cpu"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert process.returncode == 0, process.stdout + process.stderr
    assert float(process.stdout.rsplit(":", 1)[1]) > 0.99


class ConstantHeads(torch.nn.Module):
    task_heads = frozenset({"fiber", "qc", "st"})

    def __init__(self, layers, ridges, bad=None):
        super().__init__()
        self.bias = torch.nn.Parameter(torch.zeros(1))
        self.layers = layers
        self.ridges = ridges
        self.bad = bad
        self.inputs = []

    def forward(self, x, **kwargs):
        assert tuple(x.shape[1:3]) == (2 if self.ridges else 1, self.layers)
        torch.testing.assert_close(x[:, :1], torch.full_like(x[:, :1], 128 / 255))
        self.inputs.append(x.detach().cpu().clone())
        ink = self.bias.expand(len(x), 1, x.shape[-2], x.shape[-1])
        fiber = self.bias.expand(len(x), 1, 1, x.shape[-2], x.shape[-1])
        qc = self.bias.expand(len(x), 1)
        if self.bad == "ink_nan":
            ink = ink * float("nan")
        elif self.bad == "fiber_nan":
            fiber = fiber * float("nan")
        elif self.bad == "qc_inf":
            qc = qc + float("inf")
        elif self.bad == "ink_channels":
            ink = ink.expand(-1, 2, -1, -1)
        return (ink, fiber, qc) if kwargs.get("return_qc") else (ink, fiber)


def setup_prediction(tmp_path, monkeypatch, mode, configs=None, bad=None):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    if configs is None:
        configs = [
            {
                "patch_size": 8,
                "num_layers": 2,
                "base_feat": 4,
                "use_ridges": False,
                "voxel_size_um": 2.0,
            }
        ]
    volume = tmp_path / "ct.zarr"
    zarr.open(str(volume), mode="w", shape=(6, 24, 24), chunks=(2, 8, 8), dtype="u1")[
        :
    ] = 128
    created = []

    def model_for(config):
        model = ConstantHeads(
            config.get("num_layers", 2), config.get("use_ridges", False), bad
        )
        created.append(model)
        return model

    monkeypatch.setattr(
        single, "build_prediction_model", lambda config, *args: model_for(config)
    )
    monkeypatch.setattr(
        ensemble, "build_inference_model", lambda **config: model_for(config)
    )
    monkeypatch.setattr(
        vesuvius_loader, "detect_ridges", lambda ct, **kwargs: np.zeros_like(ct)
    )
    checkpoints = []
    for index, config in enumerate(configs):
        checkpoint = tmp_path / f"model{index}.pt"
        torch.save(
            {"config": config, "model_state_dict": {"bias": torch.zeros(1)}}, checkpoint
        )
        checkpoints.append(str(checkpoint))
    argv = [
        mode,
        "--uri",
        str(volume),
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
        "--output_img",
        str(tmp_path / "out/prediction.png"),
    ]
    if mode == "single":
        argv += ["--checkpoint", checkpoints[0], "--skip_active_learning"]
        runner = single.predict
    else:
        argv += ["--checkpoints", *checkpoints]
        runner = ensemble.ensemble_predict
    monkeypatch.setattr(sys, "argv", argv)
    return runner, argv, created, volume, checkpoints


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("legacy_infinite_limit", [False, True])
def test_default_training_config_can_be_published_as_inference_metadata(
    tmp_path, monkeypatch, mode, legacy_infinite_limit
):
    from scripts.training.config import ExperimentConfig

    selected = ExperimentConfig(patch_size=8, num_layers=2, base_feat=4)
    if legacy_infinite_limit:
        # A saved legacy setting is inactive, but must not make the next
        # training checkpoint impossible to publish through either predictor.
        settings = asdict(selected)
        settings["max_prize_skel_dist"] = float("inf")
        selected = ExperimentConfig.from_json(json.dumps(settings))
    runner, _, _, _, _ = setup_prediction(
        tmp_path, monkeypatch, mode, configs=[asdict(selected)]
    )
    runner()
    metadata = json.loads(next((tmp_path / "out").glob("*_meta.json")).read_text())
    assert metadata["prediction_complete"] is True
    assert metadata["model_config"]["max_prize_skel_dist"] is None


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_custom_stems_keep_same_coordinate_predictions_separate_and_rankable(
    tmp_path, monkeypatch, mode
):
    from scripts.rank_scroll23_candidates import score_row

    runner, argv, _, first_volume, _ = setup_prediction(tmp_path, monkeypatch, mode)
    output = tmp_path / "out"
    argv.extend(["--artifact_stem", "scroll_two", "--disable_tta"])
    argv[argv.index("--output_img") + 1] = str(output / "scroll_two.png")
    runner()
    first = {
        str(p.relative_to(output)): (p.read_bytes(), p.stat().st_mtime_ns)
        for p in output.rglob("*")
        if p.is_file()
    }
    second_volume = tmp_path / "other.zarr"
    zarr.open(
        str(second_volume), mode="w", shape=(6, 24, 24), chunks=(2, 8, 8), dtype="u1"
    )[:] = 128
    argv[argv.index("--uri") + 1] = str(second_volume)
    argv[argv.index("--artifact_stem") + 1] = "scroll_three"
    argv[argv.index("--output_img") + 1] = str(output / "scroll_three.png")
    runner()
    for relative, original in first.items():
        path = output / relative
        assert (path.read_bytes(), path.stat().st_mtime_ns) == original
    for stem, volume in (("scroll_two", first_volume), ("scroll_three", second_volume)):
        assert (output / f"{stem}_ink.npy").is_file()
        assert (output / f"{stem}_meta.json").is_file()
        assert (output / f"{stem}_ink.zarr").is_dir()
        row = {
            "artifact_stem": stem,
            "local_uri": str(volume),
            "x": 3,
            "y": 2,
            "z": 1,
            "width": 13,
            "height": 11,
            "patch_size": 8,
            "voxel_um": 2,
        }
        scored = score_row(row, prediction_dir=output)
        assert scored["prediction_found"] == "true", scored["metadata_error"]
        assert scored["artifact_stem"] == stem


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_invalid_stem_refuses_before_checkpoint_loading(tmp_path, monkeypatch, mode):
    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "../outside"])
    monkeypatch.setattr(
        torch, "load", lambda *args, **kwargs: pytest.fail("must not load checkpoint")
    )
    with pytest.raises(ValueError, match="artifact_stem"):
        runner()


@pytest.mark.parametrize("large", [False, True])
def test_checkpoint_hash_is_bound_to_bytes_actually_loaded(
    tmp_path, monkeypatch, large
):
    import hashlib
    import io
    import os

    runner, _, _, _, checkpoints = setup_prediction(tmp_path, monkeypatch, "single")
    path = Path(checkpoints[0])
    if large:
        saved = torch.load(path, weights_only=True)
        saved["unused_optimizer"] = torch.zeros(3 * 1024**2)
        torch.save(saved, path)
    original_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    original_size = path.stat().st_size
    original_load = torch.load
    snapshots = []

    def load_captured(stream, **kwargs):
        if large:
            assert os.fstat(stream.fileno()).st_size == original_size
        else:
            assert isinstance(stream, io.BytesIO)
        snapshots.append(stream)
        path.write_bytes(b"replacement at the same path")
        return original_load(stream, **kwargs)

    monkeypatch.setattr(torch, "load", load_captured)
    runner()
    assert len(snapshots) == 1 and snapshots[0].closed
    metadata = json.loads(next((tmp_path / "out").glob("*_meta.json")).read_text())
    assert metadata["checkpoint_path"] == str(path)
    assert metadata["checkpoint_sha256"] == original_hash
    assert (
        metadata["checkpoint_sha256"] != hashlib.sha256(path.read_bytes()).hexdigest()
    )


@pytest.fixture
def forbid_region_mask_sum(monkeypatch):
    original = torch.Tensor.sum

    def check_sum(tensor, *args, **kwargs):
        if tensor.dtype == torch.bool and tensor.shape == (11, 13):
            pytest.fail("region coverage promoted a boolean mask through sum")
        return original(tensor, *args, **kwargs)

    monkeypatch.setattr(torch.Tensor, "sum", check_sum)


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("tta", [False, True])
@pytest.mark.parametrize("gaussian", [False, True])
def test_complete_region_has_no_black_edges_and_consistent_exports(
    tmp_path, monkeypatch, forbid_region_mask_sum, mode, tta, gaussian
):
    from PIL import Image

    runner, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    if not tta:
        argv.append("--disable_tta")
    if not gaussian:
        argv.append("--no-gaussian_blend")
    else:
        argv.append("--gaussian_blend")
    runner()
    output = tmp_path / "out"
    # Zero ink logits: sigmoid(0). (0.25 while a zero QC logit gated ink by 0.5.)
    np.testing.assert_allclose(np.load(next(output.glob("*_ink.npy"))), 0.5, atol=1e-6)
    np.testing.assert_allclose(
        np.load(next(output.glob("*_fiber.npy"))), 0.5, atol=1e-6
    )
    assert len(models[0].inputs) == (24 if tta else 6)
    metadata = json.loads(next(output.glob("*_meta.json")).read_text())
    assert metadata["width_px"] == 13 and metadata["height_px"] == 11
    assert metadata["prediction_complete"] is True
    assert metadata["coverage_fraction"] == 1.0
    assert metadata["position_xyz"] == [3, 2, 1]
    assert metadata["voxel_size_um"] == 2.0
    if mode == "single":
        from scripts.rank_scroll23_candidates import score_row

        candidate = {
            "local_uri": metadata["source_uri"],
            "x": "3",
            "y": "2",
            "z": "1",
            "width": "13",
            "height": "11",
            "patch_size": "8",
            "voxel_um": "2.0",
        }
        ranked = score_row(candidate, prediction_dir=output)
        assert ranked["prediction_found"] == "true"
        assert not ranked["metadata_error"]
        assert not ranked["prediction_error"]
        assert float(ranked["fiber_mean"]) == 0.5
    assert metadata["inference_recipe"]["tta_mirrors"] == (
        ["none", "x", "y", "xy"] if tta else ["none"]
    )
    assert metadata["inference_recipe"]["blend_window"] == (
        "gaussian" if gaussian else "positive_hann"
    )
    for key in ("vc3d_zarr_path", "fiber_vc3d_zarr_path"):
        export = Path(metadata[key])
        probabilities = np.load(export.with_suffix(".npy"))
        pixels = (np.clip(probabilities, 0, 1) * 255).astype(np.uint8)
        level = zarr.open_group(str(export), mode="r")["0"]
        np.testing.assert_array_equal(level[:], pixels[None])
        with Image.open(export.with_suffix(".png")) as image:
            np.testing.assert_array_equal(np.asarray(image), pixels)
        transforms = json.loads((export / ".zattrs").read_text())["multiscales"][0][
            "datasets"
        ][0]["coordinateTransformations"]
        assert transforms == [
            {"type": "scale", "scale": [2.0, 2.0, 2.0]},
            {"type": "translation", "translation": [2.0, 4.0, 6.0]},
        ]


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize(
    "option,value",
    [
        ("--width", "0"),
        ("--width", "4"),
        ("--height", "-1"),
        ("--stride", "0"),
        ("--stride", "9"),
        ("--x", "-1"),
        ("--num_parts", "0"),
        ("--part_id", "-1"),
        ("--part_id", "1"),
    ],
)
def test_bad_geometry_fails_before_model_setup(
    tmp_path, monkeypatch, mode, option, value
):
    runner, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    if option in argv:
        argv[argv.index(option) + 1] = value
    else:
        argv += [option, value]
    with pytest.raises(ValueError):
        runner()
    assert not models
    assert not (tmp_path / "out").exists()
    assert not (tmp_path / "predictions").exists()


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_out_of_bounds_region_fails_before_inference(tmp_path, monkeypatch, mode):
    runner, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv[argv.index("--x") + 1] = "20"
    with pytest.raises(ValueError, match="volume shape"):
        runner()
    assert not any(model.inputs for model in models)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("bad", ["ink_nan", "fiber_nan", "ink_channels"])
def test_bad_head_outputs_cannot_be_exported(tmp_path, monkeypatch, mode, bad):
    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode, bad=bad)
    argv.append("--disable_tta")
    with pytest.raises(ValueError, match="model output"):
        runner()
    assert not (tmp_path / "out").exists()
    assert not (tmp_path / "predictions").exists()


@pytest.mark.parametrize("ridge_first", [False, True])
def test_ensemble_handles_ct_and_ridge_models_with_different_depths(
    tmp_path, monkeypatch, ridge_first
):
    members = [(2, False), (4, True)]
    if ridge_first:
        members.reverse()
    configs = [
        {
            "patch_size": 8,
            "num_layers": layers,
            "base_feat": 4,
            "use_ridges": ridges,
            "ridge_sigma": 3.0,
            "voxel_size_um": 2.0,
        }
        for layers, ridges in members
    ]
    runner, argv, models, _, checkpoints = setup_prediction(
        tmp_path, monkeypatch, "ensemble", configs
    )
    argv.extend(["--disable_tta", "--max_tile_input_bytes", "3072"])
    ridge_requests = []

    def track_ridges(ct, *, sigma):
        ridge_requests.append((ct.shape, sigma))
        return np.zeros_like(ct)

    monkeypatch.setattr(vesuvius_loader, "detect_ridges", track_ridges)
    runner()
    assert [m.inputs[0].shape[1:3] for m in models] == [
        (2 if ridges else 1, layers) for layers, ridges in members
    ]
    metadata = json.loads(next((tmp_path / "out").glob("*_meta.json")).read_text())
    assert metadata["ensemble_checkpoints"] == checkpoints
    assert metadata["ensemble_model_configs"] == configs
    assert ridge_requests == [((6, 8, 8), 3.0)] * len(models[0].inputs)
    assert metadata["resource_plan"]["tile_input"] == {
        "patch_size": 8,
        "model_layers": 4,
        "context_layers": 6,
        "channels": 2,
        "dtype": "float32",
        "bytes": 3072,
        "max_bytes": 3072,
    }


@pytest.mark.parametrize("mode,depths", [("single", (2,)), ("ensemble", (2, 3))])
def test_regional_prediction_releases_unused_checkpoint_storage(
    tmp_path, monkeypatch, mode, depths
):
    configs = [
        {"patch_size": 8, "num_layers": layers, "base_feat": 4} for layers in depths
    ]
    runner, argv, _, _, checkpoints = setup_prediction(
        tmp_path, monkeypatch, mode, configs
    )
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    for path in checkpoints:
        saved = torch.load(path, weights_only=True)
        saved["model_state_dict"]["bias"].fill_(1)
        saved["optimizer"] = {"unused": torch.zeros(64)}
        torch.save(saved, path)

    module = single if mode == "single" else ensemble
    factory = "build_prediction_model" if mode == "single" else "build_inference_model"
    build = getattr(module, factory)
    load = module.load_checkpoint
    open_volume = module.FastVesuviusVolume
    optimizer_storage = []
    weight_storage = []
    at_construction = []
    at_transfer = []
    at_volume_open = []

    def track_checkpoint(*args, **kwargs):
        loaded = load(*args, **kwargs)
        optimizer_storage.append(ref(loaded["optimizer"]["unused"].untyped_storage()))
        weight_storage.append(ref(loaded["model_state_dict"]["bias"].untyped_storage()))
        return loaded

    def track_volume(*args, **kwargs):
        at_volume_open.append([storage() is None for storage in optimizer_storage])
        return open_volume(*args, **kwargs)

    def track_model(*args, **kwargs):
        at_construction.append(optimizer_storage[-1]() is None)
        model = build(*args, **kwargs)
        transfer = model.to
        saved_weights = weight_storage[-1]

        def track_transfer(*args, **kwargs):
            at_transfer.append(saved_weights() is None)
            return transfer(*args, **kwargs)

        monkeypatch.setattr(model, "to", track_transfer)
        return model

    monkeypatch.setattr(module, "load_checkpoint", track_checkpoint)
    monkeypatch.setattr(module, "FastVesuviusVolume", track_volume)
    monkeypatch.setattr(module, factory, track_model)
    runner()

    assert at_construction == at_transfer == [True] * len(depths)
    assert at_volume_open == [[True]]
    expected = torch.tensor(1.0).sigmoid().item()
    for task in ("ink", "fiber"):
        probabilities = np.load(tmp_path / "out" / f"region_{task}.npy")
        np.testing.assert_allclose(probabilities, expected, rtol=1e-6)


@pytest.mark.parametrize("mode,depths", [("single", (2,)), ("ensemble", (2, 3))])
@pytest.mark.parametrize("shard", [False, True])
def test_regional_predictors_release_models_before_blend_normalization(
    tmp_path, monkeypatch, mode, depths, shard
):
    configs = [
        {"patch_size": 8, "num_layers": layers, "base_feat": 4} for layers in depths
    ]
    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode, configs)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    if shard:
        argv.extend(["--num_parts", "2", "--part_id", "0"])
    members = []
    observed = []

    def build_member(config):
        model = ConstantHeads(config["num_layers"], config.get("use_ridges", False))
        members.append((ref(model), ref(model.bias.untyped_storage())))
        return model

    target = single if mode == "single" else ensemble
    normalize = target.normalize_blend

    def observe_normalization(*args, **kwargs):
        observed.append(
            [(model() is None, storage() is None) for model, storage in members]
        )
        return normalize(*args, **kwargs)

    if mode == "single":
        monkeypatch.setattr(
            single, "build_prediction_model", lambda config, *_: build_member(config)
        )
    else:
        monkeypatch.setattr(
            ensemble, "build_inference_model", lambda **config: build_member(config)
        )
    monkeypatch.setattr(target, "normalize_blend", observe_normalization)
    runner()

    assert observed == [[(True, True)] * len(depths)] * 2
    output = tmp_path / "out"
    stem = "region_part0of2" if shard else "region"
    if shard:
        covered = np.load(output / f"{stem}_weight.npy") > 0
        assert covered.any() and not covered.all()
        expected = np.where(covered, 0.5, 0.0)
    else:
        expected = np.full((11, 13), 0.5)
    for task in ("ink", "fiber"):
        np.testing.assert_array_equal(np.load(output / f"{stem}_{task}.npy"), expected)


@pytest.mark.parametrize(
    ("mismatch", "change"),
    [
        ("patch_size", {"patch_size": 4}),
        ("voxel_size_um", {"voxel_size_um": 3.0}),
        ("ridge_sigma", {"ridge_sigma": 3.0}),
        ("num_layers", {"num_layers": 2}),
        ("num_layers", {"num_layers": 6, "use_ridges": False}),
    ],
)
def test_ensemble_rejects_an_incompatible_member_before_building_it(
    tmp_path, monkeypatch, mismatch, change
):
    config = {
        "patch_size": 8,
        "num_layers": 4,
        "base_feat": 4,
        "voxel_size_um": 2.0,
        "use_ridges": True,
        "ridge_sigma": 2.0,
    }
    other = config | change
    runner, _, models, _, _ = setup_prediction(
        tmp_path, monkeypatch, "ensemble", [config, other]
    )
    monkeypatch.setattr(
        zarr.Array,
        "__getitem__",
        lambda *args, **kwargs: pytest.fail("CT voxels requested"),
    )
    with pytest.raises(ValueError, match=mismatch):
        runner()
    assert len(models) == 1
    assert not (tmp_path / "out").exists()


def test_missing_requested_ensemble_member_fails(tmp_path, monkeypatch):
    runner, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, "ensemble")
    argv += [str(tmp_path / "missing.pt")]
    with pytest.raises(FileNotFoundError):
        runner()
    assert not models
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(("mode", "rejected_index"), [("single", 0), ("ensemble", 1)])
def test_regional_prediction_checks_state_before_transferring_the_model(
    tmp_path, monkeypatch, mode, rejected_index
):
    config = {"patch_size": 8, "num_layers": 2, "base_feat": 4}
    runner, _, models, _, checkpoints = setup_prediction(
        tmp_path, monkeypatch, mode, [config] * (rejected_index + 1)
    )
    torch.save(
        {"config": config, "model_state_dict": {"bias": torch.zeros(2)}},
        checkpoints[rejected_index],
    )
    original = ConstantHeads.to
    transfers = []

    def track_transfer(self, *args, **kwargs):
        transfers.append(self)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(ConstantHeads, "to", track_transfer)
    with pytest.raises(RuntimeError, match="size mismatch for bias"):
        runner()
    assert len(models) == rejected_index + 1
    assert transfers == models[:rejected_index]
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_checkpoint_ridge_sigma_reaches_the_loader(tmp_path, monkeypatch, mode):
    config = {
        "patch_size": 8,
        "num_layers": 4,
        "base_feat": 4,
        "voxel_size_um": 2.0,
        "use_ridges": True,
        "ridge_sigma": 3.0,
    }
    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode, [config])
    argv.append("--disable_tta")
    seen = []

    def ridges(ct, *, sigma):
        seen.append((sigma, ct.shape[0]))
        return np.zeros_like(ct)

    monkeypatch.setattr(vesuvius_loader, "detect_ridges", ridges)
    monkeypatch.setattr(vesuvius_loader, "_WARNING_COUNTS", defaultdict(int))
    runner()
    # Every tile's ridges see the depth context: all 6 slices of this volume, not
    # the model's 4. The overlay's one-slice CT read no longer reaches the filter.
    assert seen and set(seen) == {(3.0, 6)}
    assert "ridge_fallback" not in vesuvius_loader.warning_counts()
    metadata = json.loads(next((tmp_path / "out").glob("*_meta.json")).read_text())
    context = metadata["inference_recipe"]["ridge_depth_context"]
    assert context.startswith("up to num_layers + 8 slices")


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_a_non_finite_qc_head_does_not_stop_a_region(tmp_path, monkeypatch, mode):
    """QC is not served or requested, so a broken QC head cannot abort a region."""
    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode, bad="qc_inf")
    argv.append("--disable_tta")
    runner()
    ink = np.load(next((tmp_path / "out").glob("*_ink.npy")))
    np.testing.assert_allclose(ink, 0.5, atol=1e-6)


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_partial_shard_is_explicit_and_saves_blend_weights(
    tmp_path, monkeypatch, forbid_region_mask_sum, mode
):
    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv += ["--disable_tta", "--num_parts", "2", "--part_id", "0"]
    runner()
    metadata = json.loads(next((tmp_path / "out").glob("*_meta.json")).read_text())
    assert metadata["prediction_complete"] is False
    assert metadata["num_parts"] == 2 and metadata["part_id"] == 0
    weights = np.load(metadata["blend_weight_path"])
    assert weights.shape == (11, 13)
    assert 0 < metadata["coverage_fraction"] < 1
    assert metadata["coverage_fraction"] == np.count_nonzero(weights) / weights.size
    assert np.isfinite(np.load(next((tmp_path / "out").glob("*_ink.npy")))).all()


def test_readiness_rejects_partial_shards(evidence):
    path, metadata = evidence
    metadata.update(
        prediction_complete=False, num_parts=2, part_id=0, coverage_fraction=0.7
    )
    path.write_text(json.dumps(metadata))
    report = validate(path)
    assert report["status"] == "FAIL"
    assert any(
        "partial" in failure or "shard" in failure for failure in report["failures"]
    )


@pytest.mark.parametrize("architecture", ["gated_unet_typo", None, []])
def test_unknown_architecture_cannot_fall_back_to_another_model(architecture):
    with pytest.raises(ValueError, match="architecture"):
        model_wrappers.build_inference_model(
            architecture=architecture, patch_size=8, num_layers=4, base_feat=4
        )


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_bare_image_and_nested_metadata_paths(tmp_path, monkeypatch, mode):
    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv[argv.index("--output_img") + 1] = "preview.png"
    argv += [
        "--disable_tta",
        "--metadata_out",
        str(tmp_path / "evidence/nested/meta.json"),
    ]
    runner()
    metadata = json.loads((tmp_path / "evidence/nested/meta.json").read_text())
    assert Path(metadata["output_image_path"]) == tmp_path / "preview.png"
    assert Path(metadata["vc3d_zarr_path"]).parent == tmp_path
    assert not (tmp_path / "predictions").exists()


@pytest.mark.parametrize(
    ("mode", "auto_z"), [("single", False), ("single", True), ("ensemble", False)]
)
def test_empty_shard_is_rejected_before_ct_and_model_setup(
    tmp_path, monkeypatch, mode, auto_z
):
    runner, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    if auto_z:
        start = argv.index("--z")
        del argv[start : start + 2]
    argv += ["--num_parts", "7", "--part_id", "6"]
    monkeypatch.setattr(
        single if mode == "single" else ensemble,
        "FastVesuviusVolume",
        lambda *a, **k: pytest.fail("empty shard opened the CT reader"),
    )
    with pytest.raises(ValueError, match="no tiles"):
        runner()
    assert not models
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize(
    "field,value",
    [
        ("patch_size", 8.5),
        ("num_layers", True),
        ("base_feat", 0),
        ("use_ridges", "false"),
        ("ridge_sigma", float("nan")),
        ("voxel_size_um", float("inf")),
    ],
)
def test_invalid_checkpoint_settings_fail_before_reading_volume(
    tmp_path, monkeypatch, mode, field, value
):
    config = {
        "patch_size": 8,
        "num_layers": 2,
        "base_feat": 4,
        "use_ridges": False,
        "voxel_size_um": 2.0,
        field: value,
    }
    runner, _, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode, [config])
    target = single if mode == "single" else ensemble
    monkeypatch.setattr(
        target,
        "FastVesuviusVolume",
        lambda *args, **kwargs: pytest.fail("volume opened"),
    )
    with pytest.raises(ValueError):
        runner()


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("bad_checkpoint", [[], {"config": []}])
def test_malformed_checkpoint_is_rejected(tmp_path, monkeypatch, mode, bad_checkpoint):
    runner, _, _, _, paths = setup_prediction(tmp_path, monkeypatch, mode)
    torch.save(bad_checkpoint, paths[0])
    with pytest.raises(ValueError, match="object"):
        runner()
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_nonfinite_ct_cannot_be_exported(tmp_path, monkeypatch, mode):
    runner, _, models, volume, _ = setup_prediction(tmp_path, monkeypatch, mode)
    array = zarr.open(str(volume), mode="w", shape=(6, 24, 24), dtype="f4")
    array[:] = float("nan")
    with pytest.raises(ValueError, match="CT values must remain finite"):
        runner()
    assert not any(model.inputs for model in models)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("second_ridges", [False, True])
def test_ensemble_rejects_different_ridge_depth_context(
    tmp_path, monkeypatch, second_ridges
):
    configs = [
        {
            "patch_size": 8,
            "num_layers": depth,
            "base_feat": 4,
            "use_ridges": ridges,
            "voxel_size_um": 2.0,
        }
        for depth, ridges in ((3, True), (4, second_ridges))
    ]
    runner, _, _, _, _ = setup_prediction(tmp_path, monkeypatch, "ensemble", configs)
    monkeypatch.setattr(
        zarr.Array,
        "__getitem__",
        lambda *args, **kwargs: pytest.fail("CT voxels requested"),
    )
    with pytest.raises(ValueError, match="num_layers"):
        runner()


def test_spatial_mirrors_are_undone_before_probability_average():
    batch = torch.arange(24, dtype=torch.float32).reshape(1, 1, 2, 3, 4) / 12

    class SpatialHeads(torch.nn.Module):
        def forward(self, x, **kwargs):
            ink = x.mean(2)
            # An asymmetric position prior makes the model non-equivariant,
            # so reversing all output mirrors is observable in the average.
            ink = ink + torch.arange(4, dtype=x.dtype).view(1, 1, 1, 4)
            fiber = (2 * ink).unsqueeze(2)
            qc = torch.zeros((len(x), 1))
            return (ink, fiber, qc) if kwargs.get("return_qc") else (ink, fiber)

    expected_ink, expected_fiber = [], []
    model = SpatialHeads()
    for dims in ((), (-1,), (-2,), (-2, -1)):
        ink, fiber = model(torch.flip(batch, dims) if dims else batch)
        ink, fiber = torch.sigmoid(ink)[:, 0], torch.sigmoid(fiber[:, 0, 0])
        expected_ink.append(torch.flip(ink, dims) if dims else ink)
        expected_fiber.append(torch.flip(fiber, dims) if dims else fiber)
    actual_ink, actual_fiber = multitask_probabilities(model, batch)
    torch.testing.assert_close(actual_ink, torch.stack(expected_ink).mean(0))
    torch.testing.assert_close(actual_fiber, torch.stack(expected_fiber).mean(0))


def test_mirror_pass_releases_logits_and_probability_scratch(monkeypatch):
    previous_logits = []
    previous_probabilities = []
    first_probabilities = []
    flip = torch.Tensor.flip
    sigmoid = torch.sigmoid

    def observe_flip(tensor, dims):
        mirrored = flip(tensor, dims)
        if tensor.ndim == 4:
            previous_probabilities.append(ref(mirrored.untyped_storage()))
        return mirrored

    def observe_sigmoid(logits):
        probability = sigmoid(logits)
        if len(first_probabilities) < 2:
            first_probabilities.append(ref(probability.untyped_storage()))
        return probability

    def model(batch, *, return_fiber):
        assert return_fiber
        assert all(logit() is None for logit in previous_logits)
        assert all(storage() is None for storage in previous_probabilities)
        ink = batch.mean(dim=2)
        fiber = batch.square()
        previous_logits.extend((ref(ink), ref(fiber)))
        return ink, fiber

    batch = torch.arange(24, dtype=torch.float32).reshape(1, 1, 2, 3, 4) / 12
    monkeypatch.setattr(torch.Tensor, "flip", observe_flip)
    monkeypatch.setattr(torch, "sigmoid", observe_sigmoid)
    with torch.no_grad():
        ink, fiber = multitask_probabilities(model, batch)

    assert len(previous_logits) == 8
    assert all(logit() is None for logit in previous_logits)
    assert len(previous_probabilities) == 6
    assert all(storage() is None for storage in previous_probabilities)
    assert ink.untyped_storage() is first_probabilities[0]()
    assert fiber.untyped_storage() is first_probabilities[1]()
    torch.testing.assert_close(ink, batch.mean(dim=2).sigmoid()[:, 0], rtol=0, atol=0)
    torch.testing.assert_close(
        fiber, batch.square().mean(dim=2).sigmoid()[:, 0], rtol=0, atol=0
    )


def test_mirrored_inference_preserves_probability_dtype_promotion():
    batch = torch.arange(24, dtype=torch.float32).reshape(1, 1, 2, 3, 4) / 12
    dtypes = iter((torch.float32, torch.float64, torch.float64, torch.float64))

    def model(values, *, return_fiber):
        assert return_fiber
        values = values.to(dtype=next(dtypes))
        return values.mean(dim=2), values

    first = batch.mean(dim=2).sigmoid()[:, 0]
    later = batch.double().mean(dim=2).sigmoid()[:, 0]
    expected = (first + later + later + later) / 4
    with torch.no_grad():
        ink, fiber = multitask_probabilities(model, batch)

    torch.testing.assert_close(ink, expected, rtol=0, atol=0)
    torch.testing.assert_close(fiber, expected, rtol=0, atol=0)


def test_inference_tile_checks_use_scalar_extrema(monkeypatch):
    block = torch.linspace(0, 1, 32).reshape(2, 4, 4).transpose(-1, -2)
    isfinite = torch.isfinite
    checked_sizes = []

    def observe_check(tensor):
        checked_sizes.append(tensor.numel())
        return isfinite(tensor)

    def model(batch, *, return_fiber):
        assert return_fiber
        return batch.mean(dim=2), batch

    monkeypatch.setattr(torch, "isfinite", observe_check)
    batch = inference_helpers.prepare_volume_input(block, False, 2, 4, "cpu")
    ink, fiber = multitask_probabilities(model, batch, disable_tta=True)

    expected = block.mean(dim=0).sigmoid()[None]
    assert checked_sizes == [2, 2, 2]
    torch.testing.assert_close(ink, expected, rtol=0, atol=0)
    torch.testing.assert_close(fiber, expected, rtol=0, atol=0)


def test_single_view_inference_reuses_validated_probabilities(monkeypatch):
    batch = torch.arange(24, dtype=torch.float32).reshape(1, 1, 2, 3, 4) / 12
    sigmoid = torch.sigmoid
    probabilities = []
    calls = []

    def model(values, *, return_fiber):
        assert values is batch and return_fiber
        calls.append(values)
        return values.mean(dim=2), values.square()

    def record_probabilities(logits):
        result = sigmoid(logits)
        probabilities.append(result)
        return result

    monkeypatch.setattr(torch, "sigmoid", record_probabilities)
    outputs = multitask_probabilities(model, batch, disable_tta=True)

    assert len(calls) == 1
    assert len(probabilities) == 2
    for output, expected in zip(outputs, probabilities, strict=True):
        assert output.untyped_storage() is expected.untyped_storage()
        torch.testing.assert_close(output, expected[:, 0], rtol=0, atol=0)


def test_ink_only_inference_still_rejects_nonfinite_fiber_logits():
    batch = torch.zeros((1, 1, 2, 3, 4))

    def model(values, *, return_fiber):
        assert return_fiber
        return values.mean(dim=2), torch.full_like(values, float("nan"))

    with pytest.raises(ValueError, match="model output logits must be finite"):
        multitask_probabilities(model, batch, include_fiber=False)


@pytest.mark.parametrize(
    "malformed,message",
    [
        pytest.param(lambda ink, fiber: [ink, fiber], "ink and fiber", id="list"),
        pytest.param(lambda ink, fiber: (ink, fiber, ink), "ink and fiber", id="qc"),
        pytest.param(lambda ink, fiber: (ink,), "ink and fiber", id="ink_only"),
        pytest.param(lambda ink, fiber: (ink.numpy(), fiber), "floating", id="array"),
        pytest.param(lambda ink, fiber: (ink.long(), fiber), "floating", id="int_ink"),
        pytest.param(lambda ink, fiber: (ink, fiber.int()), "floating", id="int_fiber"),
        pytest.param(lambda ink, fiber: (ink[:1], fiber), "dimensions", id="ink_batch"),
        pytest.param(lambda ink, fiber: (ink, fiber[:, :, 0]), "dimensions", id="no_z"),
        pytest.param(
            lambda ink, fiber: (ink, fiber[:, :, None]), "dimensions", id="6d"
        ),
        pytest.param(
            lambda ink, fiber: (ink, fiber[:1]), "dimensions", id="fiber_batch"
        ),
        pytest.param(
            lambda ink, fiber: (ink, fiber.repeat(1, 2, 1, 1, 1)),
            "dimensions",
            id="fiber_channels",
        ),
        pytest.param(lambda ink, fiber: (ink, fiber[:, :, :0]), "dimensions", id="z0"),
        pytest.param(
            lambda ink, fiber: (ink, fiber[..., 1:]), "dimensions", id="width"
        ),
    ],
)
def test_malformed_mirror_pass_outputs_are_refused_on_the_first_pass(
    malformed, message
):
    # Integer logits would pass sigmoid, and an empty depth axis would average
    # to NaN; neither may reach the mirror average.
    batch = torch.zeros((2, 1, 3, 4, 5))
    calls = []

    def model(values, *, return_fiber):
        assert return_fiber
        calls.append(values)
        return malformed(values.mean(dim=2), values.clone())

    with pytest.raises(ValueError, match=f"model output .*{message}"):
        multitask_probabilities(model, batch)
    assert len(calls) == 1


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
@pytest.mark.parametrize("use_ridges", [False, True])
def test_volume_input_refuses_a_nonfinite_voxel_in_any_channel(use_ridges, value):
    # The last voxel of the last channel, in a strided view, must still be checked.
    block = torch.zeros((2 if use_ridges else 1, 3, 4, 4)).transpose(-1, -2)
    block[-1, -1, -1, -1] = value
    if not use_ridges:
        block = block[0]
    with pytest.raises(ValueError, match="volume patch must be finite"):
        inference_helpers.prepare_volume_input(block, use_ridges, 3, 4, "cpu")


@pytest.mark.parametrize("value", [float("nan"), float("inf")])
@pytest.mark.parametrize("head", ["ink", "fiber"])
def test_view_logits_are_checked_in_every_sample(head, value):
    batch = torch.zeros((2, 1, 3, 4, 5))

    def model(values, *, return_fiber):
        assert return_fiber
        ink, fiber = values.mean(dim=2), values.clone()
        (ink if head == "ink" else fiber)[-1].view(-1)[-1] = value
        return ink, fiber

    with pytest.raises(ValueError, match="model output logits must be finite"):
        multitask_probabilities(model, batch)


@pytest.mark.parametrize("qc_logit", [-5.0, 0.0, 5.0, float("inf")])
def test_the_qc_head_does_not_scale_served_ink(qc_logit):
    """The QC head is fit to the patch's mean fiber target, not to quality. As a
    gate, sigmoid(qc / 0.1) took the production checkpoint's ink to ~1e-5."""
    batch = torch.rand((2, 1, 2, 4, 4), generator=torch.Generator().manual_seed(3))

    class FiberDensityQC(torch.nn.Module):
        def forward(self, x, **kwargs):
            ink = 4 * x.mean(2) - 2
            qc = torch.full((len(x), 1), qc_logit)
            return (
                (ink, ink.unsqueeze(2), qc)
                if kwargs.get("return_qc")
                else (
                    ink,
                    ink.unsqueeze(2),
                )
            )

    ink, _ = multitask_probabilities(FiberDensityQC(), batch, disable_tta=True)
    torch.testing.assert_close(ink, torch.sigmoid(4 * batch.mean(2) - 2)[:, 0])
    recipe = multitask_inference_recipe(True, False)
    assert recipe["ink_probability"] == "sigmoid(ink)"
    assert recipe["ridge_depth_context"] == "none (no ridge channel)"
    ridges = multitask_inference_recipe(True, False, use_ridges=True)
    assert ridges["ridge_depth_context"].startswith("up to num_layers + 8 slices")


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("real_heads", [False, True])
def test_real_resenc_weights_match_direct_model_probabilities(
    tmp_path, monkeypatch, mode, real_heads
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    config = {
        "architecture": "resenc_unet",
        "patch_size": 8,
        "num_layers": 8,
        "base_feat": 4,
        "multi_task_heads": real_heads,
        "voxel_size_um": 2.0,
    }
    data = np.random.default_rng(2).integers(0, 256, (8, 8, 8), dtype=np.uint8)
    volume = tmp_path / "ct.zarr"
    zarr.open(str(volume), mode="w", shape=data.shape, dtype="u1")[:] = data
    batch = torch.from_numpy(data.astype(np.float32) / 255)[None, None]
    expected_ink, expected_fiber, checkpoints = [], [], []
    for index in range(1 if mode == "single" else 2):
        torch.manual_seed(100 + index)
        model = model_wrappers.build_inference_model(
            **{key: value for key, value in config.items() if key != "voxel_size_um"}
        ).eval()
        checkpoint = tmp_path / f"resenc{index}.pt"
        torch.save(
            {"config": config, "model_state_dict": model.state_dict()}, checkpoint
        )
        checkpoints.append(str(checkpoint))
        with torch.no_grad():
            ink, fiber, qc = model(batch, return_fiber=True, return_qc=True)
            expected_ink.append(torch.sigmoid(ink)[0, 0].numpy())
            expected_fiber.append(torch.sigmoid(fiber.mean(2))[0, 0].numpy())
    argv = [
        mode,
        "--uri",
        str(volume),
        "--x",
        "0",
        "--y",
        "0",
        "--z",
        "0",
        "--disable_tta",
    ]
    if mode == "single":
        argv += ["--checkpoint", checkpoints[0], "--skip_active_learning"]
    else:
        argv += ["--checkpoints", *checkpoints]
    monkeypatch.setattr(sys, "argv", argv)
    (single.predict if mode == "single" else ensemble.ensemble_predict)()
    np.testing.assert_allclose(
        np.load(next((tmp_path / "predictions").glob("*_ink.npy"))),
        np.mean(expected_ink, axis=0),
        atol=1e-6,
    )
    if real_heads:
        np.testing.assert_allclose(
            np.load(next((tmp_path / "predictions").glob("*_fiber.npy"))),
            np.mean(expected_fiber, axis=0),
            atol=1e-6,
        )
    else:  # its "fiber" is its ink: not exported as a fiber prediction
        assert not list((tmp_path / "predictions").glob("*_fiber.*"))


@pytest.mark.parametrize(
    "facts",
    [
        {"prediction_complete": "true"},
        {"prediction_complete": False},
        {"num_parts": 2, "prediction_complete": True, "coverage_fraction": 1.0},
        {"num_parts": True},
        {"coverage_fraction": float("nan")},
        {"coverage_fraction": 0.99},
        {"coverage_fraction": True},
    ],
)
def test_readiness_rejects_inconsistent_completeness_facts(evidence, facts):
    path, metadata = evidence
    metadata.update(facts)
    path.write_text(json.dumps(metadata))
    assert validate(path)["status"] == "FAIL"


@pytest.mark.parametrize(
    ("z", "depth", "expected"),
    [
        (10, 40, (6, 24, 4)),  # interior: validation's centred context
        (2, 40, (0, 24, 2)),  # near the top: context shifted inside the volume
        (24, 40, (16, 24, 8)),  # the last window
        (0, 16, (0, 16, 0)),  # a volume with no room for context
    ],
)
def test_depth_window_matches_validation_context(z, depth, expected):
    assert inference_helpers.depth_window(z, 16, depth) == expected


def test_inference_ridges_match_the_validation_input(tmp_path, monkeypatch):
    """The ridge filter min-max normalizes its block, so ridges computed over the
    window alone differ from validation's, computed over window + context."""
    from PIL import Image

    layers, size = 4, 16
    margin = inference_helpers.DEPTH_MARGIN
    monkeypatch.setattr(vesuvius_loader, "_CUPY", None)  # CPU ridges
    rng = np.random.default_rng(5)
    data = rng.integers(0, 256, (layers + 2 * margin, size, size), dtype=np.uint8)
    data[margin + layers :] //= 4  # context darker than the window
    uri = str(tmp_path / "surface_volume.zarr")
    zarr.open(uri, mode="w", shape=data.shape, dtype="u1")[:] = data
    Image.fromarray(np.full((size, size), 255, np.uint8)).save(tmp_path / "ink.png")
    (tmp_path / "patches.json").write_text(json.dumps({"patches": [{"y": 0, "x": 0}]}))
    dataset = vesuvius_loader.VesuviusLabeledDataset(
        uri,
        str(tmp_path / "ink.png"),
        patch_size=size,
        num_layers=layers + 2 * margin,
        use_ridges=True,
        ridge_sigma=1.0,
        jitter=False,
        patches_json=str(tmp_path / "patches.json"),
        cache_dir=str(tmp_path / "cache"),
    )
    validation_input = dataset[0][0][:, margin : margin + layers]
    volume = vesuvius_loader.FastVesuviusVolume(uri, use_ridges=True, ridge_sigma=1.0)

    served = inference_helpers.read_model_block(volume, margin, 0, 0, layers, size)

    torch.testing.assert_close(served, validation_input)
    window_only = volume[margin : margin + layers, 0:size, 0:size]
    assert not torch.allclose(window_only[1], validation_input[1])


@pytest.mark.parametrize(("depth", "offset"), [(24, 4), (20, 2), (18, 1), (16, 0)])
def test_centre_window_uses_validation_offset_or_centres_a_shallow_read(depth, offset):
    batch = torch.arange(depth, dtype=torch.float32).view(1, 1, depth, 1, 1)
    window = inference_helpers.centre_window(batch, 16)
    assert window[0, 0, :, 0, 0].tolist() == list(range(offset, offset + 16))


def test_centre_window_refuses_a_read_shallower_than_the_model():
    with pytest.raises(ValueError, match="below num_layers"):
        inference_helpers.centre_window(torch.zeros(1, 1, 15, 2, 2), 16)


def test_without_z_the_window_is_centred_in_the_volume_depth(tmp_path, monkeypatch):
    """Surface volumes put the segment surface at their middle layer."""
    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    index = argv.index("--z")
    del argv[index : index + 2]
    argv.append("--disable_tta")
    runner()
    metadata = json.loads(next((tmp_path / "out").glob("*_meta.json")).read_text())
    assert metadata["position_xyz"] == [3, 2, (6 - 2) // 2]


@pytest.mark.parametrize("linked_level", [False, True])
def test_without_z_the_window_is_centred_in_the_checkpoint_depth_band(
    tmp_path, monkeypatch, linked_level
):
    config = {
        "patch_size": 8,
        "num_layers": 2,
        "base_feat": 4,
        "use_ridges": False,
        "voxel_size_um": 2.0,
        "depth_band": [0, 4],
        # Relative, as config.json records it; the test runs in tmp_path.
        "val_uri": "ct.zarr",
    }
    runner, argv, _, volume, _ = setup_prediction(
        tmp_path, monkeypatch, "single", [config]
    )
    if linked_level:
        group = tmp_path / "linked view.zarr"
        zarr.open_group(str(group), mode="w")
        (group / "0").symlink_to(volume, target_is_directory=True)
        argv[argv.index("--uri") + 1] = group.as_uri()
    index = argv.index("--z")
    del argv[index : index + 2]
    argv.append("--disable_tta")
    runner()
    metadata = json.loads(next((tmp_path / "out").glob("*_meta.json")).read_text())
    assert metadata["position_xyz"] == [3, 2, (0 + 4 - 2) // 2]


def test_a_band_is_not_applied_to_a_volume_the_checkpoint_did_not_record(
    tmp_path, monkeypatch, capsys
):
    """The band names slices of the checkpoint's own volumes (finding 87: their
    slice 0 is layer 16). On another volume the same numbers name other layers,
    so the window is centred in the volume."""
    config = {
        "patch_size": 8,
        "num_layers": 2,
        "base_feat": 4,
        "use_ridges": False,
        "voxel_size_um": 2.0,
        "depth_band": [0, 4],
        "uris": ["other/fragment.zarr"],
        "val_uri": "held_out.zarr",
    }
    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single", [config])
    index = argv.index("--z")
    del argv[index : index + 2]
    argv.append("--disable_tta")
    runner()
    metadata = json.loads(next((tmp_path / "out").glob("*_meta.json")).read_text())
    assert metadata["position_xyz"] == [3, 2, (6 - 2) // 2]
    assert "the band is not applied" in capsys.readouterr().err


def test_a_band_outside_the_volume_falls_back_to_the_volume_centre(
    tmp_path, monkeypatch
):
    """A recorded volume that has become shallower than the band (a 6-slice
    volume, a 17-43 band) gets its centre rather than a refused read."""
    config = {
        "patch_size": 8,
        "num_layers": 2,
        "base_feat": 4,
        "use_ridges": False,
        "voxel_size_um": 2.0,
        "depth_band": [17, 43],
        "val_uri": "ct.zarr",
    }
    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single", [config])
    index = argv.index("--z")
    del argv[index : index + 2]
    argv.append("--disable_tta")
    runner()
    metadata = json.loads(next((tmp_path / "out").glob("*_meta.json")).read_text())
    assert metadata["position_xyz"] == [3, 2, (6 - 2) // 2]


@pytest.mark.parametrize(
    "name", ["scan:volume.zarr", "s3://bucket/local.zarr", "space volume.zarr"]
)
@pytest.mark.parametrize("reverse", [False, True])
def test_depth_band_identity_agrees_with_local_volume_aliases(
    tmp_path, monkeypatch, name, reverse
):
    from vesuvius_autoresearch.core.inference import depth_band_for

    monkeypatch.chdir(tmp_path)
    volume = tmp_path / name
    volume.mkdir(parents=True)
    recorded = volume.as_uri() if " " in name else name
    target = str(volume)
    if reverse:
        recorded, target = target, recorded
    saved = {"depth_band": [1, 27], "uris": [recorded]}
    assert depth_band_for(saved, target) == [1, 27]
    assert depth_band_for(saved, str(tmp_path / "different.zarr")) is None


@pytest.mark.parametrize("reverse", [False, True])
def test_independent_bare_arrays_do_not_share_a_band_via_a_directory_name(
    tmp_path, reverse
):
    from vesuvius_autoresearch.core.inference import depth_band_for

    root = tmp_path / "bare.zarr"
    child = root / "0"
    child.mkdir(parents=True)
    for array in (root, child):
        (array / ".zarray").write_bytes(b"stat only")
    recorded, target = (child, root) if reverse else (root, child)
    assert (
        depth_band_for({"depth_band": [1, 27], "uris": [str(recorded)]}, target) is None
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_depth_band_remote_level_zero_alias_keeps_query_identity(reverse):
    from vesuvius_autoresearch.core.inference import depth_band_for

    root, level = (
        "s3://bucket/volume.zarr?version=1",
        "s3://bucket/volume.zarr/0?version=1",
    )
    recorded, target = (level, root) if reverse else (root, level)
    saved = {"depth_band": [1, 27], "uris": [recorded]}
    assert depth_band_for(saved, target) == [1, 27]
    assert depth_band_for(saved, target.replace("version=1", "version=2")) is None


def test_local_uri_spelling_does_not_also_match_a_remote_resource(
    tmp_path, monkeypatch
):
    from vesuvius_autoresearch.core import inference_constants
    from vesuvius_autoresearch.core.inference import depth_band_for

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(inference_constants, "_REPO", str(tmp_path / "other_checkout"))
    (tmp_path / "s3:/bucket/volume.zarr").mkdir(parents=True)
    saved = {"depth_band": [1, 27], "uris": ["s3://bucket/volume.zarr"]}
    # The recorded URI opens a local bare array. The absent local /0 spelling
    # opens a remote resource; a second base must not turn the first into both.
    assert depth_band_for(saved, "s3://bucket/volume.zarr/0") is None


def test_depth_band_for_matches_recorded_volumes_by_path(tmp_path, monkeypatch):
    from vesuvius_autoresearch.core import inference_constants
    from vesuvius_autoresearch.core.inference import depth_band_for

    monkeypatch.chdir(tmp_path)
    saved = {
        "depth_band": [1, 27],
        "uris": ["local_data/Fr47/surface_volume.zarr", "s3://bucket/labeled.zarr"],
        "val_uri": "local_data/Fr143/surface_volume.zarr",
        # Training reads a label-less volume over its whole depth.
        "unlabeled_uris": ["s3://bucket/scroll.zarr"],
    }
    own = tmp_path / "local_data/Fr143/surface_volume.zarr"
    assert depth_band_for(saved, str(own)) == [1, 27]
    assert depth_band_for(saved, f"{own}/0") == [1, 27]  # the group's level 0
    assert depth_band_for(saved, f"file://{own}") == [1, 27]
    assert depth_band_for(saved, "local_data/Fr47/surface_volume.zarr/") == [1, 27]
    assert depth_band_for(saved, "s3://bucket/labeled.zarr/0") == [1, 27]
    assert depth_band_for(saved, "s3://bucket/scroll.zarr") is None
    assert depth_band_for(saved, "local_data/Fr3/surface_volume.zarr") is None
    assert depth_band_for({**saved, "depth_band": None}, str(own)) is None
    assert depth_band_for({"depth_band": [1, 27]}, str(own)) is None
    # A single path recorded as a string is one volume, not its characters.
    assert depth_band_for({"depth_band": [1, 27], "uris": "ab"}, "a") is None
    assert depth_band_for({"depth_band": [1, 27], "uris": "ab"}, "ab") == [1, 27]
    for corrupt in ([1], []):  # an empty band is corrupt too, not the whole depth
        with pytest.raises(ValueError, match="depth_band"):
            depth_band_for({**saved, "depth_band": corrupt}, str(own))
    # Relative paths recorded from config.json also resolve against the checkout,
    # so a tool run from scripts/ still finds the validation fragment.
    monkeypatch.setattr(inference_constants, "_REPO", str(tmp_path))
    (tmp_path / "scripts").mkdir()
    monkeypatch.chdir(tmp_path / "scripts")
    assert depth_band_for(saved, str(own)) == [1, 27]


def _without_heads(monkeypatch, members):
    """Patch the fakes' declared heads: ``members[i]`` for the i-th model built."""
    original = ConstantHeads.__init__
    built = []

    def init(self, *args, **kwargs):
        original(self, *args, **kwargs)
        self.task_heads = members[len(built) % len(members)]
        built.append(self)

    monkeypatch.setattr(ConstantHeads, "__init__", init)


@pytest.fixture
def tile_sigmoid_calls(monkeypatch):
    sigmoid = torch.sigmoid
    calls = []

    def record(logits):
        calls.append(logits.shape)
        return sigmoid(logits)

    monkeypatch.setattr(torch, "sigmoid", record)
    return calls


@pytest.fixture
def zeroed_region_plane_copies(monkeypatch):
    original = torch.zeros_like
    allocated = []

    def record(tensor, *args, **kwargs):
        if tensor.dtype == torch.float32 and tensor.shape == (11, 13):
            allocated.append(tensor.numel() * tensor.element_size())
        return original(tensor, *args, **kwargs)

    monkeypatch.setattr(torch, "zeros_like", record)
    return allocated


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("origin", ["upper", "lower"])
def test_a_model_without_a_fiber_head_exports_no_fiber_prediction(
    tmp_path, monkeypatch, zeroed_region_plane_copies, tile_sigmoid_calls, mode, origin
):
    """Without a fiber head a model returns its ink logits as "fiber": exported,
    that was the ink map under the fiber prediction's name (and in its zarr)."""
    from matplotlib import rc_context
    from matplotlib.axes import Axes

    runner, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.append("--disable_tta")
    _without_heads(monkeypatch, [frozenset()])
    imshow = Axes.imshow
    placeholders = []

    def capture_placeholder(axes, *args, **kwargs):
        artist = imshow(axes, *args, **kwargs)
        if kwargs.get("cmap") == "gray" and kwargs.get("vmin") == 0:
            placeholders.append(artist)
        return artist

    monkeypatch.setattr(Axes, "imshow", capture_placeholder)
    with rc_context({"image.origin": origin}):
        runner()

    (placeholder,) = placeholders
    y_extent = (10.5, -0.5) if origin == "upper" else (-0.5, 10.5)
    assert tuple(placeholder.get_extent()) == (-0.5, 12.5, *y_extent)
    np.testing.assert_array_equal(placeholder.get_array(), [[0.0]])
    assert zeroed_region_plane_copies == [11 * 13 * 4]
    assert len(tile_sigmoid_calls) == len(models[0].inputs)
    output = tmp_path / "out"
    assert list(output.glob("*_ink.npy")) and not list(output.glob("*_fiber.*"))
    metadata = json.loads(next(output.glob("*_meta.json")).read_text())
    assert metadata["fiber_vc3d_zarr_path"] is None and metadata["fiber_stats"] == {}
    key = "task_heads" if mode == "single" else "ensemble_task_heads"
    assert metadata[key] == ([] if mode == "single" else [[]])


def test_an_ensemble_exports_fiber_only_when_every_member_has_the_head(
    tmp_path, monkeypatch, zeroed_region_plane_copies, tile_sigmoid_calls
):
    config = {"patch_size": 8, "num_layers": 2, "base_feat": 4, "voxel_size_um": 2.0}
    runner, _, models, _, _ = setup_prediction(
        tmp_path, monkeypatch, "ensemble", configs=[config, dict(config)]
    )
    _without_heads(monkeypatch, [ConstantHeads.task_heads, frozenset()])
    runner()
    assert zeroed_region_plane_copies == [11 * 13 * 4]
    assert len(tile_sigmoid_calls) == sum(len(model.inputs) for model in models)
    output = tmp_path / "out"
    assert not list(output.glob("*_fiber.*"))
    metadata = json.loads(next(output.glob("*_meta.json")).read_text())
    assert metadata["ensemble_task_heads"] == [["fiber", "qc", "st"], []]


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_preview_releases_image_arrays_before_export(tmp_path, monkeypatch, mode):
    from matplotlib.axes import Axes
    from PIL import Image

    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.append("--disable_tta")
    module = single if mode == "single" else ensemble
    imshow = Axes.imshow
    stage = module.stage_regional_outputs
    image_arrays = []
    observations = []

    def observe_image(axis, *args, **kwargs):
        image = imshow(axis, *args, **kwargs)
        image_arrays.append(ref(image.get_array()))
        return image

    def observe_export(*args, **kwargs):
        observations.append([array() is None for array in image_arrays])
        return stage(*args, **kwargs)

    monkeypatch.setattr(Axes, "imshow", observe_image)
    monkeypatch.setattr(module, "stage_regional_outputs", observe_export)
    runner()

    assert observations == [[True] * 4]
    with Image.open(tmp_path / "out" / "prediction.png") as preview:
        preview.verify()


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("step", ["tight_layout", "savefig"])
def test_failed_preview_render_preserves_prior_outputs_and_closes_figure(
    tmp_path, monkeypatch, mode, step
):
    import matplotlib.figure
    import matplotlib.pyplot as plt

    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.append("--disable_tta")
    runner()
    output = tmp_path / "out"
    before = {path: path.read_bytes() for path in output.rglob("*") if path.is_file()}

    def cut_short(self, *args, **kwargs):
        if step == "savefig":
            Path(args[0]).write_bytes(b"incomplete preview")
        raise RuntimeError("stopped")

    monkeypatch.setattr(matplotlib.figure.Figure, step, cut_short)
    existing = plt.figure()
    figures_before = set(plt.get_fignums())
    try:
        with pytest.raises(RuntimeError, match="stopped"):
            runner()
        assert set(plt.get_fignums()) == figures_before
    finally:
        for number in set(plt.get_fignums()) - figures_before:
            plt.close(number)
        plt.close(existing)
    after = {path: path.read_bytes() for path in output.rglob("*") if path.is_file()}
    assert after == before


@pytest.mark.parametrize(
    "mode,compute_coherence", [("single", False), ("ensemble", False), ("single", True)]
)
def test_preview_ct_lifetime_follows_last_consumer(
    tmp_path, monkeypatch, mode, compute_coherence
):
    from matplotlib.figure import Figure

    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--disable_tta", "--artifact_stem", "region"])
    module = single if mode == "single" else ensemble
    read_ct = vesuvius_loader.FastVesuviusVolume.read_ct
    tight_layout = Figure.tight_layout
    stage_outputs = module.stage_regional_outputs
    stage_metadata = module.stage_prediction_metadata
    preview_reads = []
    observations = []

    def observe_read(dataset, z, y, x, d, h, w):
        data = read_ct(dataset, z, y, x, d, h, w)
        if (d, h, w) == (1, 11, 13):
            preview_reads.append(ref(data))
        return data

    def observe_layout(figure, *args, **kwargs):
        observations.append(("render", preview_reads[0]() is not None))
        return tight_layout(figure, *args, **kwargs)

    def observe_outputs(*args, **kwargs):
        observations.append(("export", preview_reads[0]() is not None))
        return stage_outputs(*args, **kwargs)

    def observe_metadata(*args, **kwargs):
        if kwargs.get("fiber_coherence") is not None:
            observations.append(("enrichment", preview_reads[0]() is not None))
        return stage_metadata(*args, **kwargs)

    monkeypatch.setattr(vesuvius_loader.FastVesuviusVolume, "read_ct", observe_read)
    monkeypatch.setattr(Figure, "tight_layout", observe_layout)
    monkeypatch.setattr(module, "stage_regional_outputs", observe_outputs)
    monkeypatch.setattr(module, "stage_prediction_metadata", observe_metadata)
    if compute_coherence:
        argv.append("--compute_coherence")
        coherence = pytest.importorskip("scripts.compute_fiber_coherence")

        def score_preview(ct, **kwargs):
            assert np.shares_memory(ct, preview_reads[0]())
            return 0.25

        monkeypatch.setattr(coherence, "compute_coherence", score_preview)

    runner()

    assert len(preview_reads) == 1
    expected = [("render", compute_coherence), ("export", compute_coherence)]
    if compute_coherence:
        expected.append(("enrichment", False))
    assert observations == expected
    metadata = json.loads((tmp_path / "out" / "region_meta.json").read_text())
    assert metadata["fiber_coherence"] == (0.25 if compute_coherence else None)


def test_fiber_coherence_tells_oriented_structure_from_noise():
    """It called compute_st and layout, which villa's StructureTensorComputer
    does not have: every --compute_coherence run failed, as a printed warning.
    Unsmoothed, the tensor is rank 1 per pixel and its anisotropy 1 everywhere."""
    coherence = pytest.importorskip("scripts.compute_fiber_coherence")
    yy, xx = np.meshgrid(np.arange(64.0), np.arange(64.0), indexing="ij")
    noise = np.random.default_rng(0).random((64, 64))
    stripes = coherence.compute_coherence(np.sin(0.8 * xx), device="cpu")
    scattered = coherence.compute_coherence(noise, device="cpu")
    assert 0.95 < stripes <= 1.0 and 0.0 <= scattered < 0.7
    block = coherence.compute_coherence(
        np.sin(0.8 * xx)[None].repeat(8, 0), device="cpu"
    )
    assert 0.0 <= block <= 1.0  # a 3-D block: three eigenvalues
    with pytest.raises(ValueError, match="2-D slice or a 3-D block"):
        coherence.compute_coherence(np.zeros((1, 2, 8, 8)), device="cpu")


def test_predict_records_the_fiber_coherence_it_is_asked_for(tmp_path, monkeypatch):
    pytest.importorskip("scripts.compute_fiber_coherence")
    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv += ["--disable_tta", "--compute_coherence"]
    runner()
    metadata = json.loads(next((tmp_path / "out").glob("*_meta.json")).read_text())
    assert isinstance(metadata["fiber_coherence"], float)


@pytest.mark.parametrize("enrichment", [False, True])
def test_prediction_sidecar_never_exposes_an_interrupted_write(
    tmp_path, monkeypatch, enrichment
):
    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    if enrichment:
        coherence = pytest.importorskip("scripts.compute_fiber_coherence")
        argv.append("--compute_coherence")
        monkeypatch.setattr(coherence, "compute_coherence", lambda *a, **k: 0.5)
    metadata = tmp_path / "out/region_meta.json"
    write_text = Path.write_text
    attempts = []

    def fail_after_partial_write(path, data, *args, **kwargs):
        if '"prediction_complete"' in data:
            has_coherence = json.loads(data)["fiber_coherence"] is not None
            if has_coherence == enrichment:
                attempts.append(path)
                write_text(path, '{"prediction_complete": true', *args, **kwargs)
                raise OSError("interrupted sidecar write")
        return write_text(path, data, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", fail_after_partial_write)
    if enrichment:
        runner()
        record = json.loads(metadata.read_text())
        assert record["prediction_complete"] is True
        assert record["fiber_coherence"] is None
    else:
        with pytest.raises(OSError, match="interrupted sidecar write"):
            runner()
        assert not metadata.exists()
    assert len(attempts) == 1 and not attempts[0].exists()


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("cut_short", [False, True])
def test_custom_metadata_rerun_invalidates_default_sidecar(
    tmp_path, monkeypatch, mode, cut_short
):
    from scripts.rank_scroll23_candidates import score_row

    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.append("--disable_tta")
    runner()
    output = tmp_path / "out"
    prefix = "pred" if mode == "single" else "ensemble_pred"
    default = output / f"{prefix}_1_2_3_13x11_meta.json"
    assert json.loads(default.read_text())["fiber_stats"]
    custom = output / "custom_meta.json"
    custom.write_text('{"stale": true}')
    argv += ["--metadata_out", str(custom)]
    monkeypatch.setattr(ConstantHeads, "task_heads", frozenset())

    original_replace = Path.replace
    publications = []

    def check_sidecars_before_replacing(source, destination):
        destination = Path(destination)
        if destination.parent != output or destination == custom:
            return original_replace(source, destination)
        assert not default.exists()
        assert not custom.exists()
        replaced = original_replace(source, destination)
        publications.append(destination)
        if cut_short:
            raise RuntimeError("stopped after prediction file replacement")
        return replaced

    monkeypatch.setattr(Path, "replace", check_sidecars_before_replacing)
    if cut_short:
        with pytest.raises(
            RuntimeError, match="stopped after prediction file replacement"
        ):
            runner()
        assert not custom.exists()
    else:
        runner()
        assert json.loads(custom.read_text())["fiber_stats"] == {}
    assert publications
    assert not default.exists()
    # An old fiber file may remain, but has no authoritative sidecar now.
    assert list(output.glob("*_fiber.npy"))
    if mode == "single":
        row = {"x": "3", "y": "2", "z": "1", "width": "13", "height": "11"}
        row["patch_size"] = "8"
        ranked = score_row(row, prediction_dir=output)
        assert ranked["prediction_found"] == "false"
        assert float(ranked["fiber_mean"]) == 0.0


@pytest.mark.parametrize("shape", [(64, 64), (8, 32, 32), (1, 16, 16)])
def test_coherence_constant_and_offset_invariance(shape):
    coherence = pytest.importorskip("scripts.compute_fiber_coherence")
    assert coherence.compute_coherence(np.full(shape, 100.0), device="cpu") == 0.0
    noise = np.random.default_rng(0).standard_normal(shape)
    original = noise.copy()
    score = coherence.compute_coherence(noise, device="cpu")
    offset_score = coherence.compute_coherence(noise + 100.0, device="cpu")
    assert offset_score == pytest.approx(score, abs=1e-5)
    assert 0.0 <= score <= 1.0
    np.testing.assert_array_equal(noise, original)


@pytest.mark.parametrize("parameter", ["sigma", "integration"])
@pytest.mark.parametrize("value", [0.0, -1.0, float("nan"), float("inf")])
def test_coherence_rejects_invalid_filter_scales(parameter, value):
    coherence = pytest.importorskip("scripts.compute_fiber_coherence")
    with pytest.raises(ValueError, match=parameter):
        coherence.compute_coherence(
            np.ones((16, 16)), device="cpu", **{parameter: value}
        )


@pytest.mark.parametrize("shape", [(64, 64), (8, 64, 64)])
def test_coherence_reads_slow_structure_to_the_crop_edge(shape):
    """Without the reflected halo, villa's zero padding cuts a slowly varying
    field at the crop edge (sin(0.1 x) scored 0.91 in 2-D, 0.84 in 3-D)."""
    coherence = pytest.importorskip("scripts.compute_fiber_coherence")
    xx = np.broadcast_to(np.arange(64.0), shape)
    assert coherence.compute_coherence(np.sin(0.1 * xx), device="cpu") > 0.99


def test_coherence_drops_singleton_axes():
    """A (1, H, W) block, such as predict's _ink.zarr, is the slice it holds; kept
    as a third axis, its zero gradient put noise at about 0.76 instead of 0.36."""
    coherence = pytest.importorskip("scripts.compute_fiber_coherence")
    noise = np.random.default_rng(0).standard_normal((64, 64))
    slice_score = coherence.compute_coherence(noise, device="cpu")
    assert coherence.compute_coherence(noise[None], device="cpu") == slice_score
    assert coherence.compute_coherence(noise[:, None], device="cpu") == slice_score
    with pytest.raises(ValueError, match="two axes"):
        coherence.compute_coherence(np.ones((1, 64)), device="cpu")


def test_coherence_does_not_depend_on_intensity_scale():
    """FA is scale-free; the denominator's 1e-8 is not, and put weak fields near
    zero (unit noise 0.36, the same noise times 1e-4 at 0.001)."""
    coherence = pytest.importorskip("scripts.compute_fiber_coherence")
    noise = np.random.default_rng(0).standard_normal((64, 64))
    score = coherence.compute_coherence(noise, device="cpu")
    for factor in (1e-4, 1e3):
        scaled = coherence.compute_coherence(noise * factor, device="cpu")
        assert scaled == pytest.approx(score, abs=1e-4)


def test_the_volume_read_is_named_in_the_working_directory_only(tmp_path, monkeypatch):
    """A recorded relative path may also be looked up in this checkout, but the volume being read is the one its
    path names here. A relative path that exists in the working directory is not the checkout's volume of the same
    name, so it does not take that volume's band."""
    from vesuvius_autoresearch.core import inference_constants
    from vesuvius_autoresearch.core.inference import depth_band_for

    working, checkout = tmp_path / "working", tmp_path / "checkout"
    for root in (working, checkout):
        (root / "ct.zarr").mkdir(parents=True)
        (root / "ct.zarr" / ".zarray").write_bytes(b"stat only")
    monkeypatch.setattr(inference_constants, "_REPO", str(checkout))
    monkeypatch.chdir(working)
    saved = {"depth_band": [1, 27], "uris": [str(checkout / "ct.zarr")]}
    assert depth_band_for(saved, "ct.zarr") is None
    assert depth_band_for(saved, str(checkout / "ct.zarr")) == [1, 27]


def test_a_missing_level_zero_under_an_existing_store_is_not_that_store(tmp_path):
    """#559 keeps the lexical root and level-0 match only for a store that is not there. When the store exists, the
    reader's selection decides, and a level 0 the store does not have is a different, unreadable path."""
    from vesuvius_autoresearch.core.inference import depth_band_for

    present, absent = tmp_path / "present.zarr", tmp_path / "absent.zarr"
    present.mkdir()
    (present / ".zarray").write_bytes(b"stat only")
    for store, band in ((present, None), (absent, [1, 27])):
        saved = {"depth_band": [1, 27], "uris": [str(store)]}
        assert depth_band_for(saved, str(store / "0")) == band


@pytest.mark.parametrize(
    ("state", "error"),
    [("missing", "Missing key"), ("unexpected", "Unexpected key")],
)
def test_an_ensemble_member_must_name_exactly_its_models_weights(
    tmp_path, monkeypatch, state, error
):
    """Each member's weights load strictly on the CPU before the member moves to the device. A shape mismatch fails
    even a lenient load; a weight that is missing or one the model does not have fails only a strict one."""
    config = {"patch_size": 8, "num_layers": 2, "base_feat": 4}
    runner, _, models, _, checkpoints = setup_prediction(
        tmp_path, monkeypatch, "ensemble", [config, config]
    )
    weights = {
        "missing": {},
        "unexpected": {"bias": torch.zeros(1), "spare": torch.zeros(1)},
    }
    torch.save({"config": config, "model_state_dict": weights[state]}, checkpoints[1])
    original = ConstantHeads.to
    transfers = []

    def track_transfer(self, *args, **kwargs):
        transfers.append(self)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(ConstantHeads, "to", track_transfer)
    with pytest.raises(RuntimeError, match=error):
        runner()
    assert len(models) == 2
    assert transfers == models[:1]
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    ("state", "error"),
    [("missing", "Missing key"), ("unexpected", "Unexpected key")],
)
def test_the_single_model_must_name_exactly_its_weights(
    tmp_path, monkeypatch, state, error
):
    """The single-model command loads its weights strictly on the CPU before the model moves to the device. A weight
    missing, or one the model does not have, is refused there, before the model is transferred or anything written."""
    config = {"patch_size": 8, "num_layers": 2, "base_feat": 4}
    runner, _, models, _, checkpoints = setup_prediction(
        tmp_path, monkeypatch, "single", [config]
    )
    weights = {
        "missing": {},
        "unexpected": {"bias": torch.zeros(1), "spare": torch.zeros(1)},
    }
    torch.save({"config": config, "model_state_dict": weights[state]}, checkpoints[0])
    original = ConstantHeads.to
    transfers = []

    def track_transfer(self, *args, **kwargs):
        transfers.append(self)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(ConstantHeads, "to", track_transfer)
    with pytest.raises(RuntimeError, match=error):
        runner()
    assert len(models) == 1
    assert transfers == []
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_every_regional_model_predicts_in_evaluation_mode(tmp_path, monkeypatch, mode):
    """A model left in training mode would apply dropout to every tile it predicts. Each model is switched to
    evaluation mode after its weights load and before its first forward pass."""
    runner, _, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    original = ConstantHeads.forward
    modes = []

    def record_mode(self, x, **kwargs):
        modes.append(self.training)
        return original(self, x, **kwargs)

    monkeypatch.setattr(ConstantHeads, "forward", record_mode)
    runner()
    assert models and modes
    assert not any(modes)


# --- review of #591: coverage counts positive weights, and a complete region is not counted ----------------------


def test_small_shard_coverage_counts_only_positive_weights():
    """Normalization treats every weight that is not positive as uncovered, so a shard's coverage counts the same
    pixels. On a plane below the block size, zero and negative weights are both left out."""
    weights = torch.tensor([[1.0, 0.0, -1.0], [2.0, -0.5, 0.25]])
    actual = inference_helpers.blend_coverage_fraction(weights, complete=False)
    assert actual == 3 / 6


def test_complete_coverage_is_reported_without_counting_the_weights(monkeypatch):
    """A complete region's weights were all validated positive by normalization, so its coverage is 1 without
    another pass over the plane."""

    def no_count(*args, **kwargs):
        pytest.fail("complete coverage counted the weights again")

    monkeypatch.setattr(torch, "count_nonzero", no_count)
    weights = torch.full((11, 13), 0.5)
    assert inference_helpers.blend_coverage_fraction(weights, complete=True) == 1.0


# --- review of #594: quantizing any other dtype, and an empty array ---
@pytest.mark.parametrize("strided", [False, True])
def test_other_dtypes_quantize_at_their_own_precision(monkeypatch, strided):
    """Only float32 shares the float32 scratch: a float64 value just under 1 stays 254,
    where rounding it to float32 first would make it 255."""
    values = np.linspace(-0.25, 1.25, 4096, dtype=np.float64)
    values[:3] = [1 - 1e-10, 0.5, 254.5 / 255]
    values = values.reshape(64, 64)
    if strided:
        values = values[::2, ::-1]
    expected = (np.clip(values, 0, 1) * 255).astype(np.uint8)
    clip = np.clip
    outs = []

    def track_blocks(block, *args, **kwargs):
        outs.append(kwargs.get("out"))
        return clip(block, *args, **kwargs)

    monkeypatch.setattr(np, "clip", track_blocks)
    actual = inference_helpers.quantize_probabilities(values)

    np.testing.assert_array_equal(actual, expected)
    assert actual.dtype == np.uint8 and actual.shape == values.shape
    assert inference_helpers.quantize_probabilities(np.array([1 - 1e-10]))[0] == 254
    assert outs and all(out is None for out in outs)


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_an_empty_array_quantizes_to_an_empty_image(dtype):
    image = inference_helpers.quantize_probabilities(np.empty((0, 7), dtype=dtype))
    assert image.shape == (0, 7) and image.dtype == np.uint8


# --- review of #595: the fiber plane follows the fiber head, not any head ---
@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize(
    "heads",
    [frozenset({"qc", "st"}), frozenset({"fiber", "qc"})],
    ids=["qc-st", "fiber-qc"],
)
def test_only_a_declared_fiber_head_allocates_and_exports_a_fiber_plane(
    tmp_path, monkeypatch, zeroed_region_plane_copies, tile_sigmoid_calls, mode, heads
):
    """Other heads do not make the placeholder "fiber" (the ink logits) a fiber
    prediction; the TimeSformer's fiber and QC heads export one."""
    runner, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.append("--disable_tta")
    _without_heads(monkeypatch, [heads])
    runner()
    has_fiber = "fiber" in heads
    planes = 2 if has_fiber else 1
    assert zeroed_region_plane_copies == [11 * 13 * 4] * planes
    assert len(tile_sigmoid_calls) == planes * len(models[0].inputs)
    output = tmp_path / "out"
    metadata = json.loads(next(output.glob("*_meta.json")).read_text())
    key = "task_heads" if mode == "single" else "ensemble_task_heads"
    assert metadata[key] == (sorted(heads) if mode == "single" else [sorted(heads)])
    fibers = list(output.glob("*_fiber.npy"))
    assert bool(fibers) is has_fiber
    assert (metadata["fiber_vc3d_zarr_path"] is not None) is has_fiber
    assert bool(metadata["fiber_stats"]) is has_fiber
    if has_fiber:
        np.testing.assert_allclose(np.load(fibers[0]), 0.5, atol=1e-6)


# --- review of #607: a successful run closes its preview figure, which held the rendered panels ---
@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_successful_preview_render_closes_its_figure(tmp_path, monkeypatch, mode):
    """#607's preview context clears the figure after rendering and closes it on success and failure. The failure
    test checks the close only when rendering raises, so a context that closed the figure only then would keep each
    successful run's figure registered with pyplot. At the save, the figure holds the CT, fiber and overlay panels."""
    import matplotlib.figure
    import matplotlib.pyplot as plt

    runner, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.append("--disable_tta")
    save = matplotlib.figure.Figure.savefig
    rendered = []

    def record_render(self, *args, **kwargs):
        rendered.append((self.number, [len(axis.images) for axis in self.axes]))
        return save(self, *args, **kwargs)

    monkeypatch.setattr(matplotlib.figure.Figure, "savefig", record_render)
    existing = plt.figure()
    figures_before = set(plt.get_fignums())
    try:
        runner()
        assert set(plt.get_fignums()) == figures_before
    finally:
        for number in set(plt.get_fignums()) - figures_before:
            plt.close(number)
        plt.close(existing)
    [(number, images)] = rendered
    assert number not in figures_before and images == [1, 1, 2]


# --- review of #610: the coherence case of the preview CT lifetime runs without villa ---
def test_preview_ct_lifetime_with_coherence_needs_no_villa(tmp_path, monkeypatch):
    """#610's coherence case imports the structure-tensor scorer, which needs the villa checkout, so it skips where
    there is none, as in a clone without submodules. With a stand-in module in its place, the case checks that the
    scorer gets the original slice, which stays alive through rendering and export and is gone at the metadata."""
    stand_in = ModuleType("scripts.compute_fiber_coherence")
    stand_in.compute_coherence = lambda *args, **kwargs: pytest.fail(
        "the case did not install its scorer"
    )
    monkeypatch.setitem(sys.modules, "scripts.compute_fiber_coherence", stand_in)
    test_preview_ct_lifetime_follows_last_consumer(
        tmp_path, monkeypatch, "single", True
    )


# --- review of #638: without reuse_values, gradients and integer planes still get plain division ---
@pytest.mark.parametrize("mode", ["backward", "forward"])
def test_shard_normalization_keeps_gradients_without_reusing_values(mode):
    """#638 keeps gradient-bearing planes off the reused denominator, whose out= division autograd refuses. The
    gradient tests above pass reuse_values=True, so these run the default call, where that check alone decides."""
    values = torch.tensor([[0.2, 0.75, 0.4, 0.5]])
    weights = torch.tensor([[0.3, 0.0, 1.5, -0.5]])
    if mode == "backward":
        values.requires_grad_()
        weights.requires_grad_()
        expected = values / torch.where(weights > 0, weights, weights.new_ones(()))
        actual = inference_helpers.normalize_blend(values, weights, complete=False)
        torch.testing.assert_close(actual, expected, rtol=0, atol=0)
        torch.testing.assert_close(
            torch.autograd.grad(actual.sum(), (values, weights)),
            torch.autograd.grad(expected.sum(), (values, weights)),
            rtol=0,
            atol=0,
        )
        return
    forward_ad = torch.autograd.forward_ad
    with forward_ad.dual_level():
        values = forward_ad.make_dual(values, torch.ones_like(values))
        weights = forward_ad.make_dual(weights, torch.ones_like(weights))
        expected = values / torch.where(weights > 0, weights, weights.new_ones(()))
        actual = inference_helpers.normalize_blend(values, weights, complete=False)
        torch.testing.assert_close(
            forward_ad.unpack_dual(actual),
            forward_ad.unpack_dual(expected),
            rtol=0,
            atol=0,
        )


@pytest.mark.parametrize("reuse_values", [False, True])
def test_integer_shard_planes_divide_as_plain_division(reuse_values):
    """Reuse writes the quotient into a plane of the operands' dtype, so only float32 planes take it. Integer
    planes of one dtype would otherwise raise, since an integer plane cannot hold the float quotient."""
    values = torch.tensor([[3, 4], [5, 6]])
    weights = torch.tensor([[2, 0], [4, -1]])
    before = (values.clone(), weights.clone())
    expected = values / torch.where(weights > 0, weights, weights.new_ones(()))
    actual = inference_helpers.normalize_blend(
        values, weights, complete=False, reuse_values=reuse_values
    )
    assert actual.dtype == expected.dtype == torch.float32
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    torch.testing.assert_close((values, weights), before, rtol=0, atol=0)


# --- review of #651: each mirror pass's probabilities are gone by the next forward, before alignment as well ---
@pytest.mark.parametrize("include_fiber", [True, False])
def test_mirror_pass_releases_unaligned_probabilities_before_next_forward(
    monkeypatch, include_fiber
):
    """#651's test follows the aligned probabilities, the flips' outputs. A view's sigmoid output is needed only until
    it is flipped. Kept under another name, it would hold another plane of storage through the next forward, which
    that test does not see. The first view's outputs become the sums and stay."""
    sigmoid = torch.sigmoid
    probabilities = []
    per_view = 2 if include_fiber else 1

    def observe_sigmoid(logits):
        probability = sigmoid(logits)
        probabilities.append(ref(probability.untyped_storage()))
        return probability

    def model(batch, *, return_fiber):
        assert all(storage() is None for storage in probabilities[per_view:])
        return batch.mean(dim=2), batch.square()

    batch = torch.arange(24, dtype=torch.float32).reshape(1, 1, 2, 3, 4) / 12
    monkeypatch.setattr(torch, "sigmoid", observe_sigmoid)
    with torch.no_grad():
        ink, fiber = multitask_probabilities(model, batch, include_fiber=include_fiber)

    assert len(probabilities) == 4 * per_view
    assert all(storage() is None for storage in probabilities[per_view:])
    assert ink.untyped_storage() is probabilities[0]()
    torch.testing.assert_close(ink, batch.mean(dim=2).sigmoid()[:, 0], rtol=0, atol=0)
    assert (fiber is not None) is include_fiber


# --- review of #653: the unmirrored view and then the mirrors, in the order the recipe records ---
@pytest.mark.parametrize("grad", [False, True])
def test_mirrored_views_run_and_add_in_the_order_the_recipe_records(grad):
    """#653 keeps the unmirrored view first and the three mirrors "in their original order", which the recipe
    publishes as tta_mirrors. Float32 addition is not associative, so another order can change the last bit of a
    plane, and the recipe would name an order the maps were not made in. Swapping x and y here changes one fiber
    pixel of twelve."""
    recipe = multitask_inference_recipe(False, False)["tta_mirrors"]
    flips = {"none": (), "x": (-1,), "y": (-2,), "xy": (-2, -1)}
    batch = torch.arange(24, dtype=torch.float32).reshape(1, 1, 2, 3, 4) / 7

    def generator(seed):
        return torch.Generator().manual_seed(seed)

    logits = {
        name: (
            4 * torch.randn(1, 1, 3, 4, generator=generator(k)),
            4 * torch.randn(1, 1, 2, 3, 4, generator=generator(10 + k)),
        )
        for k, name in enumerate(flips)
    }
    seen = []

    def model(values, *, return_fiber):
        name = next(n for n, d in flips.items() if torch.equal(values, batch.flip(d)))
        seen.append(name)
        return logits[name]

    ink_sum = fiber_sum = None
    for name in recipe:
        ink, fiber = logits[name]
        ink = torch.sigmoid(ink).flip(flips[name])
        fiber = torch.sigmoid(fiber.mean(dim=2)).flip(flips[name])
        ink_sum = ink if ink_sum is None else ink_sum + ink
        fiber_sum = fiber if fiber_sum is None else fiber_sum + fiber
    with torch.set_grad_enabled(grad):
        ink, fiber = multitask_probabilities(model, batch)

    assert seen == recipe == ["none", "x", "y", "xy"]
    torch.testing.assert_close(ink, ink_sum[:, 0] / 4, rtol=0, atol=0)
    torch.testing.assert_close(fiber, fiber_sum[:, 0] / 4, rtol=0, atol=0)


# --- review of #655: an ink-only run refuses every malformed fiber output, not only a nonfinite one ---
@pytest.mark.parametrize(
    "malformed,message",
    [
        pytest.param(lambda fiber: fiber.int(), "floating", id="int_fiber"),
        pytest.param(lambda fiber: fiber.exp() / 0, "finite", id="inf"),
        pytest.param(lambda fiber: fiber[:, :, 0], "dimensions", id="no_z"),
        pytest.param(lambda fiber: fiber[:, :, None], "dimensions", id="6d"),
        pytest.param(lambda fiber: fiber[:1], "dimensions", id="fiber_batch"),
        pytest.param(
            lambda fiber: fiber.repeat(1, 2, 1, 1, 1), "dimensions", id="channels"
        ),
        pytest.param(lambda fiber: fiber[:, :, :0], "dimensions", id="z0"),
        pytest.param(lambda fiber: fiber[..., 1:], "dimensions", id="width"),
    ],
)
@pytest.mark.parametrize("disable_tta", [True, False])
def test_ink_only_inference_still_refuses_malformed_fiber_logits(
    malformed, message, disable_tta
):
    """#655 skips fiber's probability when a run publishes no fiber, and its audit entry says the forward and its
    validation still check both logits. Its test gives NaN fiber logits only. A fiber head of the wrong shape or dtype
    means the checkpoint is not the model the run takes it for, whether or not fiber is exported."""
    batch = torch.zeros((2, 1, 3, 4, 5))
    calls = []

    def model(values, *, return_fiber):
        calls.append(values)
        return values.mean(dim=2), malformed(values.clone())

    with pytest.raises(ValueError, match=f"model output .*{message}"):
        multitask_probabilities(
            model, batch, disable_tta=disable_tta, include_fiber=False
        )
    assert len(calls) == 1


# --- review of #657: with gradients on, the mirror sums stay out of place, so they can be backpropagated ---
@pytest.mark.parametrize("include_fiber", [True, False])
def test_mirrored_probabilities_backpropagate_when_gradients_are_enabled(include_fiber):
    """#657 adds each mirror into the first view's sigmoid output only with gradients off. Sigmoid's backward reads
    that output, so with gradients on, adding into it would make backpropagation fail. Its tests run with gradients
    off, or with inputs that need none."""
    generator = torch.Generator().manual_seed(657)
    batch = torch.rand((2, 1, 3, 4, 5), generator=generator).requires_grad_()
    scale = torch.tensor(1.5, requires_grad=True)
    ink_weight = torch.rand((2, 4, 5), generator=generator)
    fiber_weight = torch.rand((2, 4, 5), generator=generator)

    def model(values, *, return_fiber):
        assert return_fiber
        return values.mean(dim=2) * scale, values.square() * scale - 0.5

    def view(dims):
        values = batch.flip(dims) if dims else batch
        ink, fiber = model(values, return_fiber=True)
        ink, fiber = torch.sigmoid(ink), torch.sigmoid(fiber.mean(dim=2))
        return (ink.flip(dims), fiber.flip(dims)) if dims else (ink, fiber)

    views = [view(dims) for dims in ((), (-1,), (-2,), (-2, -1))]
    expected_ink = (views[0][0] + views[1][0] + views[2][0] + views[3][0])[:, 0] / 4
    expected_fiber = (views[0][1] + views[1][1] + views[2][1] + views[3][1])[:, 0] / 4
    expected_loss = (expected_ink * ink_weight).sum()
    if include_fiber:
        expected_loss = expected_loss + (expected_fiber * fiber_weight).sum()

    assert torch.is_grad_enabled()
    ink, fiber = multitask_probabilities(model, batch, include_fiber=include_fiber)
    loss = (ink * ink_weight).sum()
    if include_fiber:
        loss = loss + (fiber * fiber_weight).sum()
    else:
        assert fiber is None

    torch.testing.assert_close(ink, expected_ink, rtol=0, atol=0)
    if include_fiber:
        torch.testing.assert_close(fiber, expected_fiber, rtol=0, atol=0)
    for actual, expected in zip(
        torch.autograd.grad(loss, (batch, scale)),
        torch.autograd.grad(expected_loss, (batch, scale)),
        strict=True,
    ):
        torch.testing.assert_close(actual, expected, rtol=0, atol=0)


# --- review of #660: a complete plane divided in place gives the plain quotient in its own dtype and layout ---


@pytest.mark.parametrize(
    "dtype", [torch.float16, torch.bfloat16, torch.float32, torch.float64]
)
def test_complete_blend_divides_in_place_exactly_in_each_floating_dtype(dtype):
    """The production and regional commands keep float32 planes, but the shared normalizer accepts any floating plane
    whose dtype matches its weights. In place, each must divide by the weights as they are, not by a rounded copy, and
    a transposed plane keeps its own layout."""
    generator = torch.Generator().manual_seed(660)
    values = (torch.rand((8, 4), generator=generator) * 3).to(dtype).T
    weights = (torch.rand((8, 4), generator=generator) + 0.1).to(dtype).T
    weights[0, 0] = 0.1
    original_weights = weights.clone()
    expected = values.clone() / weights
    storage = values.untyped_storage().data_ptr()
    stride = values.stride()

    actual = inference_helpers.normalize_blend(values, weights, reuse_values=True)

    assert actual is values
    assert actual.untyped_storage().data_ptr() == storage
    assert actual.stride() == stride
    assert actual.dtype == dtype
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    torch.testing.assert_close(weights, original_weights, rtol=0, atol=0)


# --- review of #663: shard scratch no larger than the plane, and each block's own slice of it ---


def _observe_shard_scratch(monkeypatch):
    """Record the out= tensor each shard comparison and selection writes, as it was passed."""
    gt, where = torch.gt, torch.where
    outs = {"gt": [], "where": []}

    def observe_gt(*args, **kwargs):
        if "out" in kwargs:
            outs["gt"].append(
                (kwargs["out"].numel(), kwargs["out"].untyped_storage().nbytes())
            )
        return gt(*args, **kwargs)

    def observe_where(*args, **kwargs):
        if "out" in kwargs:
            outs["where"].append(
                (kwargs["out"].numel(), kwargs["out"].untyped_storage().nbytes())
            )
        return where(*args, **kwargs)

    monkeypatch.setattr(torch, "gt", observe_gt)
    monkeypatch.setattr(torch, "where", observe_where)
    return outs


def test_small_shard_divides_in_place_with_scratch_no_larger_than_the_plane(
    monkeypatch,
):
    """A shard plane smaller than one block divides in place through a mask and a denominator of its own size, not
    through the 5 MiB a full block would take."""
    weights = torch.arange(15, dtype=torch.float32).reshape(3, 5).remainder_(7).sub_(3)
    values = torch.randn((3, 5), generator=torch.Generator().manual_seed(663))
    expected = values / torch.where(weights > 0, weights, weights.new_ones(()))
    original_weights = weights.clone()
    outs = _observe_shard_scratch(monkeypatch)

    actual = inference_helpers.normalize_blend(
        values, weights, complete=False, reuse_values=True
    )

    assert actual is values
    assert outs == {"gt": [(15, 15)], "where": [(15, 15 * 4)]}
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    torch.testing.assert_close(weights, original_weights, rtol=0, atol=0)


@pytest.mark.parametrize("reuse_values", [False, True])
def test_shard_blocks_write_only_their_own_slice_of_the_scratch(
    monkeypatch, recwarn, reuse_values
):
    """The last block of a plane that is not a whole number of blocks is shorter. Its comparison and selection must
    write a slice of that length, not the whole mask or denominator, which PyTorch would resize with a warning that it
    is deprecated."""
    weights = torch.arange(1025 * 1024, dtype=torch.float32).reshape(1025, 1024)
    weights.remainder_(7).sub_(3)
    values = torch.randn(weights.shape, generator=torch.Generator().manual_seed(663))
    expected = values / torch.where(weights > 0, weights, weights.new_ones(()))
    original_weights = weights.clone()
    outs = _observe_shard_scratch(monkeypatch)
    recwarn.clear()

    actual = inference_helpers.normalize_blend(
        values, weights, complete=False, reuse_values=reuse_values
    )

    assert [str(warning.message) for warning in recwarn] == []
    assert (actual is values) == reuse_values
    assert [numel for numel, _ in outs["gt"]] == [1024**2, 1024]
    assert [numel for numel, _ in outs["where"]] == [1024**2, 1024]
    mask_bytes = {nbytes for _, nbytes in outs["gt"]}
    denominator_bytes = {nbytes for _, nbytes in outs["where"]}
    assert mask_bytes == {1024**2}
    assert denominator_bytes == {4 * 1024**2 if reuse_values else values.nbytes}
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    torch.testing.assert_close(weights, original_weights, rtol=0, atol=0)
