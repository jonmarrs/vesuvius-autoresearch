# Design and architecture review — the owner's #566, finding 138's audit after the result

Date: 2026-11-30. Baseline: `2ccd2d5` (main after the owner's #682).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 14:12 UTC firing on 2026-11-30. Since round #255's merge, the owner merged #682, which bounds
decoded label chunks during a recorded proofreader launch. It is listed below for a later round.

It takes a second part of **#566**: `repro/first_letters/pherc0211_control/band_triage_audit.py`. It holds checks
written after finding 138's result, and not registered. Our `glyph.py` adds one window per winding that the 306B team's
script does not have: where the last window on the 1,300-pixel grid stops short of the winding's end, a window ending
at the end. The audit asks how much the place's rank rests on those end windows. It reads the glyph, verdict and place
records and reports:
- how many windows are end windows, overall and among the first 10, 20 and 50;
- the median glyph score of the end windows and of the others;
- the rank of the best place window when only the grid's windows are ranked;
- that window's score against the first rank's, the next rank's and the 10th rank's.

It first checks that its own ranking reproduces the verdict's rank. The script is under `repro/first_letters/`, so
this round adds tests only.

## What changed

### The audit's whole record is tested (`tests/test_first_letters_0211_band_triage_report.py`)

This round made 12 mutants of the audit. #566's 8 tests of the report module killed none. Its two audit tests check
the end windows' count, the grid-only ranking and three gaps on one small record, where the full and grid-only ranks
happen to agree. Three new test functions, 3 cases, kill all 12:
- **Unscored windows are left out, and ties break by winding, then x0.** A window with no glyph score is not ranked.
  Windows tied on their score are ordered by winding number, then by x0, as `band_triage.py` orders them.
- **The record on fifty windows.** Each of 25 windings has a grid window scoring i and an end window scoring 50 + i,
  so the end windows take the first 25 ranks. The place is one grid window: 38th of all 50, and 13th of the 25 grid
  windows. The test checks every field of the record:
  - the end windows' share, their counts in the first 10, 20 and 50, and both medians;
  - the grid-only rank;
  - the best place window's cells, score and three gaps;
  - the first-ranked window, an end window, and the record's "not registered" statement.

  It runs through `main`, which must write the record it returns.
- **The record on ten windows, with the place first.** With exactly ten windows the 10th rank exists. With the place
  first, its next rank is the 2nd.

No code changed. No defect was found.

## Verified, no change needed

- **The audit's ranking is the verdict's.** It sorts by score, then winding number, then x0, which is `glyph.rank`'s
  order. It refuses a record whose ranking does not reproduce the verdict's rank, as #566's own test checks.
- **An end window is one off the grid.** Its x0 is not a multiple of 1,300, which is how `glyph.starts` places the
  extra window.

## Observations for the owner (not changed)

- **The audit needs both kinds of window and a ranked place.** On a ranking with no end window, or with only end
  windows, it stops at the median with a `StatisticsError`. When no place window is ranked, it stops with a
  `TypeError`. It was written for finding 138's records, which have both kinds and a ranked place, and the run script
  does not call it. So these limits only matter if the audit is reused on another band.

## Verification

- **The touched module.** `test_first_letters_0211_band_triage_report.py` gives 11 passed, against 8 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 293 failing ids: round #255's 290, and 3 cases of the owner's new
  `test_recorded_launch_bounds_decoded_label_range_scan` from #682. They run the proofreader launcher, which stops
  here on villa's missing proofreader. The suite does not run the touched module.
- **The 322 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,809 passed: round #255's 3,806 and the 3 new cases.
  - 3 xfailed, as in round #255.
- **The doc audit**, run alone, lists the same unresolved references as on `2ccd2d5`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`band_triage_audit.py` is unchanged.** Its mutants were run in a worktree, against the report module's 8 tests,
  and then the 3 new ones.
- **The mutants are a sample.** All 12 were run again with the new tests, and all 12 are killed.
- **The rest of #566 is for later rounds:** `glyph.py`, `run_band_triage.sh` and `fetch_glyph.sh`.
- **Merged since round #232's baseline, and not reviewed:** the rest of #566, #567 to #631, #633, #634, #636, #638,
  #640, #642, #643, #645, #647, #649, #651, #653, #655, #657, #660, #663, #667, #669, #671, #673, #675, #678, #680
  and #682.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
