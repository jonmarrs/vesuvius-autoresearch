# Design and architecture review — the owner's #601, opt-in memory profiling for production inference

Date: 2026-12-07. Baseline: `2bd7150` (main after round #293's #905).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 02:12 UTC firing on 2026-12-07, which queued while this session was idle. The firings from
03:12 to 06:12 are left for later rounds. Since round #293's baseline, main gained #904, which this session reviewed
and merged at the owner's request, and round #293's own #905.

It takes **#601** (2026-11-25), the next merge in order. The production command had no `--profile-memory` flag, so it
could not record the memory observations that regional inference records. #601 added the flag to
`scripts/production_predict.py`, using the shared `RegionalMemoryProfile`:
- **`before_models`** is taken when the profiler is created, just before the model is built.
- **`models_loaded`** follows the weights and the move to the device.
- **`inference_complete`** follows the last batch and the blend.
- **`metadata_ready`** is taken while the completion record is staged. #601 reordered the staging so that this comes
  after the Zarr store is prepared, and before the record is serialized or anything is installed.

A dry run with the flag returns the plan and creates no profiler. `docs/VOLUME_INFERENCE.md` says the observations
span model construction, inference and output preparation through the staged store. The profiler's own record says
it starts "before first model construction". Later merges released memory and bounded inputs around these samples,
#602 to #801, without moving one past another. None of this code is registered.

## What changed

### Where each observation is taken (`tests/test_production_predict.py`)

This round made 11 mutants of the flag and its samples. It ran them against the 208 passing tests of
`test_production_predict.py`, `test_production_artifact_plan.py`, `test_volume_read_contracts.py` and
`test_regional_memory_profile.py`. One villa-dependent id in the last module, which also fails on main, was
deselected.

Five were killed:
- the profile left out of the completion record;
- profiling on by default;
- a profiler created for a dry run;
- the `models_loaded` sample dropped;
- the `inference_complete` sample dropped.

Six survived. Five are not equivalent: each takes a sample where its phase name no longer describes it.
- **The profiler created after the model is built.** `before_models` then follows construction, which the profiler's
  record says it precedes.
- **`models_loaded` before the weights are loaded, or before the move to the device.** On a GPU, the weights the
  observation is named for are not yet on the device.
- **`inference_complete` before the blend, or before the last batch.** The last batch's activations and the blend's
  arrays then fall outside the inference phase.

#601's tests check the names and order of the four observations, but not their place among the work. Every one of
these mutants keeps the same four names in the same order.

One new test kills all five.
- **`test_memory_observations_follow_the_work_their_phases_name`** records, in one list, each sample and each step it
  brackets. The steps are model construction, the weights, the move to the device, each batch and the blend. The test
  requires the exact sequence: `before_models`, construction, weights, device, `models_loaded`, both batches, blend,
  `inference_complete`, `metadata_ready`.

The sixth survivor, **the profiler given the CPU device instead of the selected one**, needs CUDA to be told apart.
On this container's CPU the two are the same device. It is listed under what was not tested.

The module was format-clean, and stays so. The new test is appended in the module's section style, and the owner's
lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **`metadata_ready` follows the store's preparation.** #601's cleanup test fails the final sample, requires the
  staged store's level metadata to exist at that moment, and requires the previous outputs to survive.
- **The record is installed after the store.** #601 moved the record's staging into an `ExitStack` that is entered
  before the store's staging. Context managers close in reverse, so the store is installed first and the stack
  then installs the record, as #597 requires. That ordering is pinned by round #290's test.
- **Profiling does not change the output.** #601's opt-in test requires the same pixels with and without the flag,
  and no profiler when the flag is absent.
- **The report's limits are stated.** The record says that CPU peaks cover the process lifetime, that CUDA peaks
  cover only the selected device's PyTorch allocator, and that no capacity is guaranteed.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_production_predict.py` gives 30 passed, against 29 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the worktree's 1,153 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `2bd7150`, with 7,220 tests passed
  against 7,219: the new case.
- **The 332 test modules outside the suite** give the same 23 failing ids as on `2bd7150`, with the same 4,069
  passed, 150 skipped and 3 xfailed.
- **The doc audit**, run alone, lists the same unresolved references as on `2bd7150`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The production command and the profiler are unchanged.** Their mutants were run in a worktree, and the harness
  restored each one.
- **Merged since round #232's baseline, and not reviewed:** #602 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893 and #895 to #901.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
