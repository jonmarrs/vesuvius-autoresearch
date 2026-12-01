# Design and architecture review — the owner's #579, publishing a prediction record by rename

Date: 2026-12-01. Baseline: `9a4d2a6` (main after the owner's #714).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 05:12 UTC firing on 2026-12-01. Since round #270's merge, the owner merged #714, which rejects
known invalid sparse proofreader fill before decoding. It is listed below for a later round.

It takes **#579**. An interrupted write of a prediction's JSON record left it truncated, and a failed optional
coherence update replaced a valid record with a truncated one. #579 added `staged_file` to
`src/vesuvius_autoresearch/core/new_artifacts.py`:
- **The write.** It creates the destination's folder and writes a hidden sibling in that folder.
- **On success** it sets the replacement's mode and renames the sibling over the destination.
- **On failure** it removes the sibling, so the destination is left as it was.

`predict.py` writes its records through it, and refuses an existing destination that is a link before the rename.
Neither file is registered, so a defect could be fixed here. None was found.

## What changed

### A record is not published over a link (`tests/test_predict_checkpoint_loading.py`)

This round made 6 mutants of these lines, as they stand on `9a4d2a6`. The 579 passing tests of ten modules that
reach `staged_file` killed 5:
- not creating the folder;
- not setting the mode;
- not removing the sibling on failure;
- writing the sibling elsewhere;
- `rename` for `replace`, which the production command's test of a failing `replace` catches.

The one that survived drops `predict.py`'s refusal of a destination that is a link. Full runs never reach it: the
output plan refuses an existing linked output first. One new test function, 2 cases, kills it. It calls
`write_prediction_metadata` with a destination that is a symbolic link, and then a hard link, to another file:
- the write is refused, as a file that must be a nonsymlink regular file without hard links;
- the other file keeps its contents, and the link stays as it was;
- no staged sibling is left in the folder.

No code changed. No defect was found.

## Verified, no change needed

- **The staged sibling is named after its destination.** `tests/test_staged_file_naming.py` checks the prefix, a
  failed write leaving nothing beside the output, and the longest valid name.
- **The rename replaces, and replacing is what the production command tests.** On Linux `rename` also overwrites,
  but the production command's test makes `replace` fail, and expects that failure. So it pins `replace`.

## Observations for the owner (not changed)

- **A record is atomic, the output family is not, as #579's audit entry says.** Each file is published by its own
  rename, so a failure between them can leave a mixed family. The record is written last.

## Verification

- **The touched module.** `test_predict_checkpoint_loading.py` gives 5 passed, against 3 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 304 failing ids, against round #270's 302. The owner's #714 renamed
  4 of round #270's failing cases (`..._uses_stored_chunks_when_fill_fits` to `..._uses_the_declared_fill`), added a
  fifth case to that test, and added `test_recorded_dense_labels_allow_an_unused_out_of_range_fill`. All run the
  proofreader launcher, which stops here on villa's missing proofreader. The suite runs the touched module, and
  none of its ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #270. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `9a4d2a6`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Both files are unchanged.** Their mutants were run in a worktree, against the 579 passing tests of the ten
  modules, and then the 2 new cases. Seventeen cases of those modules fail here with or without the mutants.
- **The mutants are a sample.** All 6 were run again with the new test, and all 6 are killed.
- **Merged since round #232's baseline, and not reviewed:** #580 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712 and #714.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
