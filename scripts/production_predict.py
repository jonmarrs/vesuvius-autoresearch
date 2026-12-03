#!/usr/bin/env python3
"""Batched ink prediction from a project checkpoint into a local VC3D volume.

Uses the shared model factory and normalized volume loader. Checkpoint geometry
is authoritative; tiling covers the requested region, including its boundaries.
"""

import argparse
import json
import math
import sys
import time
from contextlib import ExitStack, nullcontext, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

import torch
import torch.nn.functional as F
from tqdm.auto import tqdm

from scripts.inference.predict import (
    build_prediction_model,
    invalidate_prediction_metadata,
    stage_prediction_metadata,
    stage_vc3d_zarr,
)
from scripts.production_artifacts import ProductionArtifactPlan
from vesuvius_autoresearch.core.checkpoint_tools import load_checkpoint
from vesuvius_autoresearch.core.file_capture import capture_stream
from vesuvius_autoresearch.core.inference import (
    INK_PROBABILITY,
    hann2d,
    iter_tile_starts,
    normalize_blend,
    plan_normalized_tile_input,
    prepare_volume_input,
    quantize_probabilities,
    read_model_block,
    ridge_depth_context,
    tile_count,
    validate_model_settings,
)
from vesuvius_autoresearch.core.regional_memory import RegionalMemoryProfile
from vesuvius_autoresearch.core.regional_resources import (
    MAX_ACCUMULATOR_BYTES,
    MAX_CHECKPOINT_BYTES,
    MAX_DECODED_CHUNK_BYTES,
    MAX_TILE_INPUT_BYTES,
    plan_decoded_ct_chunk,
    plan_production_accumulators,
    validate_checkpoint_capture_limit,
)
from vesuvius_autoresearch.core.tensor_validation import all_finite
from vesuvius_autoresearch.core.vesuvius_loader import FastVesuviusVolume

MAX_BATCH_INPUT_BYTES = 512 * 1024**2


