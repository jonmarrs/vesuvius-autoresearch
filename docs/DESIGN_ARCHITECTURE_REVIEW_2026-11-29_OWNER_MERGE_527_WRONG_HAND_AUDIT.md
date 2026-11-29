# Design and architecture review — the owner's #527, finding 137's after-the-result audit

Date: 2026-11-29. Baseline: `c3be9b9` (main after the owner's #638).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 18:12 UTC firing on 2026-11-29. Since round #235's merge, the owner merged #638, which bounds the
shard normalization mask. It is listed below for a later round.

It continues **#527**, finding 137, with `repro/first_letters/pherc0211_control/wrong_hand_audit.py`. The checks
were written after the result and are not registered:
- **`turn`** measures, at 7 rows of each read winding, the angle each fit turns around the umbilicus. The fit
  declared the other way should turn the opposite way.
- **`seams`** walks 9 rows of each winding of the fit declared the other way, matching each lattice point to the
  published fit's raw windings w020 to w050 within 4 voxels. A change of winding with the column fraction jumping by
  more than half a turn is the published fit's own seam. A change with the fraction continuous is a crossing of
  sheets.

The report records the audit's numbers. Round #235 took the registered script, `wrong_hand.py`. `run_wrong_hand.sh`
is left for a later round. The audit is under `repro/first_letters/`, so this round adds tests only.

## What changed

### Each of the audit's rules is tested on known arcs (`tests/test_first_letters_0211_wrong_hand_report.py`)

#527's one test of the audit is a synthetic scroll. Its sheets all stand in, and its windings each step outward
once. It killed 4 of this round's 24 mutants. Ten new test functions, 10 cases, kill the other 20.
- **The turn.**
  - It is rounded to a tenth of a degree.
  - It is measured around the umbilicus at each row's own height, here with an umbilicus far off below the rows.
  - A row of fewer than 50 nodes is not measured.
- **The inputs.**
  - The umbilicus is read in order of height, whatever the order of its control points.
  - A fit must have exactly one patch.
- **What stands in for the sheets.**
  - Only the published windings w020 to w050 stand in, both ends included. w019, w051 and a `w050_spliced` copy
    do not.
  - A lattice point is matched within 4 voxels only: 3 voxels off matches, 6 does not.
- **Seams and crossings.**
  - Walking along one sheet split into two published windings passes that seam once a row, in either direction
    along the sheet, and crosses nothing.
  - Stepping between sheets turned 0.3 of a turn apart is a crossing. Here the column fraction matters, not only
    the winding.
  - A step inward counts as −1.
  - Two steps a row give a net of 2 a row.
- **The record and the command.**
  - The record says it is not registered and names what stands in. It ends in a newline.
  - The command needs a band and an output, and prints its usage otherwise.

No code changed. No defect was found.

## Verified, no change needed

- **The audit does what its docstring says.**
  - 7 rows from 20% to 80% for the turn, and 9 from 10% to 90% for the seams.
  - Windings w020 to w050 inclusive stand in.
  - A seam is a change of winding with the fraction jumping more than half a turn.
- **The report and the strategy quote the audit's record.** #527's report tests check them.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_first_letters_0211_wrong_hand_report.py` gives 19 passed, against 9 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #235's run. It does not run the
  touched module.
- **The 322 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,728 passed: round #235's 3,718 and the 10 new cases.
  - 4 xfailed, as in round #235.
- **The doc audit**, run alone, lists the same unresolved references as on `c3be9b9`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`wrong_hand_audit.py` is unchanged.** Its mutants were run in a worktree. The tests write their arcs and band
  under `tmp_path`.
- **The mutants are a sample.** All 24 were run again with the new tests, and all 24 are killed.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, #527's
  `run_wrong_hand.sh`, #535, #541, #542, #543, #545, #547, #549, #551, #553, #555, #557 and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #591, #593 to #597, #599 to #631,
  #633, #634, #636 and #638.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
