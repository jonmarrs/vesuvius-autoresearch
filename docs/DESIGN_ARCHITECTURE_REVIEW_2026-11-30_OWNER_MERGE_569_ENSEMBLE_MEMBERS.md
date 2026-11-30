# Design and architecture review — the owner's #569, an ensemble's member paths and links

Date: 2026-11-30. Baseline: `8153730` (main after the owner's #693).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 19:12 UTC firing on 2026-11-30. Since round #260's merge, the owner merged #693, which streams
the proofreader's source inventory rechecks. It is listed below for a later round.

It takes **#569**, the ensemble's counterpart of #567. Before any member is loaded, `ensemble_predict.py` checks
each requested path and resolves it, so the run stays tied to the files it read:
- **The requested paths.** Each must be a regular file. Each is checked as a zip checkpoint on the spelling given,
  before `resolve()`.
- **The plan.** Planning protects both the resolved files and the requested links' targets at that moment.
- **The checks before writing.** Both of the run's checks before it writes re-resolve the requested links, and
  refuse an output that would land on a current target.
- **The record.** It lists the resolved files in loading order.

A later merge put each member's read through `capture_stream`, which refuses a member whose path moved between the
check and the read. `ensemble_predict.py` is not registered, so a defect could be fixed here. None was found.

## What changed

### Each check of an ensemble's members is tested on its own (`tests/test_regional_artifact_plan.py`)

This round made 10 mutants of these lines, as they stand on `8153730`. The 380 passing tests of
`test_regional_artifact_plan.py`, `test_volume_inference_contracts.py`, `test_regional_memory_profile.py` and
`test_regional_resource_preflight.py` killed 5. As in round #259, the tests that move a link move it once, so any one
of the later checks refuses the run, and the others could be dropped unnoticed. Five new test functions, 5 cases,
kill the other 5. A shared helper runs a two-member ensemble whose first member is named through a link, with the
record aimed at another file onto which the link can be moved.
- **Moved after the first member is read, before planning.** The run is refused at planning, before any model is
  built, and nothing is written.
- **Moved during inference.** Both models are built, and the run is refused at the first check, before any output
  is staged, naming the current checkpoint target.
- **Moved while the outputs are staged.** The run is refused at the second check, and nothing is published.
- **A member spelled as a URL is refused.** `s3:model.pt` is a local file in the test, but a loader would read that
  spelling as a URL. The zip check on the spelling given refuses it before any model is built. After `resolve()`,
  the absolute path would no longer look like a URL.
- **A member that is a folder is "not found"**, before anything is read.

No code changed. No defect was found.

## Verified, no change needed

- **The members are read from the files planned.** `checkpoint_paths` is resolved once. Each member is read through
  `capture_stream`, which refuses a member whose resolved path changed after the check. The record lists these
  paths, with each read's hash, as the owner's tests check.
- **Planning runs after the first member is read**, because the patch size it plans with comes from that member.
  So a link moved after that read is refused at planning, and one moved after a later member's read is refused at
  the first check.

## Observations for the owner (not changed)

- **The checks are snapshots, as #569's audit entry says.** A link moved between the second check and publication
  is not caught.

## Verification

- **The touched module.** `test_regional_artifact_plan.py` gives 117 passed, against 112 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. The module was not format-clean
    before, so the new tests are appended as a separately formatted block, and the owner's lines are unchanged.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 295 failing ids as round #260. It runs the touched module,
  and none of that module's ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,903 passed, 143 skipped and
  3 xfailed, as in round #260. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `8153730`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`ensemble_predict.py` is unchanged.** Its mutants were run in a worktree, against the 380 passing tests of the
  four modules, and then the 5 new ones. Three cases of those modules fail here without villa.
- **The mutants are a sample.** All 10 were run again with the new tests, and all 10 are killed.
- **Merged since round #232's baseline, and not reviewed:** #570 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691 and #693.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
