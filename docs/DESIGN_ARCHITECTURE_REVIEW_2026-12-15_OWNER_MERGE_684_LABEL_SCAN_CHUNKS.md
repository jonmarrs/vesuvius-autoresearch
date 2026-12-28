# Design and architecture review — the owner's #684, recorded label scans on storage chunk boundaries

Date: 2026-12-15, checked on 2026-12-28. Baseline: `635f064` (main after round #350's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 13:12 UTC firing on 2026-12-15. The firings from 14:12 onward are left for later rounds.
Since round #350's baseline, main gained only round #350's own record.

It takes **#684** (2026-11-30), the next merge in order. `validate_input_arrays` in
`src/vesuvius_autoresearch/core/proofreader_session.py` scanned wide or signed labels in blocks of at most 64 voxels
an axis, which can split one storage chunk over several reads and decode it each time. Since #682 a recorded launch
refuses a label whose decoded chunk exceeds the per-file limit, so #684 has a bounded scan read each storage chunk
whole, in one request, and delete each read before the next. An unbounded scan keeps the 64-voxel blocks.
`docs/PROOFREADER_SESSION_RECORDS.md` says the scan reads one storage chunk per request and releases its result before
the next read.

Later merges key the choice on whether the launch is recorded, and split a regular scan's chunk only when it exceeds
64 cubed voxels. A recorded launch whose fill is in range reads only the chunk files it captured. One whose fill is
undefined or out of range must find every chunk, and then scans them all through the same chunk-aligned regions.

#684's test, **`test_recorded_range_scan_reads_each_storage_chunk_once`**, launches a recorded session on a 129 by 8
by 8 label in 80 by 8 by 8 chunks. It requires exactly two reads, each of a whole chunk, at z 0 and z 80, with no
earlier read still alive, and all reads released at the end. A 256 in the last voxel must be refused. Today it accepts
the chunks in either order and, when refusing, a scan that stops at the chunk holding the 256.

None of this code is registered.

## What changed

One test, with two cases, added at the end of `tests/test_proofreader_session.py`. No other file changed, and no owner
line changed.

This round made 3 mutants of #684's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,399
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Two are killed by
#684's test:
- **each read kept alive** into the next request;
- **only the first 64 voxels of each axis read** from a captured chunk.

One survived: **a recorded scan's large chunk split** as a regular scan's is. A recorded scan uses the chunk-aligned
regions only when its fill is undefined or out of range, and no test gives such a launch a chunk over 64 cubed voxels.
The scan would still be correct, in more reads than the doc says.

The new test, **`test_recorded_scan_reads_a_chunk_over_the_regular_block_in_one_request`**, launches a recorded
session on one 8 by 8 by 4,100 chunk, 262,400 voxels, with an undefined fill and with a fill of 300. It requires one
read of the whole chunk and a recorded session. With it, all 3 are killed.

## Verified, no change needed

- **A whole-chunk read is bounded.** A recorded launch refuses a wide or signed label whose decoded chunk exceeds the
  per-file limit before it scans, so no read returns more than that limit.
- **Each read is released before the next.** The scan deletes its only reference to a block once the block is
  checked, and #684's test requires every earlier read to be gone at each request.
- **An edge chunk is read whole.** The scan asks for the full chunk at the volume's edge and the reader returns the
  part inside the volume, so the last voxel is scanned, as #684's test shows by refusing a 256 there.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give 1,256 passed and 3 skipped on this branch, as on `635f064`. The failing ids are
  main's 219 and the new test's two cases, all for want of villa: the launcher refuses with "Villa proofreader
  missing", as it does for #684's own test.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, the changed test module among them, gives the same 9,019 passed as on
  `635f064`. Its failing ids are main's 407 and the new test's two cases, for the same reason.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `635f064`, with the same
  5,406 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `635f064`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `635f064`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 141 of
  the 15 modules' tests on main fail here for that alone, and so do the new test's two cases, as #684's own test does.
  For the mutants only, this round put an empty file at the Villa proofreader's path in its own worktree, as round
  #345 did: the launcher checks only that the file exists, and the tests replace the process it starts. With it, both
  new cases pass. The file was removed before the checks below, and nothing under villa was committed. The CPU
  workflow's portable profile does not run this module.
- **Merged since round #232's baseline, and not reviewed:** #685, #688, #691, #693, #695, #698, #700, #702, #704, #706,
  #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772,
  #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913,
  #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to
  #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123,
  #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159,
  #1161, #1163 to #1245, #1247 to #1249, #1251 to #1253, #1260, #1262, #1267. #1100 and #1104 were reviewed while open
  (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in 6435586629, posted just after it merged. The
  owner's #1128, #1133, #1143 and #1154 were reviewed while open, in 6433370903, 6434020487, 6435586764 and 6443043855
  and #1143's later commit in 6438393083, and merged on the commits reviewed. #1253 was reviewed while open, in
  6522923273, and merged with one more commit, which loads `repro/new_reconstruction/compare.py` by its path in one
  test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
