# Design and architecture review — the owner's #590, blend normalization without full-size fallbacks

Date: 2026-12-01. Baseline: `f569fa5` (main after the owner's #738).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 16:12 UTC firing on 2026-12-01. Since round #281's merge, the owner merged #738, which shares
bounded label reads across regular proofreader scans. It is listed below for a later round.

It takes **#590**. `normalize_blend`, in `src/vesuvius_autoresearch/core/inference.py`, divided the blended values by
`torch.where(covered, weights, torch.ones_like(weights))`. That allocated a full-size plane of ones, and then a
full-size denominator, even for a complete prediction whose weights were all positive. #590 changed it:
- **A complete prediction** divides by its validated weights directly.
- **A shard** takes its fallback for uncovered pixels as a scalar of the weights' dtype and device,
  `weights.new_ones(())`.

#590's test watches the fallbacks `torch.where` receives, and requires none for a complete prediction and a scalar
for a shard. It also requires the result to match the old formula exactly, and both inputs to be unchanged. Later
merges added an in-place path and a blockwise path for large shards to the same function. Those are for their own
rounds. The file is not registered, so a defect could be fixed here. None was found.

## What changed

Nothing but this record. This round made 4 mutants of #590's lines as they stand on `f569fa5`. #590's own test kills
all 4, among the 412 passing tests of `test_volume_inference_contracts.py`, `test_regional_memory_profile.py`,
`test_production_predict.py` and `test_regional_artifact_plan.py`:
- **A complete prediction dividing through a full-size fallback.** The test sees a `torch.where` call it requires not
  to happen.
- **A shard taking a full-size fallback.** The test sees a fallback with the plane's shape instead of `()`.
- **A shard falling back to zero**, and **a shard treating zero weight as covered.** Both divide uncovered pixels by
  zero. The test's exact comparison with the old formula fails.

No code or test changed. No defect was found.

## Verified, no change needed

- **The inputs are not changed.** #590's test compares both the values and the weights with copies taken before the
  call, on weights that are a transposed, non-contiguous view.
- **The scalar fallback keeps the weights' dtype and device.** `new_ones(())` takes both from the weights, so the
  denominator does not change type.

## Observations for the owner (not changed)

- **#590's test reaches only the plain `torch.where` path.** Its weights are a 3-by-2 transposed view, far under the
  1,048,576 elements past which #638's blockwise path takes over, and not contiguous, which that path needs. That
  path takes the same scalar fallback, and is left for #638's round.

## Verification

- **No test module changed**, so there is no touched module to report.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 343 failing ids, against round #281's 335. The owner's #738 added a
  parameter to `test_unrecorded_label_scan_uses_the_in_bounds_chunk_extent`, so its 4 failing cases became 12. All
  run the proofreader launcher, which stops here on villa's missing proofreader.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,910 passed, 143 skipped and
  3 xfailed, as in round #281.
- **The doc audit**, run alone, lists the same unresolved references as on `f569fa5`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`inference.py` is unchanged.** Its mutants were run in a worktree, against the 412 passing tests of the four
  modules. Three cases of those modules fail here with or without the mutants.
- **Merged since round #232's baseline, and not reviewed:** #591 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721,
  #723, #726, #728, #730, #732, #734, #736 and #738.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
