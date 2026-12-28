# Design and architecture review — the owner's #673, proofreader source fingerprints streamed

Date: 2026-12-15, checked on 2026-12-28. Baseline: `18346b5` (main after round #344's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 07:12 UTC firing on 2026-12-15. The firings from 08:12 onward are left for later rounds.
Since round #344's baseline, main gained only round #344's own record.

It takes **#673** (2026-11-30), the next merge in order. `src/vesuvius_autoresearch/core/proofreader_session.py`
fingerprints each proofreader source tree, the CT and label Zarr directories a recorded session binds, by hashing one
JSON line per file: its relative name, byte count and SHA-256, in sorted order. It read each file whole with
`capture_bytes` and hashed the bytes. #673 adds `capture_sha256_and_size` to
`src/vesuvius_autoresearch/core/file_capture.py`, which returns the digest and the byte count from one bounded read in
blocks, and keeps `capture_sha256` as a wrapper that returns the digest. The fingerprint uses the new function, so no
source file is held whole, and the receipt format is unchanged. `docs/PROOFREADER_SESSION_RECORDS.md` says the count
and digest come from one bounded read in blocks of at most 1 MiB. Later merges share one read buffer across a tree's
files, no larger than the largest file needs, and sort names by path component.

#673's test, **`test_source_fingerprint_streams_files_and_keeps_the_receipt_format`**, fingerprints a tree with a
file over 2 MiB and an empty file, with `capture_bytes` made to fail, and requires the digest of the old receipt
format, computed independently. Later merges added a nested file and require one shared 1 MiB buffer, read more than
once. #673 also moved two owner tests of a source changed during capture onto the new function.

None of this code is registered. `scripts/training/promotion.py`, which is, calls `capture_sha256` and is unchanged.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made 9 mutants of #673's part of today's code and ran them against 15 test modules: the 8 that reach the
proofreader session or the file captures, and the 7 that reach the training promotion. With the placeholder described
at the end, 1,391 passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa.
All 9 are killed:
- **the byte count read after the file is closed**, by the owner's test that a receipt is an initial record even when
  the GUI makes no progress, which records a session;
- **a byte count of zero**, **one byte short**, **only the first block hashed**, **2 MiB blocks**, **the line's count
  and digest swapped**, **the count left out of the line** and **each file read whole with `capture_bytes`**, by
  #673's test;
- **`capture_sha256` returning the byte count**, by the owner's test that validation rejects a catalog rewrite
  reverted after parsing, which reaches it through the training promotion's image digests.

## Verified, no change needed

- **The count is of the bytes hashed.** `capture_sha256_and_size` takes the count from the stream's position inside
  the bounded open, after the last block, and the bounded open then refuses a file whose size or times moved while it
  was read. The count and digest describe one read of an unchanged file, as the line from the whole-file read did.
- **The receipt format holds.** Each line still lists the relative name, the count and the digest, in that order, as
  ASCII JSON, so a receipt recorded before #673 verifies after it. #673's test computes the old format on its own.
- **The wrapper keeps its digest.** `capture_sha256` returns the first item of the pair, so its callers, the
  registered promotion among them, get the same digest from the same bounded read.
- **A source file is never held whole.** It is read through one buffer of at most 1 MiB. Whole-file captures remain
  only for the session's own JSON records, under their own byte limit.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give 1,250 passed and 3 skipped on this branch, as on `18346b5`, with the same
  217 failing ids, all for want of villa.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, gives the same 405 failing ids as on `18346b5`, with the same 9,013
  passed.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `18346b5`, with the same
  5,397 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `18346b5`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `18346b5`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 141 of
  the 15 modules' tests fail here for that alone. For the mutants only, this round put an empty file at the Villa
  proofreader's path in its own worktree: the launcher checks only that the file exists, and the tests replace the
  process it starts. The 46 tests that parse the proofreader's own functions still failed. The file was removed
  before the checks below, and nothing under villa was committed. Without it, the byte count read after closing is
  still killed, by #673's test.
- **Main moved during validation.** The owner's #1267 merged while the full runs above were on `18346b5`. It checks
  single-trace support at the points the spiral fitter retains, in `scripts/afv_generator_join_identity.py`, and touches
  neither the proofreader session nor the file captures. On its merge, `82fdbea`, the 24 doc modules and the doc audit
  were run again with this record in place, and the 15 modules above, with that script's test module. They give the same
  failing ids as main there, the same passed counts and the same unresolved references.
- **Merged since round #232's baseline, and not reviewed:** #675, #676, #678, #680, #682, #684, #685, #688, #691, #693,
  #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734,
  #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to
  #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to
  #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to
  #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149,
  #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247 to #1249, #1251 to #1253, #1260, #1262, #1267. #1100
  and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in 6435586629,
  posted just after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed while open, in 6433370903,
  6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged on the commits reviewed.
  #1253 was reviewed while open, in 6522923273, and merged with one more commit, which loads
  `repro/new_reconstruction/compare.py` by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
