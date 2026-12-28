# Design and architecture review — the owner's #678, decoded proofreader crops released after comparison

Date: 2026-12-15, checked on 2026-12-28. Baseline: `8839815` (main after round #347's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 10:12 UTC firing on 2026-12-15. The firings from 11:12 onward are left for later rounds.
Since round #347's baseline, main gained only round #347's own record.

It takes **#678** (2026-11-30), the next merge in order. With `--verify-approved-patches`, `_verify_exports` in
`src/vesuvius_autoresearch/core/proofreader_session.py` checks each approved pair: it decodes the image TIFF, compares
it with the recorded CT crop, decodes the label TIFF, checks its values fit 0..255 and, with `--verify-edited-labels`,
compares it with the edited-label Zarr. It decoded both TIFFs before comparing, so the image, its CT crop and the label
were live at once, and the last pair's arrays stayed live into the next pair's decodes. #678 decodes the label only
after the image comparison and deletes the image and the CT crop first, then deletes the label once it is checked.
`docs/PROOFREADER_SESSION_RECORDS.md` says so.

Later merges compare the image with one CT storage chunk at a time and delete each CT read after its comparison, and
read a contiguous TIFF through a read-only mapping of its snapshot. Today the loop deletes the image before decoding
the label and the label before the next pair, as #678 set out.

#678's test, **`test_approved_crops_are_released_before_the_next_tiff_decode`**, wraps the TIFF capture and the CT
read to keep a weak reference to every array they return. Each TIFF capture requires every earlier array to be gone,
and after two pairs, with and without the edited-label comparison, all six must be gone.

None of this code is registered.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made 4 mutants of #678's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,394
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. All 4 are killed
by #678's test:
- **the image kept** while the label is decoded;
- **the label kept** into the next pair's decodes;
- **the label decoded before the image comparison**, as before #678;
- **the image released with the label**, after the label's decode.

## Verified, no change needed

- **Nothing else holds the arrays.** The pair's entry keeps only the paths and each TIFF's byte count and digest. The
  comparison helpers' views and CT reads die with their frames, so the deletes free the arrays.
- **A mapped TIFF is released with its array.** For a contiguous TIFF, the array is a read-only mapping of the
  snapshot, and deleting it drops the mapping. The checker never holds two pairs' mappings.
- **The order costs no check.** The label is decoded only when the image matches. A pair with a mismatched image and
  a bad label TIFF is now refused for the image instead of the label, so it is refused either way. The export
  inventory is still compared with its saved state after the last pair.
- **The doc matches the code.** `docs/PROOFREADER_SESSION_RECORDS.md` says the checker releases each CT read after
  comparison, releases the image before opening the label TIFF and releases the label after verification.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give 1,253 passed and 3 skipped on this branch, as on `8839815`, with the same
  217 failing ids, all for want of villa.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, gives the same 405 failing ids as on `8839815`, with the same 9,016
  passed.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `8839815`, with the same
  5,406 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `8839815`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `8839815`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 141 of
  the 15 modules' tests fail here for that alone. For the mutants only, this round put an empty file at the Villa
  proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file exists, and the
  tests replace the process it starts. The file was removed before the checks below, and nothing under villa was
  committed. #678's test does not launch the proofreader, so it runs either way.
- **Merged since round #232's baseline, and not reviewed:** #680, #682, #684, #685, #688, #691, #693, #695, #698, #700,
  #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740,
  #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902,
  #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001,
  #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to
  #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to
  #1157, #1159, #1161, #1163 to #1245, #1247 to #1249, #1251 to #1253, #1260, #1262, #1267. #1100 and #1104 were
  reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in 6435586629, posted just
  after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed while open, in 6433370903, 6434020487,
  6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged on the commits reviewed. #1253 was
  reviewed while open, in 6522923273, and merged with one more commit, which loads `repro/new_reconstruction/compare.py`
  by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
