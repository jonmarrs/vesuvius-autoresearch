# Design and architecture review — the owner's #578, the staged regional preview

Date: 2026-12-01. Baseline: `b24fd65` (main after the owner's #712).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 04:12 UTC firing on 2026-12-01. Since round #269's merge, the owner merged #712, which skips
known fill chunks in recorded proofreader scans. It is listed below for a later round.

It takes **#578**. A layout or save failure could still replace outputs before the preview existed. #578 renders the
preview in a private temporary folder, with the planned filename and format, before any output is replaced:
- **`RegionalArtifactPlan.preview_files`** maps each staged file to the output folder by name. It refuses a staged
  file that is not a plain regular file, and a staging folder without the planned image.
- **`validate`** also checks those destinations, besides the image, against the inputs and the other outputs.
- **Both commands** run that check twice: right after the preview is staged, and again after the outputs are staged.

`predict.py`, `ensemble_predict.py` and `regional_prediction_artifacts.py` are not registered, so a defect could be
fixed here. None was found.

## What changed

### The staged files, and each check that reads them (`tests/test_regional_artifact_plan.py`)

This round made 8 mutants of #578's lines, as they stand on `b24fd65`. The 400 passing tests of
`test_regional_artifact_plan.py`, `test_volume_inference_contracts.py`, `test_regional_memory_profile.py` and
`test_regional_resource_preflight.py` killed 2. Both were in `validate`'s handling of the preview's destinations.
#578's companion test makes a companion alias the record, which either of a command's two checks refuses. So
dropping the preview's destinations from one check survived, in both commands. `preview_files` itself is reached
only by full runs whose staged files are always plain and complete.

Four new test functions, 7 cases, kill the other 6:
- **The staged files map by name and need the planned image.** Called directly, `preview_files` maps the preview
  and a companion to the output folder by name. Without the planned image it refuses.
- **A staged file that is a link is refused**, both a symbolic link and a hard link, and the linked file is left
  as it was.
- **A companion aliasing the record is refused at the first check.** In both commands, a renderer that writes a
  companion named as `--metadata_out` is refused before any output is staged.
- **A companion destination made a link while staging is refused at the second check.** After a first run, the
  companion's destination becomes a symbolic link while the outputs are staged. In both commands, the run is refused
  before publishing. The link's target and the prior outputs are kept.

The module was not format-clean before, so the new tests are appended as a separately formatted block, and the
owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **The staging folder is removed.** #578's own companion test checks that the private folder is gone after a run
  and after a refusal.
- **The image is checked once.** `validate` adds the staged destinations other than the image, which the plan
  already holds, so the image is not listed twice. The mutant that lists it twice fails the existing tests at
  once.

## Observations for the owner (not changed)

- **The record is still written last, and publication is not atomic, as #578's audit entry says.** A failure while
  publishing can leave some outputs replaced.

## Verification

- **The touched module.** `test_regional_artifact_plan.py` gives 129 passed, against 122 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 302 failing ids: round #269's 297, and 5 cases of the owner's new
  `test_recorded_sparse_label_scan_uses_stored_chunks_when_fill_fits` and
  `test_recorded_sparse_scan_rechecks_chunks_added_during_validation` from #712. They run the proofreader launcher,
  which stops here on villa's missing proofreader. The suite runs the touched module, and none of its ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #269. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `b24fd65`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The three files are unchanged.** Their mutants were run in a worktree, against the 400 passing tests of the
  four modules, and then the 7 new cases. Three cases of those modules fail here without villa.
- **The mutants are a sample.** All 8 were run again with the new tests, and all 8 are killed.
- **Merged since round #232's baseline, and not reviewed:** #579 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710 and #712.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
