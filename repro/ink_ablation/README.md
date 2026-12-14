# Running the released PHerc.1667 ink ablation checkpoints

Six sibling checkpoints, `scrollprize/PHerc.1667-iteration-0` through `-5`, released with **identical
architecture and identical step budget** (12,396 optimizer steps) and differing **only in
pseudo-label density**. That controlled series is the reason this line of work is possible at all.

## Environment: isolated, and pinned to 4.57.6

```bash
INK_ENV="$(mktemp -d)/venv"
uv venv --python 3.11 "$INK_ENV"
uv pip install --python "$INK_ENV/bin/python" torch --index-url https://download.pytorch.org/whl/cu128
uv pip install --python "$INK_ENV/bin/python" "transformers==4.57.6" safetensors numpy zarr fsspec aiohttp
source "$INK_ENV/bin/activate"
```

Two things that each cost a run:

* **`transformers` must be 4.57.6**, the version in the checkpoints' `config.json`. On 5.x the
  weights load (338/338) and then `from_pretrained` dies in `_finalize_model_loading` with
  `'InkDetectionModel' object has no attribute 'all_tied_weights_keys'`: 5.x renamed
  `_tied_weights_keys` and the released `modeling_inkdetection.py` predates it.
* **Use a separate venv.** An earlier install into the project environment failed with
  `safetensors>=0.8.0 required, found 0.7.0`. The commands above create a temporary
  environment outside the repository. Use its activated Python for the commands below.

The three CUDA follow-ups use the same isolated environment. From the repository root,
pass the directory that contains the `it3` and `it5` subdirectories. Omitting `--models`
keeps the original workstation path. Each command reads remote level-0 data.

```bash
python scripts/measure_third_scroll.py --models "$MODELS"
python scripts/measure_segment_vintage.py --models "$MODELS"
python scripts/measure_fourth_reconstruction.py --models "$MODELS"
```

## Input

The checkpoints take `(B, 1, 62, 256, 256)` tiles and return `(B, 1, 64, 64)` logits.
Use level 0 for model input. Clip intensities to [0, 200] and divide by 255.
Per-tile z-score normalization saturated three of the four members measured in the
[scale study](../../reports/ink_ablation_scale_bug.md). The runner requires a positive
batch size and a square region within bounds whose side is a positive multiple of 256.

Data comes from the open-data bucket, which is anonymous and region-addressable, so no bulk download
is needed:

```
s3://vesuvius-challenge-open-data/PHercParis4/segments/20231210121321/surface-volumes/
  2.4um-0.22m-78keV-volume-20260411134726.zarr    level 2 (registration): (109, 12750, 9995) uint8, chunks (109,128,128)
```

Chunks carry full depth, so a `[:, y0:y1, x0:x1]` slice costs only the tiles it covers.

**This is the same source ScrollGT's `scroll1_20231210121321` target was registered against**, which
is the point: the ground truth needs no new coordinate bridge. Our worst published error, the
"everything reads at chance" retraction, was a bridge wrong in a way its own checks could not see.

## Verified on 2026-08-30

Checkpoint `iteration-0`, the cross-segment baseline whose `config.json` records training on
`500p2a + 658 + 20250910185200 + 20250919125754*` and therefore **not** on `20231210121321`:

```
loaded 83.3M params
input  (4, 1, 62, 256, 256)   output (4, 1, 64, 64)
sigmoid  min 0.0022  max 0.9708  mean 0.0632  std 0.1144   above 0.5: 2.8%
per-tile mean: 0.060  0.065  0.062  0.066
```

Well-behaved rather than degenerate: full probability range, a plausible firing rate, and consistent
per-tile means without collapsing to a constant.

## Calibration references, which is what the pipeline must be judged against

The open-data bucket publishes canon predictions for both segments used here, on the same volumes,
at `tile256-stride128`, with `ds8` previews. They are the only available known-answers:

