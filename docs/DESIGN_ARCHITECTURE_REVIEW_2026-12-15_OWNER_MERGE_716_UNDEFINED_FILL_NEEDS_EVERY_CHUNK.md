# Design and architecture review — the owner's #716, recorded labels with undefined fill need every chunk

Date: 2026-12-16, checked on 2026-12-29. Baseline: `a5ab955` (main after the owner's #1313).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 04:12 UTC firing on 2026-12-16. The firings from 05:12 onward are left for later rounds.
Since round #365's baseline, `f34317e`, main gained round #365's own record and tests, and the owner's #1312 and
#1313, which merged during this round.

It takes **#716** (2026-12-01), the next merge in order. Before it, a recorded launch of labels with an undefined
fill scanned the grid like any other, and uint8 and Boolean labels were not read at all. With an undefined fill,
Zarr leaves the reader's buffer untouched for a missing chunk, so its voxels have no defined value, and a receipt
could be published for an incomplete uint8 array. #716 refuses a recorded launch with an undefined label fill unless
the captured inventory holds a canonical stored chunk file for every logical chunk. The check runs before the dtype
test, so it covers uint8 and Boolean labels too, and it runs before any voxel read. It also made the inventory's
chunk keys count only regular files.

Later merges moved the count into `_logical_chunk_count` and `_has_all_chunks` in
`src/vesuvius_autoresearch/core/proofreader_session.py`, shared with the CT coverage check. They limited this check
to an inventory rooted at the label array. Receipts that select a level of an OME group check each expected chunk
key instead.

#716's test: **`test_recorded_labels_with_undefined_fill_require_all_chunks`**.

None of this code is registered.

## What changed

One test, four cases, added at the end of `tests/test_ink_agreement.py` for the owner's #1312, and two tests, five
cases, at the end of `tests/test_strip_loss.py` for the owner's #1313. Nothing was added for #716. No code changed,
and no owner line changed.

This round made 9 mutants of #716's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,423
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. All 9 are killed:
- **the check dropped**, **the check made only for labels that need a range scan**, **the refusal without the words
  "undefined fill_value"** and **one chunk fewer required**, by #716's test;
- **the chunk count rounded down**, by `test_ct_coverage_requires_defined_values` in
  `tests/test_proofreader_launcher.py`, as the CT check shares the count;
- **the chunk count one too high on each axis** and **directories counted as chunks**, by
  `test_recorded_out_of_range_fill_requires_all_label_chunks`;
- **any fill outside 0..255 refused as undefined**, by `test_recorded_sparse_label_scan_uses_the_declared_fill`;
- **a grouped receipt's inventory counted as if rooted at the array**, by
  `test_grouped_receipt_checks_label_coverage_before_voxel_reads`.

### The owner's #1312

#1312 added `joint_cutoff_mask` to `repro/sota_data/ink_agreement.py`. It returns, for one region's own labels, every
pair of cutoffs on two ink maps that meets both an error budget and a recall target. It moved the joint histogram and
the reverse cumulative counts into `_joint_histogram` and `_joint_counts`, which `held_out_joint_thresholds` now uses
too. This round made 17 mutants of them and ran them against the module's 77 tests. 16 are killed, among them:
- the histogram computed in bytes or transposed;
- the counts accumulated on one axis or forward;
- either target rounded the other way or made strict;
- the classes swapped, or either one counted on unknown cells;
- one class enough;
- the held-out region left in the counts.

The survivor is not equivalent: **the recall target left unchecked.** A target of 101, -1, `True` or 50.0 is then
accepted, and gives a grid without error. The error budget is checked, and a test covers it. The new
**`test_joint_cutoff_mask_rejects_an_invalid_recall_target`** requires the percentage refusal for all four, and fails
under the mutant.

On 300 random regions of up to 20 cells, with random known and ink masks and random targets, the grid equalled the
direct count of every call at every cutoff pair. Regions missing a class gave `None`. The audit section's example
runs as written, and the two regions' feasible cutoffs are 11 to 60 and 121 to 170 on both axes, as it says.

### The owner's #1313

#1313 added `strip_loss_terms` in `repro/fibers/strip_loss.py`. It splits the fitter's unattached radius loss, and its
rate along one perturbation, into additive terms per strip, over the denominator of all points. This round made 18
mutants of it and ran them against its 13 tests. 14 are killed, among them the hinge counted as active, the center's
motion or the sign left out of the rate, each strip divided by its own count or the strips counted equally, the
median for the mean, and the margin and finite checks loosened.

Four are not equivalent:
- **a one-point vector accepted**, **a 2-D array accepted** and **a Boolean vector accepted.** The owner's test pairs
  each bad vector with a valid one, so the shape check refuses the pair whether or not the vector check holds. A
  2-D pair would then be counted by its rows, not its points. The new
  **`test_invalid_strip_data_is_refused_when_both_vectors_match`** passes each bad vector as both radii and rates, and
  requires the vector check's refusal;
- **a zero margin refused.** It is valid, and no test uses it. The new
  **`test_a_zero_margin_counts_every_deviation_from_the_center`** requires the loss and rate of a three-point strip
  with every point active.

Each new test passes today and fails under its own mutants. On 500 random draws of up to four strips, the terms
matched the loss computed directly to within 5e-16, and the rates matched central differences to within 4e-9. The
audit section's example runs as written and gives the figures it states.

## Verified, no change needed

- **A missing chunk's voxels are undefined.** With Zarr 2.18.3, a uint8 array with an undefined fill and one chunk
  missing gives back whatever the destination buffer held: 17 or 197 when it was filled with those, and leftover
  values on a plain read. This is the case #716 refuses.
- **The docs.** `docs/PROOFREADER_SESSION_RECORDS.md` says both launch modes need a canonical stored chunk file for
  every logical label chunk when the fill is undefined, and that Boolean and uint8 labels still need complete
  coverage then. Both hold, and the killed mutants above pin both.

## Observations for the owner (not changed)

None this round.

## Verification

The full checks ran on `3fb4b95`, before #1312 merged. The branch was then brought up to `504d8e4`, after #1312,
and the checks that #1312 or the test for it could affect were run again there. Once round #366's PR was open, #1313
merged, and the branch was merged with `a5ab955`. The checks that either merge or the new tests could affect were run
again there.

- **After #1312**, on `504d8e4`: the 15 modules above, with `tests/test_ink_agreement.py`, give the same 221 failing
  ids as on main, with 1,359 passed against main's 1,355.
- **After #1313**, on `a5ab955`:
  - the 15 modules above, with both changed test files, give the same 221 failing ids as on main, with 1,377 passed
    against main's 1,368;
  - `tests/test_ink_agreement.py` alone gives 81 passed against main's 77, and `tests/test_strip_loss.py` 18 against 13;
  - Ruff `check` and `ruff format` on the changed test files are clean, as below, and mypy is clean over 1,314 files;
  - the docs and the doc audit below were run there.
- **The 15 modules** above give the same 221 failing ids as on `3fb4b95`, all for want of villa, with the same
  1,278 passed and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the changed test files, on this branch or on main.
  - Mypy is clean over the worktree's 1,312 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 409 failing ids as on `3fb4b95`, with the same
  9,125 passed.
- **The 365 test modules outside the suite** give the same 23 failing ids as on `3fb4b95`, with the same
  5,554 passed, 138 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record's final text, give the same 48 failing ids as on
  `a5ab955`, with the same 916 passed.
- **The doc audit**, run with this record's final text, lists the same unresolved references as on `a5ab955`. Only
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
- **The mutants of #1312** were run in a separate worktree on `504d8e4`, and those of #1313 on `a5ab955`.
- **Merged since round #232's baseline, and not reviewed:** #718,
  #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867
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
  it.
  The owner's #1304 was reviewed while open, in 6542604407.
  The owner's #1287 and #1288 were reviewed while open, in 6537779870 and 6538165526, and merged on the commits
  reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
