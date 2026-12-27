"""Observed process/allocator scope and opt-in prediction metadata."""

import json
import sys
from types import SimpleNamespace
from weakref import ref

import numpy as np
import psutil
import pytest
import torch
from test_volume_inference_contracts import setup_prediction

from scripts import active_learning_sampler, uncertainty_artifacts
from scripts.inference import ensemble_predict as ensemble, predict as single
from vesuvius_autoresearch.core import regional_memory as memory
from vesuvius_autoresearch.core.villa_inference import GaussianBlender


@pytest.mark.parametrize(
    "platform,expected", [("linux", 7168), ("darwin", 7), ("win32", None)]
)
def test_lifetime_peak_rss_units_are_platform_specific(monkeypatch, platform, expected):
    monkeypatch.setattr(memory, "sys", SimpleNamespace(platform=platform))
    monkeypatch.setitem(
        sys.modules,
        "resource",
        SimpleNamespace(
            RUSAGE_SELF=0, getrusage=lambda _: SimpleNamespace(ru_maxrss=7)
        ),
    )
    assert memory.process_lifetime_peak_rss_bytes() == expected


def test_cpu_profile_does_not_probe_cuda_or_relabel_lifetime_peak(monkeypatch):
    def no_cuda(*args, **kwargs):
        pytest.fail("CPU profiling touched CUDA")

    for name in (
        "is_available",
        "current_device",
        "get_device_properties",
        "synchronize",
        "reset_peak_memory_stats",
        "memory_allocated",
    ):
        monkeypatch.setattr(torch.cuda, name, no_cuda)
    monkeypatch.setattr(
        psutil,
        "Process",
        lambda: SimpleNamespace(memory_info=lambda: SimpleNamespace(rss=100)),
    )
    monkeypatch.setattr(memory, "process_lifetime_peak_rss_bytes", lambda: 900)
    profiler = memory.RegionalMemoryProfile("cpu")
    initial = profiler.report()
    profiler.sample("models_loaded")
    record = profiler.report()
    assert len(initial["observations"]) == 1
    assert len(record["observations"]) == 2
    assert record["cpu_peak_scope"].startswith("process lifetime")
    assert not record["cuda_peak_counters_reset"]
    assert record["cuda_device"] is None
    assert not record["capacity_guaranteed"]
    for observation in record["observations"]:
        assert observation["process_rss_bytes"] == 100
        assert observation["process_lifetime_peak_rss_bytes"] == 900
        assert observation["cuda"] is None
    json.dumps(record, allow_nan=False)


def test_unavailable_lifetime_peak_is_null_not_a_sampled_peak(monkeypatch):
    monkeypatch.setattr(memory, "process_lifetime_peak_rss_bytes", lambda: None)
    record = memory.RegionalMemoryProfile("cpu").report()
    assert record["observations"][0]["process_rss_bytes"] > 0
    assert record["observations"][0]["process_lifetime_peak_rss_bytes"] is None


