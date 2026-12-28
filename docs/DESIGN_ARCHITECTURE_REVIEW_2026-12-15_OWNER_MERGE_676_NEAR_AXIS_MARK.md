# Design and architecture review — the owner's #676, the near-axis mark for a band read on an estimated axis

Date: 2026-12-15, checked on 2026-12-28. Baseline: `13c7b8c` (main after round #346's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 09:12 UTC firing on 2026-12-15. The firings from 10:12 onward are left for later rounds.
Since round #346's baseline, main gained only round #346's own record.

It takes **#676** (2026-11-30), the next merge in order. It registers finding 142, a band of PHerc. 0257 read on a
scroll axis estimated with `vc_gen_umbilicus`, since none is published, in
`docs/preregistration/2026-11-30_first_letters_0257_band_read.md`. The band scripts gain what that read needs:
- `repro/first_letters/eligible_band/env.sh` adds PHerc. 0257, clockwise, with an empty axis stamp.
- `repro/first_letters/eligible_band/setup/fetch_volumes.sh` copies the file `FL_AXIS` names in place of a published
  axis when the stamp is empty, printing its SHA-256. It fails without one, or when the SHA-256 is not
  `FL_AXIS_SHA256`.
- `repro/first_letters/eligible_band/band_index.py --near-axis VOXELS` shows each winding's median distance from the
  axis in the slice plane, to 0.1 voxel, and marks the windings nearer than the threshold, or with no node, as near
  the estimated axis and unreliable. It lists every winding's distance and mark in `near_axis.json`.
- `repro/first_letters/triage/look_first.py` repeats the mark on the look-first page.

The registration sets the threshold at 1,000 voxels and fixes the mark before anyone looks. #676's tests cover the
new scroll's settings, the axis step's four outcomes, the distance over valid nodes, both pages' marks and the command
line. All of this code is registered, so this round changes tests only.

## What changed

Three tests added: two to `tests/test_first_letters_band_index.py` and one to `tests/test_first_letters_0257_band.py`,
each at the file's end. No other file changed, and no owner line changed.

This round made 15 mutants of #676's part of today's scripts and ran them against the 28 test modules that load the
band index, the look-first page, the fetch step or the band settings: 439 passed and 1 skipped, with none failing.
Eleven are killed:
- **the axis's x and y swapped**, **the distance not rounded** and **nodes that do not exist counted**, by #676's test
  of the median distance over nodes;
- **the mean distance** instead of the median, by the owner's later test that node spacing does not move the
  area-weighted distance, which calls the same function;
- **every winding counted** in the page's note, by #676's test of both marks;
- **every winding marked**, **the far ones marked** and **an empty set** for a read on a published axis, by #676's
  look-first tests;
- **the SHA-256 checked when none is registered**, **never checked**, and **an empty axis file accepted**, by #676's
  tests of the axis step.

Four survived:
- **the axis taken at its first control point** instead of at each node's height. The tests' axis is vertical, so no
  test tells the two apart.
- **a winding at the threshold marked**, and **a winding with no node left unmarked**. No test has a winding at the
  threshold or one with no node, though the rule in `near_axis.json` says the second is marked.
- **a failed copy of the axis file ignored**. No test makes the copy fail, so the step could report success with no
  axis written.

The new tests:
- **`test_the_axis_distance_follows_a_tilted_axis_at_each_node_s_height`** draws a winding at radius 300 round an axis
  that moves 1 voxel in x for every 10 in z, and requires a distance of 300.
- **`test_the_mark_agrees_with_the_distance_shown_and_a_winding_with_no_node_is_marked`** builds the page at 1,000
  voxels with windings at 999.96, 999.94 and with no node. They must be recorded as 1000.0 and not marked, 999.9 and
  marked, and no distance and marked, with the page's note counting two.
- **`test_an_axis_that_cannot_be_copied_fails_the_step`** names a folder as `FL_AXIS`. It passes the non-empty check,
  `cp` refuses it, and the step must fail with no axis written.

With them, all 15 are killed.

## Verified, no change needed

- **The distance is the slice-plane distance at each node's height.** It interpolates the axis at every node's z, so
  a tilted axis is followed, and it ignores nodes the mesh does not have.
- **The mark is fixed by the meshes alone.** The page script computes it from the meshes and the axis before any
  image is shown, and the look-first page reads it from `near_axis.json` rather than computing it again.
- **A published axis is untouched.** With a stamp, the step fetches the published axis and ignores `FL_AXIS`.
  Without `--near-axis`, the pages carry no axis column, note or record.

## Observations for the owner (not changed)

- **The mark judges the distance as recorded.** The distance is rounded to 0.1 voxel before it is compared, so a
  median within 0.05 voxel under 1,000 is recorded as 1000.0 and not marked, where the registration's words, "under
  1,000 voxels", would mark it. The mark and the recorded distance agree, so the record can be checked on its own,
  and the gap is a twentieth of a voxel. The script is registered, so this round pins its behaviour and notes the
  wording.

## Verification

- **The 28 modules** above give 442 passed and 1 skipped on this branch, against 439 on `13c7b8c`, with none
  failing.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    either test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, gives the same 405 failing ids as on `13c7b8c`, with the same 9,016 passed.
  Neither changed module is in it.
- **The 363 test modules outside the suite**, both changed modules among them, give the same 23 failing ids as on
  `13c7b8c`, with 5,406 passed against main's 5,403 (the new tests), 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `13c7b8c`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `13c7b8c`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **Merged since round #232's baseline, and not reviewed:** #678, #680, #682, #684, #685, #688, #691, #693, #695, #698,
  #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738,
  #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to
  #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000,
  #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115,
  #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153,
  #1155 to #1157, #1159, #1161, #1163 to #1245, #1247 to #1249, #1251 to #1253, #1260, #1262, #1267. #1100 and #1104
  were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in 6435586629, posted
  just after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed while open, in 6433370903, 6434020487,
  6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged on the commits reviewed. #1253 was
  reviewed while open, in 6522923273, and merged with one more commit, which loads `repro/new_reconstruction/compare.py`
  by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
