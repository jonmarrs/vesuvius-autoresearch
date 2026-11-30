# Design and architecture review — the owner's #566, finding 138's triage rules

Date: 2026-11-30. Baseline: `36f0416` (main after the owner's #680).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 13:12 UTC firing on 2026-11-30. Since round #254's merge, the owner merged #680, which bounds
the proofreader's crop comparison allocations. It is listed below for a later round.

It takes **#566**, finding 138: does the PHerc. 306B team's glyph network rank PHerc. 211's known text first in a
Studio band read? #566 adds the registration, the report, its records and tests, and three scripts:
- `repro/first_letters/triage/glyph.py`, the team's window triage run on our windings;
- `repro/first_letters/pherc0211_control/band_triage.py`, which finds the winner's place on our windings and gives
  the verdict;
- `band_triage_audit.py` and `run_band_triage.sh`, which audit and drive the run.

This round takes **`band_triage.py`'s rules**, the part that turns the windows' scores and the place into the
registered verdict:
- **The place.** A read winding near the winner's surface is carried onto it. A window holds the place when at least
  1,000 of the winner's masked lattice cells fall in its columns.
- **The ranking.** Every scored window of the band is ranked by its glyph score, and the best window that holds the
  place has a rank.
- **The table.**
  - "Finds the text" is a rank in the first ten.
  - "Ranks it high" is a rank within the first 5% of windows, and at least the first ten.
  - Otherwise the triage misses it. A read with no place window misses the place, and one with no scored place window
    does not run.
- **The described fields.** The record also keeps the rows ranking, the windings by their best window, the share above
  the team's p99 line and the first twenty windows.

The scripts are under `repro/first_letters/`, so this round adds tests only. The `place` command needs OpenCV and
three other scripts' modules, and was not mutated; its helpers were.

## What changed

### Each rule is tested at its edge (`tests/test_first_letters_0211_band_triage.py`)

This round made 16 mutants of `band_triage.py`'s rules. The 30 tests of #566's two triage modules killed 1. Seven new
test functions, 8 cases, kill the other 15:
- **The box is closed, and only valid nodes count.** A node exactly on either corner of the winner's widened box is
  near, and an invalid node inside it is not.
- **Only cells inside the winner's mask hold the place.** A winding's cell outside the mask gives no column.
- **A window is [x0, x0 + 2,600).** A cell at a window's start counts in it; a cell at its end counts only in the next
  window. Exactly 1,000 place cells hold the place.
- **The high line rounds 5% up.** For 610 windows, 30.5 makes the 31st window the last that ranks high.
- **The verdict record's described fields:**
  - a place window with no glyph score counts as a place window but not a scored one;
  - two windings tied on their best window are listed by number;
  - the share above the team's p99 counts windows strictly above 9.06;
  - the rows ranking uses the rows score.
- **The record's lines and its top twenty.** For 210 windows, the high line is 11, and the record keeps exactly the
  first twenty windows.
- **The command does not replace an earlier record.** An existing output file is refused and left as it was.

No code changed. No defect was found.

## Verified, no change needed

- **The registered table is the code's.** #566's table test covers every verdict at the first-ten line and the 5%
  line. The new test covers the rounding of a fractional 5%.
- **The place uses finding 121's minimum.** `MIN_PLACE_CELLS` is 1,000, the minimum lattice cells for scoring a
  winding, as the module's docstring says.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_first_letters_0211_band_triage.py` gives 30 passed, against 22 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #254's run. It does not run the
  touched module.
- **The 322 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,806 passed: round #254's 3,798 and the 8 new cases.
  - 3 xfailed, as in round #254.
- **The doc audit**, run alone, lists the same unresolved references as on `36f0416`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`band_triage.py` is unchanged.** Its mutants were run in a worktree, against the 30 tests of
  `test_first_letters_0211_band_triage.py` and `test_first_letters_0211_band_triage_report.py`, and then the 8 new
  cases.
- **The mutants are a sample.** All 16 were run again with the new tests, and all 16 are killed.
- **The rest of #566 is for later rounds:** `glyph.py`, `band_triage_audit.py`, `run_band_triage.sh` and
  `fetch_glyph.sh`, and the report's own tests.
- **Merged since round #232's baseline, and not reviewed:** the rest of #566, #567 to #631, #633, #634, #636, #638,
  #640, #642, #643, #645, #647, #649, #651, #653, #655, #657, #660, #663, #667, #669, #671, #673, #675, #678 and #680.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
