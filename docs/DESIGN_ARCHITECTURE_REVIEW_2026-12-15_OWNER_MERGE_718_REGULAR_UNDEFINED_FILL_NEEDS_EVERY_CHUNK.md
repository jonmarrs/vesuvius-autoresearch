# Design and architecture review — the owner's #718, regular labels with undefined fill need every chunk

Date: 2026-12-16, checked on 2026-12-29. Baseline: `ac747cf` (main after the owner's #1315).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 05:12 UTC firing on 2026-12-16. The firings from 06:12 onward are left for later rounds.
Since round #366's baseline, `a5ab955`, main gained round #366's own record and tests, and the owner's #1315, which
merged during this round.

It takes **#718** (2026-12-01), the next merge in order. #716 had required a recorded launch with an undefined label
fill to hold every logical chunk. A regular launch still started the proofreader for incomplete Boolean and uint8
labels with an undefined fill, and wide or signed labels reached voxel decoding before the missing chunk was named.
#718 checks the expected chunk file for every logical chunk before any voxel read, and names the first missing key
in grid order. The check runs before the dtype test, so it covers Boolean and uint8 labels too.

Later merges moved the check into `_check_label_chunk_files`, `_expected_chunk_files` and `_chunk_key` in
`src/vesuvius_autoresearch/core/proofreader_session.py`. They extended it to an out-of-range fill, and shared it
with receipts that select a level of an OME group, which check the captured inventory rather than the files.

#718's test, **`test_unrecorded_undefined_fill_requires_all_chunks`**, is now
**`test_unrecorded_invalid_fill_requires_all_chunks`** in `tests/test_proofreader_launcher.py`, with cases for an
out-of-range fill added.

None of this code is registered.

## What changed

Four tests, five cases, added at the end of `tests/test_trace_plane.py` for the owner's #1315. Nothing was added for
#718. No code changed, and no owner line changed.

This round made 11 mutants of #718's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,423
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. All 11 are
killed. The harness met these first failures:
- **a missing chunk accepted for an undefined fill**, **the key or the path left out of the refusal**, **stored and
  missing chunks swapped**, **only wide or signed labels checked**, **an undefined fill skipped** and **the check
  stopped at the first stored chunk**, by `test_grouped_receipt_checks_label_coverage_before_voxel_reads`, which
  shares the check;
- **a directory counted as a stored chunk**, by #718's test;
- **the key built from voxel origins** and **the key always joined with dots**, by
  `test_grouped_receipt_checks_ct_coverage_from_the_inventory`, as the CT check shares the key;
- **a scan of listed chunks for an undefined fill**, by `test_regular_label_scan_reads_before_planning_later_chunks`.

Run alone, #718's test kills each of them but the last, which changes only how the scan finds chunks that the check
has already shown are all stored.

### The owner's #1315

#1315 added `repro/fibers/trace_plane.py`. Its `fit_plane` estimates a common plane normal from length-weighted chord
directions and withholds it when the two lowest eigenvalues are within 1e-8. Its `tangent_error` scores fixed
directions against a normal as a length-weighted RMS sine. This round made 21 mutants of them and ran them against
their 16 tests. 14 are killed, among them zero steps kept, the moment unweighted or left undivided, the largest axis
taken, the gap measured to the largest eigenvalue, a threshold of 1e-10, the score unweighted or left squared, and
the masked, finite, chord shape and NaN normal checks loosened. One is equivalent in practice: **a gap of exactly
1e-8 resolved**.

Six are not:
- **the common scale dropped.** Coordinates near the float limit then give infinite lengths, and the fit fails. The
  new **`test_coordinates_near_the_float_limit_keep_their_directions`** fits two chords
  with components of 1.5e308;
- **a threshold of 1e-6.** No test has a gap between 1e-8 and 1/6. The new
  **`test_a_gap_just_above_the_threshold_resolves_the_normal`** requires a gap of 1e-7 to resolve;
- **a loose unit-length tolerance**, and **the normal's shape unchecked.** A normal of length 1 + 1e-9 would pass, and
  a 3-by-1 column would reach the score. The new **`test_a_normal_must_be_a_unit_vector_of_three_components`**
  requires the refusal for both;
- **Boolean coordinates accepted.** The new **`test_boolean_coordinates_are_refused`** requires the refusal from both
  functions.

Each new test passes today and fails under its own mutants. On 500 random draws of 2 to 11 chords at three scales,
every normal was resolved, and no one of 4,000 random unit vectors scored below it. The audit section's example runs
as written.

## Verified, no change needed

- **The docs.** `docs/PROOFREADER_SESSION_RECORDS.md` says regular setup checks the expected files directly and names
  the first missing key, and that Boolean and uint8 labels still need complete coverage when the fill is undefined.
  Both hold, and the killed mutants above pin both.

## Observations for the owner (not changed)

None this round.

## Verification

The full checks ran on `1d0c0a1`, before #1315 merged. The branch was then brought up to `ac747cf`, and the checks
that #1315 or the tests for it could affect were run again there.

- **After #1315**, on `ac747cf`:
  - the 15 modules above, with `tests/test_trace_plane.py`, give the same 221 failing ids as on main, with 1,299
    passed against main's 1,294;
  - `tests/test_trace_plane.py` alone gives 21 passed against main's 16;
  - Ruff `check` and `ruff format` on the changed test file are clean, as below, and mypy is clean over 1,316 files;
  - the docs and the doc audit below were run there, and give on main the same results as on `1d0c0a1`.
- **The 15 modules** above give the same 221 failing ids as on `1d0c0a1`, all for want of villa, with the same
  1,278 passed and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the changed test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,314 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 409 failing ids as on `1d0c0a1`, with the same
  9,125 passed.
- **The 366 test modules outside the suite** give the same 23 failing ids as on `1d0c0a1`, with the same
  5,582 passed, 138 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record's final text, give the same 48 failing ids as on
  `ac747cf`, with the same 916 passed.
- **The doc audit**, run with this record's final text, lists the same unresolved references as on `ac747cf`. Only
  the summary counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated
  records cite, so the audit and mypy were run without it.
- **The smoke test** gives 8 passed and 3 skipped.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so the
  tests among the 15 modules that launch it fail here for that alone. For the mutants only, this round put an empty
  file at the Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file
  exists, and the tests replace the process it starts. The file was removed before the checks below, and nothing
  under villa was committed.
- **The mutants of #1315** were run in a separate worktree on `ac747cf`.
- **Merged since round #232's baseline, and not reviewed:** #721,
  #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867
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
  just after it merged, in 6538165410. The owner's #1293, which merged during round #360, was reviewed just after it
  merged, in 6539572874, and #1294, #1295 and #1296, which merged during round #360 too, in 6539670216,
  6539778880 and 6539837702. Round #360 added a test for #1296. The owner's #1298, which merged during round #361,
  was reviewed just after it merged, in 6540406455, and round #361 added five tests for it.
  The owner's #1300, which merged at the start of round #362, was reviewed just after it merged, in 6541332556, and
  round #362 added a test for it.
  The owner's #1302 and #1303, which merged between rounds #362 and #363, were reviewed after they merged, in
  6542544922 and 6542545063, and round #363 added tests for both. The owner's #1305, which merged during round
  #363, was reviewed just after it merged, in 6542658015, and round #363 added a test for it.
  The owner's #1306, which merged during round #364, was reviewed just after it merged, in 6542940556, and
  needed no new test. The owner's #1308, which merged during round #364 too, was reviewed just after it merged, in
  6543723215, and round #364 added a test for it. The owner's #1310, which merged during round #365, was reviewed just
  after it merged, in 6544611299, and round #365 added two tests for it. The owner's #1312, which merged during round
  #366, was reviewed just after it merged, in 6545434260, and round #366 added a test for it. The owner's #1313, which
  merged during round #366 too, was reviewed just after it merged, in 6545736919, and round #366 added two tests for
  it. The owner's #1315, which merged during round #367, was reviewed just after it merged, in 6546704599, and round
  #367 added four tests for it.
  The owner's #1304 was reviewed while open, in 6542604407.
  The owner's #1287 and #1288 were reviewed while open, in 6537779870 and 6538165526, and merged on the commits
  reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
