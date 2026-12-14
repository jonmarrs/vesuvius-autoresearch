# Design and architecture review — the owner's #620, logits released between mirror passes

Date: 2026-12-14. Baseline: `961904a` (main after round #313's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 00:12 UTC firing on 2026-12-14. The firings from 01:12 to 12:12 are left for later rounds.
Since round #313's baseline, main gained only round #313's own record.

It takes **#620** (2026-11-29), the next merge in order. Regional single-model and ensemble prediction share
`multitask_probabilities`. It runs the model on a tile and, with test-time augmentation, on three mirrored copies,
then averages the probabilities with each mirror undone. Before #620 the loop body called the model, validated its
output and took the sigmoids inline. The previous view's ink and volumetric fiber logits stayed bound to the loop's
names until the next forward returned, so each later forward began with the last view's logits still held.

#620 moved one view's work into `_multitask_view_probabilities`. It calls the model, then checks:
- that the output is a tuple of two;
- that each is a finite floating-point tensor;
- that ink is (B, 1, H, W) and fiber is (B, 1, Z, H, W) with Z of at least 1, matching the batch and the tile.

It returns the sigmoid of ink and of fiber's depth mean, so the logits are dropped when the call returns. #620
measured 4.25 MiB of previous logits at the start of each later forward on a 16-by-256-by-256 float32 tile, and none
after. It added a test that the model never sees an earlier view's logits still alive.

Later merges built on the helper:
- #623 checks finiteness with `all_finite`, from extrema;
- #651 releases each view's aligned probabilities before the next forward;
- #653 returns a single view's probabilities without a division;
- #655 skips fiber's probability for ink-only exports, but still validates fiber's logits;
- #657 sums the views in place when gradients are off.

#620's checks are otherwise unchanged in today's helper. None of this code is registered.

## What changed

One test (13 cases) added to `tests/test_volume_inference_contracts.py`. No other file changed, and no owner line
changed.

This round made 23 mutants of #620's part of today's code, in `_multitask_view_probabilities` and the mirror loop
that calls it. It ran them against the 50 test modules that reach the inference helpers or the regional predictors:
2,069 passed and 28 skipped, with 147 ids deselected that fail on main in this container for want of villa. Ten are
killed:
- **not checking finiteness**, or **checking ink alone**;
- **not checking ink's shape**;
- **fiber's depth maximum** in place of its mean;
- **keeping the last view's logits** on the helper;
- **two mirrors** in place of three;
- **not undoing ink's mirror**, or **fiber's**;
- **keeping a view's aligned ink**, or **its fiber**, past the next forward.

Thirteen survived, every one in the output guards:
- **any sequence** in place of a tuple, and **a length check that lets a third output through**;
- **no tensor check**, and **no floating-point check**;
- **ink's batch size unchecked**;
- **fiber's rank unchecked**, or **checked only from below**;
- **fiber's batch and channel unchecked**, or **each checked alone**;
- **an empty depth axis allowed**;
- **fiber's plane unchecked**, or **its height alone**.

The existing tests give the guards three malformed outputs: NaN ink, NaN fiber, and two-channel ink. Several of the
survivors would not fail loudly:
- **Integer logits.** `torch.sigmoid` promotes an integer tensor to float, so without the floating-point check integer
  logits would become probabilities.
- **No depth axis.** A fiber head that returned (B, 1, H, W) would be averaged over height. Both regional predictors
  add the tile's fiber plane into a tile-sized sum, and the one row left broadcasts across the tile without an error.
  A check with the single-model predictor's accumulation gave a tile whose rows were all the same.
- **An empty depth axis.** An empty tensor passes the finiteness check, and its depth mean is NaN. It would be refused
  only when the blend is normalized, after the whole region has run, as a nonfinite blend rather than a malformed
  model.

The new test, **`test_malformed_mirror_pass_outputs_are_refused_on_the_first_pass`**, gives
`multitask_probabilities` thirteen malformed outputs for a two-sample batch of three slices:
- **a list, a third output, and a lone ink output**;
- **a NumPy ink array, integer ink, and integer fiber**;
- **ink of the wrong batch**;
- **fiber without its depth axis, and with a sixth axis**;
- **fiber of the wrong batch, and with two channels**;
- **fiber with no slices**;
- **fiber of the wrong width**.

Each must be refused with the helper's own message, on the first view, before any mirrored forward runs. With it,
all 23 mutants are killed:
- the list kills the any-sequence mutant, and the third output the length mutant;
- the NumPy array kills the tensor mutant, and integer ink the floating-point mutant;
- ink of the wrong batch kills the ink batch mutant;
- fiber without its depth axis and with a sixth axis kill the two rank mutants;
- fiber of the wrong batch and with two channels kill the three head mutants;
- fiber with no slices kills the empty-depth mutant, and the wrong width both plane mutants.

## Verified, no change needed

- **The logits are dropped when the call returns.** `outputs`, `ink` and `fiber` are the helper's locals, and only the
  two probabilities return. #620's test, which #651 extended to the aligned probabilities, holds weak references to
  every view's logits. It asserts that each is gone before the next forward and at the end. The mutant that keeps
  the last view's outputs on the helper first fails
  `test_regional_predictors_release_models_before_blend_normalization`. Run alone, #620's test kills it too.
- **Both callers run under `no_grad`.** With gradients on, a probability's autograd graph would keep its logits.
  Regional single-model and ensemble prediction both call the helper inside `torch.no_grad()`.
- **A refused view adds nothing.** Every check runs before the sigmoids, and the first view is checked before any
  mirrored forward. The new test counts one model call for each malformed output.
- **Mirrors are undone before the average.** Each later view flips the batch and its probabilities on the same axes,
  and a flip is its own inverse. `test_spatial_mirrors_are_undone_before_probability_average` uses a model that is not
  mirror-equivariant, so a missing undo is observable, and it kills both such mutants.
- **Fiber is averaged over depth before the sigmoid**, as before #620. The maximum mutant is killed.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 50 modules** above give 2,082 passed and 28 skipped with the new cases (2,069 before), with the same 147
  villa-dependent failures as main's full runs.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves the added
    lines unchanged. The test file was not format-clean before this round, and its other lines are left as they were.
  - Mypy is clean over the worktree's 1,185 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 269 modules, includes the changed module. It gives the same 397 failing ids as
  on `961904a`, with 8,262 passed against main's 8,249 (the 13 new cases).
- **The 317 test modules outside the suite** give the same 23 failing ids as on `961904a`, with the same
  3,936 passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 40 failing ids as on
  `961904a`, with the same 735 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `961904a`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #621 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009 and #1011 to #1019.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
