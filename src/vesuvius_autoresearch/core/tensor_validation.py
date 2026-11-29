"""Bound temporary storage when validating dense floating-point tensors."""

import torch


def validation_extent(tensor: torch.Tensor) -> torch.Tensor:
    """Return the extrema for supported tensors, or the input for a direct check."""
    if (
        tensor.layout == torch.strided
        and tensor.device.type in ("cpu", "cuda")
        and tensor.dtype
        in (torch.float16, torch.bfloat16, torch.float32, torch.float64)
        and tensor.numel()
    ):
        # Both reductions propagate NaN. The combined reduction can make a
        # full contiguous copy of a strided view.
        if tensor.is_contiguous():
            return torch.stack(torch.aminmax(tensor))
        return torch.stack((tensor.amin(), tensor.amax()))
    return tensor


def all_finite(tensor: torch.Tensor) -> bool:
    """Check for NaN and infinity with scalar-sized temporaries where supported."""
    return bool(torch.isfinite(validation_extent(tensor)).all())
