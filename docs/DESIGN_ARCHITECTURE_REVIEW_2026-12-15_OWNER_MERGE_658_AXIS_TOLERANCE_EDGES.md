# Design and architecture review — the owner's #658, finding 141's axis-tolerance study at its edges

Date: 2026-12-15, checked on 2026-12-27. Baseline: `2ce75bc` (main after round #337's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 00:12 UTC firing on 2026-12-15. The firings from 01:12 onward are left for later rounds.
Since round #337's baseline, main gained only round #337's own record.

It takes **#658** (2026-11-30), the next merge in order: finding 141, whether villa's spiral fit with PHerc. 211's
published scroll axis moved 15 sheets still reads the text where its First Letters prize was won. Its registration,
`docs/preregistration/2026-11-29_first_letters_axis_tolerance.md`, came first. The verdict was
`TOLERATES_15_SHEETS_PARTLY`: the long arm read alike, the cross arm partly, and both arms' outer windings held.

#658's code is `repro/first_letters/pherc0211_control/axis_tolerance.py` and its chain, `run_axis_tolerance.sh`, an
axis arm in `repro/first_letters/eligible_band/run_fit.sh`, and the described tools in
`repro/first_letters/axis_estimate`. The script moves the published axis, counts the sheets of the surface prediction
crossed between two axes, bins the fit's windings by distance from the published axis, judges the registered
geometric line, relabels finding 137's comparison for this finding, and writes the verdict over both arms. The
owner's #1047 (2026-12-15) later left unscored windings out of the distance bins. All of it is registered, so only
tests change.

#658 added `tests/test_first_letters_axis_tolerance.py` and `tests/test_first_letters_0211_axis_tolerance_report.py`.
They pin the shift, the ring count, the merging gap, the verdict tables, the compare wrapper, the summary command and
the launcher's axis arm. The report test recomputes the arms' and the summary's verdicts from the record.

## What changed

Thirteen tests (18 cases) added to `tests/test_first_letters_axis_tolerance.py`, at its end. No other file changed,
and no owner line changed.

This round made 42 mutants of today's `axis_tolerance.py` and ran them against the four test modules that use it:
#658's two, `tests/test_december_prize_draft.py` and `tests/test_first_letters_0257_studio_band_report.py`, 77 passed.
Seven are killed: the shift's three, the merging gap, the distance in pixels, the margin added instead of subtracted,
and the compare wrapper's leftover file. Thirty-five survived:
- **the axis:** control points not sorted by z, or y and x swapped;
- **the sheet count:** one sample short of a pixel's spacing, samples past the far edge read (which fails) or before
  the near edge read (which wraps round), no sheet counted under the starting axis, and each point read in the nearest
  pixel instead of the one that holds it;
- **the described count:** the mean over the slices instead of the median;
- **the bins and the outer range:** each edge moved to the other side, means instead of medians, and a scored winding
  without a distance kept (which fails);
- **the geometric line:** ten windings not enough, the count read from the published-axis fit, no count at all, the
  published fit's score unchecked (which fails), the margin's edge excluded, and no margin;
- **the commands:** finding 137's `unreached` record not relabelled, a comparison that wrote nothing counted as run, an
  arm record without a verdict read as alike, the geometry files required, ignored or swapped between arms, a record
  written twice, and the geometry command's two fits or two mesh folders swapped;
- **the winding distances:** a node's x and y swapped, spliced copies or other folders measured, missing nodes
  measured, and the mean instead of the median.

Finding 141's record is far from the edges these mutants move: its outer medians are 0.2067 and 0.233 against a line
of 0.1595, from 28 and 26 windings. But each is a reading of the registration, or of the instrument, that no test
pinned. The registration says at least 0.1595 holds and fewer than 10 windings is not measured. The chain relies on
the `unreached` relabel, on a missing geometry record reading `OUTER_NOT_MEASURED`, and on a record written once.

The new tests:
- **`test_the_axis_is_y_then_x_whatever_the_order_of_its_points`**, an axis listed from the top;
- **`test_every_pixel_on_the_segment_is_sampled`**, alternate pixels, a run each;
- **`test_a_sheet_under_the_published_axis_is_counted`**;
- **`test_a_point_is_read_in_the_level_2_pixel_that_holds_it`**: voxel 11 is pixel 2;
- **`test_a_segment_past_the_plane_reads_only_the_plane`**, past both edges;
- **`test_the_described_count_is_the_median_over_the_slices`**, counts 1, 2 and 8;
- **`test_the_bins_and_the_outer_range_are_half_open_and_agree`**, windings on every edge, several to a bin;
- **`test_a_scored_winding_without_a_distance_is_left_out`**;
- **`test_the_geometric_line_at_its_registered_edges`** (6 cases): 0.1595 and 0.1594, 10 and 9 windings, no score;
- **`test_the_unreached_record_is_relabelled_and_a_missing_record_fails`**;
- **`test_the_summary_reads_a_record_without_a_verdict_as_not_run_and_each_arm_s_own_line`**, which also runs it twice;
- **`test_the_geometry_command_measures_the_moved_axis_fit_against_the_published_one`**, with distances stubbed;
- **`test_each_raw_winding_s_distance_is_the_median_over_its_valid_nodes`**, on tifxyz folders written with
  `tifffile`.

With them, all 42 mutants are killed.

## Verified, no change needed

- **The registered tables are encoded as written.** The arm table relabels finding 137's four verdicts one for one.
  The registration's rows overlap when one arm does not read and the other did not run; the code, and an owner test,
  give `DOES_NOT_RUN`, so the run is repeated rather than judged. The line holds at 0.1895 minus 0.03, which is 0.1595
  in floating point too.
- **The chain cannot pass a missing arm off as a read.** An arm that stops before its comparison gets a `DOES_NOT_RUN`
  record, and a missing geometry record reads `OUTER_NOT_MEASURED`.
- **The moved axes are the registered ones.** The chain runs `arm long 104 509` and `arm cross 333 -68`, as an owner
  test checks, and every distance is measured from the published axis.
- **The described tools reuse the instrument.** `repro/first_letters/axis_estimate/compare_axes.py` builds its axes
  with `axis_at` and counts with `crossings`, so the tests above cover its arithmetic too.

## Observations for the owner (not changed)

- **A sample computed on a whole pixel can land just below it.** `crossings` places samples at `a + t * (b - a)` and
  truncates. From x 0 to x 50, the sample meant for pixel 29 is 28.999999999999996, so pixel 28 is read twice and
  pixel 29 not at all. At quarter-pixel ends, as voxel coordinates divided by four give, 22 of 190,712 samples in a
  random check read the pixel before. A count could differ by one in rare cases. The counts are described only, and
  the shifts were chosen with them before the registration, so nothing decided here depends on it. The new sampling
  test uses pixel centres to stay clear of it.

## Verification

- **The four modules** above give 95 passed on this branch, against 77 on `2ce75bc`, with none failing.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes none of the
    added lines. It changes nothing in the owner's lines of the test file either, as on main.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, does not include the changed module. It gives the same 405 failing ids as on
  `2ce75bc`, with the same 9,004 passed.
- **The 363 test modules outside the suite** include the changed one. They give the same 23 failing ids as on
  `2ce75bc`, with 5,354 passed against main's 5,336 (the new tests, 18 cases), and the same 142 skipped and 2
  xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `2ce75bc`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `2ce75bc`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **Mypy refused the first draft of one test.** It reversed the module's `HAND` points, whose inferred type has no
  `reversed`. The test now lists its two points itself. The checks on this branch and the mutants were run again.
- **The records of rounds #335 and #336 lost their last line.** Round #337's record ends with the full list. This
  record does too, and was checked against round #334's for that line.
- **Merged since round #232's baseline, and not reviewed:** #660, #661, #663, #667, #669, #671, #673, #675, #676, #678,
  #680, #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718,
  #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to
  #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926,
  #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027
  to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135,
  #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247 to #1249, #1251 to
  #1253. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in
  6435586629, posted just after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed while open, in
  6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged on the commits
  reviewed. #1253 was reviewed while open, in 6522923273, and merged with one more commit, which loads
  `repro/new_reconstruction/compare.py` by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