def test_cuda_allocator_peaks_use_one_reset_and_the_selected_device(monkeypatch):
    events = []
    monkeypatch.setattr(
        torch.cuda,
        "get_device_properties",
        lambda _: SimpleNamespace(name="mock-device", total_memory=24 * 1024**3),
    )
    live = {
        "allocated": 100,
        "reserved": 200,
        "peak_allocated": 100,
        "peak_reserved": 200,
    }
    for name in ("synchronize", "reset_peak_memory_stats"):
        monkeypatch.setattr(
            torch.cuda,
            name,
            lambda device, name=name: events.append((name, str(device))),
        )
    for name, key in [
        ("memory_allocated", "allocated"),
        ("memory_reserved", "reserved"),
        ("max_memory_allocated", "peak_allocated"),
        ("max_memory_reserved", "peak_reserved"),
    ]:

        def metric(device, name=name, key=key):
            events.append((name, str(device)))
            return live[key]

        monkeypatch.setattr(torch.cuda, name, metric)
    profiler = memory.RegionalMemoryProfile("cuda:1")
    live.update(allocated=40, reserved=80, peak_allocated=150, peak_reserved=300)
    profiler.sample("inference_complete")
    record = profiler.report()
    assert events[:3] == [
        ("synchronize", "cuda:1"),
        ("reset_peak_memory_stats", "cuda:1"),
        ("synchronize", "cuda:1"),
    ]
    assert sum(name == "reset_peak_memory_stats" for name, _ in events) == 1
    assert all(device == "cuda:1" for _, device in events)
    assert record["observations"][-1]["cuda"] == {
        "allocated_bytes": 40,
        "reserved_bytes": 80,
        "peak_allocated_bytes": 150,
        "peak_reserved_bytes": 300,
    }
    assert record["cuda_device"]["name"] == "mock-device"
    assert record["cuda_device"]["total_memory_bytes"] == 24 * 1024**3
    assert not record["total_device_peak_measured"]
    assert record["cuda_peak_counters_reset"]
    json.dumps(record, allow_nan=False)


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_profile_is_opt_in_and_preserves_predictions(tmp_path, monkeypatch, mode):
    configs = (
        [{"patch_size": 8, "num_layers": layers, "base_feat": 4} for layers in (2, 3)]
        if mode == "ensemble"
        else None
    )
    run, argv, models, _, _ = setup_prediction(
        tmp_path, monkeypatch, mode, configs=configs
    )
    argv.extend(["--artifact_stem", "region"])
    real = memory.RegionalMemoryProfile
    module = single if mode == "single" else ensemble
    monkeypatch.setattr(
        module,
        "RegionalMemoryProfile",
        lambda *a: pytest.fail("profiling enabled by default"),
    )
    run()
    sidecar = tmp_path / "out/region_meta.json"
    assert "memory_profile" not in json.loads(sidecar.read_text())
    arrays = {
        name: np.load(tmp_path / f"out/region_{name}.npy") for name in ("ink", "fiber")
    }
    monkeypatch.setattr(module, "RegionalMemoryProfile", real)
    argv.append("--profile_memory")
    models.clear()
    run()
    record = json.loads(sidecar.read_text())["memory_profile"]
    assert record["device"] == "cpu" and record["units"] == "bytes"
    assert [o["phase"] for o in record["observations"]] == [
        "before_models",
        "models_loaded",
        "inference_complete",
        "metadata_ready",
    ]
    assert len(models) == (2 if mode == "ensemble" else 1)
    for observation in record["observations"]:
        assert observation["process_rss_bytes"] > 0
        assert observation["elapsed_seconds"] >= 0
        assert observation["cuda"] is None
    for name, before in arrays.items():
        np.testing.assert_array_equal(
            np.load(tmp_path / f"out/region_{name}.npy"), before
        )


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("shard, gaussian", [(False, False), (True, True)])
def test_regional_releases_tile_buffers_before_next_read_and_blend(
    tmp_path, monkeypatch, mode, shard, gaussian
):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region"])
    if shard:
        argv.extend(["--num_parts", "2", "--part_id", "0"])
    if not gaussian:
        argv.append("--no-gaussian_blend")
    module = single if mode == "single" else ensemble
    read = module.read_model_block
    prepare = module.prepare_volume_input
    predict = module.multitask_probabilities
    window_owner = GaussianBlender if gaussian else module
    get_window = window_owner.get_weight_window
    normalize = module.normalize_blend
    tile_buffers = []
    window_buffers = []
    at_read = []
    at_forward = []
    at_blend = []

    def live_names(buffers):
        return [name for name, storage in buffers if storage() is not None]

    def remember(buffers, name, tensor):
        buffers.append((name, ref(tensor.untyped_storage())))
        return tensor

    def track_read(*args):
        at_read.append(live_names(tile_buffers))
        tile_buffers.clear()
        return remember(tile_buffers, "CT", read(*args))

    def track_input(*args):
        # Simulate a transfer with separate source and device storage.
        return remember(tile_buffers, "input", prepare(*args).clone())

    def track_prediction(*args, **kwargs):
        at_forward.append(live_names(tile_buffers))
        ink, fiber = predict(*args, **kwargs)
        remember(tile_buffers, "ink", ink)
        remember(tile_buffers, "fiber", fiber)
        return ink, fiber

    def track_window(*args):
        return remember(window_buffers, "window", get_window(*args))

    def track_normalization(*args, **kwargs):
        at_blend.append(live_names(tile_buffers + window_buffers))
        return normalize(*args, **kwargs)

    monkeypatch.setattr(module, "read_model_block", track_read)
    monkeypatch.setattr(module, "prepare_volume_input", track_input)
    monkeypatch.setattr(module, "multitask_probabilities", track_prediction)
    monkeypatch.setattr(window_owner, "get_weight_window", track_window)
    monkeypatch.setattr(module, "normalize_blend", track_normalization)
    run()

    assert len(at_read) > 1 and not any(at_read)
    assert at_forward == [["input"]] * len(at_read)
    assert len(window_buffers) == 1
    assert at_blend == [[], []]
    output = tmp_path / "out"
    stem = "region_part0of2" if shard else "region"
    if shard:
        weights = np.load(output / f"{stem}_weight.npy")
        expected = np.where(weights > 0, 0.5, 0.0)
    else:
        expected = np.full((11, 13), 0.5)
    for task in ("ink", "fiber"):
        np.testing.assert_array_equal(np.load(output / f"{stem}_{task}.npy"), expected)


