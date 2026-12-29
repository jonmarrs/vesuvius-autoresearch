# Design and architecture review — the owner's #714, a known out-of-range fill refused before voxel reads

Date: 2026-12-16, checked on 2026-12-29. Baseline: `f34317e` (main after the owner's #1310).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 03:12 UTC firing on 2026-12-16. The firings from 04:12 onward are left for later rounds.
Since round #364's baseline, `8145346`, main gained round #364's own record and tests, and the owner's #1310, which
merged during this round.

It takes **#714** (2026-12-01), the next merge in order. Before it, a recorded launch of wide or signed labels with a
defined fill outside 0..255 scanned every logical chunk, and was refused only when the scan reached a missing chunk
and read the fill. #714 refuses such a launch before any voxel read when the captured inventory shows a chunk is
missing, and names the fill in the refusal. A launch whose chunks are all stored is still scanned, so an unused
out-of-range fill passes when the stored labels are in range.

Later merges replaced #714's test of missing chunks, an inventory with fewer entries than the grid has chunks, with
`_has_all_chunks` in `src/vesuvius_autoresearch/core/proofreader_session.py`. It counts the canonical chunk keys
stored in the inventory, so an inventory with enough entries that are not all chunk files is refused too. The
refusal for an out-of-range fill is now the branch of `validate_input_arrays` that runs when the inventory is rooted
at the label array and the fill is defined but not in range.

#714's tests: the cases of **`test_recorded_sparse_label_scan_uses_the_declared_fill`** with a fill of 256 and of
-1. Its dense case, `test_recorded_dense_labels_allow_an_unused_out_of_range_fill`, was folded by a later merge into
**`test_recorded_out_of_range_fill_requires_all_label_chunks`**.

None of this code is registered.

## What changed

Two tests, five cases in all, added at the end of `tests/test_trace_coverage.py` for the owner's #1310. Nothing was
added for #714. No code changed, and no owner line changed.

This round made 9 mutants of #714's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,423
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Five are killed:
- **a missing chunk with an out-of-range fill accepted**, and **the fill left out of the refusal**, by
  `test_recorded_sparse_label_scan_uses_the_declared_fill`;
- **a complete array with an out-of-range fill refused**, by `test_recorded_out_of_range_fill_requires_all_label_chunks`
  with no chunk missing;
- **coverage judged by the entry count alone**, and **one chunk short counted as complete**, by the same test with a
  chunk replaced by a directory and decoy keys beside it.

The other four are equivalent here:
- **the entry count's shortcut dropped**: each inventory entry yields at most one chunk origin, so with fewer entries
  than chunks the count of stored chunks falls short too. The shortcut only saves the walk;
- **the stored count allowed to exceed the grid**: an origin comes only from a canonical key inside the array, and
  each key names one origin, so the count cannot exceed the grid;
- **the entry count required to exceed the grid**: the inventory used here always lists `.zarray`, so an inventory
  with every chunk stored has more entries than the grid has chunks;
- **the branch taken for an undefined fill too**: with an undefined fill, the coverage check before it has already
  refused unless every chunk is stored, so the branch would find them all and leave the full scan as it is.

### The owner's #1310

#1310 added `repro/fibers/trace_coverage.py`. Its `trace_coverage` measures the length of each hand-traced edge
within a radius of the retained samples of two arms, as common, lost and gained. This round made 26 mutants of it
and ran them against its 13 tests. 15 are killed. Eight are equivalent:
- **the search bound widened to the whole length**: more candidates, which the chord test then drops;
- **a tangent ball kept**: it gives an empty interval;
- **events at one position taken in another order**, in two ways: the pieces between them have zero length, and the
  state after them is the same;
- **zero-length edges, a zero radius and an empty set of points walked**: no interval comes from any of them;
- **the dimension test dropped**: the test of the trailing shape implies it.

Three are not:
- **the search bound without the radius.** The candidates for an edge are the samples within half its length plus
  the radius of its midpoint. Without the radius, a sample just past an end is never tested, though its ball reaches
  onto the edge. The new **`test_a_sample_past_either_end_still_covers_the_edge`** puts one past each end of a
  10-voxel edge with a radius of 2, and requires one voxel lost and one gained;
- **Boolean coordinates accepted**, and **the trailing shape left unchecked**. Edges of three vertices would then be
  read as their first two, and points with two coordinates would fail later, inside SciPy. The new
  **`test_coordinates_need_the_documented_shape_and_a_numeric_dtype`** requires the module's own refusal for
  both shapes and for Boolean edges and points.

Each new test passes today and fails under its own mutants. On 400 random cases of up to three edges and four
points in each arm, the lengths matched dense sampling of 200,000 points on each edge, to within 0.00013 voxels.
The audit section's example runs as written and gives the lengths it states.

## Verified, no change needed

- **No voxel is read before the refusal.** A recorded check of a signed array of 1,025 one-voxel chunks, with the
  first 1,024 stored and a fill of -1, is refused here with the message naming `fill_value=-1`, before any chunk is
  read. #714's dated audit section gives 1,025 reads before #714, for an array with 1,024 stored chunks before its
  first missing one.
- **The docs.** `docs/PROOFREADER_SESSION_RECORDS.md` says both launch modes need a canonical stored chunk file for
  every logical label chunk when the fill is undefined or outside 0..255, and that a complete array can use an
  out-of-range fill when its stored labels are in range. Both hold, and the killed mutants above pin both.
- **Boolean and uint8 labels** skip the range scan, and the refusal with it. Their dtype cannot hold a value outside
  0..255.

## Observations for the owner (not changed)

- **One sentence in #714's dated audit section no longer holds.** It says a launch is refused when the inventory has
  fewer entries than the grid has chunks, and scanned otherwise. Today the launch is refused whenever the inventory's
  canonical chunk keys do not cover the grid, whatever the entry count. The live text in
  `docs/PROOFREADER_SESSION_RECORDS.md` describes it. The dated section is left as it is.

## Verification

The full checks ran on `d421c23`, before #1310 merged. Main was then merged into the branch at `f34317e`, and the
checks that #1310 or the tests for it could affect were run again there.

- **After #1310**, on `f34317e`:
  - the 15 modules above, with `tests/test_trace_coverage.py`, give the same 221 failing ids as on main, with 1,296
    passed against main's 1,291;
  - `tests/test_trace_coverage.py` alone gives 18 passed against main's 13;
  - Ruff `check` and `ruff format` on the changed test file are clean, as below, and mypy is clean over 1,312 files;
  - the docs and the doc audit below were run there.
- **The 15 modules** above give the same 221 failing ids as on `d421c23`, all for want of villa, with the same
  1,278 passed and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the changed test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,310 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 409 failing ids as on `d421c23`, with the same
  9,125 passed.
- **The 364 test modules outside the suite** give the same 23 failing ids as on `d421c23`, with the same
  5,536 passed, 138 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record's final text, give the same 48 failing ids as on
  `f34317e`, with the same 916 passed.
- **The doc audit**, run with this record's final text, lists the same unresolved references as on `f34317e`. Only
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
- **The mutants of #1310** were run in a separate worktree on `f34317e`.
- **Merged since round #232's baseline, and not reviewed:** #716,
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
  The owner's #1300, which merged at the start of round #362, was reviewed just after it merged, in 6541332556, and
  round #362 added a test for it.
  The owner's #1302 and #1303, which merged between rounds #362 and #363, were reviewed after they merged, in
  6542544922 and 6542545063, and round #363 added tests for both. The owner's #1305, which merged during round
  #363, was reviewed just after it merged, in 6542658015, and round #363 added a test for it.
  The owner's #1306, which merged during round #364, was reviewed just after it merged, in 6542940556, and
  needed no new test. The owner's #1308, which merged during round #364 too, was reviewed just after it merged, in
  6543723215, and round #364 added a test for it. The owner's #1310, which merged during round #365, was reviewed just
  after it merged, in 6544611299, and round #365 added two tests for it.
  The owner's #1304 was reviewed while open, in 6542604407.
  The owner's #1287 and #1288 were reviewed while open, in 6537779870 and 6538165526, and merged on the commits
  reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
