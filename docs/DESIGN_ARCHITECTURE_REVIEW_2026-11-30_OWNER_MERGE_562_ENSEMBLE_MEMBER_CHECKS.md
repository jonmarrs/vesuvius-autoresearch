# Design and architecture review — the owner's #562, the ensemble's member checks before each model

Date: 2026-11-30. Baseline: `876a254` (main after the owner's #673).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 10:12 UTC firing on 2026-11-30. Since round #251's merge, the owner merged #673, which streams
the proofreader's source fingerprints. It is listed below for a later round.

It takes **#562**. Before it, `scripts/inference/ensemble_predict.py` built every member and moved it to the device,
then checked that the members agree. #562 makes the command:
- check every checkpoint path before loading any;
- load the checkpoints one at a time on the CPU, and compare each member with those before it before building it:
  - the patch size and voxel size must match;
  - ridge-enabled members must share one ridge sigma;
  - a ridge-enabled member must have the ensemble's full depth;
- load each member's weights strictly on the CPU before moving it to the device.

Later merges kept these checks and added the checkpoint capture and the artifact plan around them. This round reviews
the checks as they stand now. The script is not registered; no defect was found in it, so it is unchanged.

## What changed

### A member's weights must be exactly its model's (`tests/test_volume_inference_contracts.py`)

This round made 10 mutants of these checks. The 369 tests that pass here, of four modules that run the ensemble or
plan its artifacts, killed 9. One new test function, 2 cases, kills the last:
- **A second member whose weights are missing a key, or carry one the model does not have, is refused.** The load
  fails before that member reaches the device, and nothing is written. #562's own fixture uses a weight of the wrong
  shape, which even a lenient load refuses. So loading with `strict=False` passed every existing test, and these two
  cases fail it.

No code changed. No defect was found.

## Verified, no change needed

- **The audit entry states what the code does.** Every path is checked first, then the checkpoints load one at a
  time and each is compared before its model is built. Earlier compatible members can already be on the device
  when a later one fails, as the entry says.
- **Each ridge rule is held by its own test.** #562's tests kill dropping the first ridge member's depth check and
  dropping the current member's, each on the member order that needs it.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_volume_inference_contracts.py` gives 207 passed, 19 skipped and 2 failed, against
  205, 19 and 2 before. The 2 need villa's structure-tensor source, and are among the suite's known failing ids.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - `format` is clean on the new test. The module's four older lines that `format` would rewrap are left as they
    are, as in round #248.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #251's run. It runs the touched
  module, and the 2 new cases pass in it.
- **The 322 test modules outside the suite** give the same 23 failing ids, with 3,795 passed and 3 xfailed, as in
  round #251.
- **The doc audit**, run alone, lists the same unresolved references as on `876a254`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`ensemble_predict.py` is unchanged.** Its mutants were run in a worktree, against the 369 tests that pass here of
  `test_volume_inference_contracts.py`, `test_regional_resource_preflight.py`, `test_regional_artifact_plan.py` and
  `test_regional_memory_profile.py`. The 3 that fail here need villa's structure-tensor source.
- **The mutants are a sample.** The survivor was run again with the new test, and it is killed.
- **Merged since round #232's baseline, and not reviewed:** #564 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #660, #663, #667, #669, #671 and #673.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