@pytest.mark.parametrize("shard, gaussian", [(False, False), (True, True)])
def test_ensemble_blends_directly_from_its_tile_sum_buffers(
    tmp_path, monkeypatch, shard, gaussian
):
    configs = [{"patch_size": 8, "num_layers": 2, "base_feat": 4}] * 2
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "ensemble", configs)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    if shard:
        argv.extend(["--num_parts", "2", "--part_id", "0"])
    if not gaussian:
        argv.append("--no-gaussian_blend")

    zeros_like = torch.zeros_like
    add = torch.Tensor.__iadd__
    tile_sums = []
    blend_inputs = []

    def track_sum(tensor, *args, **kwargs):
        result = zeros_like(tensor, *args, **kwargs)
        if result.shape == (8, 8):
            tile_sums.append(ref(result))
        return result

    def track_add(target, values):
        # Only the three strided regional accumulator views receive tile blends.
        if target.shape == (8, 8) and target.stride() == (13, 1):
            blend_inputs.append(any(source() is values for source in tile_sums))
        return add(target, values)

    monkeypatch.setattr(torch, "zeros_like", track_sum)
    monkeypatch.setattr(torch.Tensor, "__iadd__", track_add)
    run()

    tile_count = len(tile_sums) // 2
    assert tile_count > 1
    assert blend_inputs == [True, True, False] * tile_count
    output = tmp_path / "out"
    stem = "region_part0of2" if shard else "region"
    if shard:
        weights = np.load(output / f"{stem}_weight.npy")
        expected = np.where(weights > 0, 0.5, 0.0)
    else:
        expected = np.full((11, 13), 0.5)
    for task in ("ink", "fiber"):
        np.testing.assert_array_equal(np.load(output / f"{stem}_{task}.npy"), expected)


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_regional_releases_the_tile_input_before_blending_the_tile(
    tmp_path, monkeypatch, mode
):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region"])
    module = single if mode == "single" else ensemble
    prepare = module.prepare_volume_input
    add = torch.Tensor.__iadd__
    inputs = []
    at_blend = []

    def track_input(*args):
        # Simulate a transfer with separate source and device storage.
        result = prepare(*args).clone()
        inputs.append(ref(result.untyped_storage()))
        return result

    def track_add(target, values):
        # Only the three strided regional accumulator views receive tile blends.
        if target.shape == (8, 8) and target.stride() == (13, 1):
            at_blend.append(any(storage() is not None for storage in inputs))
        return add(target, values)

    monkeypatch.setattr(module, "prepare_volume_input", track_input)
    monkeypatch.setattr(torch.Tensor, "__iadd__", track_add)
    run()

    # Ink, fiber and weight are blended per tile, each after the tile's input is gone.
    assert len(inputs) > 1
    assert at_blend == [False] * 3 * len(inputs)


