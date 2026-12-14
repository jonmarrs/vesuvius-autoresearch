# Design and architecture review — the owner's #618, finding 140's addendum 2 with villa #2434

Date: 2026-12-14. Baseline: `13d5843` (main after round #311's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 22:12 UTC firing on 2026-12-13. The firings from 23:12 that day to 10:12 on 2026-12-14 are
left for later rounds. Since round #311's baseline, main gained round #311's own record and four of the owner's
merges:
- **#1016** requires the registered deterministic render setup for all twelve pooled fits;
- **#1017** rejects conflicting render settings in upstream fitter comparisons;
- **#1018** validates scorer counts before comparing upstream fits and renders;
- **#1019** checks spiralcheck ink counts before scoring or replaying studies.

None of them touches finding 140's runner or its tests.

It takes **#618** (2026-11-28), the next merge in order. #618 is finding 140's addendum 2. Villa #2434 joins splines
at a shared end point, and it changed three modules that every arm of finding 140 runs through. With #2434 in both
arms, does the repaired seam trim keep its gain over main? The verdict was `GAIN_HOLDS_AFTER_2434`. #618 added
these to `scripts/afv_generator_seam_repair.py`, which the registration names as the measure:
- **`package_problems`** gates the #2434 package. Every `.py` file must equal #1934's, except #2434's four, each at
  its registered sha256.
- **`joins_a_shared_end`** is #2434's own test case on the loaded stitcher: two splines that meet at one end point
  must chain into one fiber.
- **`gate_problems`** checks the gate cube, rerun as finding 140 ran it. It must report no problems of its own, and
  must equal finding 140's repaired row and files.
- **`load_2434`** loads the package only when every gate passes, then checks the join.
- **`after2434`** and **`zone2434`** score main and the repaired trim, both with #2434. The first runs on one cube of
  the eighteen, the second on finding 107's 1024³ zone.
- **`summary2434`**, **`verdict2434`** and **`record2434`** turn the rows into the registered decision. The lost
  crossing line is main's own count plus 18.

#618 also added the patch that applies #2434 to #1934's package, and the run script
`repro/fibers/run_afv_generator_seam_repair_after_2434.sh`. It added the record, the report, and five tests of
addendum 2 in `tests/test_afv_generator_seam_repair.py`: the registration, the verdict, the package gate, the
reproduction gate, and the local package, which needs the generator's copies. In
`tests/test_afv_generator_seam_repair_report.py` it added tests that check every reported figure against the record,
and recompute both summaries from the recorded rows.

Addenda 3 to 10 later grew the script, but #618's functions are unchanged. Addenda 3, 4, 6 and 8 call
`package_problems` and `joins_a_shared_end` again. The script is registered, so this round only adds tests.

## What changed

Seventeen tests (29 cases) appended to `tests/test_afv_generator_seam_repair.py`. No other file changed.

This round made 53 mutants of #618's part of today's script. It ran them against the eight test modules that name the
script: 204 passed and 17 skipped, unmutated. 43 survived, and ten were killed: the package gate's four, three of the
reproduction gate's four, and three of the verdict's six bounds. The survivors:
- **`joins_a_shared_end`**, all five:
  - passing on more than one chain, or always;
  - not closing the stitcher;
  - a gap between the two splines;
  - giving them different families.
- **`gate_problems`**: dropping the gate run's own problems.
- **`load_2434`**, all seven:
  - not gating the cube, or not gating the package;
  - gating the packages swapped;
  - not checking the repaired file's hash;
  - loading despite the problems;
  - loading #1934's package;
  - not checking the join.
- **`after2434`**, all seven:
  - accepting a cube from the other set, or running a cube twice;
  - skipping the gate;
  - trimming main, or not trimming the repaired arm;
  - recording no package hashes, or the wrong addendum.
- **`zone2434`**, all eight:
  - running twice;
  - not gating the fields, the identity problems or the scan;
  - skipping the gate;
  - trimming main, or not trimming the repaired arm;
  - recording no package hashes.
- **`summary2434`**: counting an unchanged cube as up; comparing finding 140's main with #2434's the wrong way round.
- **`verdict2434`**: "at least +6%", "at most main's plus 18" and "under +3%", each made strict or inclusive at the
  line itself.
- **`record2434`**, all eight:
  - rewriting the record;
  - not gating;
  - ignoring the gate's problems, or a missing cube;
  - summarising Scroll 3 without all eight cubes;
  - dropping Scrolls 1 and 5's summary, the zone's rows, or the cubes.
- **The commands**: swapping `after2434` and `zone2434`; dropping `--gate` from the gated arguments.

The report test replays the record. Every recorded gate passed, and #2434 left main's median unchanged (0.0). No
recorded cube's gain is exactly zero, and none of the verdict's bounds is met exactly. So the replay could not catch
a gate, a comparison reversed or a bound moved.

The new tests stand in for the generator's modules, ScrollGT and the scoring, reusing round #310's helpers:
- **The join check, three tests.** A stand-in stitcher records the two splines. Both are family `V`, and the first
  ends where the second starts, at x = 60. One chain passes; zero or two fail. The stitcher is closed even when
  chaining raises.
- **`test_the_reproduction_gate_reports_the_gate_runs_own_problems`.**
- **`load_2434`, three tests.** When the gate cube, the package or the repaired file fails, the load stops with that
  problem and loads nothing. When all pass, it loads #2434's package and then checks the join. A join that fails
  stops it.
- **`after2434`, two tests**, on a Scrolls 1 and 5 cube. Main is scored untrimmed and the repaired arm trimmed, after
  the gate, with the package hashes recorded. A cube runs once, and only in its set, and a refusal runs no gate.
- **`zone2434`, two tests**, the same for the zone. Each of its three gates refuses and writes no result.
- **`summary2434` and `verdict2434`, two tests.** A cube at zero gain is not up. Main's change is #2434's main over
  finding 140's. Each bound is decided at the line itself and just past it.
- **`record2434`, three tests**, through the command line:
  - The full record holds the verdict, both summaries, the zone, the lines, the hashes and every cube, and is written
    once.
  - Without the gate cube, it does not run.
  - With a cube missing from either set, it does not run, and Scroll 3's summary needs all eight cubes.
- **`test_the_addendum_2_commands_take_the_gated_arguments`** runs both commands with the six gated arguments.

With them, all 53 mutants are killed.

## Verified, no change needed

- **The gates are the registration's.** The registration gates the package file for file, with #2434's four files at
  their sha256, and requires that the loaded stitcher chain two splines meeting at one end point. It requires that
  the gate cube's main and trim reproduce their recorded rows, which `run`'s own problems check, and that its
  repaired row and files equal finding 140's. `load_2434` applies all of these before each cube and the zone, and
  nothing loads before they pass. `record2434` checks the gate cube again.
- **The verdict lines are the registration's**, with the lost line taken from main's own count. The record's
  `GAIN_HOLDS_AFTER_2434` is the rule applied to its own Scroll-3 summary, which the report test recomputes.
- **The run script's outputs do not collide.** The gate cube writes under `gate/`, each cube under its set, and the
  zone under `zone/`. `record2434` reads only the two sets and the zone, so the gate cube's result is not counted
  as a Scroll-3 cube.

## Observations for the owner (not changed)

None this round.

## Verification

- **The eight modules** above give 233 passed and 17 skipped with the new tests (204 before), with no failures.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format --check` passes on
    the changed test file, as it did before.
  - Mypy is clean over the worktree's 1,185 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 269 modules, gives the same 397 failing ids as on `13d5843`, with the same
  8,243 tests passed. It does not include the changed module.
- **The 317 test modules outside the suite** include the changed module. They give the same 23 failing ids
  as on `13d5843`, with 3,936 passed against main's 3,907 (the 29 new cases), and 143 skipped and 2 xfailed on both.
- **The 24 modules that read the docs**, run with this record in place, give the same 40 failing ids as on
  `13d5843`, with the same 735 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `13d5843`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The runner is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #619 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009 and #1011 to #1019.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
