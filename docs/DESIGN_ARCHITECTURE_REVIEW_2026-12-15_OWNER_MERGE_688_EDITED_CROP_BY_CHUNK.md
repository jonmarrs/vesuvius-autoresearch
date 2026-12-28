# Design and architecture review — the owner's #688, edited-label crops compared one storage chunk at a time

Date: 2026-12-15, checked on 2026-12-28. Baseline: `7c6926f` (main after round #352's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 15:12 UTC firing on 2026-12-15. The firings from 16:12 onward are left for later rounds.
Since round #352's baseline, main gained only round #352's own record.

It takes **#688** (2026-11-30), the next merge in order. With `--verify-edited-labels`, `_verify_exports` in
`src/vesuvius_autoresearch/core/proofreader_session.py` compared each approved label TIFF with the edited-label Zarr by
reading the whole crop at once. #688 turns #685's `_ct_crop_matches` into `_zarr_crop_matches`, which takes the volume,
the crop, its origin, a reader and whether the read's type must match. `_ct_crop_matches` becomes a reader over
`get_chunk` with the type matched. The edited-label comparison calls the same loop with the Zarr's own
`__getitem__` and the type not matched, since a label TIFF may be wider than the `uint8` Zarr.
`docs/PROOFREADER_SESSION_RECORDS.md` says the checker compares the label TIFF with one overlapping edited-label
storage chunk at a time and releases each read after comparison.

Later merges add a check for each CT chunk file when the CT has no fill value to the CT reader, and compare into one
scratch buffer. Round #352 tested the shared loop through the CT comparison.

#688's test, **`test_edited_crop_is_compared_one_storage_chunk_at_a_time`**, verifies a `uint16` label crop at
(5, 6, 7) against an edited Zarr in 8-voxel chunks, with the CT in one 16-voxel chunk. It requires eight reads of
the edited Zarr, each of one chunk's overlap, in order, with no earlier read alive at each read or at the end. A
changed voxel in the Zarr must be refused.

None of this code is registered.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made 6 mutants of #688's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,402
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. All 6 are killed:
- **the edited read's type matched**, **the edited crop split on the CT's chunk grid**, **the edited comparison
  skipped** and **the whole crop read for each chunk**, by #688's test;
- **a CT read given its stop as its size** and **a CT read from the start of its storage chunk**, by #685's test.

The shared loop's own mutants, from the bounds to the release of each read, were run in round #352.

## Verified, no change needed

- **Each edited read is bounded.** A read is one storage chunk's overlap with the crop. The edited Zarr must be
  `uint8` with zero fill, and the checker refuses one whose decoded chunk exceeds the per-file limit.
- **The edited Zarr's grid is its own.** The loop takes the chunk grid from the volume it reads, so the edited crop
  is split on the Zarr's chunks, not the CT's.
- **The types differ on purpose.** The CT comparison requires the TIFF's type, up to byte order, as the capture does.
  The edited comparison compares values, which `_label_values_fit_uint8` keeps within the Zarr's range.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `7c6926f`, all for want of villa, with the same
  1,257 passed and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, gives the same 409 failing ids as on `7c6926f`, with the same 9,020 passed.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `7c6926f`, with the same
  5,406 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `7c6926f`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `7c6926f`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 141 of
  the 15 modules' tests on main fail here for that alone. For the mutants only, this round put an empty file at the
  Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file exists, and
  the tests replace the process it starts. The file was removed before the checks below, and nothing under villa was
  committed.
- **Merged since round #232's baseline, and not reviewed:** #691, #693, #695, #698, #700, #702, #704, #706, #708, #710,
  #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852,
  #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to
  #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009,
  #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127,
  #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to
  #1245, #1247 to #1249, #1251 to #1253, #1260, #1262, #1267. #1100 and #1104 were reviewed while open (reviews
  6431081004 and 6430810898), #1117 in round #319, and #1142 in 6435586629, posted just after it merged. The owner's
  #1128, #1133, #1143 and #1154 were reviewed while open, in 6433370903, 6434020487, 6435586764 and 6443043855 and
  #1143's later commit in 6438393083, and merged on the commits reviewed. #1253 was reviewed while open, in 6522923273,
  and merged with one more commit, which loads `repro/new_reconstruction/compare.py` by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