@pytest.mark.parametrize("shard, gaussian", [(False, False), (True, True)])
def test_ensemble_releases_tile_sums_before_next_read_and_blend(
    tmp_path, monkeypatch, shard, gaussian
):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "ensemble")
    argv.extend(["--artifact_stem", "region"])
    if shard:
        argv.extend(["--num_parts", "2", "--part_id", "0"])
    if not gaussian:
        argv.append("--no-gaussian_blend")
    zeros_like = torch.zeros_like
    read = ensemble.read_model_block
    normalize = ensemble.normalize_blend
    tile_sums = []
    at_read = []
    at_blend = []

    def live_sums():
        return sum(storage() is not None for storage in tile_sums)

    def track_sum(tensor, *args, **kwargs):
        result = zeros_like(tensor, *args, **kwargs)
        if result.shape == (8, 8):
            tile_sums.append(ref(result.untyped_storage()))
        return result

    def track_read(*args):
        at_read.append(live_sums())
        return read(*args)

    def track_normalization(*args, **kwargs):
        at_blend.append(live_sums())
        return normalize(*args, **kwargs)

    monkeypatch.setattr(torch, "zeros_like", track_sum)
    monkeypatch.setattr(ensemble, "read_model_block", track_read)
    monkeypatch.setattr(ensemble, "normalize_blend", track_normalization)
    run()

    # Each tile's ink and fiber sums are gone before the next read and the blend.
    assert len(at_read) > 1 and len(tile_sums) == 2 * len(at_read)
    assert at_read == [0] * len(at_read)
    assert at_blend == [0, 0]


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("shard", [False, True])
def test_regional_releases_host_export_arrays_before_metadata(
    tmp_path, monkeypatch, mode, shard
):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    if shard:
        argv.extend(["--num_parts", "2", "--part_id", "0"])
    module = single if mode == "single" else ensemble
    stage_outputs = module.stage_regional_outputs
    stage_metadata = module.stage_prediction_metadata
    planes = {}
    at_metadata = []

    def track_outputs(artifacts, outputs, preview_files, *, blend_weights, **kwargs):
        planes.update({kind: ref(array) for kind, (array, _) in outputs.items()})
        if blend_weights is not None:
            planes["weights"] = ref(blend_weights)
        return stage_outputs(
            artifacts, outputs, preview_files, blend_weights=blend_weights, **kwargs
        )

    def track_metadata(*args, **kwargs):
        at_metadata.append(
            [kind for kind, plane in planes.items() if plane() is not None]
        )
        return stage_metadata(*args, **kwargs)

    monkeypatch.setattr(module, "stage_regional_outputs", track_outputs)
    monkeypatch.setattr(module, "stage_prediction_metadata", track_metadata)
    run()

    assert set(planes) == ({"ink", "fiber", "weights"} if shard else {"ink", "fiber"})
    assert at_metadata == [[]]
    output = tmp_path / "out"
    stem = "region_part0of2" if shard else "region"
    record = json.loads((output / f"{stem}_meta.json").read_text())
    for task in ("ink", "fiber"):
        plane = np.load(output / f"{stem}_{task}.npy")
        assert record[f"{task}_stats"] == {
            "mean": float(plane.mean()),
            "std": float(plane.std()),
            "max": float(plane.max()),
        }


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_regional_records_each_planes_own_statistics(tmp_path, monkeypatch, mode):
    # The fixture's heads are equal; shifting the fiber logits tells the two records apart.
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    module = single if mode == "single" else ensemble
    factory = "build_prediction_model" if mode == "single" else "build_inference_model"
    build = getattr(module, factory)

    def distinct_heads(*args, **kwargs):
        model = build(*args, **kwargs)
        forward = model.forward

        def shifted(x, **options):
            ink, fiber, *rest = forward(x, **options)
            return (ink, fiber + 1.0, *rest)

        monkeypatch.setattr(model, "forward", shifted)
        return model

    monkeypatch.setattr(module, factory, distinct_heads)
    run()

    output = tmp_path / "out"
    record = json.loads((output / "region_meta.json").read_text())
    planes = {task: np.load(output / f"region_{task}.npy") for task in ("ink", "fiber")}
    assert planes["fiber"].mean() > planes["ink"].mean()
    for task, plane in planes.items():
        assert record[f"{task}_stats"] == {
            "mean": float(plane.mean()),
            "std": float(plane.std()),
            "max": float(plane.max()),
        }


@pytest.mark.parametrize("mode", ["single", "ensemble"])
@pytest.mark.parametrize("shard", [False, True])
def test_regional_blend_buffer_lifetime_before_preview(
    tmp_path, monkeypatch, mode, shard
):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region", "--profile_memory"])
    if shard:
        argv.extend(["--num_parts", "2", "--part_id", "0"])
    module = single if mode == "single" else ensemble
    normalize = module.normalize_blend
    sample = memory.RegionalMemoryProfile.sample
    raw_probability_storage = []
    raw_weights = None
    weight_storage = None
    expected_weights = None
    observations = []
    reused = []

    def observe_blend(values, weights, complete, **kwargs):
        nonlocal raw_weights, weight_storage, expected_weights
        raw_probability_storage.append(ref(values.untyped_storage()))
        if raw_weights is None:
            raw_weights = ref(weights)
            weight_storage = ref(weights.untyped_storage())
            if shard:
                expected_weights = weights.numpy().copy()
        normalized = normalize(values, weights, complete, **kwargs)
        reused.append(normalized is values)
        return normalized

    def observe_phase(self, phase):
        if phase == "inference_complete":
            assert raw_weights is not None and weight_storage is not None
            observations.append(
                (
                    raw_weights() is None,
                    weight_storage() is None,
                    [storage() is None for storage in raw_probability_storage],
                )
            )
        sample(self, phase)

    monkeypatch.setattr(module, "normalize_blend", observe_blend)
    monkeypatch.setattr(memory.RegionalMemoryProfile, "sample", observe_phase)
    run()

    assert reused == [True, True]
    assert observations == [(True, not shard, [False, False])]
    output = tmp_path / "out"
    stem = "region_part0of2" if shard else "region"
    weight_file = output / f"{stem}_weight.npy"
    if shard:
        np.testing.assert_array_equal(
            np.load(weight_file), expected_weights, strict=True
        )
        expected = np.where(expected_weights > 0, 0.5, 0.0)
    else:
        assert not weight_file.exists()
        expected = np.full((11, 13), 0.5)
    for task in ("ink", "fiber"):
        np.testing.assert_array_equal(np.load(output / f"{stem}_{task}.npy"), expected)


