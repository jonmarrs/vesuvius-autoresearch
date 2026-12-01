# Design and architecture review — the owner's #581, replacing regional NumPy arrays by rename

Date: 2026-12-01. Baseline: `093555a` (main after the owner's #718).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 07:13 UTC firing on 2026-12-01. Since round #272's merge, the owner merged #718, which rejects
missing chunks in regular proofreader label inputs. It is listed below for a later round.

It takes **#581**. Both regional commands saved the ink, fiber and blend-weight arrays with `np.save` straight over
their destinations, so an interrupted save truncated the old NPY. #581 added `save_regional_array`, which saved each
array into a sibling from `_stage_prediction_file`, with the suffix `.npy` and `allow_pickle=False`, and renamed it
into place after the helper's final path check.

A later merge, #585, replaced that function. Today the arrays are saved inside `stage_regional_outputs`, in
`predict.py`, which both commands use. Each array is still saved into a `.npy` sibling from `_stage_prediction_file`,
without pickling, and renamed into place when the outputs are published. So #581's behaviour is reviewed here as it
now stands. `predict.py` is not registered, so a defect could be fixed here. None was found.

## What changed

### A regional array is never written as a pickle (`tests/test_predict_checkpoint_loading.py`)

This round made 7 mutants of the array saves in `stage_regional_outputs`, as they stand on `093555a`. The 412 passing
tests of the four prediction modules and `test_predict_checkpoint_loading.py` killed 5:
- **Saving straight onto the destination**, for the probabilities and for the weights. #581's interrupted-save test,
  `test_interrupted_array_save_preserves_the_previous_run` today, catches both.
- **Not saving the weights at all.** The same test catches it: the save it interrupts never comes.
- **No `.npy` suffix on the staged sibling**, for the probabilities and for the weights. `np.save` then appends
  `.npy` to the name it is given, so the array lands in a second file and the empty sibling is published. For the
  probabilities, the same test catches it only by that second file, left beside the outputs when the fiber save is
  interrupted. For the weights, a test of `test_volume_inference_contracts.py` that loads them catches it.

The 2 that survived drop `allow_pickle=False`, for the probabilities and for the weights. For a float array the two
saves write the same bytes, and both commands pass float arrays. Only an object array tells them apart. One new test
function, 2 cases, kills both. It calls `stage_regional_outputs` directly with an object array, as the ink
probabilities and then as the blend weights, over a previous float NPY:
- the save is refused, as `np.save` refuses an object array when `allow_pickle=False`;
- the previous NPY keeps its bytes;
- no staged sibling is left in the folder.

Run first, its 2 cases alone kill all 7 mutants.

The module was format-clean, and stays so. The test imports `SimpleNamespace` and `stage_regional_outputs` inside
itself, so the owner's import lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **The weights are saved exactly when the run is a shard.** Both commands set `blend_weights` to `None` when
  `--num_parts` is 1, and record `blend_weight_path` only when it is more than 1. The memory-profile test checks
  the file for a shard and its absence otherwise.
- **The record names the weight file that was written.** Both use the plan's folder and stem, and
  `test_volume_inference_contracts.py` loads the weights through the record's `blend_weight_path`.
- **An interrupted save keeps the whole previous run.** Since #585, #581's test requires every previous file
  unchanged, the record included, where #581 required only the targeted NPY and an absent record. #585's audit
  entry says so.

## Observations for the owner (not changed)

- **The output family is still published file by file, as #585's audit entry says.** The NPY and grayscale PNG
  files are installed first, then the stores and the previews, so an interruption between two renames leaves new
  files beside old ones. The record, written last, is absent.

## Verification

- **The touched module.** `test_predict_checkpoint_loading.py` gives 7 passed, against 5 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 314 failing ids: round #272's 308, and 6 cases of the owner's new
  `test_unrecorded_undefined_fill_requires_all_chunks` from #718. They run the proofreader launcher, which stops
  here on villa's missing proofreader. The suite runs the touched module, and none of its ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #272. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `093555a`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`predict.py` is unchanged.** Its mutants were run in a worktree, against the 412 passing tests of the five
  modules, and then with the 2 new cases first. Three cases of those modules fail here with or without the mutants.
- **#581's function is gone, its behaviour is not.** The mutants are of today's code that does #581's job.
- **Merged since round #232's baseline, and not reviewed:** #582 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716 and #718.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
