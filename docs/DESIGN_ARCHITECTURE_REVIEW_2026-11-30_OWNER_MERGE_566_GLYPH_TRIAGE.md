# Design and architecture review — the owner's #566, the glyph triage's rules

Date: 2026-11-30. Baseline: `40c6d41` (main after the owner's #684).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 15:12 UTC firing on 2026-11-30. Since round #256's merge, the owner merged #684, which scans
recorded proofreader labels on storage chunk boundaries. It is listed below for a later round.

It takes a third part of **#566**: `repro/first_letters/triage/glyph.py`. It re-implements, from the PHerc. 306B
team's commit, the inference path of their glyph CNN and their row score, and scores every window of a band read:
- **The windows.** Each winding is cut into windows 2,600 render pixels wide at a 1,300-pixel stride, with one more
  at the winding's end. A window less than 30% on the sheet is skipped.
- **The overlay.** The map is z-scored over the sheet and drawn as the team's review overlay on their 50 um grid: a
  3x area reduction, a = clip((z - 0.9) / 1.8, 0, 1), and a mask of the cells mostly on the sheet.
- **The glyph score.** A window's score is the best network logit over its 128-pixel sub-windows that are at least
  70% on the sheet.
- **The row score.** It is the team's spectral row statistic against shuffled 2.5 mm tiles. It needs eight tiles
  mostly on the sheet.
- **The sheet.** It is the render's middle layer above zero.

The module is under `repro/first_letters/`, so this round adds tests only.

## What changed

### glyph.py's rules are tested at their edges (`tests/test_first_letters_0211_band_triage.py`)

This round made 18 mutants of `glyph.py`. The module's 30 tests killed none: #566's own tests check values well
inside each rule, and round #255's tests are of `band_triage.py`. Nine new test functions, 10 cases, kill 16. The
other 2 are equivalent, as described under "Verified, no change needed".
- **The z-score needs 100 sheet pixels.** With 99 the map is zero, and with 100 it is normalized over the sheet.
- **The overlay's values and mask, worked by hand.** At 50/3 um a pixel, one 3-pixel block is one 50 um cell:
  - a full sheet at z 1.8 draws (1.8 - 0.9) / 1.8 = 0.5;
  - cells with five of their nine pixels on the sheet are above the values' half but below the mask's 0.6, so they
    are masked and drawn as zero.
- **A cell exactly half on the sheet.** At 25/3 um a pixel, four reduced cells make one drawn cell. Three are on
  the sheet and one is exactly half on it. The mask, 0.875, keeps the drawn cell, but the half cell's value is left
  out, so the drawn value is 3/4.
- **The sub-windows include the last row and the last column**, which the 16-pixel stride alone would miss.
- **A window exactly 30% on the sheet is scored, with its best sub-window.** A stand-in network scores each
  sub-window with its overlay's mean. On a bright stripe, the window's score is the best sub-window's, well above
  their mean. With rows off, no row score is computed.
- **A score of zero is ranked**, and a window with no score is left out.
- **The row score needs eight tiles.** At 50 um a pixel, a strip with seven 2.5 mm tiles has no score, and one with
  eight has.
- **A sheet of exactly 15% is not "no sheet"**, which scores 0.0. With no tile mostly on it, the row score is "no
  score".
- **The sheet is the middle layer, above zero**, read from a small render under the test's temporary directory. A
  render of another shape is refused.

No code changed. No defect was found.

## Verified, no change needed

- **The sub-windows' 70% line cannot tie.** It is 0.7 x 128 x 128 = 11,468.8 pixels, and a sub-window's count is a
  whole number. So `>=` and `>` agree, and that mutant is equivalent.
- **The width of a window's slice of the overlay never matters.** A window narrower than 2,600 pixels only occurs
  at x0 = 0, on a winding shorter than one window. There the overlay's own width is at most the slice's, so slicing
  2,600 pixels gives the same array. That mutant is equivalent too.
- **The constants are pinned.** #566's constants test pins the window, the stride, the 30% skip, the 128-pixel
  sub-windows, their 16-pixel stride and 70% line, the team's commit and the weights' hash.

## Observations for the owner (not changed)

None this round. `score_cmd` and `main` need the weights, so they were not mutated. #566's tests cover the weights
check and the network's five-fold augmentation.

## Verification

- **The touched module.** `test_first_letters_0211_band_triage.py` gives 40 passed, against 30 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 295 failing ids: round #256's 293, and 2 cases of the owner's new
  `test_recorded_range_scan_reads_each_storage_chunk_once` from #684. They run the proofreader launcher, which stops
  here on villa's missing proofreader. The suite does not run the touched module.
- **The 322 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,819 passed: round #256's 3,809 and the 10 new cases.
  - 3 xfailed, as in round #256.
- **The doc audit**, run alone, lists the same unresolved references as on `40c6d41`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`glyph.py` is unchanged.** Its mutants were run in a worktree, against the module's 30 tests, and then the 10
  new cases.
- **The mutants are a sample.** All 18 were run again with the new tests: 16 are killed, and the 2 survivors are
  equivalent.
- **The rest of #566 is for later rounds:** `run_band_triage.sh` and `fetch_glyph.sh`.
- **Merged since round #232's baseline, and not reviewed:** the rest of #566, #567 to #631, #633, #634, #636, #638,
  #640, #642, #643, #645, #647, #649, #651, #653, #655, #657, #660, #663, #667, #669, #671, #673, #675, #678, #680,
  #682 and #684.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
