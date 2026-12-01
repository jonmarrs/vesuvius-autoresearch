# Design and architecture review — the owner's #582, replacing regional grayscale PNGs by rename

Date: 2026-12-01. Baseline: `a918642` (main after the owner's #721).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 08:12 UTC firing on 2026-12-01. Since round #273's merge, the owner merged #721, which avoids
redundant chunk decodes in regular proofreader label scans. It is listed below for a later round.

It takes **#582**. Both regional commands saved the ink and fiber grayscale PNGs with Pillow straight over their
destinations, so an interrupted encode truncated the old PNG. #582 added `save_regional_png`, which saved each image
into a sibling from `_stage_prediction_file` and renamed it into place after the helper's final path check. The
sibling has no extension, so #582 names the format to Pillow.

A later merge, #585, replaced that function. Today the PNGs are saved inside `stage_regional_outputs`, in
`predict.py`, which both commands use. Each image is still saved as a PNG into a sibling from
`_stage_prediction_file`, and renamed into place when the outputs are published. So #582's behaviour is reviewed here
as it now stands. `predict.py` is not registered, so a defect could be fixed here. None was found.

## What changed

### Each grayscale PNG is a PNG of the quantized probabilities (`tests/test_regional_artifact_plan.py`)

This round made 6 mutants of the PNG save in `stage_regional_outputs`, as it stands on `a918642`. The 414 passing
tests of the four prediction modules and `test_predict_checkpoint_loading.py` killed 4:
- **Not naming the format.** Pillow refuses a file name without an extension ("unknown file extension"), so every
  full run fails.
- **Saving straight onto the destination.** The empty sibling is then published over the new PNG. The interrupted
  NPY test catches it first: the ink PNG is written over its destination before the fiber NPY's save is
  interrupted.
- **Saving an RGB image.** #582's interrupted-PNG test, which interrupts only 8-bit grayscale saves, catches it.
- **Saving the inverted image.** `test_complete_region_has_no_black_edges_and_consistent_exports` compares each PNG's
  pixels with the quantized NPY, and catches it.

The 2 that survived save a BMP under the `.png` name, and save the image upside down. The test that compares the
pixels never asks for the format, and it uses a complete region, whose pixels are all 127, so a flip leaves it
unchanged. One new test function, 2 cases, kills both. In each command it runs a shard, whose uncovered pixels stay
at 0, and requires for the ink and the fiber:
- the quantized probabilities of the run's NPY to hold both 0 and 127, so the image is not uniform;
- the published file to be a PNG, in 8-bit grayscale;
- its pixels to equal those quantized probabilities, with the same shape and type.

Run first, its first case alone kills all 6 mutants.

The module was not format-clean before, so the new test is appended as a separately formatted block, and the
owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **An interrupted encode keeps the whole previous run.** #582's test interrupts an 8-bit grayscale save after
  partial bytes. #582 required the targeted PNG unchanged and the record absent. Since #585 it requires every
  previous file unchanged, the record included, as #585's audit entry says.
- **The PNG and the VC3D store are made from the same 8-bit image.** `stage_regional_outputs` quantizes each
  probability array once, and passes that image to both.

## Observations for the owner (not changed)

- **The output family is still published file by file, as #585's audit entry says.** The NPY and grayscale PNG
  files are installed first, then the stores and the previews, so an interruption between two renames leaves new
  files beside old ones. The record, written last, is absent.

## Verification

- **The touched module.** `test_regional_artifact_plan.py` gives 131 passed, against 129 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    appended block.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 318 failing ids, against round #273's 314. The owner's #721 split
  `test_unrecorded_label_scan_keeps_bounded_reads_within_chunks` from 2 failing cases into 6. All run the
  proofreader launcher, which stops here on villa's missing proofreader. The suite runs the touched module, and
  none of its ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #273. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `a918642`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`predict.py` is unchanged.** Its mutants were run in a worktree, against the 414 passing tests of the five
  modules, and then with the 2 new cases first. Three cases of those modules fail here with or without the mutants.
- **#582's function is gone, its behaviour is not.** The mutants are of today's code that does #582's job.
- **Merged since round #232's baseline, and not reviewed:** #583 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718 and #721.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
