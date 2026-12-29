# Design and architecture review — the owner's #702, no range scan of labels their dtype bounds

Date: 2026-12-15, checked on 2026-12-29. Baseline: `a1ab518` (main after round #358).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 21:12 UTC firing on 2026-12-15. The firings from 22:12 onward are left for later rounds.
Since round #358's baseline, main gained only round #358's own record.

It takes **#702** (2026-11-30), the next merge in order. The approved label TIFFs and the launch's source labels
must hold values in `0..255`. In `src/vesuvius_autoresearch/core/proofreader_session.py`, #702 moves the launch's
dtype test into `_label_dtype_fits_uint8`, true for Boolean and one-byte unsigned labels, and uses it to skip the
minimum and maximum scans of each approved label TIFF of those dtypes. `docs/PROOFREADER_SESSION_RECORDS.md` says
that Boolean and uint8 TIFFs satisfy the range by dtype, and that signed and wider labels are scanned.

A later merge replaced the TIFF check with `_label_values_fit_uint8`, which scans only the bounds a dtype can exceed:
the minimum of signed labels and the maximum of labels wider than a byte. The launch scans its source labels'
blocks with the same function, and still returns before scanning when `_label_dtype_fits_uint8` holds.

#702's test: **`test_approved_bool_and_uint8_labels_need_no_range_scan`** verifies a Boolean and a uint8 label TIFF
through a view whose `min` and `max` fail the test.

None of this code is registered.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made 7 mutants of #702's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,414
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. All 7 are
killed:
- **Boolean labels left out of the helper** and **signed bytes let in**, by round #350's test that a launch
  bounds signed one-byte labels but not Boolean ones;
- **two-byte unsigned labels let in** and **the launch never scanning**, by the owner's test that a launch refuses
  out-of-range labels in its captured source;
- **the launch always scanning**, by the owner's test of the decoded label chunk budget, which admits a one-byte
  label chunk over it;
- **the maximum of one-byte TIFFs scanned** and **the minimum of Boolean TIFFs scanned**, by the owner's later test
  that approved labels are scanned only for the bounds their dtype can exceed.

## Verified, no change needed

- **The skipped bounds cannot be exceeded.** A Boolean or one-byte unsigned value lies in `0..255` by its dtype,
  and a one-byte signed value cannot exceed 255. Every other dtype is scanned for the bounds it can exceed.
- **Only integer and Boolean labels reach the check.** The TIFF capture refuses label dtypes of any other kind first,
  and the launch refuses non-categorical label arrays before it decides whether to scan.
- **The two checks agree.** The launch and the approved TIFFs share `_label_values_fit_uint8`, so a label value
  admitted at launch is admitted in an approved TIFF and the reverse.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `a1ab518`, all for want of villa, with 1,269 passed
  and 3 skipped, as on main.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,307 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 277 modules, gives the same 410 failing ids as on `a1ab518`, with 9,067 passed,
  as on main. One of them is the suite guard noted in round #357's record, which the owner's open #1288 fixes.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `a1ab518`, with the same
  5,497 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `a1ab518`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `a1ab518`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 145 of
  the 15 modules' tests on main fail here for that alone. For the mutants only, this round put an empty file at the
  Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file exists, and
  the tests replace the process it starts. The file was removed before the checks below, and nothing under villa was
  committed.
- **Merged since round #232's baseline, and not reviewed:** #704, #706, #708, #710, #712, #714, #716,
  #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867
  to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923,
  #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025,
  #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134,
  #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247 to #1249,
  #1251 to #1253, #1260, #1262, #1267. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898),
  #1117 in round #319, and #1142 in 6435586629, posted just after it merged. The owner's #1128, #1133, #1143 and #1154
  were reviewed while open, in 6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083,
  and merged on the commits reviewed. #1253 was reviewed while open, in 6522923273, and merged with one more commit,
  which loads `repro/new_reconstruction/compare.py` by its path in one test. The owner's #1275 was reviewed while open,
  in 6532801576, and merged on the commit reviewed, and #1277 in 6533888990, posted just after it merged. The owner's
  #1281, #1282 and #1283, which merged during this round, were reviewed just after they merged, in 6537348258,
  6537348346 and 6537348439.
  #1284, which merged during round #356, was reviewed just after it merged, in 6537463426, and #1285 while open, in
  6537463561, and merged on the commit reviewed. The owner's #1289, which merged during this round, was reviewed
  just after it merged, in 6538165410.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
