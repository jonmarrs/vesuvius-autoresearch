# Design and architecture review — the owner's #598, the crop of a window at the image's own edges

Date: 2026-12-07. Baseline: `d220d15` (main after the owner's #878).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 23:12 UTC firing on 2026-12-06. Since round #290's merge, the owner merged #853 and #878,
which were reviewed on their PRs before they merged, and #891, #892 and #893, which are listed below for later rounds.

It takes **#598** (2026-11-29), the next merge in order. It changed `tests/test_studio_fast.py` only, after the owner's
audit of #532 found two weaknesses in the tests of finding 132's skip of empty windows:
- **The crop's edges.** `has_ct` in `repro/first_letters/pherc0211_control/studio_fast.py` asks whether a window's
  128-pixel crop, rows `y - 16` to `y + 111` and columns `x - 16` to `x + 111`, holds a pixel with CT. The tests now
  put a window one pixel inside and one pixel outside each side of the test volume's CT block, rows 150 to 259 and
  columns 180 to 329. All 7 one-character mutants of `has_ct` that the audit listed are killed.
- **The run test's leak.** The test of `run`'s checks imported a stand-in `inference` module and left it in
  `sys.modules`. It now records a restore of the missing key first, and `test_the_run_test_does_not_leak_inference`
  checks that teardown removes it.

`studio_fast.py` is registered material, so this round adds tests only.

## What changed

### The crop is clipped at the image's own edges (`tests/test_studio_fast.py`)

This round made 20 mutants of `has_ct`, of `integral`, which builds the integral image it reads, and of the skip in
`predict`. It ran them against the 59 passing tests of `test_studio_fast.py`, `test_band_read_skip_empty.py` and
`test_band_read_after_controls.py`.

12 were killed:
- the crop run past the integral image at the bottom or the right;
- a crop counted as holding CT when the count is zero;
- the integral image's corner term dropped from the count;
- CT required in every plane instead of any;
- the integral image shifted by one row and column, or summed over rows only;
- `predict` passing the height and width swapped, or the row and column swapped;
- `predict` always or never skipping, or counting the windows run as the windows.

Eight survived. Six are not equivalent, and each changes the crop where it meets the image's own edge:
- **the top or left clip removed.** At row 0 the crop starts at row -16, which indexes the integral image from its
  far end. The count then comes out as minus the CT that lies beyond the crop, never positive, so every window in the
  first row or column reads as empty;
- **the clip moved to row or column 1**, which leaves the image's first row or column out of every crop;
- **the clip moved to the last row or column**, which leaves the image's last row or column out.

Every CT pixel in the tests' volume lies in its middle block, so no test had a window at the image's edge whose crop
holds CT. With any of the six, the skip would drop the windows at the image's edge whose only CT lies in its first or
last rows or columns. Only those windows write the edge's pixels, so its pixels with CT would be left at 0. That is
the change the registration says the skip cannot make. Real band images have CT up to their edges.

Two new tests kill all six, and each kills all six alone. Both use a volume of the tests' size, 400 by 500, with CT
in the image's corner pixels only:
- **`test_a_window_flush_with_the_image_edges_has_the_ct_in_its_corner`**, one case per corner, requires the window
  flush with that corner to hold the corner's CT.
- **`test_skipping_empty_windows_keeps_the_ct_in_the_image_corners`**, for the winner's tiling (stride 64, Hann blend)
  and the plain one (stride 96), requires the skipping run's map to equal the full run's, every corner's probability
  to be above 0.5, and fewer windows to run. Each corner pixel lies in the central pixels of the windows at that corner
  only.

The module was format-clean, and stays so. Formatting touched only the new block, and the owner's lines are
unchanged.

The other two survivors are equivalent. **`> 0` instead of `!= 0`** when the integral image marks CT is the same test
on unsigned planes, and `predict` refuses anything but `uint8` before it builds the integral image. **An `int32`
integral image** instead of `int64` holds every count up to 2,147,483,647, so it differs only for an image of more
pixels than that, whose float32 map alone would take 8 GiB. No test was added for them.

No code changed. No defect was found.

## Verified, no change needed

- **Clipping the crop to the image is the right rule.** The winner's `crop` pads a crop that runs past the image by
  reflecting the part inside it. Reflection copies pixels that are already in the clipped crop, so the padded crop
  holds CT exactly when the clipped crop does.
- **The skip cannot change a pixel with CT.** A window writes only to its central 96 pixels, which lie inside its crop.
  A skipped window's crop holds no CT, so none of the pixels it would write has CT, and the loop sets every pixel
  without CT to 0 at the end. The pixels with CT are written only by windows that run, in the same order as before.
  The new tests check this at the image's corners, and #532's at the CT block's edges.
- **The run test no longer leaks.** `test_the_run_test_does_not_leak_inference` passes on its own and after the run
  test.
- **The new exact comparison is stable here.** #598 notes that #475's exact comparison with the Hann blend can differ
  by one unit in the last place under the default thread count. The new tests passed three times each with 1, 2, 3, 4
  and 8 threads and with the default, while the full suite ran beside them. Each corner pixel holds the same value in
  every plane.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_studio_fast.py` gives 39 passed and 1 skipped, against 33 passed and 1 skipped
  before. The skip is the winner's file, which only the owner's machine has.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the worktree's 1,142 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `d220d15`, with the same 7,200 tests
  passed. `test_studio_fast.py` is not one of its modules.
- **The 327 test modules outside the suite** give the same 23 failing ids as on `d220d15`, with 3,963 passed against
  3,957, 143 skipped and 3 xfailed. The 6 are the new cases.
- **The doc audit**, run alone, lists the same unresolved references as on `d220d15`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`studio_fast.py` is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #599 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889 and #891 to #893.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
