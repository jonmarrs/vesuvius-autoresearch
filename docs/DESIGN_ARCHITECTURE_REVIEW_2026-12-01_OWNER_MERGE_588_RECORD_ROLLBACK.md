# Design and architecture review — the owner's #588, restoring a regional record if invalidation cannot finish

Date: 2026-12-01. Baseline: `cc9c7db` (main after the owner's #734).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 14:14 UTC firing on 2026-12-01. Since round #279's merge, the owner merged #734, which reads
clipped proofreader label chunks within the voxel budget. It is listed below for a later round.

It takes **#588**. A rerun that names a custom record while the canonical one also exists must invalidate both.
`invalidate_prediction_metadata` removed them one after the other, so a failure on the second left the first already
gone. #588 changed it:
- **Each existing record is checked first.** It must be a regular file that is not a link.
- **One record** is simply removed, as before.
- **With two**, the first is moved into a private folder beside it, `.prediction-sidecars-*`, while the second is
  removed. If that removal fails, the first is moved back. If moving it back fails too, the error names where it is.
- **The private folder is removed** once both records are gone, or once the first is back in place.

`predict.py` is not registered, so a defect could be fixed here. None was found.

## What changed

### Invalidating two records, and refusing a linked one (`tests/test_predict_checkpoint_loading.py`)

This round made 11 mutants of the function, as it stands on `cc9c7db`. The 517 passing tests of the five prediction
modules, `test_uncertainty_handoff.py` and `test_file_modes.py` killed 9:
- **Not removing a duplicate path.** With no custom record, the canonical path appears twice, so any rerun fails.
- **Treating one record as a pair.** `test_custom_metadata_and_explicit_canonical_paths_remain_supported` catches
  it.
- **Seven mutants of the pair's handling**, all caught by #588's own test, which makes the second removal fail, and
  then the restoration as well:
  - not moving the first record back;
  - not naming the backup in the error;
  - keeping the empty private folder, or removing it with the backup inside;
  - the default prefix for the folder, or a folder in the system's temporary directory;
  - swapping which record is moved aside.

Two survived. The 72 passing tests of the production command, which also calls the function, did not kill them
either. Two new test functions, 3 cases, kill both:
- **Invalidating both records leaves neither, and no backup.** Called directly with a canonical and a custom record,
  the function removes both and returns the custom path. The folder is left empty. This kills never marking the
  invalidation done, which kept the private folder, holding the previous record, after every successful rerun with
  two records.
- **A linked record is refused before either is removed**, the canonical one or the custom one. Both records and the
  link's target are left as they were. This kills dropping the check of each record. In a full run the plan's own
  recheck, just before, already refuses a linked record, so only a direct call can see this check.

The module was format-clean, and stays so. The tests import the function inside themselves, so the owner's lines
are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **The two paths cannot name one file under two spellings.** The plan builds the canonical and the custom record
  paths the same way: the parent folder resolved, then the name. A custom record that names the canonical file is the
  same path, and appears once. Another name for the same file, such as a hard link, is refused by the plan's inode
  check before invalidation.
- **The private folder never becomes an output.** `test_file_modes.py` lists the function with the other temporary
  folders, and #588's test checks the folder's mode, 0o700, when it holds the backup.

## Observations for the owner (not changed)

- **A failed restoration leaves the previous record in the private folder.** The error names the path, as #588's
  audit entry says. Nothing later looks for it there, so recovering it is left to whoever reads the error.

## Verification

- **The touched module.** `test_predict_checkpoint_loading.py` gives 16 passed, against 13 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 335 failing ids: round #279's 331, and 4 cases of the owner's new
  `test_unrecorded_label_scan_uses_the_in_bounds_chunk_extent` from #734. They run the proofreader launcher, which
  stops here on villa's missing proofreader. The suite runs the touched module, and none of its ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #279. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `cc9c7db`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`predict.py` is unchanged.** Its mutants were run in a worktree, against the 517 passing tests of the seven
  modules, and then with the 3 new cases first. Three cases of those modules fail here with or without the mutants.
- **Merged since round #232's baseline, and not reviewed:** #589 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721,
  #723, #726, #728, #730, #732 and #734.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
