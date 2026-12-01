# Design and architecture review — the owner's #587, preparing the completion record before publication

Date: 2026-12-01. Baseline: `40b44ec` (main after the owner's #732).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 13:16 UTC firing on 2026-12-01. Since round #278's merge, the owner merged #732, which walks
stored regular proofreader label chunks. It is listed below for a later round.

It takes **#587**. After #586, an interrupted JSON encode or a failed temporary write of the completion record came
after both commands had removed the old record and installed the new outputs. #587 split the record writer:
- **`stage_prediction_metadata`**, in `predict.py`, encodes and writes the record in a sibling, and installs it on
  exit.
- **`write_prediction_metadata`** prepares and installs at once, for standalone writers.
- **Both commands** stage the record with the other outputs, in the outermost stack, so it is installed last.
- **Optional coherence** rewrites the published record with its score, through the same staging.
- **The memory profile** takes its `metadata_ready` observation while the record is staged.

`predict.py` and `ensemble_predict.py` are not registered, so a defect could be fixed here. None was found.

## What changed

### The record's coherence rewrite, and its place after the mask (`tests/test_regional_artifact_plan.py`)

This round made 5 mutants of these lines, as they stand on `40b44ec`. The 503 passing tests of the five prediction
modules and `test_uncertainty_handoff.py` killed 2:
- **Installing the record as soon as it is staged.** Each command then removes it when it invalidates the previous
  record, so the first full run that reads its record fails.
- **Not taking the `metadata_ready` observation.** `test_profile_is_opt_in_and_preserves_predictions` catches it.

Three survived. Two new test functions, 3 cases, kill all 3:
- **A coherence score rewrites the published record, or leaves it.** The single command runs with
  `--compute_coherence`, and a stand-in module takes the place of Villa's scorer through `sys.modules`. A score of
  0.25 reaches the record. A NaN score, which the record cannot encode, leaves the published record without a
  score, and no staged copy. This kills not rewriting the record, and rewriting it without the score.
- **The record is installed after the proofreader mask.** With the mask export, the last two installs into the
  output folder are the mask and then the record. This kills swapping the record's stack and the mask's, which
  installs the record first.

The coherence tests already in `test_volume_inference_contracts.py` need Villa's pinned scorer, and are skipped
here. One of them, `test_preview_ct_lifetime_follows_last_consumer` with coherence, checks the record's score, so
on a checkout with Villa it would catch the first two. The stand-in lets this container check the rewrite too.
Round #277's order test ran without the mask, so it could not see the mask's place.

The module was not format-clean before, so the new tests are appended as a separately formatted block, and the
owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **A failure while the record is prepared keeps the whole previous run.** #587's test makes the encode fail, then
  a partial temporary write, in both commands, after changing the weights, and compares the whole output folder.
- **A failed coherence rewrite only loses the score.** The rewrite runs after the record is published, inside the
  command's `except Exception`. The NaN case shows the published record stays as it was.

## Observations for the owner (not changed)

- **The coherence rewrite replaces a complete record with another.** Between the two installs, readers see a record
  without the score. That is the documented order: `VOLUME_INFERENCE.md` says optional coherence records a later
  observation.

## Verification

- **The touched module.** `test_regional_artifact_plan.py` gives 139 passed, against 136 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    appended block.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 331 failing ids as round #278. The owner's #732 added
  no failing case here. The suite runs the touched module, and none of its ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #278. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `40b44ec`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Both commands are unchanged.** Their mutants were run in a worktree, against the 503 passing tests of the six
  modules, and then with the 3 new cases first. Three cases of those modules fail here with or without the mutants.
- **Merged since round #232's baseline, and not reviewed:** #588 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721,
  #723, #726, #728, #730 and #732.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
