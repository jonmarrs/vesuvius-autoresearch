# Design and architecture review — the owner's #586, preparing the regional proofreader mask before publication

Date: 2026-12-01. Baseline: `6c0a0be` (main after the owner's #730).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 12:13 UTC firing on 2026-12-01. Since round #277's merge, the owner merged #730, which skips
regular proofreader reads for a valid label fill. It is listed below for a later round.

It takes **#586**. After #585, an interrupted mask write kept the old mask, but the single command had already
installed the new prediction files and removed the previous record. #586 split the mask writer:
- **`stage_mask`**, in `scripts/uncertainty_artifacts.py`, prepares the mask in a sibling from `staged_directory`
  and yields its record. On exit it checks the destination against its sources again, keeps the previous mode and
  publishes.
- **`publish_mask`** prepares and publishes at once, for standalone exports.
- **The single command** stages the mask with the other outputs, so a failure while preparing keeps the whole
  previous run.
- **A short staging prefix**, `.uncertainty-`, leaves room for a 239-character stem.

Neither `predict.py` nor `uncertainty_artifacts.py` is registered, so a defect could be fixed here. None was found.

## What changed

### The staged mask's record, storage and last source check (`tests/test_uncertainty_handoff.py`)

This round made 14 mutants of these lines, as they stand on `6c0a0be`. The 500 passing tests of
`test_uncertainty_handoff.py` and the five prediction modules killed 7:
- **Recording every mask as exported, writing no attributes, or not replacing an existing mask.**
  `test_confident_rerun_cannot_keep_old_uncertainty_mask` catches all three.
- **Not keeping the previous mode, at either of its two lines.**
  `test_existing_store_requires_explicit_replacement_and_preserves_mode` catches both.
- **Not checking the destination again on exit.** `test_source_overlap_and_late_alias_block_publication` catches it.
- **The default staging prefix.** #586's long-stem test catches it.

Seven survived. Three new test functions, one case each, kill all 7:
- **A sparse mask, published through a linked folder.** A mask of 2×70×130 voxels with 4 uncertain ones is recorded:
  - at its resolved path;
  - with `mask_voxels` as every voxel and `uncertain_voxels` as the 4;
  - with only the one chunk that holds them written beside `.zarray` and `.zattrs`.

  This kills three survivors: recording the uncertain count as `mask_voxels`, recording the unresolved path, and
  writing every chunk.
- **The regional mask records the run that made it.** After a single run, the mask's provenance names the artifact
  stem, the run's coverage fraction, the threshold, the score kind and the CT. The record's `uncertainty_export`
  holds the threshold. This kills three survivors, each of which drops one of the threshold, the stem and the
  coverage.
- **A checkpoint link retargeted into the mask while the preview is installed is refused.** The mask is published
  after the other outputs, and its own check on exit is the only one left by then. The run is refused as an artifact
  collision. The mask, and the file the link now names, keep their bytes. This kills the seventh survivor: the
  single command calling `stage_mask` without the mask's sources. The command's own earlier checks still catch
  everything before that point.

The module was format-clean, and stays so. The tests use its existing imports, so the owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **A failure while preparing the mask keeps the whole previous run.** #586's test interrupts a chunk write and an
  attribute write, after changing the weights, and compares the whole output folder with the previous run's.
- **The mask's destination is checked at four points**, as round #276's record found: at planning, when it is
  staged, after every output is staged, and when it is published. The standalone late-alias test already needs the
  last of them. This round's retarget test is the first to need the mask's sources there in a regional run.

## Observations for the owner (not changed)

- **The mask is published after the numeric files, the stores and the previews.** Its exit check can therefore
  refuse after those installs, leaving new outputs and no record, as #585's audit entry says for any failure after
  publication begins.

## Verification

- **The touched module.** `test_uncertainty_handoff.py` gives 76 passed, against 73 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 331 failing ids: round #277's 327, and 4 cases of the owner's new
  `test_unrecorded_label_scan_skips_missing_chunks_with_valid_fill` from #730. They run the proofreader launcher,
  which stops here on villa's missing proofreader. The suite runs the touched module, and none of its ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #277. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `6c0a0be`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Both files are unchanged.** Their mutants were run in a worktree, against the 500 passing tests of the six
  modules, and then with the 3 new cases first. Three cases of those modules fail here with or without the mutants.
- **Merged since round #232's baseline, and not reviewed:** #587 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721,
  #723, #726, #728 and #730.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
