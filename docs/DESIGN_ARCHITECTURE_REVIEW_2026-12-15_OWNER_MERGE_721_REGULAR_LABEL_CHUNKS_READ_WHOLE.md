# Design and architecture review — the owner's #721, regular label chunks read whole within the voxel budget

Date: 2026-12-16, checked on 2026-12-29. Baseline: `c75ad8f` (main after the owner's #1304).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 06:12 UTC firing on 2026-12-16. The firings from 07:12 onward are left for later rounds.
Since round #367's baseline, `ac747cf`, main gained round #367's own record and tests. During this round it also gained
the owner's #1317 and #1304.

It takes **#721** (2026-12-01), the next merge in order. A regular launch scanned wide or signed labels in blocks of
up to 64 voxels per axis, so a storage chunk with any axis over 64 was split even when it held no more than 64³
voxels. #721 reads such a chunk in one request and splits only a chunk over the budget, while recorded launches keep
their decoded-byte limit. It adds the constant `_REGULAR_LABEL_SCAN_EDGE` and the condition that picks the block
shape.

Both are in `validate_input_arrays` in `src/vesuvius_autoresearch/core/proofreader_session.py` today, beside the
budget `_REGULAR_LABEL_SCAN_VOXELS`, 64³. Later merges planned the reads in `_regular_label_regions`, whose
whole-chunk shortcut serves an unsplit block. They also decided by each chunk's in-bounds extent, and compared
one-axis slabs for a larger chunk.

#721 parametrized **`test_unrecorded_label_scan_keeps_bounded_reads_within_chunks`** in
`tests/test_proofreader_launcher.py` over chunks below, at and above the budget. It also gave
**`test_label_range_checks_every_axis_with_bounded_reads`** one chunk over it.

None of this code is registered.

## What changed

Tests for two owner PRs that merged during this round, added at the end of their files:
- four tests, seven cases, in `tests/test_local_trace_plane.py`, for #1317;
- six tests in `tests/test_new_reconstruction_side_by_side.py`, for #1304.

Nothing was added for #721. No code changed, and no owner line changed.

This round made 11 mutants of #721's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,423
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Nine are
killed:
- **a 32-voxel edge** and **the cap at the budget made inclusive**, by #721's case at exactly 64³ voxels, chunks of
  128 by 32 by 64;
- **a 128-voxel edge**, **no chunk ever split** and **each axis capped by the larger of the edge and the chunk**, by
  its case over the budget, chunks of 80 by 64 by 64;
- **a budget of 64² voxels**, **every chunk split** and **the whole-chunk shortcut dropped**, by its case below the
  budget, chunks of 80 by 8 by 8, whose edge chunk must be read at its full declared depth;
- **recorded launches split too**, by `test_recorded_scan_reads_a_chunk_over_the_regular_block_in_one_request` in
  `tests/test_proofreader_session.py`.

Run alone, #721's two tests kill each of them but the last. Only a recorded launch can show that one, and #721's
tests launch regular sessions.

Two are equivalent:
- **a block of 64 voxels on every axis**, instead of 64 or the chunk's length if smaller. A read never crosses its
  storage chunk, so an axis under 64 voxels is clipped to the chunk either way. The slab comparison counts one block
  on that axis either way too. Over 759 cases with chunks over the budget, drawn from nine axis lengths and up to
  three array shapes per chunk shape, the planned reads were the same;
- **the whole-chunk shortcut decided by voxel count**, as a split block always holds fewer voxels than its chunk.

### The owner's #1317

#1317 added `clip_chords` to `repro/fibers/trace_plane.py`. For each segment it returns the displacement inside a ball,
from the roots of the segment's distance to the center, and raises on any floating-point overflow, invalid value or
division. This round made 21 mutants of it and ran them against its 12 tests. Fifteen are killed, among them:
- the direction or offset reversed, or the offset taken from the segment's end;
- the radius or length left unsquared, or the fraction squared;
- either clamp on the overlap dropped;
- a touch divided;
- misses kept;
- the radius checks loosened, or a zero radius refused.

One is equivalent: **the rank check dropped**, as an array of any other rank has a `shape[1:]` of another length.

Five are not:
- **the pair shape unchecked.** The tests' only bad shape is two-dimensional, which the rank check refuses first. The
  new **`test_each_segment_must_be_a_pair_of_3d_points`** requires the refusal for triples and for 2-D points;
- **the center unvalidated.** A NaN center would make every segment a zero vector, and a Boolean one would be read as
  ones. The new **`test_the_center_is_checked_like_the_segments`** requires both refusals;
- **a negative discriminant folded to its absolute value.** No test had a line passing outside the ball. The new
  **`test_a_segment_passing_outside_the_ball_contributes_nothing`** passes one 6 voxels from the center at radius 5;
- **all floating-point errors silenced**, and **overflow alone silenced**. A segment of length 1e200 would return NaN,
  and a center 1e200 voxels away would return zero. The new
  **`test_an_overflow_is_raised_rather_than_passed_through`** requires the error for both. It pins the choice to raise
  even where zero is right, which review 6547611806 asks the owner about.

Each new test passes today and fails under its own mutants. On 400 random segments at three scales, with random
centers and radii, the clip matched 200,000-point sampling to 4.1e-6 of the segment's length, within the sampling's
step. The audit section's example runs as written.

### The owner's #1304

#1304 added `repro/new_reconstruction/side_by_side.py`, which draws finding 158's maps by rule. Review 6542604407 of
its head, while it was open, found six of its 12 mutants unkilled and listed them as optional. #1304 merged on that
head. Run again on `c75ad8f`, the same six survive its four tests, and each changes which crop or surface is drawn,
or how it looks:
- **the bright cells off the sheet counted** in a window with papyrus on 95% of its cells. The new
  **`test_bright_cells_off_the_sheet_do_not_count_in_a_covered_window`** puts one bright cell off the sheet;
- **the 95% cover rule dropped.** The new **`test_a_window_mostly_off_the_sheet_is_not_chosen`** puts ten bright
  papyrus cells in an otherwise empty window;
- **the window ranked by its sum.** The new **`test_the_crop_ranks_by_mean_not_by_sum`** compares 390 cells at 1 with
  400 at 0.98;
- **the 95% boundary made strict.** The new **`test_a_window_at_exactly_95_percent_cover_is_eligible`** has the best
  window at exactly 380 of 400 cells;
- **the surface-name tie-break dropped.** The new **`test_equal_gains_are_ordered_by_surface_name`** requires the
  same median surface from three orders of equal gains;
- **off-sheet cells drawn black.** The new **`test_cells_off_the_sheet_are_drawn_white`** requires white.

Each new test passes today, with warnings as errors, and fails under its own mutant.

## Verified, no change needed

- **The docs.** `docs/PROOFREADER_SESSION_RECORDS.md` says the regular launch reads wide or signed labels one
  storage chunk at a time when the chunk fits within 64³ voxels, and keeps its 64³-voxel read limit. Both hold.
- **The measured decodes.** #721's audit entry reports 12 decodes, down from 18, for a 129 by 95 by 131 array in
  80 by 48 by 64 chunks. Today's planner gives 12 reads, one per chunk, and blocks of 64 voxels per axis give 18.

## Observations for the owner (not changed)

None this round.

## Verification

The full checks ran on `b363f13`, before #1317 and #1304 merged. The branch was then brought up to `4067b77`, and the
checks that #1317 or the tests for it could affect were run again there. It was then brought up to `c75ad8f`, where
the docs, the doc audit, mypy and the two changed test files were run again.

- **After #1317**, on `4067b77`:
  - the 15 modules above, with `tests/test_local_trace_plane.py`, give the same 221 failing ids as on main, with 1,297
    passed against main's 1,290;
  - `tests/test_local_trace_plane.py` alone gives 19 passed against main's 12;
  - Ruff `check` and `ruff format` on the changed test file are clean, as below, and mypy is clean over 1,317 files;
  - the docs and the doc audit give on main the same results as on `b363f13`.
- **After #1304**, on `c75ad8f`:
  - `tests/test_new_reconstruction_side_by_side.py` gives 10 passed against main's 4, and
    `tests/test_local_trace_plane.py` gives 19 against 12;
  - Ruff `check` is clean over the repository, `ruff format` leaves both changed test files unchanged, and mypy is
    clean over 1,319 files;
  - the docs and the doc audit below were run there.
- **The 15 modules** above give the same 221 failing ids as on `b363f13`, all for want of villa, with the same
  1,278 passed and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    either changed test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,316 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 409 failing ids as on `b363f13`, with the same
  9,125 passed.
- **The 367 test modules outside the suite** give the same 23 failing ids as on `b363f13`, with the same
  5,603 passed, 138 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record's final text, give the same 48 failing ids as on
  `c75ad8f`, with the same 916 passed.
- **The doc audit**, run with this record's final text, lists the same unresolved references as on `c75ad8f`. Only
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
- **The mutants of #1317 and #1304** were run in a separate worktree, on `4067b77` and `c75ad8f`.
- **Merged since round #232's baseline, and not reviewed:** #723,
  #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867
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
  #367 added four tests for it. The owner's #1317, which merged during round #368, was reviewed just after it merged,
  in 6547611806, and round #368 added four tests for it.
  The owner's #1304 was reviewed while open, in 6542604407, and merged during round #368 on the commit reviewed. Round
  #368 added six tests for it.
  The owner's #1287 and #1288 were reviewed while open, in 6537779870 and 6538165526, and merged on the commits
  reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
