# Design and architecture review — the owner's #675, proofreader TIFF exports parsed from a bounded snapshot

Date: 2026-12-15, checked on 2026-12-28. Baseline: `e05d64e` (main after round #345's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 08:12 UTC firing on 2026-12-15. The firings from 09:12 onward are left for later rounds.
Since round #345's baseline, main gained only round #345's own record.

It takes **#675** (2026-11-30), the next merge in order. `_capture_tiff` in
`src/vesuvius_autoresearch/core/proofreader_session.py` reads each approved export TIFF, an image crop and a label
crop per approved pair. It checks the TIFF's series, pages and strip tables, decodes it, and records its byte count
and SHA-256 in `progress.approved_exports`. It read each file whole with `capture_bytes` and parsed a `BytesIO` of
it. #675 parses the snapshot `capture_stream` makes instead, in memory up to 8 MiB and in a temporary file above,
with the count and digest of the same read. tifffile is given the file's own name, since a disk-backed snapshot's
name can be a file descriptor number, and the strip tables are bounded by the captured size.
`docs/PROOFREADER_SESSION_RECORDS.md` says encoded snapshots above 8 MiB use temporary disk space for one file at a
time. Later merges map contiguous crops from the snapshot, decode large ones into reserved disk space, check each
strip's size against the rows per strip, and check the image's dtype against the CT's.

#675's test, **`test_tiff_samples_and_digest_share_a_bounded_snapshot`**, captures crops 8 and 176 voxels on an edge
and rewrites the file once tifffile opens the snapshot. It requires the original samples and digest, one snapshot,
closed afterwards, and an in-memory snapshot for the small crop only. Later merges added big-endian samples and the
mapped path to its cases. None of this code is registered.

## What changed

Two tests (3 cases) added to `tests/test_proofreader_session.py`, at its end. No other file changed, and no owner
line changed.

This round made 7 mutants of #675's part of today's capture and ran them against the 2 test modules that reach it,
`tests/test_proofreader_session.py` and `tests/test_proofreader_launcher.py`. With the placeholder round #345 used
for the Villa proofreader, 328 passed, with 46 ids deselected that fail on main in this container for want of villa.
Four are killed:
- **the decoded size recorded as the byte count**, by the owner's test that approved pairs equal to the recorded CT
  are verified and hashed;
- **the digest taken from the path after decoding** and **the file parsed from its path** instead of the snapshot,
  by #675's test's small case;
- **no name given to tifffile**, by its large case, whose snapshot is a temporary file.

Three survived:
- **the strip tables bounded one byte past the captured size**, and **not bounded by it at all**. No test has a
  strip that runs past the end of the file. tifffile then fails its own read, so such a file is still refused, but
  while it is decoded and with tifffile's message, not by the checker's table check before it.
- **the capture limit doubled**. No test has a TIFF whose encoded size exceeds the limit while its decoded voxels
  fit, so a small crop with a long description, up to twice the limit, was read and parsed.

The new tests:
- **`test_a_tiff_cut_inside_its_last_strip_is_refused_before_decoding`** writes a crop page by page, so that each
  page's strip follows its directory and the last strip ends the file. Cut one byte short, the file must be refused as
  invalid or incomplete TIFF data without being decoded. Whole, it decodes to its planes, with the whole file's count
  and digest.
- **`test_a_tiff_over_the_byte_limit_is_refused_before_it_is_parsed`** gives a crop 8 voxels on an edge a 4 KiB
  description. It must be refused at a limit one byte under the file's size, before tifffile opens the snapshot, and
  accepted at its size.

With them, all 7 are killed. The killing tests all run without the placeholder too.

## Verified, no change needed

- **The record describes the bytes decoded.** The count and digest come from the read that filled the snapshot, and
  tifffile reads only the snapshot, so a file replaced after its capture changes neither the record nor the samples.
- **One snapshot at a time.** The parse and the capture close together at the end of the block. Verification drops
  each image before it captures the label, and each label before the next pair, so temporary space holds one encoded
  export, as the document says.
- **The limit is the export limit.** The capture is bounded by `max_file_bytes`, as the export inventory is, so a
  file that grew past it after the inventory is refused when it is opened.

## Observations for the owner (not changed)

- **A crop tifffile reads as one block is checked by tables it does not read.** For a crop tifffile wrote with its
  own shape metadata, tifffile reads the series as one contiguous block from the first page's data offset. The
  checker validates every page's strip table, but decodes that block. This round pointed the last page's table of
  such a crop at a strip of zeros appended to the file: the crop passes the table checks and decodes to its original
  planes, while that page, read through its own table, is zeros. The digest covers the whole file, and exports from
  the pinned writer have tables that describe the block. Requiring the tables to tile the block whenever tifffile
  reads it as one, or decoding pages through their own tables, would close it. The contiguous read predates #675;
  it came with the checker in `8184fd2`.

## Verification

- **The 2 modules** above give 190 passed on this branch, against 187 on `e05d64e`, with the same 187 failing ids,
  all for want of villa.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on
  `e05d64e`, with 9,016 passed against main's 9,013 (the new tests, 3 cases).
- **The 363 test modules outside the suite** give the same 23 failing ids as on `e05d64e`, with the same
  5,403 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `e05d64e`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `e05d64e`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **The placeholder** was an empty file at the Villa proofreader's path in this round's own worktree, for the mutant
  runs only, as in round #345. It was removed before the checks above, and nothing under villa was committed.
- **Merged since round #232's baseline, and not reviewed:** #676, #678, #680, #682, #684, #685, #688, #691, #693, #695,
  #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736,
  #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895
  to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998,
  #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113,
  #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151,
  #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247 to #1249, #1251 to #1253, #1260, #1262, #1267. #1100 and
  #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in 6435586629,
  posted just after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed while open, in 6433370903,
  6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged on the commits reviewed.
  #1253 was reviewed while open, in 6522923273, and merged with one more commit, which loads
  `repro/new_reconstruction/compare.py` by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
