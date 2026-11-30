# Design and architecture review — the owner's #557, the linked Zarr arrays in the training checks

Date: 2026-11-30. Baseline: `ac7259b` (main after the owner's #663).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 05:12 UTC firing on 2026-11-30. Since round #246's merge, the owner merged #663, which reuses
the blend accumulators in regional shards. It is listed below for a later round.

It takes **#557**, which makes the training setup checks see the array the reader will open. Before #557, two
configured Zarr groups whose level-0 links pointed at one array passed the holdout split check. A linked group used
as labeled or UA-MT input then reached Torch setup while the reader read the holdout array. #557 changes this:
- **`select_local_zarr_array`** in `core/volume_paths.py` picks a bare array, or else level 0 when level 0 is an
  array, using only the filesystem. The volume wrapper's `local_volume_array_path` now uses it too, so the checks
  and the reader select alike.
- **The split check** compares each configured root and its selected array with the holdout's root and array.
- **The checkpoint guard** protects each CT input's selected array as well as its root.

`scripts/training/` takes tests only. `core/volume_paths.py` and the wrapper are not registered; no defect was found
in them, so they are unchanged.

## What changed

### The selector is tested as the reader uses it (`test_training_split.py`, `test_volume_read_benchmark_contracts.py`)

This round made 11 mutants of #557's changes. The 847 tests that pass here, of eleven modules that use the selector
or the checks, killed 8. Two new test functions, 4 cases, kill the other 3.

`select_local_zarr_array` is tested in the split check's module, which CI's portable profile runs without Zarr:
- **A bare array named relative to the working directory** is returned as its resolved path. This kills not
  resolving the root.
- **A link to a bare array** is returned as the array it points to. This kills the same mutant.
- **A level 0 that is only a group** is not selected; the group itself is returned. This kills selecting any level-0
  directory.

The reader's `local_volume_array_path`, which the proofreader launcher and the benchmark also use, is tested beside
the reader:
- **A percent-encoded file URI of a group** whose level 0 links to an array is decoded and returns that array. This
  kills not decoding the URI before selecting.

No code changed. No defect was found.

## Verified, no change needed

- **The workspace guide states what the checks compare.** The split check compares the configured root and the
  resolved array, a linked level 0 included. The checkpoint guard protects the resolved array as well as the root.
- **The selection is stat-only.** It checks whether `.zarray` exists and resolves paths; it opens no array, as the
  split check's docstring and the guide say.
- **A bare array wins over an unused level 0**, as #557's own test checks, and as the reader opens it.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched modules.** `test_training_split.py` gives 120 passed, against 117 before, and
  `test_volume_read_benchmark_contracts.py` 90, against 89.
- **CI's portable profile**, 20 modules with only NumPy and pytest installed, gives 643 passed. It was run here in
  a fresh environment from `requirements/ci-cpu.txt`, as the workflow builds it.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched modules.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #246's run. It runs both touched
  modules, and the 4 new cases pass in it.
- **The 322 test modules outside the suite** give the same 23 failing ids, with 3,785 passed and 3 xfailed, as in
  round #246.
- **The doc audit**, run alone, lists the same unresolved references as on `ac7259b`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **#557's code is unchanged.** Its mutants were run in a worktree, against the 847 tests that pass here of the
  eleven modules, and then the 4 new cases. The 62 of those modules' tests that fail here all need villa:
  16 its `find_valid_patches`, 14 its proofreader, and 32 its test-time augmentation or structure-tensor source.
- **The mutants are a sample.** All 11 were run again with the new tests, and all 11 are killed.
- **The first push failed CI's portable profile.** Its test imported the reader, which needs Zarr, in a module the
  profile runs without it. The selector cases now call the stat-only selector, and the file-URI case moved beside
  the reader. The failure was reproduced, and the fix checked, in a fresh portable environment.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py` and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #631, #633, #634, #636, #638, #640,
  #642, #643, #645, #647, #649, #651, #653, #655, #657, #660 and #663.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