def production_predict(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uri", required=True, help="Zarr volume URI")
    parser.add_argument("--checkpoint", default="best_model.pt")
    for axis in ("z", "y", "x"):
        parser.add_argument(f"--{axis}", type=int, required=True)
    parser.add_argument("--width", type=int, default=1024)
    parser.add_argument("--height", type=int, default=1024)
    parser.add_argument(
        "--patch-size", type=int, help="must match the checkpoint; defaults to its size"
    )
    parser.add_argument(
        "--stride", type=int, help="defaults to half the checkpoint patch size"
    )
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument(
        "--max-batch-input-bytes",
        type=int,
        default=MAX_BATCH_INPUT_BYTES,
        help="byte limit for one float32 input batch (default: 512 MiB)",
    )
    parser.add_argument(
        "--max-tile-input-bytes",
        type=int,
        default=MAX_TILE_INPUT_BYTES,
        help="byte limit for one normalized tile with ridge context (default: 512 MiB)",
    )
    parser.add_argument(
        "--max-accumulator-bytes",
        type=int,
        default=MAX_ACCUMULATOR_BYTES,
        help="byte limit for the two full-region blend buffers (default: 512 MiB)",
    )
    parser.add_argument(
        "--max-decoded-chunk-bytes",
        type=int,
        default=MAX_DECODED_CHUNK_BYTES,
        help="byte limit for one full decoded CT storage chunk (default: 64 MiB)",
    )
    parser.add_argument("--voxel-size-um", type=float, default=7.91)
    parser.add_argument("--out-dir", default="predictions/production")
    parser.add_argument(
        "--artifact-stem", help="basename for this region's Zarr and metadata outputs"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print a JSON plan without model construction, voxel reads or output writes",
    )
    parser.add_argument(
        "--profile-memory",
        action="store_true",
        help="record process RSS and selected-device PyTorch peaks during inference",
    )
    parser.add_argument(
        "--max-checkpoint-bytes",
        type=int,
        default=MAX_CHECKPOINT_BYTES,
        help="checkpoint capture byte limit (default: 4 GiB; not a model-memory estimate)",
    )
    args = parser.parse_args(argv)
    if args.max_batch_input_bytes < 1:
        parser.error("--max-batch-input-bytes must be positive")
    if args.max_tile_input_bytes < 1:
        parser.error("--max-tile-input-bytes must be positive")
    if args.max_decoded_chunk_bytes < 1:
        parser.error("--max-decoded-chunk-bytes must be positive")
    try:
        validate_checkpoint_capture_limit(
            args.max_checkpoint_bytes, option="--max-checkpoint-bytes"
        )
    except ValueError as exc:
        parser.error(str(exc))
    base = f"prod_pred_{args.z}_{args.y}_{args.x}_{args.width}x{args.height}"
    plan = ProductionArtifactPlan.create(
        args.out_dir, base, args.artifact_stem, args.uri, args.checkpoint
    )
    args.out_dir = str(plan.directory)
    args.inference_recipe = {
        "ink_probability": INK_PROBABILITY,
        "tta_mirrors": ["none"],
        "blend_window": "positive_hann",
    }

    # A project checkpoint is a zip of tensors plus plain config values. NumPy
    # scalars recorded beside those tensors are allowlisted; nothing else is.
    requested_checkpoint = args.checkpoint
    with capture_stream(plan.checkpoint, args.max_checkpoint_bytes) as (
        checkpoint_path,
        snapshot,
        checkpoint_sha256,
        checkpoint_size,
    ):
        if checkpoint_path != plan.checkpoint:
            raise RuntimeError(
                "checkpoint path changed while capturing production inputs"
            )
        args.checkpoint = str(checkpoint_path)
        args.checkpoint_sha256 = checkpoint_sha256
        args.checkpoint_size_bytes = checkpoint_size
        ckpt = load_checkpoint(
            snapshot, map_location="cpu", weights_only=True, allow_numpy_scalars=True
        )
    if not isinstance(ckpt, dict) or not isinstance(ckpt.get("config"), dict):
        raise ValueError("checkpoint must contain a config object")
    config_dict = ckpt["config"]
    try:
        json.dumps(config_dict, allow_nan=False)
    except (TypeError, ValueError, RecursionError) as exc:
        raise ValueError(
            f"checkpoint config cannot be recorded as JSON metadata: {exc}"
        ) from exc
    size = config_dict.get("patch_size", 64)
    args.num_layers = config_dict.get("num_layers", 16)
    args.base_feat = config_dict.get("base_feat", 128)
    ridge_sigma = validate_model_settings(
        config_dict, size, args.num_layers, args.base_feat
    )
    if args.patch_size is not None and args.patch_size != size:
        parser.error("--patch-size must match the checkpoint")
    args.patch_size = size
    args.stride = max(1, size // 2) if args.stride is None else args.stride
    if args.width < size or args.height < size:
        parser.error("width and height must be at least the checkpoint patch size")
    if not 0 < args.stride <= size or args.batch_size <= 0:
        parser.error(
            "stride must be in [1, patch_size] and batch-size must be positive"
        )
    if min(args.x, args.y, args.z) < 0:
        parser.error("x, y and z must be non-negative")
    accumulator_dtype = torch.get_default_dtype()
    try:
        args.resource_plan = plan_production_accumulators(
            args.width,
            args.height,
            args.max_accumulator_bytes,
            dtype=str(accumulator_dtype).removeprefix("torch."),
            element_size=accumulator_dtype.itemsize,
        )
    except ValueError as exc:
        parser.error(str(exc))
    args.voxel_size_um = float(
        config_dict.get(
            "voxel_size_um", config_dict.get("voxelsize", args.voxel_size_um)
        )
    )
    if not math.isfinite(args.voxel_size_um) or args.voxel_size_um <= 0:
        parser.error("voxel size must be finite and positive")
    state = ckpt.get("model_state_dict", ckpt.get("model"))
    del ckpt
    if not isinstance(state, dict) or not state:
        raise ValueError(
            "checkpoint must contain model_state_dict (or legacy model weights)"
        )

    use_ridges = config_dict.get("use_ridges", False)
    args.inference_recipe["ridge_depth_context"] = ridge_depth_context(use_ridges)
    tile_rows = tile_count(args.height, size, args.stride)
    tiles_total = tile_rows * tile_count(args.width, size, args.stride)
    batch_capacity = min(args.batch_size, tiles_total)
    input_channels = 2 if use_ridges else 1
    # The loader normalizes both CT and ridge inputs to float32 before batching.
    tile_bytes = input_channels * args.num_layers * size**2 * torch.float32.itemsize
    batch_bytes = batch_capacity * tile_bytes
    if batch_bytes > args.max_batch_input_bytes:
        parser.error(
            f"production input batch requires {batch_bytes} bytes, exceeding "
            f"--max-batch-input-bytes={args.max_batch_input_bytes}. "
            "Reduce --batch-size or explicitly raise the limit after checking capacity."
        )
    args.resource_plan["batch_input"] = {
        "capacity": batch_capacity,
        "channels": input_channels,
        "dtype": "float32",
        "bytes": batch_bytes,
        "max_bytes": args.max_batch_input_bytes,
    }
    # Readers may print which OME level was selected. Keep the dry-run's stdout
    # a single JSON document, while retaining those diagnostics on stderr.
    with redirect_stdout(sys.stderr) if args.dry_run else nullcontext():
        dataset = FastVesuviusVolume(
            str(plan.source_array),
            use_ridges=use_ridges,
            ridge_sigma=ridge_sigma,
            strict_reads=True,
        )
    if dataset.vol.path != plan.source_array:
        raise RuntimeError(
            "CT source selection changed while opening the production volume"
        )
    ends = (args.z + args.num_layers, args.y + args.height, args.x + args.width)
    if any(end > limit for end, limit in zip(ends, dataset.shape, strict=True)):
        raise ValueError(f"requested region exceeds volume shape {dataset.shape}")
    try:
        args.resource_plan["decoded_ct_chunk"] = plan_decoded_ct_chunk(
            dataset.vol, args.max_decoded_chunk_bytes, option="--max-decoded-chunk-bytes"
        )
        args.resource_plan["tile_input"] = plan_normalized_tile_input(
            args,
            size,
            args.num_layers,
            dataset.shape[0],
            use_ridges,
            option="--max-tile-input-bytes",
        )
    except ValueError as exc:
        parser.error(str(exc))

    if args.dry_run:
        result = {
            "status": "PLANNED",
            "source_uri": args.uri,
            "source_local_path": str(plan.source),
            "source_array_path": str(plan.source_array),
            "source_shape_zyx": [int(value) for value in dataset.shape],
            "checkpoint_path": args.checkpoint,
            "checkpoint_sha256": args.checkpoint_sha256,
            "checkpoint_size_bytes": args.checkpoint_size_bytes,
            "position_xyz": [args.x, args.y, args.z],
            "width_px": args.width,
            "height_px": args.height,
            "num_layers": args.num_layers,
            "patch_size": size,
            "stride": args.stride,
            "batch_size": args.batch_size,
            "resource_plan": args.resource_plan,
            "voxel_size_um": args.voxel_size_um,
            "model_config": config_dict,
            "tiles_total": tiles_total,
            "artifact_stem": plan.stem,
            "outputs": {
                "ink_zarr": str(plan.zarr_path),
                "metadata": str(plan.metadata_path),
            },
            "inference_recipe": args.inference_recipe,
            "model_weights_verified": False,
            "voxel_data_verified": False,
            "inference_performed": False,
        }
        print(json.dumps(result, indent=2, allow_nan=False))
        return result

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    memory_profile = RegionalMemoryProfile(device) if args.profile_memory else None
    model = build_prediction_model(config_dict, args, use_ridges=use_ridges)
    model.load_state_dict(state, strict=True)
    del state
    model = model.to(device).eval()
    if memory_profile is not None:
        memory_profile.sample("models_loaded")
    full_prob = torch.zeros(
        (args.height, args.width), dtype=accumulator_dtype, device=device
    )
    full_count = torch.zeros_like(full_prob)
    window = hann2d(size, size, device=device)
    coords = []

    def flush(model, batch, full_prob, full_count):
        logits = model(batch.to(device))
        if isinstance(logits, tuple):
            logits = logits[0]
        if (
            not isinstance(logits, torch.Tensor)
            or not logits.is_floating_point()
            or not all_finite(logits)
        ):
            raise ValueError("model must return finite floating-point ink logits")
        if logits.ndim != 4 or logits.shape[:2] != (len(coords), 1):
            raise ValueError(
                "model must return ink logits with shape (batch, 1, height, width)"
            )
        if logits.shape[-2:] != (size, size):
            logits = F.interpolate(
                logits, size=(size, size), mode="bilinear", align_corners=False
            )
        probs = torch.sigmoid(logits)[:, 0]
        del logits
        if not all_finite(probs):
            raise ValueError("model returned non-finite probabilities")
        # Sigmoid owns this buffer. Reuse it when weighting preserves precision.
        weighted_in_place = (
            torch.promote_types(probs.dtype, window.dtype) == probs.dtype
        )
        if weighted_in_place:
            probs.mul_(window)
        for (y, x), prob in zip(coords, probs, strict=True):
            full_prob[y : y + size, x : x + size] += (
                prob if weighted_in_place else prob * window
            )
            full_count[y : y + size, x : x + size] += window
        coords.clear()

    print(f"Starting production inference ({tiles_total} tiles)...")
    start = time.time()
    with torch.inference_mode():
        host_batch = None
        rows = iter_tile_starts(args.height, size, args.stride)
        for y in tqdm(rows, total=tile_rows, desc="Rows"):
            for x in iter_tile_starts(args.width, size, args.stride):
                block = read_model_block(
                    dataset, args.z, args.y + y, args.x + x, args.num_layers, size
                )
                patch = prepare_volume_input(
                    dataset.normalize(block), use_ridges, args.num_layers, size, "cpu"
                )[0]
                if host_batch is None:
                    host_batch = patch.new_empty((batch_capacity, *patch.shape))
                host_batch[len(coords)].copy_(patch)
                del block, patch
                coords.append((y, x))
                if len(coords) == batch_capacity:
                    flush(model, host_batch, full_prob, full_count)
        if coords:
            flush(model, host_batch[: len(coords)], full_prob, full_count)
        del model, host_batch
        final_prob = normalize_blend(
            full_prob, full_count, reuse_values=True
        ).cpu().numpy()
    # Quantization and export only use the normalized host array.
    del full_prob, full_count
    if memory_profile is not None:
        memory_profile.sample("inference_complete")
    args.tiles_total = args.tiles_processed = tiles_total
    final_uint8 = quantize_probabilities(final_prob)
    print(f"Inference complete in {time.time() - start:.1f}s")

    ink_stats = {"mean": float(final_prob.mean()), "max": float(final_prob.max())}
    del final_prob
    plan.validate(source_uri=args.uri, checkpoint_alias=requested_checkpoint)
    with (
        ExitStack() as pending_metadata,
        stage_vc3d_zarr(
            plan.zarr_path,
            final_uint8,
            name="ink",
            voxel_size_um=args.voxel_size_um,
            source_uri=args.uri,
            origin_xyz=[args.x, args.y, args.z],
        ),
    ):
        del final_uint8
        # Take the final observation after store preparation. The outer stack
        # installs the completion record after the store.
        pending_metadata.enter_context(
            stage_prediction_metadata(
                plan.metadata_path,
                args,
                config_dict,
                plan.zarr_path,
                None,
                ink_stats,
                extra_metadata={
                    "artifact_stem": plan.stem,
                    "checkpoint_size_bytes": args.checkpoint_size_bytes,
                    "source_local_path": str(plan.source),
                    "source_array_path": str(plan.source_array),
                },
                memory_profile=memory_profile,
            )
        )
        plan.validate(source_uri=args.uri, checkpoint_alias=requested_checkpoint)
        invalidate_prediction_metadata(plan.directory, plan.stem)
    print(f"Saved production results to {args.out_dir}")


if __name__ == "__main__":
    production_predict()
