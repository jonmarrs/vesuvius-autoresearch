# Design and architecture review — the owner's #567, a single prediction's checkpoint link

Date: 2026-11-30. Baseline: `acdd611` (main after the owner's #661).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 17:13 UTC firing on 2026-11-30. Since round #258's merge, the owner merged #688, #658, #676
and #661. They are listed below for a later round.

It takes **#567**, the first of the merges after #566. When a single prediction is asked for its checkpoint through
a link, and the link is moved while the run is going, #567 keeps the run tied to the file it read:
- **The read.** `predict.py` resolves the link before it reads the checkpoint, and keeps the resolved path as
  `args.resolved_checkpoint_path`.
- **The plan.** Planning protects both the file read and the link's target at that moment.
- **The checks before writing.** Both of the run's checks before it writes re-resolve the link, and refuse an output
  that would land on its current target. The second check was added by a later merge, and has the same rule.
- **The record.** It names the file read, not the link's later target.
- **The uncertainty mask.** Its sources name both the link and the file read.

`predict.py` and `regional_prediction_artifacts.py` are not registered, so a defect could be fixed here. None was
found.

## What changed

### Each check of the link is tested on its own (`tests/test_regional_artifact_plan.py`)

This round made 12 mutants of #567's lines, as they stand on `acdd611`. The 318 passing tests of
`test_regional_artifact_plan.py` and `test_volume_inference_contracts.py` killed 4. #567's two tests move the link
once, so any one of the later checks is enough to refuse the run, and the others can be dropped unnoticed. Five new
test functions, 5 cases, kill the other 8. A shared helper runs a single prediction on a link to its checkpoint,
with the record aimed at another file onto which the link can be moved.
- **Moved after the read, before planning.** The run is refused at planning, before any model is built, and
  nothing is written.
- **Moved during inference.** The run is refused at the first check, before any output is staged, with an error
  that names the current checkpoint target.
- **Moved while the outputs are staged.** The run is refused at the second check, and nothing is published.
- **A record written alone**, as `write_prediction_metadata` writes it for other callers, names the file a link
  points to, and no file when there is no checkpoint.
- **The uncertainty mask's sources** start with the link, the file read and the planned image.

No code changed. No defect was found.

## Verified, no change needed

- **The read, the plan and the record use the same file.** `capture_stream`, which later replaced #567's own
  `resolve()`, resolves the link once, and the path it returns is the one hashed, recorded and protected. #567's
  own tests pin this: the record's path and hash are the original file's after the link moves.
- **Moving the link onto a planned output is refused at every stage.** Planning checks the link's target when it
  plans. The two checks before writing resolve it again, after inference and after staging.
- **The uncertainty mask's sources are a second line.** The planned paths include the mask's folder, so a
  checkpoint at or under it is already refused by the plan. The new test pins the sources directly.

## Observations for the owner (not changed)

- **The checks are snapshots, as #567's audit entry says.** A link moved between the second check and the
  publication is not caught. The new tests cover each check, not that window.

## Verification

- **The touched module.** `test_regional_artifact_plan.py` gives 112 passed, against 107 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. The module was not
    format-clean before, so the new tests are appended as a separately formatted block, and the owner's lines are
    unchanged.
  - Mypy is clean over the whole repository, 1,141 files with the owner's new ones, with
    `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 295 failing ids as round #258. It runs the touched module,
  and none of that module's ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids. They are round #258's 322 and the
  owner's 3 new ones: `test_first_letters_0211_axis_tolerance_report.py`, `test_first_letters_0257_band.py` and
  `test_first_letters_axis_tolerance.py`.
  - 3,896 passed and 143 skipped, against round #258's 3,837 and 142. This round's tests are in a suite module, so
    the difference is the owner's merges: the 3 new modules give 41 passes, and new tests in listed modules 18.
  - 3 xfailed, as in round #258.
- **The doc audit**, run alone, lists the same unresolved references as on `acdd611`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`predict.py` and `regional_prediction_artifacts.py` are unchanged.** Their mutants were run in a worktree,
  against the 318 passing tests of the two modules, and then the 5 new ones.
- **The mutants are a sample.** All 12 were run again with the new tests, and all 12 are killed.
- **Merged since round #232's baseline, and not reviewed:** #568 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685 and #688.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
