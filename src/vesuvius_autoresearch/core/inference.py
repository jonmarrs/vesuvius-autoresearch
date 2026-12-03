"""Shared contracts for regional CT-volume inference.

Coordinates are source voxel indices in z/y/x order; model inputs are B/C/Z/H/W.
Ink probability is sigmoid(ink) on every path: the quantity training validates
(val_f1 and its threshold) and production_predict exports.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import chain
from numbers import Real
from typing import overload

import numpy as np
import torch

from .inference_constants import (  # noqa: F401 (re-exported)
    DEPTH_MARGIN,
    INK_PROBABILITY,
    depth_band_for,
    positive_integer,
    ridge_depth_context,
)
from .tensor_validation import all_finite, validation_extent

_SHARD_MASK_BLOCK_ELEMENTS = 1024**2


def depth_window(z, num_layers, depth, margin=DEPTH_MARGIN):
    """Slices to read for a model window starting at z, as validation reads them.

    Returns (start, length, offset): read [start, start + length) and the window
    is at [offset, offset + num_layers) within it. Near the volume's ends the
    context is shifted to stay inside, so the offset runs from 0 to 2 * margin.
    Training samples offsets 0 to 2 * margin - 1, so the last window of a volume
    (offset 2 * margin) has no training counterpart.
    """
    length = min(num_layers + 2 * margin, depth)
    start = min(max(z - margin, 0), depth - length)
    return start, length, z - start


def centre_window(batch, num_layers, margin=DEPTH_MARGIN):
    """The model window of a B/C/Z/H/W batch read with depth context.

    Validation's offset (margin) when the read is num_layers + 2 * margin deep;
    a shallower read, from a volume without room for the full context, is
    centred on what it has.
    """
    extra = batch.shape[2] - num_layers
    if extra < 0:
        raise ValueError(f"batch depth {batch.shape[2]} is below num_layers")
    offset = min(margin, extra // 2)
    return batch[:, :, offset : offset + num_layers]


def read_model_block(volume, z, y, x, num_layers, size):
    """A model-input block from a FastVesuviusVolume, with training's depth context.

    The ridge channel, when the volume computes one, is computed over the context
    and then cropped to the window; CT-only reads take just the window.
    """
    if not getattr(volume, "use_ridges", False):
        return volume[z : z + num_layers, y : y + size, x : x + size]
    start, length, offset = depth_window(z, num_layers, volume.shape[0])
    block = volume[start : start + length, y : y + size, x : x + size]
    return block[..., offset : offset + num_layers, :, :]


def plan_normalized_tile_input(
    args,
    patch_size,
    num_layers,
    volume_depth,
    use_ridges,
    *,
    option="--max_tile_input_bytes",
):
    """Budget the float32 tile retained by the CT loader, including ridge context."""
    max_bytes = positive_integer(args.max_tile_input_bytes, "max_tile_input_bytes")
    context_layers = (
        depth_window(args.z, num_layers, volume_depth)[1] if use_ridges else num_layers
    )
    channels = 2 if use_ridges else 1
    tile_bytes = channels * context_layers * patch_size**2 * torch.float32.itemsize
    if tile_bytes > max_bytes:
        raise ValueError(
            f"normalized tile input requires {tile_bytes} bytes, exceeding "
            f"{option}={max_bytes}. Use a checkpoint with smaller "
            "tile geometry or explicitly raise the limit after checking capacity."
        )
    return {
        "patch_size": patch_size,
        "model_layers": num_layers,
        "context_layers": context_layers,
        "channels": channels,
        "dtype": "float32",
        "bytes": tile_bytes,
        "max_bytes": max_bytes,
    }


def positive_number(value, name):
    if (
        not isinstance(value, Real)
        or isinstance(value, bool)
        or not math.isfinite(value)
        or value <= 0
    ):
        raise ValueError(f"{name} must be positive and finite")
    return float(value)


def validate_model_settings(config, patch_size, num_layers, base_feat):
    """Validate effective shape and ridge settings before constructing a model."""
    if not isinstance(config, dict):
        raise ValueError("checkpoint config must be an object")
    for name, value in (
        ("patch_size", patch_size),
        ("num_layers", num_layers),
        ("base_feat", base_feat),
    ):
        positive_integer(value, f"checkpoint {name}")
    if not isinstance(config.get("use_ridges", False), bool):
        raise ValueError("checkpoint use_ridges must be a boolean")
    return positive_number(config.get("ridge_sigma", 2.0), "checkpoint ridge_sigma")


def validate_region(args, patch_size, num_layers, shape=None, *, allow_auto_z=False):
    """Resolve region defaults, optionally deferring Z until a source is opened."""
    positive_integer(patch_size, "patch_size")
    positive_integer(num_layers, "num_layers")
    explicit_region = args.width is not None or args.height is not None
    args.width = patch_size if args.width is None else args.width
    args.height = patch_size if args.height is None else args.height
    for name in ("width", "height"):
        positive_integer(getattr(args, name), name)
        if getattr(args, name) < patch_size:
            raise ValueError(f"{name} must be at least the checkpoint patch_size")
    if args.stride is None:
        args.stride = max(1, patch_size // 2) if explicit_region else patch_size
    positive_integer(args.stride, "stride")
    if args.stride > patch_size:
        raise ValueError("stride must be <= patch_size to avoid gaps")
    for name in ("x", "y", "part_id"):
        positive_integer(getattr(args, name), name, minimum=0)
    if args.z is not None or not allow_auto_z or shape is not None:
        positive_integer(args.z, "z", minimum=0)
    positive_integer(args.num_parts, "num_parts")
    if args.part_id >= args.num_parts:
        raise ValueError("part_id must be smaller than num_parts")
    if shape is not None:
        ends = (args.z + num_layers, args.y + args.height, args.x + args.width)
        if len(shape) != 3 or any(
            end > limit for end, limit in zip(ends, shape, strict=True)
        ):
            raise ValueError(f"requested region exceeds volume shape {shape}")


def tile_count(length, size, stride):
    """Count regular tile starts plus the final edge without allocating them."""
    length = positive_integer(length, "length")
    size = positive_integer(size, "size")
    stride = positive_integer(stride, "stride")
    if length < size or stride > size:
        raise ValueError("tiling requires length >= size and stride <= size")
    edge = length - size
    return edge // stride + 1 + int(edge % stride != 0)


def iter_tile_starts(length, size, stride):
    """Yield regular starts followed by the final edge, exactly once."""
    count = tile_count(length, size, stride)
    step = int(stride)
    return chain(range(0, (count - 1) * step, step), (int(length) - int(size),))


def tile_starts(length, size, stride):
    return list(iter_tile_starts(length, size, stride))


@dataclass(frozen=True)
class _RegionTiles(Sequence[tuple[int, int]]):
    edge_y: int
    edge_x: int
    stride: int
    columns: int
    indices: range

    def __len__(self):
        return len(self.indices)

    @overload
    def __getitem__(self, index: int) -> tuple[int, int]: ...

    @overload
    def __getitem__(self, index: slice) -> "_RegionTiles": ...

    def __getitem__(self, index):
        selected = self.indices[index]
        if isinstance(index, slice):
            return _RegionTiles(
                self.edge_y, self.edge_x, self.stride, self.columns, selected
            )
        row, column = divmod(selected, self.columns)
        return min(row * self.stride, self.edge_y), min(
            column * self.stride, self.edge_x
        )


def region_tiles(args, patch_size):
    """A sized lazy shard in the existing row-major, interleaved tile order."""
    rows = tile_count(args.height, patch_size, args.stride)
    columns = tile_count(args.width, patch_size, args.stride)
    positive_integer(args.num_parts, "num_parts")
    positive_integer(args.part_id, "part_id", minimum=0)
    if args.part_id >= args.num_parts:
        raise ValueError("part_id must be smaller than num_parts")
    total = rows * columns
    if args.part_id >= total:
        raise ValueError(
            "requested inference shard contains no tiles; reduce num_parts"
        )
    my_tiles = _RegionTiles(
        args.height - patch_size,
        args.width - patch_size,
        args.stride,
        columns,
        range(args.part_id, total, args.num_parts),
    )
    args.tiles_total = total
    args.tiles_processed = len(my_tiles)
    return my_tiles


def hann2d(height, width, device="cpu"):
    """Positive Hann weights so outer edges receive predictions too."""
    positive_integer(height, "height")
    positive_integer(width, "width")
    wy = torch.hann_window(height + 2, periodic=False, device=device)[1:-1]
    wx = torch.hann_window(width + 2, periodic=False, device=device)[1:-1]
    return torch.outer(wy, wx)


def prepare_volume_input(block, use_ridges, layers, size, device):
    """Convert a normalized loader result to one validated B/C/Z/H/W batch."""
    if not isinstance(block, torch.Tensor):
        raise ValueError("volume patch must be a tensor")
    if not use_ridges:
        block = block.unsqueeze(0)
    expected = (2 if use_ridges else 1, layers, size, size)
    if (
        tuple(block.shape) != expected
        or not block.is_floating_point()
        or not all_finite(block)
    ):
        raise ValueError(f"volume patch must be finite with shape {expected}")
    return block.unsqueeze(0).to(device)


def _multitask_view_probabilities(model, batch, *, include_fiber):
    """Convert one mirror pass to planar probabilities."""
    b, _, _, height, width = batch.shape
    outputs = model(batch, return_fiber=True)
    if not isinstance(outputs, tuple) or len(outputs) != 2:
        raise ValueError("model output must contain ink and fiber logits")
    ink, fiber = outputs
    for output in outputs:
        if (
            not isinstance(output, torch.Tensor)
            or not output.is_floating_point()
            or not all_finite(output)
        ):
            raise ValueError(
                "model output logits must be finite floating-point tensors"
            )
    if (
        tuple(ink.shape) != (b, 1, height, width)
        or fiber.ndim != 5
        or tuple(fiber.shape[:2]) != (b, 1)
        or fiber.shape[2] < 1
        or tuple(fiber.shape[-2:]) != (height, width)
    ):
        raise ValueError(
            "model output dimensions do not match the input batch and region"
        )
    ink_probability = torch.sigmoid(ink)
    fiber_probability = torch.sigmoid(fiber.mean(dim=2)) if include_fiber else None
    return ink_probability, fiber_probability


def _accumulate_probability(total, probability, reuse):
    if reuse and total.dtype == probability.dtype:
        return total.add_(probability)
    return total + probability


def multitask_probabilities(model, batch, disable_tta=False, *, include_fiber=True):
    """Ink and depth-collapsed fiber probabilities, with optional TTA.

    With include_fiber=False, validate the model outputs and return None for fiber.

    QC logits are not requested. The QC head is trained to predict the patch's
    mean fiber target (train.py's loss_qc), not a quality score, so it sits below
    zero on ordinary patches: the old gate sigmoid(qc / 0.1) scaled the
    production checkpoint's ink by at most 0.09 (median 1.6e-5 over plausible
    inputs), and its exported uint8 maps were blank.
    """
    result_ink, result_fiber = _multitask_view_probabilities(
        model, batch, include_fiber=include_fiber
    )
    if disable_tta:
        return result_ink[:, 0], None if result_fiber is None else result_fiber[:, 0]

    # With gradients disabled the fresh sigmoid outputs can hold the sums.
    reuse_sums = not torch.is_grad_enabled()
    mirrors = ((-1,), (-2,), (-2, -1))
    for dims in mirrors:
        prob_ink, prob_fiber = _multitask_view_probabilities(
            model, batch.flip(dims), include_fiber=include_fiber
        )
        prob_ink = prob_ink.flip(dims)
        result_ink = _accumulate_probability(result_ink, prob_ink, reuse_sums)
        del prob_ink
        if prob_fiber is not None:
            prob_fiber = prob_fiber.flip(dims)
            result_fiber = _accumulate_probability(result_fiber, prob_fiber, reuse_sums)
        del prob_fiber
    view_count = 1 + len(mirrors)
    if reuse_sums:
        result_ink.div_(view_count)
        if result_fiber is not None:
            result_fiber.div_(view_count)
        return result_ink[:, 0], None if result_fiber is None else result_fiber[:, 0]

    ink = result_ink[:, 0] / view_count
    fiber = None if result_fiber is None else result_fiber[:, 0] / view_count
    return ink, fiber


def multitask_inference_recipe(disable_tta, gaussian_blend, use_ridges=False):
    """Record probability transforms separately from the training configuration."""
    return {
        "ink_probability": INK_PROBABILITY,
        "ridge_depth_context": ridge_depth_context(use_ridges),
        "fiber_probability": "sigmoid(mean(fiber, z))",
        "tta_mirrors": ["none"] if disable_tta else ["none", "x", "y", "xy"],
        "blend_window": "gaussian" if gaussian_blend else "positive_hann",
    }


def normalize_blend(values, weights, complete=True, *, reuse_values=False):
    """Normalize by positive weights, using one for uncovered shard pixels.

    reuse_values allows division into a caller-owned values plane that is
    independent of weights and matches their shape, device and floating dtype.
    Shards can reuse values for contiguous float32 planes on CPU or CUDA
    without gradients.
    """
    if not all_finite(values.detach()):
        raise ValueError("prediction blend must be finite")
    weight_extent = validation_extent(weights.detach())
    if not torch.isfinite(weight_extent).all():
        raise ValueError("prediction blend must be finite")
    if complete:
        if not (weight_extent > 0).all():
            raise ValueError("complete prediction has uncovered pixels")
        if reuse_values:
            return values.div_(weights)
        return values / weights
    can_reuse = (
        values.dtype == weights.dtype == torch.float32
        and values.shape == weights.shape
        and values.device == weights.device
        and values.is_contiguous()
        and values.numel() > 0
        and not any(
            tensor.requires_grad
            or torch.autograd.forward_ad.unpack_dual(tensor).tangent is not None
            for tensor in (values, weights)
        )
    )
    fallback = weights.new_ones(())
    can_select_blocks = (
        can_reuse and weights.device.type in ("cpu", "cuda") and weights.is_contiguous()
    )
    if can_select_blocks and reuse_values:
        return _normalize_shard_in_place(values, weights, fallback)
    if can_select_blocks and weights.numel() > _SHARD_MASK_BLOCK_ELEMENTS:
        denominator = _select_shard_denominator(weights, fallback)
    else:
        denominator = torch.where(weights > 0, weights, fallback)
    if can_reuse and denominator.is_contiguous():
        # The selection owns its storage. Reuse it for the normalized plane.
        return torch.div(values, denominator, out=denominator)
    return values / denominator


def _select_shard_block(weights, fallback, mask, output):
    covered = torch.gt(weights, 0, out=mask[: weights.numel()])
    return torch.where(covered, weights, fallback, out=output)


def _normalize_shard_in_place(values, weights, fallback):
    size = min(weights.numel(), _SHARD_MASK_BLOCK_ELEMENTS)
    denominator = weights.new_empty((size,))
    mask = weights.new_empty((size,), dtype=torch.bool)
    for value_block, weight_block in zip(
        values.view(-1).split(size), weights.view(-1).split(size), strict=True
    ):
        selected = _select_shard_block(
            weight_block, fallback, mask, denominator[: weight_block.numel()]
        )
        value_block.div_(selected)
    return values


def _select_shard_denominator(weights, fallback):
    denominator = torch.empty_like(weights)
    mask = weights.new_empty((_SHARD_MASK_BLOCK_ELEMENTS,), dtype=torch.bool)
    for block, output in zip(
        weights.view(-1).split(_SHARD_MASK_BLOCK_ELEMENTS),
        denominator.view(-1).split(_SHARD_MASK_BLOCK_ELEMENTS),
        strict=True,
    ):
        _select_shard_block(block, fallback, mask, output)
    return denominator


def blend_coverage_fraction(weights, *, complete):
    """Report coverage after normalization has validated a complete region."""
    if complete:
        return 1.0
    total = weights.numel()
    block_elements = _SHARD_MASK_BLOCK_ELEMENTS
    if total <= block_elements or not weights.is_contiguous():
        return int(torch.count_nonzero(weights > 0).item()) / total

    mask = weights.new_empty((block_elements,), dtype=torch.bool)
    # Coverage is a count. Detaching also permits the out= comparison on dual tensors.
    blocks = weights.detach().view(-1).split(block_elements)
    counts = [
        torch.count_nonzero(torch.gt(block, 0, out=mask[: block.numel()]))
        for block in blocks
    ]
    return int(torch.stack(counts).sum().item()) / total


def probability_stats(probabilities: np.ndarray) -> dict[str, float]:
    """Compute the scalar statistics recorded for a regional probability plane."""
    return {
        "mean": float(probabilities.mean()),
        "std": float(probabilities.std()),
        "max": float(probabilities.max()),
    }


def quantize_probabilities(probabilities: np.ndarray) -> np.ndarray:
    """Convert to 8-bit export pixels with bounded scratch arrays."""
    block_elements = 262_144
    image = np.empty_like(probabilities, dtype=np.uint8, subok=False)
    scratch = (
        np.empty(min(probabilities.size, block_elements), dtype=np.float32)
        if probabilities.dtype == np.float32
        else None
    )
    with np.nditer(
        [probabilities, image],
        flags=["external_loop", "buffered", "zerosize_ok"],
        op_flags=[["readonly"], ["writeonly"]],
        buffersize=block_elements,
    ) as blocks:
        for values, pixels in blocks:
            if scratch is None:
                pixels[...] = np.clip(values, 0, 1) * 255
                continue
            block = scratch[: values.size]
            np.clip(values, 0, 1, out=block)
            np.multiply(block, 255, out=block)
            pixels[...] = block
    return image
