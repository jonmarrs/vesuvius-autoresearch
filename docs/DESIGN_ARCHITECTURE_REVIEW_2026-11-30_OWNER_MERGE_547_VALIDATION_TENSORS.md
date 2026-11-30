# Design and architecture review — the owner's #547, the trainer's validation tensor checks

Date: 2026-11-30. Baseline: `91b0b0a` (main after the owner's #651).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 00:12 UTC firing on 2026-11-30. Since round #241's merge, the owner merged four pull requests,
all listed below for later rounds:
- #592, which finishes the dense-snap comparison when a tercile has no distance;
- #598, which tightens #532's Studio skip tests;
- #643, finding 140's addendum 3;
- #651, which releases aligned probabilities between mirror passes.

It takes **#547**, which checks every pair the trainer's validation sends to its metrics. A new
`_validation_scoring_tensors` takes the batch, the probabilities and the targets. It refuses anything other than
finite floating-point probabilities in [0, 1] of the batch's own shape, and checks the targets with
`checkpoint_tools.validate_targets`. It returns float32 probabilities. The rest of #547:
- **Validation's default** now goes through `ink_probabilities`, which checks the logits before the sigmoid.
- **Each validation batch** is checked by the new function. A failed check counts as a failed batch, so the sample
  is incomplete and cannot support a promotion.
- **The periodic pixel AUC** checks each patch the same way, and its sample size must be a positive integer.

`scripts/training/` takes tests only. No defect was found in #547, so no code changed.

## What changed

### The scoring pair is tested on its own (`tests/test_autoresearch_measurement.py`)

This round made 13 mutants of #547's changes, and #547's tests that run here killed 9. Three new test functions, 3
cases, kill the other 4:
- **The pair must be the batch's own size**, even when the probabilities and the targets agree with each other.
  Otherwise the target check, which compares the two, would pass them.
- **A saturated half-precision probability is scored as float32.** Under autocast the probabilities can be float16,
  and a confident pixel's sigmoid rounds to exactly 0 or 1. Both ends are accepted, the result is float32, and a 3D
  target gains its channel.
- **An incomplete validation sample** blocks promotion with the reason "failed batches", which now covers a failed
  tensor check as well as a failed read.

No code changed. No defect was found.

## Verified, no change needed

- **The periodic AUC still scores against binary labels.** #547 passes the checked float targets where it used to
  pass `t > 0.5`, but `pooled_pixel_auc` thresholds its labels at 0.5 itself. A pseudo-label's 128/255 band is still
  scored as ink.
- **A failed check is a failed batch, not a crash.** The checks run inside the batch's `try`, so one bad batch
  counts against completeness and validation goes on. #547's tests check this for malformed probabilities and
  targets.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_autoresearch_measurement.py` gives 157 passed and 3 failed, against 154 and 3
  before. The 3 are among the suite's known failing ids.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #241's run. It runs the touched module,
  and the 3 new cases pass in it.
- **The 322 test modules outside the suite** give the same 23 failing ids.
  - 3,785 passed, against round #241's 3,761, with the owner's new tests from #592, #598 and #643.
  - 3 xfailed, one fewer: #592 fixed the dense-snap defect a strict xfail pinned, a tercile with no finite distance,
    and its test now passes.
- **The doc audit**, run alone, lists the same unresolved references as on `91b0b0a`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`train.py` is unchanged.** Its mutants were run in a worktree, against the 154 tests of the touched module that
  pass here, and then the 3 new ones. The 3 that fail here are among the suite's known failing ids.
- **The mutants are a sample.** All 13 were run again with the new tests, and all 13 are killed.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, #549, #551, #553, #555,
  #557 and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #631, #633, #634, #636, #638, #640,
  #642, #643, #645, #647, #649 and #651.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
