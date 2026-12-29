# Design and architecture review — the owner's #706, only the label bounds a dtype can exceed

Date: 2026-12-15, checked on 2026-12-29. Baseline: `c9f0db4` (main after round #360).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 23:12 UTC firing on 2026-12-15. The firings from 2026-12-16 onward are left for later rounds.
Since round #360's baseline, `bfb5c12`, main gained the owner's #1293 to #1296 and round #360's own record.

It takes **#706** (2026-12-01), the next merge in order. Labels saved by the pinned proofreader must fit `uint8`, so
wide or signed labels are scanned for values outside `0..255`, at launch and in each approved TIFF. In
`src/vesuvius_autoresearch/core/proofreader_session.py`, #706 adds `_label_values_fit_uint8`. It scans for a value
below 0 only in signed labels, and for a value above 255 only in labels wider than one byte. The launch's range scan
and the approved TIFF check both call it, so an `int8` or `uint16` label is reduced once instead of twice.
`docs/PROOFREADER_SESSION_RECORDS.md` says the checker tests the lower bound for signed labels and the upper bound
for integers wider than one byte.

#706's tests: **`test_approved_labels_scan_only_bounds_the_dtype_can_exceed`** counts the reductions of an approved
label TIFF for Boolean, `uint8`, `int8`, `uint16` and `int16` labels, and **`test_a_label_outside_0_to_255_is_refused`**
gained signed and unsigned cases with the bad value in the last voxel.

None of this code is registered.

## What changed

One test added at the end of `tests/test_proofreader_session.py` for #706, and five at the end of
`tests/test_afv_generator_join_identity.py` for the owner's #1298, which merged during this round. No code changed,
and no owner line changed.

This round made 9 mutants of #706's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,414
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Eight are
killed:
- **unsigned labels scanned for a minimum**, **zero refused**, **no minimum check**, **one-byte labels scanned for a
  maximum** and **the TIFF check scanning both bounds**, by #706's test of the TIFF reductions;
- **two-byte labels spared the maximum check** and **the launch's check dropped**, by the owner's test of
  out-of-range labels in a recorded launch's captured source;
- **255 refused**, by the owner's test that a recorded scan reads each storage chunk once.

One survived: **the launch scanning both bounds**, as before #706. It refuses the same labels, so only the cost
differs, but saving that cost at launch is half of what #706 changed, and no test counted the launch's reductions.

The new test, **`test_the_launch_scans_only_label_bounds_the_dtype_can_exceed`**, runs the launch's array check on
`int8`, `uint16` and `int16` labels of eight chunks, and counts the reductions of each chunk read: the minimum only,
the maximum only, and both. It calls `validate_input_arrays` directly, so it does not need the proofreader.

With it, 1,417 passed, and all nine are killed.

### The owner's #1298

#1298 added `strip_bend_indices` to `scripts/afv_generator_join_identity.py`. It keeps the ends of a strip and a
point count, and splits the interval with the largest vertex-to-segment error until the count is reached. This
round made 19 mutants of it and ran them against its 15 tests. Ten are killed. Four survivors are equivalent:
- a projection exactly at either end counted as inside, which gives the same distance as measuring from that end;
- the shortcuts for two points or for every point dropped, which returns the same indices.

Five are not, and each new test fails under its own mutant and passes on today's code:
- **`test_bend_prefers_the_interval_whose_worst_vertex_is_nearer_its_midpoint`**: two halves with the same error
  and span, where the third heap key, nearness to the midpoint, decides;
- **`test_bend_measures_a_vertex_past_the_far_end_from_that_end`**: a vertex 1 past the far end, which is closer
  than a vertex 3 beside the near end;
- **`test_bend_split_next_to_an_end_leaves_no_empty_interval`**: a first split beside an end, which leaves a
  one-wide interval that must not be queued;
- **`test_bend_keeps_the_midpoint_of_a_straight_line_with_fractional_steps`**: a straight line with steps of 0.1
  along one axis, where measuring the line distance by subtraction rounds away from the midpoint;
- **`test_bend_rejects_boolean_coordinates`**: Boolean coordinates refused with the real ones.

## Verified, no change needed

- **Only integer and Boolean labels reach the check.** The launch refuses a label dtype of any other kind before its
  scan, and the TIFF capture refuses one before the bound check.
- **Every bound a dtype can leave is checked.** A signed label can fall below 0, and so is checked for it. A label
  of one byte cannot exceed 255, whether signed, unsigned or Boolean. Every wider integer label is checked for it.
- **Boolean and `uint8` labels are not scanned at launch.** `_label_dtype_fits_uint8` ends the launch check before
  the range scan, and in an approved TIFF `_label_values_fit_uint8` reduces neither.

## Observations for the owner (not changed)

- **#1298 keeps a straight line's midpoint only where its products are exact.** On a diagonal straight line with
  fractional steps, `np.arange(23)[:, None] * [0.1, 0.3, 0.7]`, today's code at count 3 keeps indices 0, 21 and
  22. Rounding leaves tiny nonzero errors, and the largest of them wins before any tie-break applies. This is within
  the preregistration's float64 wording and its exact ties, and on a near-straight run any vertex fits about as
  well. A tolerance would need to be preregistered if the midpoint matters for the fitted strips, which are not
  integer. Raised in the review of #1298.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `c9f0db4`, all for want of villa, with 1,272 passed
  and 3 skipped against main's 1,269 and 3. The three more passing are the new test's cases.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,307 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 277 modules, the changed test module among them, gives the same 410 failing ids as
  on `c9f0db4`, with 9,070 passed against main's 9,067. One of them is the suite guard noted in round #357's
  record, which the owner's open #1288 fixes.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `c9f0db4`, with the same
  5,517 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `c9f0db4`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `c9f0db4`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.
- **The tests for #1298**, added after the runs above, were checked on `e055bd7`.
  - `tests/test_afv_generator_join_identity.py` gives 42 passed and 1 skipped here, against 37 passed and 1
    skipped on main, with no failure on either side.
  - Ruff `check` and `format --check` are clean on the file, and mypy is clean over the worktree's 1,307 files.
  - The 24 doc modules and the doc audit, run with this record's final text, give the same failing ids and the same
    unresolved references as main there.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 145 of
  the 15 modules' tests on main fail here for that alone. For the mutants only, this round put an empty file at the
  Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file exists, and
  the tests replace the process it starts. The file was removed before the checks below, and nothing under villa was
  committed. The new test does not launch the proofreader, so it runs either way.
- **Main moved during validation.** The owner's #1298 merged as `e055bd7` after the full runs above, on `c9f0db4`.
  It adds the bend placement above to `scripts/afv_generator_join_identity.py`, and touches neither the proofreader
  session nor the file captures. On `e055bd7`, the 24 doc modules and the doc audit were run again with this record
  in place, and the 15 modules above with `tests/test_afv_generator_join_identity.py`. They give the same failing ids
  as main there and the same unresolved references, and pass the same tests, with the three new ones more. The five
  tests for #1298 were added after that recheck. On `e055bd7`, their module and the doc checks were run again with
  this record's final text, as the Verification section says.
- **Merged since round #232's baseline, and not reviewed:** #708, #710, #712, #714, #716,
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
  just after it merged, in 6538165410. The owner's #1293, which merged during round #360, was reviewed just after it
  merged, in 6539572874, and #1294, #1295 and #1296, which merged during round #360 too, in 6539670216,
  6539778880 and 6539837702. Round #360 added a test for #1296. The owner's #1298, which merged during round #361,
  was reviewed just after it merged, in 6540406455, and round #361 added five tests for it.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
