# Design and architecture review — the owner's #616, finding 140's seam repair runner

Date: 2026-12-14. Baseline: `1f5b91f` (main after round #309's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 20:12 UTC firing on 2026-12-13. The firings from 21:12 that day to 01:12 on 2026-12-14 are
left for later rounds. Since round #309's baseline, main gained round #309's own record and the owner's #1007, which
rejects invalid counts and zero means in the pooled-floor analysis. Neither touches this runner.

It takes **#616** (2026-11-28), the next merge in order. #616 is finding 140: the seam trim of villa #2711, repaired
as villa's review asked, measured on the cached fiber fields of findings 106, 107 and 109. Its verdict was
`REPAIR_KEEPS_THE_GAIN`. Its code is `scripts/afv_generator_seam_repair.py`, which the registration names as the
measure:
- **`meeting`** lists, for each block, the other blocks whose read box meets its own.
- **`stitch_repaired`** fits every block's splines first, then trims each block against the untrimmed splines of the
  blocks it meets, as villa's `generate` does once it holds each block until its neighbours are fitted.
- **`run`** stitches one cube three ways: main, the old trim and the repaired trim. Main's and the old trim's rows
  must equal the cube's recorded rows.
- **`zone`** does the same for finding 107's 1024³ zone (addendum 1). It is gated on finding 107's trim file and scan.
- **`summary`**, **`verdict`** and the `verdict` command turn the cubes' rows into the registered decision.

Later merges grew the script from 434 lines to 2,213 with addenda 2 to 10. Addenda 2 and 3 call `stitch_repaired`
again. #616's functions are otherwise unchanged. #616 also added `tests/test_afv_generator_seam_repair.py`, which
checks `meeting`, the verdict lines and the summary's arithmetic. It added
`tests/test_afv_generator_seam_repair_report.py`, which checks every reported figure against the records and
recomputes each summary from the recorded rows.

The script is registered, so this round only adds tests.

## What changed

Nine tests (18 cases) appended to `tests/test_afv_generator_seam_repair.py`. No other file changed.

This round made 40 mutants of #616's part of today's script and ran them against the eight test modules that name it
(186 passed and 17 skipped unmutated). 36 survived, and four were killed:
- **`meeting`.** Counting boxes that only touch as meeting, at either end (two survivors).
- **`stitch_repaired`**, all sixteen:
  - leaving neighbours' points block-local, offsetting them by the trimmed block's corner, or by the neighbour's corner
    in XYZ order;
  - giving each neighbour the trimmed block's box, or its own box in XYZ order;
  - taking every block as a neighbour, or the block itself as one of its own;
  - trimming against earlier blocks' trimmed splines;
  - handing the trim its box or the zone's reach in XYZ order;
  - not feeding the exterior mask;
  - halving the threshold;
  - stitching the untrimmed splines;
  - giving the stitcher the block's size as the core's end;
  - not closing the stitcher;
  - not cleaning the result.
- **`verdict`.** Each of the registered bounds made strict or inclusive at the line itself: "at least +6%", "at most
  190" and "under +3%" (three survivors).
- **`run`**, all eight: accepting a cube from the other set; running a cube twice; gating the old trim on main's row;
  not gating main; always recording the cube as reproduced; using the first-form trim on Scrolls 1 and 5; trimming
  main; recording the first-form trim's hash as the zone form's.
- **`zone`**, all four: running twice; not gating on finding 107's trim file; not gating on its scan; not gating the
  old trim's row.
- **The `verdict` command**, all three: ignoring a cube's problems; ignoring a missing cube; rewriting the record.

The four killed are `meeting` including the block itself or checking one axis, and the verdict's up-count bounds.
The report test checks the recorded figures, and every recorded cube passed its gates, so it cannot show a gate or a
stitch argument going wrong.

The new tests stand in for the generator's modules, ScrollGT and the scoring, and record what the runner hands them:
- **`test_read_boxes_that_only_touch_do_not_meet`.** Read boxes are half-open, so two that share a face share no voxel.
- **`test_the_verdict_lines_include_their_registered_bounds`** decides each bound at the line itself and just past it.
- **`test_the_repaired_stitch_trims_each_block_against_its_neighbours_untrimmed_splines`** uses three blocks:
  - two read overlapping boxes, and the third meets neither;
  - each block's corner has distinct coordinates, so an XYZ for ZYX swap shows;
  - the stand-in trim drops each spline's last point, so a neighbour seen after trimming shows.
- **`test_a_run_reproduces_main_and_the_old_trim_before_its_repaired_row_counts`** runs a Scrolls 1 and 5 cube with
  recorded rows that match, a trim row that does not, and a main row that does not.
- **`test_each_cube_runs_once_and_only_in_its_set`** checks both refusals, and that the first result is unchanged.
- **The two zone tests**, `test_the_zone_reproduces_finding_107s_main_and_trim_rows` and
  `test_the_zone_runs_only_on_finding_107s_trim_and_scan`, do the same for the zone. A failed gate writes no result.
- **`test_the_verdict_needs_every_cube_reproduced`** and **`test_the_verdict_record_is_written_once`** run the
  `verdict` command over stand-in results.

With them, all 40 mutants are killed.

## Verified, no change needed

- **Coordinate order.** The blocks carry their read boxes in XYZ order, and the repaired trim takes ZYX. The runner
  reverses the box, the zone's reach and each neighbour's corners before the call. The registered patch's
  `trim_cut_ends` documents block-local ZYX traces and absolute ZYX neighbours. The runner offsets each neighbour's
  block-local points by that neighbour's own corner, so the two agree.
- **Untrimmed neighbours.** Every block is fitted before any is trimmed, and each trim reads the fitted list, not the
  trimmed one. This is the repair villa's review asked for.
- **`meeting` never excluded a block in the registered runs.** Each cube is split into two blocks per axis with a
  32-voxel margin, as is the 1024³ zone. With the block split the cross-block tests copy from #1934's head, every
  block of a 256³ cube, a 512³ cube and the zone meets the other seven. So the neighbour lists held every other block.
- **The verdict command** writes `DOES_NOT_RUN` when any cube has a problem or is missing, and writes the record once.
  Finding 140's record lists no problems and no missing cube.

## Observations for the owner (not changed)

None this round.

## Verification

- **The eight modules** above give 204 passed and 17 skipped with the new tests (186 before), with no failures.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format --check` passes on
    the changed test file, as it did before.
  - Mypy is clean over the worktree's 1,180 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 268 modules, gives the same 397 failing ids as on `1f5b91f`, with the same
  8,166 tests passed. It does not include the changed module.
- **The 315 test modules outside the suite** include the changed module. They give the same 23 failing ids
  as on `1f5b91f`, with 3,897 passed against main's 3,879 (the 18 new cases), and 143 skipped and 2 xfailed on both.
- **The 24 modules that read the docs**, run with this record in place, give the same 40 failing ids as on
  `1f5b91f`, with the same 735 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `1f5b91f`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The runner is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Main moved.** During this round the owner merged #1009, which reports exact ties in the pooled fit-only noise
  ranking. It touches neither this runner nor its tests. I posted a comment review on it after the merge, and it is
  left for a later round.
- **Merged since round #232's baseline, and not reviewed:** #617 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005, #1006 and #1007.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