@pytest.mark.parametrize(
    "mask_mode,mask_status",
    [("skip", "SKIPPED"), ("score", "EXPORTED"), ("shard", "INCOMPLETE")],
)
def test_single_releases_normalized_tensors_after_last_device_use(
    tmp_path, monkeypatch, mask_mode, mask_status
):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv.extend(["--artifact_stem", "region", "--profile_memory"])
    if mask_mode != "skip":
        argv.remove("--skip_active_learning")
    if mask_mode == "shard":
        argv.extend(["--num_parts", "2", "--part_id", "0"])

    normalize = single.normalize_blend
    sample = memory.RegionalMemoryProfile.sample
    original_cpu = torch.Tensor.cpu
    score = active_learning_sampler.identify_uncertain_patches
    stage_mask = single.stage_mask
    validate_mask_destination = uncertainty_artifacts.validate_destination
    normalized = []
    normalized_storage = []
    copied_to_host = []
    mask_storage = []
    staged_masks = []
    host_masks = []
    mask_at_validation = []
    observations = {}

    def capture_normalized(*args, **kwargs):
        plane = normalize(*args, **kwargs)
        normalized.append(ref(plane))
        normalized_storage.append(ref(plane.untyped_storage()))
        return plane

    def copy_to_host(tensor, *args, **kwargs):
        result = original_cpu(tensor, *args, **kwargs)
        if any(plane() is tensor for plane in normalized):
            # A CUDA-to-CPU transfer owns distinct storage.
            copied_to_host.append(tensor.shape)
            return result.clone()
        if mask_storage and mask_storage[0]() is tensor.untyped_storage():
            return result.clone()
        return result

    def observe_phase(self, phase):
        if phase in ("inference_complete", "metadata_ready"):
            observations[phase] = [
                storage() is not None for storage in normalized_storage
            ]
        if phase == "metadata_ready":
            assert all(mask() is None for mask in host_masks)
        sample(self, phase)

    def observe_score(plane, **kwargs):
        assert plane is normalized[0]()
        observations["score"] = [
            storage() is not None for storage in normalized_storage
        ]
        mask = score(plane, **kwargs)
        mask_storage.append(ref(mask.untyped_storage()))
        return mask

    def observe_mask_stage(mask, *args, **kwargs):
        staged_masks.append((mask_storage[0]() is not None, mask.dtype))
        host_masks.append(ref(mask))
        return stage_mask(mask, *args, **kwargs)

    def observe_mask_destination(*args, **kwargs):
        mask_at_validation.append(host_masks[0]() is not None)
        return validate_mask_destination(*args, **kwargs)

    monkeypatch.setattr(single, "normalize_blend", capture_normalized)
    monkeypatch.setattr(torch.Tensor, "cpu", copy_to_host)
    monkeypatch.setattr(memory.RegionalMemoryProfile, "sample", observe_phase)
    monkeypatch.setattr(
        active_learning_sampler, "identify_uncertain_patches", observe_score
    )
    monkeypatch.setattr(single, "stage_mask", observe_mask_stage)
    monkeypatch.setattr(
        uncertainty_artifacts, "validate_destination", observe_mask_destination
    )
    run()

    assert copied_to_host == [(11, 13)] * 2
    assert staged_masks == ([(False, np.dtype(bool))] if mask_mode == "score" else [])
    assert mask_at_validation == ([False, False] if mask_mode == "score" else [])
    expected = {
        "inference_complete": [mask_mode == "score", False],
        "metadata_ready": [False, False],
    }
    if mask_mode == "score":
        expected["score"] = [True, False]
    assert observations == expected

    output = tmp_path / "out"
    stem = "region_part0of2" if mask_mode == "shard" else "region"
    metadata = json.loads((output / f"{stem}_meta.json").read_text())
    assert metadata["uncertainty_export"]["status"] == mask_status
    if mask_mode == "shard":
        weights = np.load(output / f"{stem}_weight.npy")
        expected_plane = np.where(weights > 0, 0.5, 0.0)
    else:
        expected_plane = np.full((11, 13), 0.5)
    for task in ("ink", "fiber"):
        np.testing.assert_array_equal(
            np.load(output / f"{stem}_{task}.npy"), expected_plane
        )


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_profile_does_not_bypass_accumulator_preflight(tmp_path, monkeypatch, mode):
    run, argv, models, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--profile_memory", "--max_accumulator_bytes", "1"])
    monkeypatch.setattr(
        single if mode == "single" else ensemble,
        "RegionalMemoryProfile",
        lambda *a: pytest.fail("over-budget run initialized profiler"),
    )
    with pytest.raises(ValueError, match="max_accumulator_bytes"):
        run()
    assert not models and not (tmp_path / "out").exists()


