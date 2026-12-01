# Design and architecture review — the owner's #580, replacing preview files by rename

Date: 2026-12-01. Baseline: `e0a1332` (main after the owner's #716).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 06:12 UTC firing on 2026-12-01. Since round #271's merge, the owner merged #716, which requires
stored chunks for recorded proofreader labels with an undefined fill. It is listed below for a later round.

It takes **#580**. After the preview was staged, both regional commands copied each staged file straight over its
destination, so an interrupted copy truncated the old preview or companion. #580 added `publish_regional_previews`,
which copied each file beside its destination, refused a destination that was a link, and renamed it into place.

A later merge, #585, replaced that function. Today the preview files are published inside `stage_regional_outputs`,
in `predict.py`, which both commands use. Each preview is copied into a sibling from `_stage_prediction_file`, the
helper #579 added for the records. That helper refuses a linked destination and renames the copy into place when
the outputs are published. So #580's behaviour is reviewed here as it now stands. `predict.py` is not registered, so
a defect could be fixed here. None was found.

## What changed

Nothing but this record. This round made 3 mutants of the preview publication on `e0a1332`, and the passing tests of
the four prediction modules and `test_predict_checkpoint_loading.py` kill all 3:
- **Copying straight onto the destination.** #580's own test catches it. It interrupts the copy after partial
  bytes, and finds the old preview or companion changed.
- **Not staging the preview at all**, the copy written straight to its destination. The existing tests catch it
  at once.
- **Not refusing a linked destination.** Only round #271's test of a record written over a symbolic or hard link
  catches it. That test exercises `_stage_prediction_file`, which the previews share with the records.

No code or test changed. No defect was found.

## Verified, no change needed

- **An interrupted preview copy leaves the old file and no sibling.** #580's test checks both, for the preview and a
  renderer's companion, in both commands, and that the run's record is not written.
- **The previews are published after the numeric files and the stores.** `stage_regional_outputs` enters them in an
  outer exit stack, so they are installed last. That order is #585's, and is left for #585's round.

## Observations for the owner (not changed)

- **The output family is published file by file, as #580's audit entry says.** An interruption between two renames
  leaves a mixed family. The record, written last, is absent.

## Verification

- **No test module changed**, so there is no touched module to report.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 308 failing ids: round #271's 304, and 4 cases of the owner's new
  `test_recorded_labels_with_undefined_fill_require_all_chunks` from #716. They run the proofreader launcher, which
  stops here on villa's missing proofreader.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #271.
- **The doc audit**, run alone, lists the same unresolved references as on `e0a1332`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`predict.py` is unchanged.** Its mutants were run in a worktree, against the 409 passing tests of the five
  modules.
- **#580's function is gone, its behaviour is not.** The mutants are of today's code that does #580's job.
- **Merged since round #232's baseline, and not reviewed:** #581 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714 and #716.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
