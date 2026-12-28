# Design and architecture review — the owner's #685, approved CT crops compared one storage chunk at a time

Date: 2026-12-15, checked on 2026-12-28. Baseline: `d09514a` (main after round #351's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 14:12 UTC firing on 2026-12-15. The firings from 15:12 onward are left for later rounds.
Since round #351's baseline, main gained only round #351's own record.

It takes **#685** (2026-11-30), the next merge in order. With `--verify-approved-patches`, `_verify_exports` in
`src/vesuvius_autoresearch/core/proofreader_session.py` read each approved image's CT crop with one `get_chunk`, which
decodes every storage chunk the crop touches and assembles a crop-sized array. #685 adds `_ct_crop_matches`. It
refuses a crop outside the CT. For each storage chunk the crop overlaps, it reads only the overlap, checks the read's
type up to byte order, and compares it with the matching region of the TIFF. It deletes each read before the next.
`docs/PROOFREADER_SESSION_RECORDS.md` says the checker compares the image with one overlapping CT storage chunk at a
time and releases each CT read after comparison.

Later merges move the loop into `_zarr_crop_matches`, which the edited-label comparison shares without the type check.
They require each CT chunk file when the CT has no fill value, compare into one scratch buffer, and have the TIFF
capture refuse a TIFF whose type is not the CT's.

#685's test, **`test_ct_crop_is_compared_one_storage_chunk_at_a_time`**, verifies a crop at (5, 6, 7) on a 16-voxel
cube in 8-voxel chunks. It requires eight reads, each of one chunk's overlap, in order, with no earlier read alive at
each read or at the end. A flipped voxel in the crop must be refused.

None of this code is registered.

## What changed

One test added at the end of `tests/test_proofreader_session.py`. No other file changed, and no owner line changed.

This round made 11 mutants of #685's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,401
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Eight are killed:
- **chunks counted from the crop's origin**, **an overlap's start not clamped to the crop**, **its stop not clipped
  to the crop**, **each read kept alive** into the next and **a differing chunk ignored**, by #685's test;
- **a crop at the far edge refused** and **the TIFF region not offset by the crop's origin**, by the owner's test that
  approved pairs equal to the recorded CT are verified and hashed;
- **byte order not normalized** in the type check, by #680's test of bounded blocks, whose CT is big-endian.

One survived: **the type check dropped.** The TIFF capture refuses a TIFF of another type first, so no test reaches
the check with a read of another type. The new test,
**`test_a_ct_read_of_another_type_does_not_match_even_with_equal_values`**, calls `_zarr_crop_matches` directly. A
read with equal values in a wider type must not match when types are matched, and must match when they are not. A
big-endian read of the same type must match. With it, the 9 that are not equivalent are killed.

Two are equivalent: **a negative origin allowed** and **a crop past the far edge allowed.** The approved coordinates
are checked against the recorded shape, which the CT and the edited-label Zarr must match, so no caller passes such a
crop. A region outside the array also reads short or empty, which the comparison's shape check refuses. This round
confirmed that by hand for crops at z -2, 12 and 16 of a 16-voxel array.

## Verified, no change needed

- **Each read is bounded.** A read is at most one storage chunk's overlap with the crop, and the checker refuses a CT
  whose decoded chunk exceeds the per-file limit before the first pair.
- **Each read is released before the next.** The loop deletes its only reference to a read once it is compared, and
  #685's test requires every earlier read to be gone at each request.
- **The regions line up.** Each read's region is the chunk's overlap with the crop, and the TIFF region is the same
  overlap offset by the crop's origin, so every voxel of the crop is compared once.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `d09514a`, all for want of villa, with 1,257 passed
  and 3 skipped against main's 1,256 and 3. The one more passing is the new test.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, the changed test module among them, gives the same 409 failing ids as on
  `d09514a`, with 9,020 passed against main's 9,019.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `d09514a`, with the same
  5,406 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `d09514a`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `d09514a`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure. The
  byte-order mutant was added after the new test was written. It was run first against the owner's tests alone.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 141 of
  the 15 modules' tests on main fail here for that alone. For the mutants only, this round put an empty file at the
  Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file exists, and
  the tests replace the process it starts. The file was removed before the checks below, and nothing under villa was
  committed. The new test does not launch the proofreader, so it runs either way.
- **Merged since round #232's baseline, and not reviewed:** #688, #691, #693, #695, #698, #700, #702, #704, #706, #708,
  #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to
  #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918
  to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009,
  #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127,
  #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to
  #1245, #1247 to #1249, #1251 to #1253, #1260, #1262, #1267. #1100 and #1104 were reviewed while open (reviews
  6431081004 and 6430810898), #1117 in round #319, and #1142 in 6435586629, posted just after it merged. The owner's
  #1128, #1133, #1143 and #1154 were reviewed while open, in 6433370903, 6434020487, 6435586764 and 6443043855 and
  #1143's later commit in 6438393083, and merged on the commits reviewed. #1253 was reviewed while open, in 6522923273,
  and merged with one more commit, which loads `repro/new_reconstruction/compare.py` by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
