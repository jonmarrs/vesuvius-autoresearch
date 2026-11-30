# Design and architecture review — the owner's #560, the single-model CT check before the model

Date: 2026-11-30. Baseline: `f1b3a06` (main after the owner's #669).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 08:13 UTC firing on 2026-11-30. Since round #249's merge, the owner merged #669, which reuses
production batch probabilities for blending. It is listed below for a later round.

It takes **#560**, the first of the owner's merges since round #232's baseline. Before #560, the single-model command
in `scripts/inference/predict.py` built the model and moved it to the device before it checked the region against
the CT's shape. #560 changes two things:
- **The region is checked against the CT's shape before the model is built.**
- **Automatic depth selection reuses its CT reader for inference.** Before, it opened a second one. The second reader
  could follow a retargeted level-0 link to another array, pairing one array's depth with another's voxels.
  Automatic selection now opens one strict reader and checks that its array is the planned one.

Later merges refined these checks:
- automatic selection compares both the root and the array with the plan;
- the reader opened for an explicit `--z` must be the planned array;
- the source selection is checked again before the region.

This round reviews #560's checks as they stand now. `predict.py` is not registered; no defect was found in it, so it
is unchanged.

## What changed

### The reader is held to the planned array (`tests/test_regional_resource_preflight.py`)

This round made 8 mutants of these checks. The 375 tests that pass here, of four modules that run the single-model
command or plan its artifacts, killed 6. Two new test functions, 2 cases, kill the other 2. Both change a path only
while the CT opens and put it back after, so only the rule under test can see the change.
- **With `--z` given, the reader that supplies the voxels must be the planned array.** The planned array's directory
  is swapped for a link to another array while it opens, then restored. The plan and a fresh selection of the URI
  both still name the planned array. Only the opened reader's own path shows another array, so its check alone
  refuses, before any model is built and with nothing written. This kills dropping that check.
- **Automatic depth selection opens the selected array, not the link again.** The level-0 link points elsewhere only
  while the reader opens, then points back. The reader opened the array the link had resolved to, so the run
  completes on that array. This kills reopening the group's root, which would follow the moved link.

No code changed. No defect was found.

## Verified, no change needed

- **The inference guide states the order the code follows.** The region is checked against the selected CT before
  the model is built. Automatic depth selection and inference share one reader, and a linked array that changes
  during planning stops the command before the model.
- **#560's own tests run here.** The out-of-bounds regions, the one-reader rule and the retargeted level 0 all pass.
  The retargeted link now gets the later message, "CT source selection changed".
- **The weights are checked on the CPU before the model moves to the device**, after the region check, so an
  out-of-bounds region allocates no device memory.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_regional_resource_preflight.py` gives 22 passed, against 20 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #249's run. It runs the touched
  module, and the 2 new cases pass in it.
- **The 322 test modules outside the suite** give the same 23 failing ids, with 3,794 passed and 3 xfailed, as in
  round #249.
- **The doc audit**, run alone, lists the same unresolved references as on `f1b3a06`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`predict.py` is unchanged.** Its mutants were run in a worktree, against the 375 tests that pass here of
  `test_regional_resource_preflight.py`, `test_volume_inference_contracts.py`, `test_regional_artifact_plan.py` and
  `test_production_artifact_plan.py`, and then the 2 new ones. The 2 that fail here need villa's structure-tensor
  source.
- **The mutants are a sample.** All 8 were run again with the new tests, and all 8 are killed.
- **Merged since round #232's baseline, and not reviewed:** #561, #562, #564 to #631, #633, #634, #636, #638, #640,
  #642, #643, #645, #647, #649, #651, #653, #655, #657, #660, #663, #667 and #669.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
