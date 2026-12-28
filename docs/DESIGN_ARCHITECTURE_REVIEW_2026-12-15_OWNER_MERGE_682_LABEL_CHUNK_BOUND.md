# Design and architecture review — the owner's #682, the decoded label chunk bounded in a recorded launch

Date: 2026-12-15, checked on 2026-12-28. Baseline: `5987edd` (main after round #349's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 12:12 UTC firing on 2026-12-15. The firings from 13:12 onward are left for later rounds.
Since round #349's baseline, main gained only round #349's own record.

It takes **#682** (2026-11-30), the next merge in order. The pinned proofreader saves `uint8` labels, so
`validate_input_arrays` in `src/vesuvius_autoresearch/core/proofreader_session.py` scans wide or signed categorical
labels for values outside 0..255, decoding them chunk by chunk. Nothing bounded the decoded size of a chunk, which a
small compressed file can hide. #682 gives `validate_input_arrays` a `max_label_chunk_bytes` keyword, and the recorded
launch's `create_record` passes it the per-file limit. A wide or signed label whose declared chunk shape times its item
size exceeds that limit is refused before the scan reads anything, even when the array is smaller than one chunk.
Boolean and `uint8` labels are neither scanned nor bounded. `docs/PROOFREADER_SESSION_RECORDS.md` says so.

Later merges give the regular launch in `scripts/launch_proofreader.py` the same bound and apply it before the chunk
coverage checks. Today `needs_label_scan` decides both the bound and the scan.

#682's test, **`test_recorded_launch_bounds_decoded_label_range_scan`**, launches a recorded session on an 8 by 16 by
16 label stored in one 8 by 32 by 32 chunk, whose compressed file is under every limit used. A `uint16` label is
refused at 4,096 bytes with no read and accepted at 16,384 bytes, its decoded chunk, after one read. A `uint8` label is
accepted at 4,096 bytes with no read.

None of this code is registered.

## What changed

One test, with two cases, added at the end of `tests/test_proofreader_session.py`. No other file changed, and no owner
line changed.

This round made 8 mutants of #682's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,397
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Six are killed:
- **a chunk at the limit refused**, **the array's shape used instead of the chunk's**, **`uint8` labels bounded**,
  **the recorded launch left unbounded** and **the source tree's limit passed instead of the per-file limit**, by
  #682's test;
- **the item size ignored**, by the owner's later test that the regular preflight bounds decoded label chunks when
  asked, through the byte count in its message.

Two survived. Each changes which types the bound covers, and no test has either type under a limit:
- **signed byte labels left unbounded.** An `int8` label can hold values below 0, so it is scanned, and the doc says
  the limit caps the chunk before scanning wide or signed labels.
- **Boolean labels bounded.** A Boolean label cannot leave 0..255, and the doc says it has metadata-only range checks.

The new test, **`test_recorded_launch_bounds_signed_byte_labels_but_not_boolean_ones`**, launches a recorded session on
#682's layout at a 4,096-byte limit. An `int8` label, with an 8,192-byte decoded chunk, must be refused before any
read. A Boolean label of the same layout must be accepted with no read. With it, all 8 are killed.

## Verified, no change needed

- **The bound precedes every read.** It is checked as soon as the scan is known to be needed, before the chunk
  coverage checks and the scan. #682's test requires no label read when it refuses.
- **The decoded size is what is bounded.** The check multiplies the declared chunk shape by the item size, which is
  what one chunk decodes to, so a well-compressed chunk cannot slip under the limit. A partial edge chunk is counted
  at its declared shape, as the doc says.
- **The limit is the per-file one.** The recorded launch passes `max_file_bytes`, the limit the doc names, and the
  message names it and the chunk's decoded size.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give 1,256 passed and 3 skipped on this branch, as on `5987edd`. The failing ids are
  main's 217 and the new test's two cases, all for want of villa: the launcher refuses with "Villa proofreader
  missing", as it does for #682's own test.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, the changed test module among them, gives the same 9,019 passed as on
  `5987edd`. Its failing ids are main's 405 and the new test's two cases, for the same reason.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `5987edd`, with the same
  5,406 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `5987edd`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `5987edd`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure. The
  item-size mutant's failure was confirmed by hand: the later test requires 2,097,152 bytes in the message and gets
  1,048,576.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 141 of
  the 15 modules' tests on main fail here for that alone, and so do the new test's two cases, as #682's own test does.
  For the mutants only, this round put an empty file at the Villa proofreader's path in its own worktree, as round
  #345 did: the launcher checks only that the file exists, and the tests replace the process it starts. With it, both
  new cases pass. The file was removed before the checks below, and nothing under villa was committed. The CPU
  workflow's portable profile does not run this module.
- **Merged since round #232's baseline, and not reviewed:** #684, #685, #688, #691, #693, #695, #698, #700, #702, #704,
  #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to
  #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911,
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
