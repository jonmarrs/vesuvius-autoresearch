# Design and architecture review — the owner's #643, finding 140's outcome-checked seam trim

Date: 2026-12-14, checked on 2026-12-21. Baseline: `f7cdfdb` (main after the owner's #1161).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 17:12 UTC firing on 2026-12-14. The firings from 18:12 onward are left for later rounds.
Since round #330's baseline, main gained round #330's own record and, while this round's checks ran, the owner's
#1161, which bounds the overlap counts that `scripts/afv_generator_join_line.py` accepts from saved comparisons.
#1161 does not touch `scripts/afv_generator_seam_repair.py`, but it changes one of the 8 modules below. The full
checks under Verification were run on `2c32515`. The 8 modules, the mutants before and after the new tests, the doc
audit, the modules that read the docs, ruff and mypy were run again on `f7cdfdb`.

It takes **#643** (2026-11-29), the next merge in order. It registers and decides finding 140's addendum 3: the
outcome-checked seam trim, the stitch module of the owner's villa branch at c8c642293, whose `trim_zone` keeps a
block's trims only where every fiber main writes lies within 3 voxels of one written fiber. #643 adds the `checked`,
`zonechecked` and `recordchecked` commands to `scripts/afv_generator_seam_repair.py`. Each cube of finding 106's
eight on Scroll 3 and finding 109's ten on Scrolls 1 and 5, and finding 107's zone, runs three arms: main untrimmed,
the repaired trim of villa #2711's head, and the checked trim. The script's own check of the outcome is
`uncovered_main`. It counts the fibers main writes that no single written fiber of the same family covers to within
3 voxels, measured to the written fiber's segments rather than to its samples. `summary_checked` sums a set's cubes.
`verdict_checked` applies the registered lines:
- any fiber main writes uncovered on any of the nineteen runs: `CHECK_DOES_NOT_HOLD`;
- ERL at tolerance 4 up on at least 7 of 8, a median gain of at least +6%, and lost crossings at most main's plus
  18: `CHECKED_KEEPS_THE_GAIN`;
- a median gain under +3%, or up on 5 or fewer: `CHECKED_LOSES_THE_GAIN`;
- otherwise `CHECKED_PARTLY`.

`record_checked` writes `reports/afv_generator_seam_outcome_check.json` once, and the verdict is `DOES_NOT_RUN` if a
run is missing or reports a problem. The committed record reads `CHECKED_KEEPS_THE_GAIN`: up on 8 of 8, a median gain
of +6.28%, 155 lost crossings against main's 172, and no uncovered fiber on any run.

The script is the runner `docs/preregistration/2026-11-27_afv_generator_seam_repair.md` names, so it is registered,
and this round changes only tests. The arms that run the generator need villa, which this container does not have.
This round tested the parts that do not.

## What changed

Tests added to `tests/test_afv_generator_seam_repair.py`, at its end. No other file changed, and no owner line
changed.

This round made 27 mutants of #643's part of today's code:
- `sampled` without its end point; `farthest` without the clip to each segment, with the largest distance over the
  segments or only the first segment, or with only the first or the last chunk of points;
- in `uncovered_main`: a strict radius, a cover of any family, an identity that ignores the family, a candidate
  search within 3 voxels, a `<=10` bin that cannot be reached, and the length counted in points;
- `digest` without the family, sorted, or in float32;
- in `summary_checked`: tolerance 4 in place of 2 for the median gain or the merges, the range's minimum replaced by
  its maximum, and the per-cube gains at tolerance 2;
- in `verdict_checked`: the +6%, +3% and lost-crossings bounds made strict or inclusive;
- in `record_checked`: the zone's uncovered fibers, the zone's problems or a missing zone ignored, the uncovered
  count over Scroll 3 only, and the verdict given with a run missing.

It ran them against the 8 test modules that reach the script: 304 passed and 17 skipped on `2c32515`, with none
failing. Eleven are killed. The end point, the clip, the first chunk and the four `uncovered_main` mutants are killed
by the cover-count and farthest-distance tests #643 added. The four summary mutants are killed only by
`test_addendum_3_verdict_is_the_registered_rule_applied_to_its_record`, which recomputes both summaries from the
committed record's cubes.

Sixteen survived:
- **`farthest` over several segments or chunks.** #643's test measures a line against one segment, and its lines are
  shorter than the 256 points of a chunk. The largest distance over the segments, the first segment only and the last
  chunk only all pass it.
- **The bounds of the cover.** No test puts a fiber exactly 3 voxels off, so a strict radius passes. No test puts
  one between 6 and 10 voxels off, so a `<=10` bin that is never reached passes.
- **`digest`.** No test calls it. It decides `main_identical`, the check that the checked arm's inner main writes
  what the main arm writes. Without the family, sorted, or in float32, it passes.
- **`verdict_checked`'s bounds.** #643's verdict test sits on the 7-of-8 and 5-or-fewer bounds but stays away from
  these three, and the committed record's values (+6.28%, and 155 lost crossings against a bound of 190) are not
  near them either.
- **`record_checked`.** No test runs it. The committed record has no problems, no missing runs and no uncovered
  fibers, so all five of its mutants give the same record.

The new tests:
- **`test_the_farthest_distance_is_the_worst_point_over_every_segment_and_chunk`** measures lines along each leg of a
  bent polyline, and an 801-point line, three chunks, with its worst point moved to the first, the middle and the last
  chunk.
- **`test_a_fiber_exactly_at_the_radius_is_covered_and_one_eight_voxels_off_bins_under_ten`** covers main's fiber
  with one 3 voxels off, and bins one 8 voxels off as `<=10`.
- **`test_the_digest_tells_families_order_and_float64_points_apart`** changes the family, the order, and a point by
  1e-12, which float32 cannot hold.
- **`test_the_addendum_3_lines_hold_at_their_registered_bounds`** calls `verdict_checked` at exactly 7 of 8, +6% and
  main's lost crossings plus 18, at one crossing more, and at +3% and just under it.
- **`test_the_addendum_3_summary_keeps_tolerance_2_the_range_and_each_cube_apart`** gives tolerance 2 its own gains
  and merges.
- **Four tests run `recordchecked` from the command line** over a synthetic output directory with every cube of both
  sets and the zone, under `tmp_path`. The full record holds the verdict, both summaries, the zone and every cube, and
  is written once. An uncovered fiber on the zone, a Scrolls 1 and 5 cube or a Scroll 3 cube gives
  `CHECK_DOES_NOT_HOLD`. A missing zone, a zone with a problem, or a missing Scrolls 1 and 5 cube gives `DOES_NOT_RUN`.

With them, all 27 mutants are killed.

## Verified, no change needed

- **The candidate search misses no cover.** Each fiber of main is sampled every 0.25 voxels, and every eighth sample
  is queried within 10 voxels of the other fibers' 0.5-voxel samples. A fiber within 3 voxels of every point has a
  sample within 3.25 voxels of each queried one, so it is always a candidate. A fiber within 10 voxels of every point
  is too, so the `<=10` bin is complete.
- **The radius is inclusive, as registered.** The registration's line is "lies within 3 voxels of one written fiber",
  and `uncovered_main` takes `best <= radius`. `trim_zone`'s own check, in
  `repro/fibers/villa_fiber_generator_trim_zone_c8c642293.patch`, queries a `cKDTree` with `distance_upper_bound`,
  which leaves out a point exactly at the bound, and measures to the written fiber's samples. Where the two differ at
  the bound, the script's check is the more lenient, and the committed record has no uncovered fiber.
- **The record's gates.** Scroll 3's summary needs all eight cubes, and Scrolls 1 and 5 are summarised over those
  that ran. Any missing run or problem makes the verdict `DOES_NOT_RUN`, and the record is written once.
- **The committed record agrees with the code.** The report test recomputes both summaries and the verdict from the
  record's cubes and gets the record's own.
- **`uncovered_length` measures as the rows do.** It adds the arc position of each uncovered fiber's last
  0.5-voxel sample from `bs.dense`, so a fiber of 100.3 voxels counts as 100.0. The rows' `length`, which the report
  divides it by, is the same sum over the fibers written, and #1161's docstring states that convention. The share
  compares like with like.
- **The check's known limit is on record.** A distinct trace within 3 voxels counts as a cover. Addendum 4,
  registered after this one, records villa's review finding just that case, and the joins-only trim it tests.

## Observations for the owner (not changed)

- **`recordchecked` requires `--a2` but does not read it.** `record_checked` uses only `--out` and `--record`.
  `repro/fibers/run_afv_generator_seam_outcome_check.sh` passes addendum 2's record. It does no harm, but the usage
  line suggests the record is checked against addendum 2, and it is not.

## Verification

- **The 8 modules** above give 330 passed and 17 skipped on this branch at `f7cdfdb`, against 319 on `f7cdfdb`, with
  none failing. On `2c32515` they gave 315 against 304.
- **The mutants**, run again on `f7cdfdb`, give the same results: 11 of 27 killed on main and 27 of 27 on this
  branch.
- **Ruff and mypy**, run on this branch at `f7cdfdb`.
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves the test
    file unchanged.
  - Mypy is clean over the worktree's 1,209 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, gives the same 405 failing ids as on `2c32515`, with the same 8,962 passed.
  The changed module is not in it.
- **The 324 test modules outside the suite** include the changed module. They give the same 23 failing ids as on
  `2c32515`, with 4,266 passed against main's 4,255 (the new tests, 11 cases), and the same 143 skipped and 2
  xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `f7cdfdb`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `f7cdfdb`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #645, #647, #651, #653, #655, #657, #658, #660, #661, #663,
  #667, #669, #671, #673, #675, #676, #678, #680, #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704,
  #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to
  #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911,
  #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005
  to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123,
  #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159 and
  #1161. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in
  6435586629, posted just after it merged. The owner's #1128, #1133 and #1143 were reviewed while open, in 6433370903,
  6434020487 and 6435586764 and #1143's later commit in 6438393083, and merged on the commits reviewed. The owner's
  #1154, still open, was reviewed in 6443043855.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