def test_profile_includes_successful_optional_exports_and_coherence(
    tmp_path, monkeypatch
):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv.remove("--skip_active_learning")
    argv.extend(
        ["--profile_memory", "--compute_coherence", "--artifact_stem", "region"]
    )
    run()
    record = json.loads((tmp_path / "out/region_meta.json").read_text())
    assert record["uncertainty_export"]["status"] == "EXPORTED"
    assert record["fiber_coherence"] == 0
    phases = record["memory_profile"]["observations"]
    assert [o["phase"] for o in phases][-2:] == ["metadata_ready", "metadata_ready"]
    assert (
        len(phases) == 5
        and phases[-1]["elapsed_seconds"] >= phases[-2]["elapsed_seconds"]
    )


@pytest.mark.parametrize("mode", ["single", "ensemble"])
def test_failed_measurement_preserves_the_previous_run(tmp_path, monkeypatch, mode):
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, mode)
    argv.extend(["--artifact_stem", "region"])
    run()
    directory = tmp_path / "out"

    def snapshot():
        return {
            path.relative_to(directory): path.read_bytes()
            for path in directory.rglob("*")
            if path.is_file()
        }

    before = snapshot()
    argv.append("--profile_memory")
    sample = memory.RegionalMemoryProfile.sample

    def fail_at_metadata(self, phase):
        if phase == "metadata_ready":
            raise OSError("measurement unavailable")
        sample(self, phase)

    monkeypatch.setattr(memory.RegionalMemoryProfile, "sample", fail_at_metadata)
    with pytest.raises(OSError, match="measurement unavailable"):
        run()
    assert snapshot() == before
    assert not list(directory.glob(".*-*"))


# Added by the design review of 2026-11-17: the device a bare "cuda" names, the phase names, the clock and the
# report's own fields.


def _fake_cuda(monkeypatch, current=1):
    """A fake CUDA backend that records the device of every call."""
    asked = []
    monkeypatch.setattr(torch.cuda, "current_device", lambda: current)

    def properties(device):
        asked.append(("get_device_properties", str(device)))
        return SimpleNamespace(name="mock-device", total_memory=24 * 1024**3)

    monkeypatch.setattr(torch.cuda, "get_device_properties", properties)
    for name in (
        "synchronize",
        "reset_peak_memory_stats",
        "memory_allocated",
        "memory_reserved",
        "max_memory_allocated",
        "max_memory_reserved",
    ):

        def call(device, name=name):
            asked.append((name, str(device)))
            return 0

        monkeypatch.setattr(torch.cuda, name, call)
    return asked


def test_a_bare_cuda_device_is_the_current_one_throughout(monkeypatch):
    asked = _fake_cuda(monkeypatch, current=1)
    profiler = memory.RegionalMemoryProfile("cuda")
    profiler.sample("models_loaded")
    record = profiler.report()
    assert record["device"] == "cuda:1"
    assert asked[0] == ("get_device_properties", "cuda:1")
    assert {device for _, device in asked} == {"cuda:1"}
    assert record["cuda_synchronized_at_observations"] is True


def test_the_cpu_report_names_its_device_and_claims_no_cuda_synchronisation():
    record = memory.RegionalMemoryProfile("cpu").report()
    assert record["schema_version"] == 1 and record["device"] == "cpu"
    assert record["cuda_synchronized_at_observations"] is False


