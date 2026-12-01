# Design and architecture review — the owner's #583, staging the VC3D Zarr export before replacing it

Date: 2026-12-01. Baseline: `903af29` (main after the owner's #723).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 09:13 UTC firing on 2026-12-01. Since round #274's merge, the owner merged #723, which checks
canonical coverage for invalid proofreader label fill. It is listed below for a later round.

It takes **#583**. The shared VC3D writer wrote level 0 straight into the previous store, so an interrupted chunk
write left the old store with changed pixels. #583 builds the store in a sibling from `staged_directory`, and
installs it by rename:
- **Before staging**, `_retain_vc3d_entries` checks the previous store's tree. It refuses a level 0 that is not a
  directory, and copies every other entry but the metadata files into the staging folder.
- **The metadata.** `.zattrs` and `meta.json` are written anew. A previous `.zmetadata` index is regenerated, so
  it does not report the old level 0's shape.
- **Before the rename**, the previous store's tree is checked again. The metadata files and the root take the
  previous modes.
- **`staged_directory`** takes a `prefix`, so a long store name still leaves room for the staging folder's name.

The code now sits in `stage_vc3d_zarr`, the context manager that `save_vc3d_zarr`, both regional commands and
`production_predict.py` use. #583's checks run before staging and on exit. `predict.py` and
`src/vesuvius_autoresearch/core/new_artifacts.py` are not registered, so a defect could be fixed here. None was found.

## What changed

### The previous store's checks, retained modes and missing metadata (`tests/test_predict_checkpoint_loading.py`)

This round made 17 mutants of these lines, as they stand on `903af29`. The 454 passing tests of the five prediction
modules, `test_production_predict.py` and `test_file_modes.py` killed 9. #583's own replacement test,
`test_replacing_vc3d_level_zero_preserves_other_entries_and_modes`, kills all 9:
- not retaining directories, files, or anything at all;
- not treating a previous `.zmetadata` as consolidated, not listing it among the metadata files, or not
  regenerating it;
- not giving the metadata files or the root their previous modes;
- the default staging prefix, which its 249-character store name makes too long.

Of the 8 that survived, 3 are equivalent (below). Four new test functions, 6 cases, kill the other 5:
- **A link in the previous store is refused before it is replaced.** A link there when staging begins is refused
  before anything is staged, which the second check alone would not do. A link made while the replacement is staged
  is refused before the rename, which the first check alone would not do. In both cases the store keeps its level 0,
  the link and its target are as they were, and no staging folder is left.
- **A previous level 0 that is a file is refused** before anything is staged, and the file is left as it was.
- **A retained file keeps its mode.** A script kept beside the generated level stays executable, which a plain copy,
  made with the default mode for new files, never is.
- **A previous store without `.zattrs`, or without `meta.json`, is still replaced.** Only the metadata files the
  previous store has give their modes, and the replacement has both.

The module was format-clean, and stays so. The tests use its existing imports, and import the rest inside
themselves, so the owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **Three mutants are equivalent.**
  - Not checking each metadata file before staging, and not checking it again before the rename: each check runs
    right after `validate_output_tree`, which already checks every file in the store, the metadata included.
  - Copying the metadata files with the other entries: `.zattrs` and `meta.json` are then written anew,
    `.zmetadata` is regenerated, and all three take the previous modes on exit. The published files are the same.
- **A store's own staging folder is not left behind.** The interrupted-Zarr test of `test_regional_artifact_plan.py`
  checks that no `.prediction-zarr-*` folder remains after a failure.

## Observations for the owner (not changed)

- **A retained level describes the previous run.** #583's test keeps a previous level `1` while level 0 is replaced.
  The new `.zattrs` lists only level 0, so the retained level is no longer part of the multiscale pyramid, and its
  pixels are the previous prediction's. #583 keeps such entries on purpose. A reader that lists the store's arrays,
  rather than its multiscales, still finds it.
- **The store is replaced by two renames, as #583's audit entry says.** Between them the previous store sits in the
  workspace, and a failed rollback leaves it there and says so.

## Verification

- **The touched module.** `test_predict_checkpoint_loading.py` gives 13 passed, against 7 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 321 failing ids, against round #274's 318. The owner's #723
  replaced the failing `test_recorded_dense_labels_allow_an_unused_out_of_range_fill` with
  `test_recorded_out_of_range_fill_requires_all_label_chunks`, whose 4 cases also fail. All run the proofreader
  launcher, which stops here on villa's missing proofreader. The suite runs the touched module, and none of its ids
  fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #274. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `903af29`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Both files are unchanged.** Their mutants were run in a worktree, against the 454 passing tests of the seven
  modules, and then with the 6 new cases first. Three cases of those modules fail here with or without the mutants.
- **The new tests call the writer directly.** The regional commands reach these checks only after their output
  plan has checked the previous store's tree, so their runs cannot tell the writer's own checks apart.
- **Merged since round #232's baseline, and not reviewed:** #584 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721
  and #723.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
