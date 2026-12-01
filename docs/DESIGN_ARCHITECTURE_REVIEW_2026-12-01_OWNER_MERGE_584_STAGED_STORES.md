# Design and architecture review — the owner's #584, preparing the regional stores before replacing outputs

Date: 2026-12-01. Baseline: `ca12740` (main after the owner's #726).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 10:13 UTC firing on 2026-12-01. Since round #275's merge, the owner merged #726, which streams
recorded label checks over stored chunks. It is listed below for a later round.

It takes **#584**. After #583, an interrupted Zarr encode kept its own store, but the run had already invalidated
the previous record and replaced NumPy and PNG files. #584 added `stage_regional_zarr`, which builds the ink and
fiber stores before anything is replaced:
- **Each command** prepares its stores first, with the label and the CT source that each store records.
- **After encoding**, the commands check the CT source selection and the output paths again. The single command
  also checks the uncertainty mask's destination again.
- **Only then** is the previous record invalidated, the files written and the stores installed.

A later merge, #585, replaced `stage_regional_zarr` with `stage_regional_outputs`, in `predict.py`, which stages the
arrays, PNGs and previews as well. Today the rechecks come after all of that preparation, just before the previous
record is invalidated. So #584's behaviour is reviewed here as it now stands. `predict.py` and `ensemble_predict.py`
are not registered, so a defect could be fixed here. None was found.

## What changed

### What the stores record, and the mask's destination checked again (`tests/test_regional_artifact_plan.py`)

This round made 8 mutants of these lines, as they stand on `ca12740`. The 422 passing tests of the five prediction
modules killed 5:
- **Dropping the CT source recheck after staging**, in either command. The tests of rounds #262 and #263, which
  retarget the CT link while the outputs are staged, catch them.
- **Dropping the output path recheck after staging**, in either command. The tests of rounds #259 and #261, which
  retarget a checkpoint link after staging, catch them.
- **Publishing each store as soon as it is staged.** The interrupted NPY test catches it, since the ink store is
  then replaced before the fiber NPY's save is interrupted.

Three survived. Two new test functions, 3 cases, kill all 3:
- **Each regional store names its prediction and its CT source.** In each command, the ink and fiber stores'
  multiscale name and `meta.json` name are the command's label, "Ink Prediction region" or "Ensemble ink" and so
  on. `meta.json`'s `source_uri` is the CT the run was given. Without the label, or without the source, a store
  was still written and no test looked.
- **A mask replaced while staging is refused before anything else is replaced.** After a first run of the single
  command with the mask export, the mask is replaced by a 2D Zarr array while the record is being staged. The run
  is refused as not a bare 3D Zarr array, and every output beside the mask keeps its bytes, the record included.

The mask case needed care. The plan's own recheck, just before, also checks the mask's tree. So a link put into the
mask is refused there, and a first version of this test, which used a link, left the mutant alive. Only the mask's
own check requires a bare 3D array. Without that recheck, the mask's check still runs when the mask is published.
But that is after the NPY and PNG files, the stores and the previews are installed, and after the previous record
is invalidated. So the run is refused with the same message, but the previous run is gone.

The module was not format-clean before, so the new tests are appended as a separately formatted block, and the
owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **The mask's destination is checked at four points**: at planning, when the mask is staged, after every output
  is staged, and when the mask is published. Only the third keeps the previous run when the mask is replaced after
  it was staged.
- **The stores record the run's position.** `test_complete_region_has_no_black_edges_and_consistent_exports` checks
  each store's scale and translation, so the origin and voxel size each command passes are already pinned.

## Observations for the owner (not changed)

- **The ensemble's store labels do not name the region.** The single command labels its stores "Ink Prediction"
  and "Fiber Prediction" followed by the artifact stem. The ensemble's are "Ensemble ink" and "Ensemble fiber", so
  two ensemble stores opened side by side carry the same name. The new test records each command's labels as they
  are.
- **The output family is still published file by file, as #585's audit entry says.**

## Verification

- **The touched module.** `test_regional_artifact_plan.py` gives 134 passed, against 131 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    appended block.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 323 failing ids: round #275's 321, and 2 cases of the owner's new
  `test_recorded_scan_skips_missing_chunks_when_inventory_covers_grid_count` from #726. They run the proofreader
  launcher, which stops here on villa's missing proofreader. The suite runs the touched module, and none of its ids
  fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #275. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `ca12740`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Both commands are unchanged.** Their mutants were run in a worktree, against the 422 passing tests of the five
  modules, and then with the 3 new cases first. Three cases of those modules fail here with or without the mutants.
- **#584's function is gone, its behaviour is not.** The mutants are of today's code that does #584's job.
- **Merged since round #232's baseline, and not reviewed:** #585 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721,
  #723 and #726.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