@pytest.mark.parametrize("phase", ["", None, 3])
def test_a_phase_must_be_a_nonempty_string(phase):
    profiler = memory.RegionalMemoryProfile("cpu")
    with pytest.raises(ValueError, match="nonempty string"):
        profiler.sample(phase)
    assert len(profiler.report()["observations"]) == 1


def test_elapsed_time_counts_from_the_start_of_profiling(monkeypatch):
    clock = iter([100.0, 100.25, 103.5])
    monkeypatch.setattr(memory.time, "perf_counter", lambda: next(clock))
    profiler = memory.RegionalMemoryProfile("cpu")
    profiler.sample("inference_complete")
    elapsed = [o["elapsed_seconds"] for o in profiler.report()["observations"]]
    assert elapsed == [0.25, 3.5]


# --- review of #604: the ensemble releases each normalized plane once it is copied to the host ---
@pytest.mark.parametrize("shard", [False, True])
def test_ensemble_releases_normalized_planes_once_copied_to_the_host(
    tmp_path, monkeypatch, shard
):
    """#604 releases the ensemble's ink and fiber planes once each is normalized and copied to the host. On CPU the
    host array is a view of the reused plane, so the release frees no storage there, and the lifetime test above
    cannot see a plane that is kept. Here each host copy owns its storage, as a CUDA-to-CPU transfer does, so a plane
    kept past its copy is still resident at `inference_complete`."""
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "ensemble")
    argv.extend(["--artifact_stem", "region", "--profile_memory"])
    if shard:
        argv.extend(["--num_parts", "2", "--part_id", "0"])
    normalize = ensemble.normalize_blend
    sample = memory.RegionalMemoryProfile.sample
    original_cpu = torch.Tensor.cpu
    normalized = []
    normalized_storage = []
    copied_to_host = []
    observations = {}

    def capture_normalized(*args, **kwargs):
        plane = normalize(*args, **kwargs)
        normalized.append(ref(plane))
        normalized_storage.append(ref(plane.untyped_storage()))
        return plane

    def copy_to_host(tensor, *args, **kwargs):
        result = original_cpu(tensor, *args, **kwargs)
        if any(plane() is tensor for plane in normalized):
            # A CUDA-to-CPU transfer owns distinct storage.
            copied_to_host.append(tensor.shape)
            return result.clone()
        return result

    def observe_phase(self, phase):
        if phase in ("inference_complete", "metadata_ready"):
            observations[phase] = [
                storage() is not None for storage in normalized_storage
            ]
        sample(self, phase)

    monkeypatch.setattr(ensemble, "normalize_blend", capture_normalized)
    monkeypatch.setattr(torch.Tensor, "cpu", copy_to_host)
    monkeypatch.setattr(memory.RegionalMemoryProfile, "sample", observe_phase)
    run()

    assert copied_to_host == [(11, 13)] * 2
    assert observations == {
        "inference_complete": [False, False],
        "metadata_ready": [False, False],
    }
    output = tmp_path / "out"
    stem = "region_part0of2" if shard else "region"
    weight_file = output / f"{stem}_weight.npy"
    if shard:
        covered = np.load(weight_file) > 0
        assert covered.any() and not covered.all()
        expected = np.where(covered, 0.5, 0.0)
    else:
        assert not weight_file.exists()
        expected = np.full((11, 13), 0.5)
    for task in ("ink", "fiber"):
        np.testing.assert_array_equal(np.load(output / f"{stem}_{task}.npy"), expected)


