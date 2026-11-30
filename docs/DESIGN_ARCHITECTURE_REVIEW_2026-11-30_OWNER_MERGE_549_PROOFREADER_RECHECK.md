# Design and architecture review — the owner's #549, the proofreader check's late rechecks

Date: 2026-11-30. Baseline: `020bd98` (main after the owner's #653).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 01:12 UTC firing on 2026-11-30. Since round #242's merge, the owner merged #653, which skips
the probability division for single-view regional inference. It is listed below for a later round.

It takes **#549**, which makes the proofreader session check look at its inputs again before it reports success.
`verify_record` hashes the CT and label sources, then reads the progress log. Before #549, only the two export checks
then walked the sources' inventories again. The default check did not, so a voxel changed while the progress log was
read still gave `input_record_matches: true`. #549 changes this in three ways:
- **Both sources' inventories** are walked again after progress is checked, in every mode. A change is reported as
  made during "session verification", or during "export verification" when an export check was asked for.
- **The input receipt** is hashed again in every mode, as the export checks already did.
- **The pinned proofreader source** is hashed again in every mode.

The session records guide and the repository audit say the same. #551 later moved the inventory recheck into
`_recheck_source_states`, which receipt creation also uses. `core/proofreader_session.py` is not registered; no
defect was found in it, so it is unchanged.

## What changed

### The default check is tested without villa (`tests/test_proofreader_session.py`)

This round made 13 mutants of #549's changes. Of the module's 134 tests, the 69 that pass here killed 8. #549's own
default-mode test launches the session through villa's proofreader, so it fails here before verification. Three new
test functions, 4 cases, kill the other 5. They use the module's session fixture that needs no villa.
- **A source changed while progress is read is named.**
  - A CT or label voxel rewritten during the progress read is refused as "recorded CT changed during session
    verification", or "recorded labels".
  - The source's file list is unchanged, so the recheck must compare each entry's state, not only the names.
  - This kills keeping the source states only for the export checks, and naming every change "export
    verification".
- **The default check reads no approved TIFF.** It reports the receipt's own hash, no export results and the
  narrower scope. This kills handing the CT volume to the progress check in every mode.
- **The recheck stays within the stricter entry limit.** The caller's limit is set to the sources' exact entry
  count. When the CT gains an entry during the progress read, it is refused as over `max_entries`, as the
  fingerprint would refuse it, rather than walked in full under the default limits.

No code changed. No defect was found.

## Verified, no change needed

- **The recheck sees an ordinary rewrite.** Each entry's state is its device, inode, mode, link count, size, and
  modification and change times in nanoseconds. A write changes the change time, which a user process cannot set
  back. The audit entry claims no more than this: the checks detect ordinary file changes.
- **The recheck runs after the last read.** The receipt and the pinned source are hashed again after the
  inventories, and the report is built after all three. #549's tests for a late receipt or proofreader change run
  here, in both modes.
- **The labels are named "labels", and the CT "CT"**, in both modes. The module's edited-label test checks the
  export mode, and the first new test the default.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_proofreader_session.py` gives 73 passed and 65 failed, against 69 and 65 before. The
  65 need villa, and are among the suite's known failing ids.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #242's run. It runs the touched module,
  and the 4 new cases pass in it.
- **The 322 test modules outside the suite** give the same 23 failing ids, with 3,785 passed and 3 xfailed, as in
  round #242.
- **The doc audit**, run alone, lists the same unresolved references as on `020bd98`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`proofreader_session.py` is unchanged.** Its mutants were run in a worktree, against the 69 tests of the touched
  module that pass here, and then the 3 new ones.
- **One mutant was first made wrong.** It added a recheck before the progress read and kept the one after, so it
  could not change the result. It was remade to move the recheck, and #549's tests kill it.
- **The mutants are a sample.** All 13 were run again with the new tests, and all 13 are killed.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, #551, #553, #555, #557
  and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #631, #633, #634, #636, #638, #640,
  #642, #643, #645, #647, #649, #651 and #653.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
