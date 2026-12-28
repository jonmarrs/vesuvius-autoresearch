"""Run the six released PHerc.1667 ablation checkpoints over one segment region.

PREPROCESSING IS THE WHOLE STORY HERE. The model card documents three mutually
inconsistent conventions:

  * `modeling_inkdetection.py` docstring: "intensity already z-score normalised";
  * the full-segment inference snippet: raw uint8 cast to float;
  * Quick start: "roughly [0, 1] ... clipped raw uint8 layers to [0, 200] then
    applied Normalize(mean=0, std=1)". albumentations' Normalize divides by
    max_pixel_value, 255 by default, so this is `clip(x, 0, 200) / 255`
    (docs/VILLA_RECORD_issue1659_input_conventions.md).

This uses the Quick start's. On a 2048^2 window of the models' home segment,
iteration-5 fires on 18% of pixels with it and on 91 to 99% with z-score or raw
input (repro/ink_ablation/README.md); on a 512^2 patch some other members stay
low under raw input (`reports/ink_ablation_scale_bug.md`). The published canon
prediction fires on 2.82% of that whole segment.

LEVEL 0, NOT LEVEL 2. The checkpoints operate on 2.4 um data, which is pyramid
level 0 (level 2 is [2.4, 9.6, 9.6], four times coarser laterally). ScrollGT's
target is *defined* at level 2 because that is where its ground truth was
registered; inheriting that level for model input was the original error.
Level-0 input means the 4x-downsampled output lands at exactly the ground
truth's own resolution.

STREAMED, because the region is 16384^2 x 62 at level 0, about 16 GiB. Row-blocks
are fetched, tiled, run, and discarded.

MUST RUN IN THE ISOLATED VENV, transformers pinned to 4.57.6. See
repro/ink_ablation/README.md.
"""

import argparse
import time
from typing import TYPE_CHECKING

import fsspec
import numpy as np
import torch
import zarr

if TYPE_CHECKING or __package__:
    from .measure_calibration_transfer import prep
else:
    import sys
    from pathlib import Path

    # Python -I omits the script directory. Only add our own resolved directory.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from measure_calibration_transfer import prep

DEPTH, TILE, OUT_TILE = 62, 256, 64


@torch.no_grad()
def predict_row(block, models, outputs, row, batch_size, device):
    """Normalize one batch at a time and share it across ensemble members."""
    n = block.shape[-1] // TILE
    tiles = block.reshape(DEPTH, TILE, n, TILE).transpose(2, 0, 1, 3)
    for start in range(0, n, batch_size):
        batch = torch.from_numpy(prep(tiles[start : start + batch_size]))[:, None].to(
            device
        )
        expected = (len(batch), 1, OUT_TILE, OUT_TILE)
        for name, model in models.items():
            result = model(batch)
            logits = torch.as_tensor(
                result.logits if hasattr(result, "logits") else result
            )
            if (
                logits.shape != expected
                or not logits.is_floating_point()
                or not torch.isfinite(logits).all()
            ):
                raise ValueError(
                    f"{name}: expected finite floating-point logits of shape {expected}"
                )
            predictions = logits.sigmoid().squeeze(1).float().cpu().numpy()
            for col, tile in enumerate(predictions, start):
                outputs[name][
                    row * OUT_TILE : (row + 1) * OUT_TILE,
                    col * OUT_TILE : (col + 1) * OUT_TILE,
                ] = tile
            del result, logits
        del batch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--models", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--y0", type=int, required=True, help="level-0 row origin")
    ap.add_argument("--x0", type=int, required=True, help="level-0 col origin")
    ap.add_argument(
        "--size",
        type=int,
        default=16384,
        help="level-0 extent in pixels, a positive multiple of 256",
    )
    ap.add_argument("--batch", type=int, default=8)
    args = ap.parse_args()

    if args.batch <= 0:
        ap.error("--batch must be positive")
    if args.size <= 0 or args.size % TILE:
        ap.error(f"--size must be a positive multiple of {TILE}")
    if min(args.x0, args.y0) < 0:
        ap.error("--x0 and --y0 must be nonnegative")

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    a = zarr.open(fsspec.get_mapper(args.url), mode="r")["0"]
    if len(a.shape) != 3 or a.shape[0] < DEPTH:
        ap.error(f"expected level 0 in ZYX order with at least {DEPTH} slices")
    if args.y0 + args.size > a.shape[1] or args.x0 + args.size > a.shape[2]:
        ap.error("requested region exceeds level 0 bounds")

    from transformers import AutoModel

    d = a.shape[0]
    lo = d // 2 - DEPTH // 2
    n = args.size // TILE
    print(
        f"level0 {a.shape}, depth [{lo},{lo + DEPTH}), {n}x{n} tiles, device {dev}",
        flush=True,
    )

    models = {}
    for i in range(6):
        models[f"it{i}"] = (
            AutoModel.from_pretrained(f"{args.models}/it{i}", trust_remote_code=True)
            .eval()
            .to(dev)
        )
    print("six members loaded", flush=True)

    out = {k: np.zeros((n * OUT_TILE, n * OUT_TILE), np.float32) for k in models}
    t0 = time.time()
    for by in range(n):
        y = args.y0 + by * TILE
        block = np.asarray(
            a[lo : lo + DEPTH, y : y + TILE, args.x0 : args.x0 + args.size]
        )
        if block.shape != (DEPTH, TILE, args.size):
            raise ValueError(f"incomplete row {by}: got {block.shape}")
        predict_row(block, models, out, by, args.batch, dev)
        del block
        if (by + 1) % 8 == 0 or by == n - 1:
            el = time.time() - t0
            print(
                f"  row-block {by + 1}/{n}  elapsed {el / 60:.1f}m  "
                f"eta {el / (by + 1) * (n - by - 1) / 60:.1f}m",
                flush=True,
            )

    for k, v in out.items():
        print(
            f"  {k}: mean {v.mean():.4f}  above0.5 {(v > 0.5).mean():.4f}  max {v.max():.4f}"
        )
    np.savez_compressed(args.out, **out)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
