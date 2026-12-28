# Design and architecture review — the owner's #661, finding 140's joins-only trim at its edges

Date: 2026-12-15, checked on 2026-12-28. Baseline: `d091d37` (main after round #339's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 02:12 UTC firing on 2026-12-15. The firings from 03:12 onward are left for later rounds.
Since round #339's baseline, main gained only round #339's own record.

It takes **#661** (2026-11-30), the next merge in order. It registers and decides finding 140's addendum 4: the
joins-only trim, a18fa07c1 on the owner's villa branch. Its `trim_zone` compares the fibers finally written, and a
written fiber may cover two of main's only when each reaches 16 voxels past the other. #661 adds to
`scripts/afv_generator_seam_repair.py`:
- `span_on`, the largest distance from a line to a polyline and the arc-length span of its nearest points;
- `kept_main`, which counts main's fibers **lost**, with no cover of the family within 3 voxels, or **absorbed**, two
  belonging to one closest cover where neither reaches 16 voxels past the other;
- `stitch_joins`, `load_joins` and `joins_arms`, the three arms: main, the checked trim and the joins-only trim;
- `joins_cube` and `zone_joins`, a cube or finding 107's zone, gated on addendum 3's main and checked rows and on each
  trim's own stitch of main;
- `summary_joins`, `verdict_joins` and `record_joins`, addendum 3's lines for the joins-only trim, and the record,
  written once.

`repro/fibers/run_afv_generator_seam_joins.sh` runs the cubes, the zone and the record. The committed record,
`reports/afv_generator_seam_joins.json`, reads `JOINS_PARTLY`. No fiber main writes was lost or absorbed on any run.
On Scroll 3, the trim was up on 8 of 8 by a median +4.02%, against the checked trim's +6.28%, with 155 crossings
lost against main's 172. The checked trim absorbed 275 of main's fibers there.

The script is the runner `docs/preregistration/2026-11-27_afv_generator_seam_repair.md` names, so it is registered,
and this round changes only tests. Later merges moved `stitch_joins`'s stitch into `prepare_joins`, and addendum 6
gave `kept_main` a `copies` option; this round tests the rest as #661 left it, and `kept_main`'s default. The arms
that run the generator need villa, which this container does not have, so the tests stand in for them.

#661 added tests of `span_on`, `kept_main`, the verdict lines and the files to
`tests/test_afv_generator_seam_repair.py`. Its tests in `tests/test_afv_generator_seam_repair_report.py` check the
record against the registered rule and the report's figures against the record.

## What changed

Eighteen tests (32 cases) added to `tests/test_afv_generator_seam_repair.py`, at its end. No other file changed, and
no owner line changed.

This round made 64 mutants of #661's part of today's script and ran them against the 8 test modules that reach it,
the set round #331 used: 365 passed and 17 skipped on `d091d37`, with none failing. Eighteen are killed: four of
`span_on`'s and four of `kept_main`'s by #661's tests of them, and eight of the summary's and two of the verdict's by
#661's verdict test and by the report test that recomputes the record. Forty-six survived:
- **`span_on`:** a one-point polyline read at its nearest point, the parameter not clipped to each segment, and the
  worst distance or the far end of the span taken from the last chunk only;
- **`kept_main`:** a cover exactly at the radius refused, candidates searched within 3 voxels instead of 10, the
  farthest cover taken instead of the closest, three of the four 16-voxel allowances dropped, and the allowances
  made strict;
- **`summary_joins`:** a cube with no gain counted as up, and the trims kept counted on the checked arm;
- **`verdict_joins`:** the 7-of-8, +6% and lost-crossings bounds made strict, and the +3% bound inclusive;
- **`record_joins`:** a record written twice; the zone's absence or problems ignored; Scroll 3 summarised with a cube
  missing; the count of fibers not kept taken over Scroll 3 only, without the zone, of lost fibers only, or for the
  checked arm; the verdict given with a problem or a run missing; and the 16-voxel line recorded as the radius;
- **`joins_cube`:** a cube of another set run, a cube run twice, only main's row gated, the own-stitch check ignored,
  every block reading the last block's field, the cube's size recorded as its block, and the two trims' hashes
  swapped;
- **`zone_joins`:** the zone run twice, a missing field, an identity problem or another scan let through, every block
  reading the last block's field, only main's row gated, and the own-stitch check ignored;
- **`joins_arms`:** each trim's stitch of main compared with itself, the fibers kept measured the wrong way round,
  and the trim's seconds without the fit;
- **the command line:** `joins` and `zonejoins` swapped.

The committed record is far from these edges, and it is fixed: the new tests do not change it. But each mutant is a
reading of the registration, or of the gates, that no test pinned, and the script is what any rerun would use.

The new tests:
- **`test_a_span_clips_to_the_polyline_and_keeps_the_worst_point_and_far_end_of_every_chunk`**, a line from past the
  far end back to the start, over three chunks, and a one-point polyline;
- **`test_a_cover_exactly_at_the_radius_is_found_and_keeps_the_fiber`**, whose samples lie just over 3 voxels from
  main's;
- **`test_each_main_fiber_belongs_to_its_closest_cover_not_to_one_that_covers_both`**;
- **`test_a_fiber_reaching_exactly_apart_past_the_other_is_absorbed_as_trim_zone_has_it`** (6 cases), each end of
  each order at exactly 16 voxels, and joins at 16.5;
- **`test_the_addendum_4_summary_counts_a_cube_up_only_above_zero_and_the_joins_trims_kept`**;
- **`test_the_addendum_4_lines_hold_at_their_registered_bounds`**;
- four tests of `recordjoins` from the command line (7 cases): the verdict, both summaries, the zone, the lines and
  the written-once rule; a fiber absorbed on the zone, a Scroll 1 cube or a Scroll 3 cube; the zone absent or with a
  problem; and a cube missing from either set;
- three tests of `joins_cube` (5 cases) and three of `zone_joins` (6 cases), the generator's arms stood in for: each
  block reads its own field, the result's fields and hashes, a checked row or a trim's stitch of main that differs,
  the run-once and set rules, and the zone's gates;
- **`test_the_addendum_4_arms_measure_each_trim_against_main_and_check_its_own_main_stitch`**;
- **`test_the_addendum_4_commands_take_the_gated_arguments`** (2 cases).

With them, all 64 mutants are killed.

## Verified, no change needed

- **The measure is the registered one.** Main's fibers are sampled every 0.25 voxels and measured exactly to the
  segments of written fibers of their family; each kept fiber belongs to its closest cover, and two sharing one are
  absorbed unless each reaches 16 voxels past the other.
- **It reads the edges as the trim does.** `kept_main`'s test of a pair is the comparison in the patch's own
  `_uncovered`, `repro/fibers/villa_fiber_generator_joins_a18fa07c1.patch`, written the same way, so the measure and
  the trim agree on every pair.
- **The gates are the registered ones.** Main's and the checked trim's rows must equal addendum 3's on every cube and
  on the zone, and each trim's own stitch of main must equal main's written fibers. A failed gate is a problem, the
  record's verdict is then `DOES_NOT_RUN`, and the runner stops at a cube that does not reproduce.
- **The check counts every run.** The fibers not kept with the joins-only trim are summed over the eighteen cubes
  and the zone, lost and absorbed alike, as the registration's first line says.

## Observations for the owner (not changed)

- **A fiber reaching exactly 16 voxels past another is absorbed.** The registration lets a written fiber cover two
  of main's only when each reaches 16 voxels past the other, which reads as including 16. The patch refuses such a
  pair, and `kept_main` counts it absorbed, when one reaches exactly 16 past; both allow it from just over 16.
  Arc-length positions on real fibers are not exactly 16 apart, so nothing measured depends on it. The new edge test
  pins the code's reading, which is the trim's.

## Verification

- **The 8 modules** above give 397 passed and 17 skipped on this branch, against 365 on `d091d37`, with none failing.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, does not include the changed module. It gives the same 405 failing ids as on
  `d091d37`, with the same 9,008 passed.
- **The 363 test modules outside the suite** include the changed one. They give the same 23 failing ids as on
  `d091d37`, with 5,386 passed against main's 5,354 (the new tests, 32 cases), and the same 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `d091d37`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `d091d37`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **Mypy refused the first draft of one test.** It passed each parametrized span to `_line` as `*first` before a
  `y=` keyword, which mypy reads as possibly giving `y` twice. The test now unpacks the spans first. The checks on
  this branch and the mutants were run again.
- **The first draft of this record backticked the trim's villa commit**, which the doc audit cannot find on main.
  The audit and the doc modules were run again with the final text.
- **Main moved during validation.** The owner's #1260 merged while the full runs above were on `d091d37`. It adds a
  check of ink ranking after a depth rebuild, and touches neither the seam-repair runner nor its tests. On its merge,
  `52881f1`, the 24 doc modules and the doc audit were run again with this record in place, and the 8 modules above
  with the new tests. They give the same failing ids as main there, the same passed counts but for the new tests,
  and the same unresolved references.
- **Merged since round #232's baseline, and not reviewed:** #663, #667, #669, #671, #673, #675, #676, #678, #680, #682,
  #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723,
  #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to
  #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099,
  #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to
  #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247 to #1249, #1251 to #1253,
  #1260. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in
  6435586629, posted just after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed while open, in
  6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged on the commits
  reviewed. #1253 was reviewed while open, in 6522923273, and merged with one more commit, which loads
  `repro/new_reconstruction/compare.py` by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
