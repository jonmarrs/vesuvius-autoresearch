# Design and architecture review — the owner's #564, the single model's weights before the device

Date: 2026-11-30. Baseline: `8523d5e` (main after the owner's #675).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 11:12 UTC firing on 2026-11-30. Since round #252's merge, the owner merged #675, which bounds
the proofreader's TIFF snapshot memory. It is listed below for a later round.

It takes **#564**. The single-model command in `scripts/inference/predict.py` used to move its model to the device and
then load the checkpoint's weights, so a checkpoint whose weights did not fit had already allocated device memory.
#564 builds the model, loads its weights strictly on the CPU, releases the checkpoint's state, and only then moves the
model to the device and switches it to evaluation mode. #562's ensemble fixture became one test over both regional
commands.

`predict.py` is not registered; no defect was found in it, so it is unchanged.

## What changed

### The single model's load and mode are tested (`tests/test_volume_inference_contracts.py`)

This round made 4 mutants of #564's three lines. The 371 tests that pass here, of four modules that run the regional
commands, killed 2. Two new test functions, 4 cases, kill the other 2:
- **The single model's weights must name exactly its parameters.** A checkpoint whose weights miss a key, or carry
  one the model lacks, is refused at the CPU load. Nothing is moved to the device, and nothing is written. The shape
  mismatch in #564's test fails even a lenient load, so loading with `strict=False` passed every existing test.
- **Every regional model predicts in evaluation mode.** Each forward pass, in the single and the ensemble command,
  records that its model is not in training mode. A model left training would apply dropout to every tile it
  predicts. The stand-in model has no dropout, so dropping the switch to evaluation mode passed every existing test.

The evaluation-mode test also kills the same mutant in the ensemble command, which was checked by hand.

No code changed. No defect was found.

## Verified, no change needed

- **The checkpoint's state is released before the transfer.** The existing tests fail if the state is kept past
  the transfer, or if the model moves before its weights load.
- **The audit entry states what the code does.** The single-model command checks the complete weights on the CPU
  and releases the checkpoint before it transfers the model.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_volume_inference_contracts.py` gives 211 passed, 19 skipped and 2 failed, against
  207, 19 and 2 before. The 2 need villa's structure-tensor source, and are among the suite's known failing ids.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - `format` is clean on the new tests. The module's four older lines that `format` would rewrap are left as they
    are, as in round #248.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #252's run. It runs the touched
  module, and the 4 new cases pass in it.
- **The 322 test modules outside the suite** give the same 23 failing ids, with 3,795 passed and 3 xfailed, as in
  round #252.
- **The doc audit**, run alone, lists the same unresolved references as on `8523d5e`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`predict.py` is unchanged.** Its mutants were run in a worktree, against the 371 tests that pass here of
  `test_volume_inference_contracts.py`, `test_regional_resource_preflight.py`, `test_regional_artifact_plan.py` and
  `test_regional_memory_profile.py`. The 3 that fail here need villa's structure-tensor source.
- **The mutants are a sample.** All 4 were run again with the new tests, and all 4 are killed.
- **Merged since round #232's baseline, and not reviewed:** #565 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #660, #663, #667, #669, #671, #673 and #675.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
