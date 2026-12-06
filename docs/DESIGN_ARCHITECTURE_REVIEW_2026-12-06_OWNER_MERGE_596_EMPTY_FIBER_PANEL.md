# Design and architecture review — the owner's #596, one pixel for an empty fiber panel

Date: 2026-12-06. Baseline: `44ef9e2` (main after the owner's #887).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 21:12 UTC firing on 2026-12-06. Since round #288's merge, the owner merged #887, which is
listed below for later rounds.

It takes **#596** (2026-11-25), the next merge in order. Without a fiber head, each regional preview's middle panel
showed `np.zeros_like` of the ink map, a full-region float32 image. For a 4096-by-4096 region, the owner's audit note
measured 144.04 MiB of traced allocations to build it and add it to the axes, and about 21 KiB after the change.
#596 replaced it with one helper:
- **`draw_empty_fiber_panel`**, in `scripts/inference/predict.py`, draws a single black pixel stretched over the
  region's pixel coordinates. It reads the image origin from matplotlib's settings and orders the vertical edges to
  match, so the panel's axes are the ones a full image would give.
- **`predict.py`** and **`scripts/inference/ensemble_predict.py`** call it for their empty panels.
- **`tests/test_volume_inference_contracts.py`** checks, for both predictors and both origins, that the panel is one
  zero pixel spanning the region.

The helper and its two calls are unchanged since. None of this code is registered.

## What changed

Only this record. No test, document or code changed, and no defect was found.

### The mutants

This round made 19 mutants of the helper and its calls, and ran them against the 436 passing tests of
`test_volume_inference_contracts.py`, `test_regional_resource_preflight.py`, `test_regional_memory_profile.py` and
`test_regional_artifact_plan.py`.

15 were killed:
- the vertical edges flipped for the wrong origin, never flipped, or not shifted by half a pixel;
- the horizontal edge past the region, or taken from the height;
- no extent at all;
- the origin fixed to `upper`;
- a full-region image, as before #596, or a white pixel;
- another colour map;
- either predictor passing the height and width swapped;
- the old full-region zeros in either predictor, and the ensemble skipping the panel.

Four survived, and each is equivalent:
- a float64 pixel instead of float32;
- `vmax=0` instead of `vmax=1`;
- no `vmax`;
- no `origin=` argument.

With `vmin=0` and a single zero pixel, matplotlib maps the pixel to the bottom of the colour map whatever the `vmax`:
a `vmax` equal to `vmin` normalizes to zero, and no `vmax` autoscales to the pixel's own zero. Without `origin=`,
`imshow` takes the same setting the helper read. To confirm, the round rendered a preview figure with each variant
under both origins, beside a CT-like panel. Each variant gave the same PNG, pixel for pixel, and the same axis
limits as the helper. So no test was added for them.

## Verified, no change needed

- **The panel shares the other panels' coordinates.** The CT and overlay panels draw region-sized images with
  matplotlib's default extent, which for `upper` is `(-0.5, width - 0.5, height - 0.5, -0.5)`. The helper gives the
  empty panel that extent, and its `lower` counterpart, so all three panels have the same axis limits.
- **The full-region image is gone from both paths.** The single predictor and the ensemble draw the empty panel only
  through the helper, and the test from #596 fails on a full-region array in either.

## Observations for the owner (not changed)

None this round.

## Verification

- **Ruff and mypy.** No Python file changed.
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the main checkout's 1,143 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `44ef9e2`, with the same 7,187 tests
  passed.
- **The 326 test modules outside the suite** give the same 23 failing ids as on `44ef9e2`, with 3,943 passed, 143
  skipped and 3 xfailed.
- **The doc audit**, run alone, lists the same unresolved references as on `44ef9e2`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The predictors are unchanged.** Their mutants were run in a worktree, and the harness restored each one. The
  rendering check ran from a scratch script, outside the repository.
- **Merged since round #232's baseline, and not reviewed:** #597 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883 and #887.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