| segment | published canon fires above 0.5 | our pipeline |
|---|---:|---:|
| `PHerc1667/...w011` (models' home scroll) | 2.82% | 7.0% |
| `PHercParis4/20231210121321` (our GT target) | **14.06%** | **59 to 82%** |

**Our pipeline runs hot everywhere and much hotter on Scroll 1.** Any result computed on it is
suspect until those rates are close, because saturation compresses the probability range and destroys
rank-based statistics regardless of whether a signal exists. See
`reports/ink_absence_vs_unrecovered_result.md`.

(Superseded the same day, 2026-08-30, by `reports/ink_ablation_transfer_result.md`. AUC is
rank-based, so the over-firing does not affect the ranking results. The right reference for these
checkpoints is their own published held-out preview, 26.27% for iteration-5 on `l_5`, not canon's
rate. The over-firing on Scroll 1 is then real and specific to it:
`reports/ink_calibration_does_not_transfer.md`.)

Known differences from the published recipe, in the order worth trying:

1. **stride 128, not 256.** The published runs overlap-average 2x; ours scored each tile once.
   Averaging alone reduces extremes.
2. **the fragment mask.** The published snippet skips any window touching a zero mask pixel; ours
   scored every tile including edges.
3. **the intensity convention.** Three are documented and they disagree. Measured with
   `conventions_home.py` on one 2048^2 level-0 window of the models' own scroll (PHerc 1667 `w011`),
   iteration-5:

   | convention | fires above 0.5 | mean prob |
   |---|---:|---:|
   | docstring: z-score per tile | 99.11% | 0.7675 |
   | clip to [0,200] without /255, our misreading of the card prose | 92.13% | 0.9172 |
   | card snippet: raw uint8 | 91.43% | 0.9102 |
   | card prose: clip to [0,200] then `Normalize(mean=0, std=1)`, i.e. `clip(0,200)/255` | **18.06%** | 0.3644 |

   Published canon on that segment fires at 2.82%. ~~So `clip(0,200)/255` is not merely the closest
   of the four, it is the only one that is not saturated, and it is the one convention the card never
   states.~~ Reported upstream as villa#1659.

   (Corrected 2026-10-17, after the 2026-09-15 retraction in
   `docs/VILLA_RECORD_issue1659_input_conventions.md`: albumentations' `Normalize` divides by
   `max_pixel_value`, 255 by default, so `Normalize(mean=0, std=1)` is `x/255` and the card's prose
   states `clip(0,200)/255`. The second row measured a clip without the division, which nothing
   documents. The rows were labelled "which is the identity" and "documented nowhere" before.)

## Fetchers

`fetch_checkpoints.sh` pulls all six members (~1.9 GB). `fetch_region.py` pulls a region from a
surface-volume zarr; chunks carry full depth, so a `[:, y0:y1, x0:x1]` slice costs only the tiles it
covers. Note the region for a level-0 run is 4x the level-2 extent per axis: ScrollGT's 4096^2
level-2 target is 16384^2 at level 0, about 16 GiB across 62 depth slices, which is why
`scripts/run_ink_ablation.py` streams by row-block instead of materialising it.

## Second-segment corroboration and the nulls (2026-08-30)

Run order, all in the isolated venv described above, from the data directory that holds the
checkpoints (`it0`..`it5`) and the cached predictions:

```
ladder_second_segment.py    # predict on segment 20231012184424, score against published canon
ladder_null_control.py      # 4 hand-picked misalignments + canon from another segment
ladder_permutation_null.py  # 400 torus rolls -> proper null for segment B
ladder_segA_null.py         # the same 400-roll null on segment A, the claim in the report
ladder_two_nulls.py         # exact label-permutation test over all 720 orderings
```

The canon references are the published `new_canon_autoresearch_recipe` ds8 JPEGs under
`PHercParis4/segments/<seg>/ink-detection/downsampled/`. `ladder_null_control.py` caches the six
prediction maps to `preds_segB.npz`, and the two null scripts read that cache rather than re-running
inference, so only the first is GPU-bound.

Findings and the reasoning are in `reports/ink_ablation_second_segment.md`. The short version: the
roll null is the right null for "does this member read", and the label-permutation null is the right
null for "does reading track tile count". Using the first for the second question understates the
dose-response; using neither, as the original report did, overstates the ordering.
