# Design and architecture review — the owner's #600, binding the opened production inputs to the plan

Date: 2026-12-07. Baseline: `1ec9e53` (main after round #292's #903).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 01:12 UTC firing on 2026-12-07, which queued while this session was idle. The firings from
02:12 to 05:12 are left for later rounds. Since round #292's baseline, the owner merged #901, which is listed below.
This session also reviewed two of the owner's open PRs, each in a comment:
- **#902**, the finding 143 registration, is left unmerged, because the PR asks to be merged only on the owner's word.
- **#904**, which keeps a long suffix when a new file is staged, was merged after this round's baseline. It changes
  only the fallback for a staging name that is too long, which this round's short names never reach.

It takes **#600** (2026-11-25), the next merge in order. Fixtures had handed production a CT reader for a different
array, and a checkpoint captured from a different file, than the plan had checked. Inference and the dry run accepted
the CT mismatch. The dry-run JSON then paired the planned path with the other array's dimensions. #600 added two
checks to `scripts/production_predict.py`:
- **The checkpoint.** The path the capture returns must be the plan's checkpoint, or the command raises "checkpoint
  path changed while capturing production inputs".
- **The CT.** The opened reader's array path must be the plan's source array, or the command raises "CT source
  selection changed while opening the production volume".

#600 also added a sentence to `docs/VOLUME_INFERENCE.md`, and three tests to `tests/test_production_artifact_plan.py`.
Its entry in `docs/REPOSITORY_AUDIT.md` gives the order: the checkpoint path is compared before decoding, and the CT
path before geometry is checked or a dry-run plan returned. Later merges kept both checks in place. #627 moved the
checkpoint check inside the streamed capture, still ahead of `load_checkpoint`. #793 and #801 added the CT chunk and
tile budgets after the region check. None of this code is registered.

## What changed

### The order of both checks (`tests/test_production_artifact_plan.py`)

This round made 9 mutants of the two checks. It ran them against the 170 passing tests of
`test_production_artifact_plan.py`, `test_production_predict.py` and `test_volume_read_contracts.py`.

Five were killed:
- the checkpoint check switched off;
- the CT check switched off;
- the CT check comparing the plan's group instead of its array;
- the CT check run only for real runs, or only for dry runs.

Four survived, and one of them is equivalent: the record taking the checkpoint path from the plan instead of the
capture. The check above it makes the two paths equal.

The other three are not equivalent. Each one moves a check later.
- **The checkpoint check after `load_checkpoint`.** A capture from another file still refuses before inference, so
  #600's test passes. But the other file's bytes are decoded first, which the audit entry says does not happen.
- **The CT check after the region check.** The other array's shape is checked against the requested region first.
  #600's test uses an array large enough for the region, so it still reaches the refusal. A smaller array gives
  "requested region exceeds volume shape", which names the wrong array and hides the changed selection.
- **The CT check after the chunk and tile budgets.** The same: the other array's geometry is used before the refusal.

Two new tests kill all three.
- **`test_a_checkpoint_from_another_path_is_refused_before_it_is_decoded`** captures the checkpoint from a copy at
  another path, as #600's test does. It wraps `load_checkpoint`, and requires the refusal, no call to the loader, no
  inference and the previous output byte for byte.
- **`test_a_reader_for_a_smaller_ct_array_is_refused_before_its_shape_is_used`** hands the command a reader for an
  array too small for the requested region. It requires the CT refusal, for a real run and for a dry run, with no
  inference and the previous output.

The module was format-clean, and stays so. The new tests are appended, and the owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **Both comparisons are between resolved paths.** The capture returns the resolved checkpoint path, and the reader
  resolves the source and records the level-0 array it opened. The plan resolves both the same way, so an OME group
  compares its level 0, as `test_the_run_reads_the_array_its_plan_protected` shows.
- **The dry run checks first.** The CT check runs before the dry-run JSON is built, so a dry run cannot report one
  array's path with another's shape. The parametrized #600 test covers both modes.
- **The checks are snapshots.** They compare paths at the moment of capture and of opening. Later retargets are left
  to the rechecks before and after staging, which round #292 covered.

## Observations for the owner (not changed)

- **The direct-Zarr fallback in `vesuvius_loader.py` records its path as given.** When `volume_cartographer_wrapper`
  cannot be imported, `FastLocalVolume` falls back to a class that stores the path it is given, a string that is not
  resolved. The production check compares that string with the plan's `Path`, so every run would be refused with
  "CT source selection changed", which misnames the cause. The wrapper ships in this repository, and the refusal
  fails closed, so this was left as it is.

## Verification

- **The touched module.** `test_production_artifact_plan.py` gives 60 passed, against 57 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the worktree's 1,153 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `1ec9e53`, with 7,216 tests passed
  against 7,213: the new cases.
- **The 332 test modules outside the suite** give the same 23 failing ids as on `1ec9e53`, with the same 4,069
  passed, 150 skipped and 3 xfailed.
- **The doc audit**, run alone, lists the same unresolved references as on `1ec9e53`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The production command and the reader are unchanged.** Their mutants were run in a worktree, and the harness
  restored each one.
- **Merged since round #232's baseline, and not reviewed:** #601 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893 and #895 to #901.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
