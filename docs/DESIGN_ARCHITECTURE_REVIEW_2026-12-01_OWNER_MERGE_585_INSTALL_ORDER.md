# Design and architecture review — the owner's #585, preparing every regional output before publication

Date: 2026-12-01. Baseline: `a028bb0` (main after the owner's #728).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 11:12 UTC firing on 2026-12-01. Since round #276's merge, the owner merged #728, which rejects
missing regular proofreader chunks with an invalid fill. It is listed below for a later round.

It takes **#585**. After #584, an interrupted NPY save, PNG encode or preview copy kept its own file, but the run had
already invalidated the previous record. #585 added `stage_regional_outputs`, in `predict.py`, which both commands
use:
- **It prepares everything first.** The preview files, each NPY and grayscale PNG, each store and the blend weights
  are all staged on the destination filesystem.
- **Then each command rechecks** the CT source and the output plan, and invalidates the previous record.
- **The installs come on exit**, in the order a comment there states: the numeric files, then the stores, then the
  previews. The record comes last.
- **#585's tests** moved the stale-record checks to the final replacement of each file.

Rounds #272 to #274 left that order for this round. `predict.py` and `ensemble_predict.py` are not registered, so a
defect could be fixed here. None was found.

## What changed

### The order in which prepared outputs are installed (`tests/test_regional_artifact_plan.py`)

This round made 7 mutants of these lines, as they stand on `a028bb0`. The 425 passing tests of the five prediction
modules killed 3:
- **Not invalidating the previous record**, in either command.
  `test_failure_invalidating_second_sidecar_preserves_previous_run` catches both.
- **Recording the wrong store path.** `test_complete_region_has_no_black_edges_and_consistent_exports` opens each
  store through the record, and catches it.

The 4 that survived change the order of the installs. Each leaves every output staged and every check in place:
- reversing the three exit stacks, so the previews are installed first and the numeric files last;
- installing the stores before the numeric files;
- installing the previews with the numeric files;
- installing the stores with the numeric files.

One new test function, 2 cases, kills all 4. In each command, a second run of a shard watches every rename into
the output folder. It watches `Path.replace`, which installs the files and the record, and `Path.rename`, which
installs the stores. It requires:
- every output to be installed exactly once: the four NPY and PNG files, the weights, the two stores, the preview
  and the record;
- the installs to come in four groups, in order: the numeric files, the stores, the preview, the record.

The test does not fix the order within a group. Run first, its first case alone kills all 4.

The module was not format-clean before, so the new test is appended as a separately formatted block, and the
owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **Every install comes after the previous record is invalidated.** The installs happen only when
  `stage_regional_outputs` exits, and each command invalidates the record inside it. #585's
  `test_custom_metadata_rerun_invalidates_default_sidecar` requires both records to be absent at every file
  replacement. Since the stores are installed by `Path.rename`, which that test does not watch, the new test adds
  them to the order.
- **A failure while preparing keeps the whole previous run.** #585's interrupted NPY, PNG and preview tests, and
  #584's interrupted Zarr test, compare the whole output folder with the previous run's, after changing the weights.

## Observations for the owner (not changed)

- **The stated order has no stated reason.** The comment says what the order is, not why. An interruption between
  two installs leaves a mixed family without a record either way. If the order matters to a reader of a partial
  family, the comment could say so. The new test pins the order as the comment gives it.
- **Preparing everything first needs room for two runs**, as #585's audit entry says: every staged output sits
  beside the previous run's until the installs.

## Verification

- **The touched module.** `test_regional_artifact_plan.py` gives 136 passed, against 134 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    appended block.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 327 failing ids, against round #276's 323. The owner's #728
  renamed `test_unrecorded_undefined_fill_requires_all_chunks`, whose 6 cases failed here, to
  `test_unrecorded_invalid_fill_requires_all_chunks`, with 10. All run the proofreader launcher, which stops here
  on villa's missing proofreader. The suite runs the touched module, and none of its ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #276. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `a028bb0`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Both commands are unchanged.** Their mutants were run in a worktree, against the 425 passing tests of the five
  modules, and then with the 2 new cases first. Three cases of those modules fail here with or without the mutants.
- **The rounds on #580 to #584 reviewed parts of this function** as they reviewed the merges it replaced: the
  preview copy, the NPY and PNG saves, the stores, and the rechecks. This round adds the install order.
- **Merged since round #232's baseline, and not reviewed:** #586 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721,
  #723, #726 and #728.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