# --- review of #611: the ink tensor is gone at the mask's host copy, and after a failed scorer import ---
@pytest.mark.parametrize("scorer", ["available", "unavailable"])
def test_single_drops_the_ink_tensor_before_the_mask_copy_or_after_a_failed_import(
    tmp_path, monkeypatch, scorer
):
    """#611 keeps the normalized ink tensor only for requested uncertainty scoring, and drops it as soon as scoring
    ends or the scorer cannot be imported. Its test observes the tensor at scoring and when metadata is ready, so a
    tensor kept through the mask's host copy and Zarr staging, or after a failed import, passed it. Host copies of
    the normalized planes get their own storage here, as a CUDA transfer would give them."""
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv.remove("--skip_active_learning")
    argv.extend(["--artifact_stem", "region"])
    normalize = single.normalize_blend
    original_cpu = torch.Tensor.cpu
    score = active_learning_sampler.identify_uncertain_patches
    stage_metadata = single.stage_prediction_metadata
    planes = []
    mask_pointers = []
    ink_alive = {}

    def capture_normalized(*args, **kwargs):
        plane = normalize(*args, **kwargs)
        planes.append((ref(plane), ref(plane.untyped_storage())))
        return plane

    def copy_to_host(tensor, *args, **kwargs):
        result = original_cpu(tensor, *args, **kwargs)
        if any(plane() is tensor for plane, _ in planes):
            return result.clone()
        if mask_pointers and tensor.data_ptr() == mask_pointers[0]:
            ink_alive["mask copy"] = planes[0][1]() is not None
        return result

    def capture_mask(*args, **kwargs):
        mask = score(*args, **kwargs)
        mask_pointers.append(mask.data_ptr())
        return mask

    def observe_metadata(*args, **kwargs):
        ink_alive.setdefault("metadata", planes[0][1]() is not None)
        return stage_metadata(*args, **kwargs)

    monkeypatch.setattr(single, "normalize_blend", capture_normalized)
    monkeypatch.setattr(torch.Tensor, "cpu", copy_to_host)
    monkeypatch.setattr(
        active_learning_sampler, "identify_uncertain_patches", capture_mask
    )
    monkeypatch.setattr(single, "stage_prediction_metadata", observe_metadata)
    if scorer == "unavailable":
        monkeypatch.setitem(sys.modules, "scripts.active_learning_sampler", None)
    run()

    expected = {"metadata": False}
    if scorer == "available":
        expected["mask copy"] = False
    assert ink_alive == expected
    metadata = json.loads((tmp_path / "out" / "region_meta.json").read_text())
    status = "EXPORTED" if scorer == "available" else "UNAVAILABLE"
    assert metadata["uncertainty_export"]["status"] == status


# --- review of #634: each tile's mean is taken before its window, as before the reuse ---
@pytest.mark.parametrize("gaussian", [False, True])
def test_ensemble_of_three_takes_each_tile_mean_before_its_window(
    tmp_path, monkeypatch, gaussian
):
    """With two members, halving is exact, so the order of the mean and the window cannot show. With three, the
    windowed sum divided by three misses half the window by a unit in the last place on some cells."""
    configs = [{"patch_size": 8, "num_layers": 2, "base_feat": 4}] * 3
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "ensemble", configs)
    argv.extend(["--artifact_stem", "region", "--disable_tta"])
    if not gaussian:
        argv.append("--no-gaussian_blend")
    run()

    output = tmp_path / "out"
    for task in ("ink", "fiber"):
        np.testing.assert_array_equal(
            np.load(output / f"region_{task}.npy"), np.full((11, 13), 0.5)
        )


# --- review of #647: the host copy's storage, not only its array, is released before staging ---
def test_single_releases_host_mask_storage_before_the_mask_destination_is_validated(
    tmp_path, monkeypatch
):
    """#647's test follows the host array object. A host tensor the caller kept would let that object go but hold
    its storage, which for the 4096 x 4096 mask the audit measured is 16 MiB."""
    run, argv, _, _, _ = setup_prediction(tmp_path, monkeypatch, "single")
    argv.extend(["--artifact_stem", "region"])
    argv.remove("--skip_active_learning")

    original_cpu = torch.Tensor.cpu
    score = active_learning_sampler.identify_uncertain_patches
    validate = uncertainty_artifacts.validate_destination
    device_mask = []
    host_storage = []
    live_at_validation = []

    def observe_score(plane, **kwargs):
        mask = score(plane, **kwargs)
        device_mask.append(ref(mask.untyped_storage()))
        return mask

    def copy_to_host(tensor, *args, **kwargs):
        result = original_cpu(tensor, *args, **kwargs)
        if device_mask and device_mask[0]() is tensor.untyped_storage():
            # A CUDA-to-CPU transfer owns distinct storage.
            result = result.clone()
            host_storage.append(ref(result.untyped_storage()))
        return result

    def observe_destination(*args, **kwargs):
        live_at_validation.append(host_storage[0]() is not None)
        return validate(*args, **kwargs)

    monkeypatch.setattr(
        active_learning_sampler, "identify_uncertain_patches", observe_score
    )
    monkeypatch.setattr(torch.Tensor, "cpu", copy_to_host)
    monkeypatch.setattr(
        uncertainty_artifacts, "validate_destination", observe_destination
    )
    run()

    assert len(host_storage) == 1
    assert live_at_validation == [False, False]
    metadata = json.loads((tmp_path / "out" / "region_meta.json").read_text())
    assert metadata["uncertainty_export"]["status"] == "EXPORTED"
