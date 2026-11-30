# Design and architecture review — the owner's #559, depth bands for the arrays actually read

Date: 2026-11-30. Baseline: `2af92f3` (main after round #247's merge).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 06:13 UTC firing on 2026-11-30. The owner merged nothing new since round #247's merge.

It takes **#559**, which makes the depth-band matcher in `core/inference_constants.py` decide identity by the array
the reader opens. A checkpoint's `depth_band` names slices of its own labeled volumes. Prediction and UA-MT apply it
only to a volume that is one of them. Before #559, the matcher treated a path ending in `0` as its parent. So:
- a linked level 0 lost the band, and a prediction window started at Z=2 rather than Z=1;
- a separate bare array stored in a directory named `0` under another took that array's band.

#559 changes the matcher and its live caller:
- **Local keys** are the array `select_local_zarr_array` selects, as in round #247's review. The lexical root and
  level-0 match stays only for a store that is not there.
- **`depth_band_for`** takes an optional `recorded_base_dir`. By default, recorded relative paths still resolve in
  the working directory or this checkout.
- **UA-MT's `unlabeled_dataset`** passes the live working directory as that base, and matches only the normalized
  `uris` and `val_uri`. The deprecated `uri` is no longer consulted.

`scripts/training/` takes tests only. `core/inference_constants.py` is not registered; no defect was found in it, so
it is unchanged.

## What changed

### The matcher's two identity rules are tested (`tests/test_volume_inference_contracts.py`)

This round made 9 mutants of #559's changes. The 575 tests that pass here, of eight modules that use depth bands,
killed 7. Two new test functions, 2 cases, kill the other 2:
- **The volume read is named in the working directory only.** A recorded path may also be looked up in this
  checkout, but a relative target names what is read here. The test has a `ct.zarr` in both the working directory
  and the checkout, and a band recorded for the checkout's. The working directory's `ct.zarr` does not take that
  band, and the checkout's own path does. This kills resolving the target in the checkout too.
- **A missing level 0 under an existing store is not that store.** The lexical match is kept only when the store
  itself is missing. For an existing bare array, `present.zarr/0` does not take `present.zarr`'s band, while
  `absent.zarr/0` still takes `absent.zarr`'s. This kills keeping the lexical match whenever the level 0 is missing.

No code changed. No defect was found.

## Verified, no change needed

- **The guides state what the matcher does.** Prediction's guide says local identity follows the selected array,
  linked level 0 included. The training-data guide says UA-MT applies the band when an unlabeled path selects a
  configured labeled array, resolved in the live working directory, from the normalized `uris`.
- **#559's fixtures run here.** The linked-level prediction window, the UA-MT read range through a file URI to a
  linked group, the two live-config cases and the separate bare arrays all pass in this container.
- **The other callers keep the default bases.** `predict.py`, the active-learning sampler and `measure_ink_auc.py`
  call `depth_band_for` without `recorded_base_dir`, so a recorded relative path still resolves in the working
  directory or this checkout, as their configs were written.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_volume_inference_contracts.py` gives 205 passed, 19 skipped and 2 failed, against
  203, 19 and 2 before. The 2 need villa's structure-tensor source, and are among the suite's known failing ids.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - `format` is clean on the new tests. The touched module already had four older lines that `format` would
    rewrap; they are left as they are.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #247's run. It runs the touched
  module, and the 2 new cases pass in it.
- **The 322 test modules outside the suite** give the same 23 failing ids, with 3,785 passed and 3 xfailed, as in
  round #247.
- **The doc audit**, run alone, lists the same unresolved references as on `2af92f3`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **#559's code is unchanged.** Its mutants were run in a worktree, against the 575 tests that pass here of the
  eight modules, and then the 2 new cases. The 21 that fail here all need villa: 18 its `find_valid_patches`, 2 its
  structure-tensor source, and 1 its training transforms.
- **The mutants are a sample.** All 9 were run again with the new tests, and all 9 are killed.
- **#559 closes the list from round #182.** Of the owner's merges reviewed since then, only #519's `audit_pickle.py`
  remains.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #631, #633, #634, #636, #638, #640,
  #642, #643, #645, #647, #649, #651, #653, #655, #657, #660 and #663.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
