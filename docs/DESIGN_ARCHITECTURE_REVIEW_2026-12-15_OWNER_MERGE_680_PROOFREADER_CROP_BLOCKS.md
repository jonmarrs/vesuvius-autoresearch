# Design and architecture review — the owner's #680, proofreader crop comparisons in bounded blocks

Date: 2026-12-15, checked on 2026-12-28. Baseline: `cfb3c29` (main after round #348's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 11:12 UTC firing on 2026-12-15. The firings from 12:12 onward are left for later rounds.
Since round #348's baseline, main gained only round #348's own record.

It takes **#680** (2026-11-30), the next merge in order. With `--verify-approved-patches`, `_verify_exports` in
`src/vesuvius_autoresearch/core/proofreader_session.py` compared each approved image with its CT crop, and each label
with the edited-label Zarr, using `np.array_equal`, which builds a boolean array the size of the crop. #680 adds
`_crop_arrays_equal`. It refuses regions of different shapes, walks both through a buffered `np.nditer` in blocks of
`_CROP_COMPARE_BLOCK_VOXELS`, 262,144 voxels, and stops at the first block that differs.
`docs/PROOFREADER_SESSION_RECORDS.md` says comparisons operate on blocks of up to 262,144 voxels.

Later merges compare each crop one storage chunk at a time, in `_zarr_crop_matches`, and write each block's result into
one scratch buffer the caller sizes to the smaller of the region and the block. `_crop_arrays_equal` keeps #680's
shape check, buffered loop and early stop.

#680's test, **`test_approved_image_and_label_comparisons_use_bounded_blocks`**, sets a small block and records every
comparison. Each block must fit, the blocks must cover both crops once, and a label differing in its last voxel must be
refused. As merged, its crop sat on one 8-voxel storage chunk. Later merges moved it to 4-voxel chunks, for the
chunk-at-a-time comparison, and require each comparison's blocks to share one buffer.

None of this code is registered.

## What changed

Three tests added at the end of `tests/test_proofreader_session.py`. No other file changed, and no owner line changed.

This round made 9 mutants of #680's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,394
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Five are killed:
- **numpy's default buffer size**, **only the first block compared** and **the whole crop compared at once**, by
  #680's test;
- **a differing block ignored** and **a block matching if any voxel matches**, by the owner's later test that the CT
  crop is compared one storage chunk at a time.

Three survived:
- **a block of 1,048,576 voxels.** Every test sets its own block, so none checks the 262,144 the doc states.
- **no shape check.** Both callers read exactly the region they compare, so no test passes regions of different
  shapes. Without the check, a region that broadcasts to the crop would match it, and one that does not would raise
  numpy's error instead of being a mismatch.
- **an unbuffered loop.** With 4-voxel chunks, each region in #680's test is a strided view, which an unbuffered loop
  also walks in short runs. A crop on one storage chunk, as the test had it when merged, is read as contiguous arrays,
  which the loop hands over whole: more voxels than the scratch buffer holds, so the comparison raises. On real data
  that is any crop on one storage chunk of more than 262,144 voxels, such as a 128-voxel patch on 128-voxel chunks.

The fourth, **zero-size regions refused**, is equivalent: the patch size is a positive integer, and every storage
chunk the comparison visits overlaps the crop.

The new tests:
- **`test_a_crop_on_one_storage_chunk_is_still_compared_in_bounded_blocks`** verifies a pair on one 8-voxel chunk
  with a 32-voxel block. Every block must fit, the blocks must cover both crops, and a differing last voxel is refused.
- **`test_comparisons_go_in_blocks_of_262144_voxels`** compares two contiguous regions of 524,288 voxels with a
  scratch buffer of 262,144 and requires two blocks of 262,144.
- **`test_a_region_of_another_shape_never_matches`** requires a region that would broadcast to the crop, and one that
  would not, both to be mismatches.

With them, the 8 that are not equivalent are killed.

## Verified, no change needed

- **The memory is bounded.** Each comparison holds at most one block of each operand's buffered copy and the scratch
  buffer of at most 262,144 booleans, whatever the crop's size.
- **Mixed types compare by value.** The image comparison requires the CT's type, in either byte order, before it
  compares. The label comparison compares values across types, so an `int16` label TIFF can match a `uint8` Zarr, as
  before #680.
- **The first difference ends the comparison.** The loop returns at the first block that differs, and the caller
  refuses the pair with the same message as before.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give 1,256 passed and 3 skipped on this branch, against 1,253 on `cfb3c29` (the new
  tests), with the same 217 failing ids, all for want of villa.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, the changed test module among them, gives the same 405 failing ids as on
  `cfb3c29`, with 9,019 passed against main's 9,016.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `cfb3c29`, with the same
  5,406 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `cfb3c29`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `cfb3c29`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **The unbuffered loop's failure** was confirmed by hand: the new test fails on numpy's refusal to write 512 results
  into a 32-voxel buffer.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 141 of
  the 15 modules' tests fail here for that alone. For the mutants only, this round put an empty file at the Villa
  proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file exists, and the
  tests replace the process it starts. The file was removed before the checks below, and nothing under villa was
  committed. The new tests do not launch the proofreader, so they run either way.
- **Merged since round #232's baseline, and not reviewed:** #682, #684, #685, #688, #691, #693, #695, #698, #700, #702,
  #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744
  to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911,
  #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005
  to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123,
  #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159,
  #1161, #1163 to #1245, #1247 to #1249, #1251 to #1253, #1260, #1262, #1267. #1100 and #1104 were reviewed while open
  (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in 6435586629, posted just after it merged. The
  owner's #1128, #1133, #1143 and #1154 were reviewed while open, in 6433370903, 6434020487, 6435586764 and 6443043855
  and #1143's later commit in 6438393083, and merged on the commits reviewed. #1253 was reviewed while open, in
  6522923273, and merged with one more commit, which loads `repro/new_reconstruction/compare.py` by its path in one
  test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
