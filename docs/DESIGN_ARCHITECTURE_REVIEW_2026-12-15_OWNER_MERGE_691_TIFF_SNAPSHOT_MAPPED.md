# Design and architecture review — the owner's #691, contiguous proofreader TIFFs read through their snapshot

Date: 2026-12-15, checked on 2026-12-28. Baseline: `57cd32d` (main after the owner's #1275).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 16:12 UTC firing on 2026-12-15. The firings from 17:12 onward are left for later rounds.
Since round #353's baseline, main gained round #353's own record and the owner's #1277 and #1275. Both were
reviewed while open or just after they merged; the list at the end says where.

It takes **#691** (2026-11-30), the next merge in order. `_capture_tiff` in
`src/vesuvius_autoresearch/core/proofreader_session.py` hashes a seekable snapshot of each approved TIFF and then
decoded the voxels with `series.asarray()`. #691 names the decoded size and, when four conditions hold, reads the
voxels through a mapping of the same snapshot with `series.asarray(out="memmap")`:
- the series has a data offset, which tifffile gives only when each page's data starts where the last one ends;
- the data ends within the captured file;
- tifffile calls the first page memory-mappable, which needs a real file, data in final form and aligned voxels;
- the series has no transform.

Otherwise it decodes as before. `docs/PROOFREADER_SESSION_RECORDS.md` says disk-backed snapshots with a contiguous
layout are read through a read-only mapping, and that in-memory snapshots, packed Boolean TIFFs and noncontiguous
TIFFs use the ordinary decoder.

A later merge adds `_decode_tiff`. When the decoded bytes pass 8 MiB and the system can reserve disk blocks, it
decodes into a reserved temporary file and returns that mapping read-only.

#691's tests are **`test_tiff_samples_and_digest_share_a_bounded_snapshot`** and
**`test_disk_backed_tiff_with_nonmappable_layout_decodes_normally`**:
- An 8-voxel crop, small enough for an in-memory snapshot, must not come back as a mapping.
- A big-endian 176-voxel crop, large enough for a disk-backed one, must come back as a read-only mapping.
- A packed Boolean crop and one written page by page without metadata, on disk, must not.

None of this code is registered.

## What changed

Two tests added at the end of `tests/test_proofreader_session.py`, four cases in all. No other file changed, and
no owner line changed.

This round made 7 mutants of #691's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,402
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Two are killed:
- **a missing data offset not checked**, by the Boolean case of the owner's test that a label scan checks only the
  bounds its type can exceed;
- **memory-mappable not checked**, by the 8-voxel case of #691's first test.

Three survived:
- **Never mapped.** Always decoding passes #691's 176-voxel case: its 10.9 MB decode now goes to `_decode_tiff`'s
  temporary mapping, which is also a read-only `np.memmap`. The type no longer tells a mapped snapshot from a
  decoded copy.
- **Data that ends the file not mapped** (`<` for `<=`). tifffile writes the first page's tags, then the data, then
  the other pages' tags, so in its own files the data never ends the file.
- **The decoded size counted in voxels.** For an uncompressed TIFF the encoded size bounds the decoded size, so the
  limit check does not move. But a 16-bit TIFF whose voxels are under the decode threshold and whose bytes are over
  it would be decoded in memory instead of into the reserved file.

The new tests:
- **`test_a_contiguous_tiff_on_disk_is_read_through_its_snapshot`** captures a big-endian 8-voxel crop on a disk-backed
  snapshot, with `_decode_tiff` replaced by a failure. The crop is written as pages and as one page of separate
  planes, whose voxels end the file, as the test checks. Both must come back as a read-only mapping.
- **`test_the_decode_threshold_counts_bytes_not_voxels`** decodes a crop written page by page with the threshold set
  one byte under, and at, its 1,024 decoded bytes. The crop has 512 voxels. Under it the result must be the reserved
  mapping where `posix_fallocate` exists; at it, an ordinary array.

With them, the 5 that are not equivalent are killed.

Two are equivalent:
- **The end of the data not checked.** A series with a data offset is contiguous, and `_has_complete_tiff_strips`
  has already required every strip to lie inside the captured file. A packed Boolean TIFF, whose decoded size is
  eight times its stored size, has no data offset and is not memory-mappable.
- **The transform not checked.** In tifffile 2025.5.10 only the MD Gel reader sets a transform. It declares the
  series `float32` while the page holds stored integers, and keeps its scale on a second page. The capture's checks
  of each page's type and of the total voxel count refuse such a file first.

## Verified, no change needed

- **The mapping cannot change the record.** tifffile maps the snapshot read-only, the digest is taken from the same
  snapshot, and the tests rewrite the source file after the capture without changing the values read.
- **Byte order is kept.** A big-endian crop maps as `>u2`. The CT comparison checks the type up to byte order, and
  the comparisons compare values, which numpy reads in either byte order.
- **Only real files are mapped.** An in-memory snapshot is not memory-mappable, so a small TIFF never asks tifffile
  for a temporary mapping of its own.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `57cd32d`, all for want of villa, with 1,261 passed
  and 3 skipped against main's 1,257 and 3. The four more passing are the new tests' cases.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,307 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 277 modules, the changed test module among them, gives the same 409 failing ids as on
  `57cd32d`, with 9,060 passed against main's 9,056.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `57cd32d`, with the same
  5,414 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `57cd32d`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `57cd32d`. Only the summary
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
  committed. The new tests do not launch the proofreader, so they run either way.
- **Merged since round #232's baseline, and not reviewed:** #693, #695, #698, #700, #702, #704, #706, #708, #710, #712,
  #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854
  to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920,
  #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to
  #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to
  #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247
  to #1249, #1251 to #1253, #1260, #1262, #1267. #1100 and #1104 were reviewed while open (reviews 6431081004 and
  6430810898), #1117 in round #319, and #1142 in 6435586629, posted just after it merged. The owner's #1128, #1133,
  #1143 and #1154 were reviewed while open, in 6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later
  commit in 6438393083, and merged on the commits reviewed. #1253 was reviewed while open, in 6522923273, and merged
  with one more commit, which loads `repro/new_reconstruction/compare.py` by its path in one test. The owner's #1275 was
  reviewed while open, in 6532801576, and merged on the commit reviewed, and #1277 in 6533888990, posted just after it
  merged.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
