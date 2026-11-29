# Design and architecture review — the owner's #527, finding 137's wrong-hand read script

Date: 2026-11-29. Baseline: `0f34b90` (main after the owner's #636).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 17:12 UTC firing on 2026-11-29. Since round #234's merge, the owner merged:
- #633, which records the verified November submission;
- #636, which bounds the regional uncertainty scoring's scratch space.

Both are listed below for later rounds.

It takes **#527**, finding 137. The question is whether a fit declared to turn the wrong way still reads the text at
PHerc. 211's winner place. This round takes `repro/first_letters/pherc0211_control/wrong_hand.py`, the script that
decides it:
- **`choose`** picks the windings of a fit that come nearest the winner's surface in the band. It takes the four
  with the most winner lattice points within 4 voxels.
- **`compare`** carries each arm, right and wrong, onto the winner's surface and scores it as finding 124 did.
- **`unreached`** records amendment 1's verdict when no winding comes near.
- **`verdict`** is the registered table.

`wrong_hand_audit.py`, `run_wrong_hand.sh` and the report are left for later rounds. The script is under
`repro/first_letters/`, so this round adds tests only.

## What changed

### The table's edges, the choice and the command are tested (`tests/test_first_letters_0211_wrong_hand.py`)

This round made 28 mutants of the script, and #527's tests killed 4. Twelve new test functions, 14 cases, kill 22
more. The last 2 are left, below.
- **The table at its edges.** The registration says "at least" for each line, and the tests hold the code to it:
  - a wrong arm on exactly a quarter of the winner's cells reads partly;
  - a control exactly half of r still clears, on either control;
  - alike holds exactly at its margin, the right arm's r less 0.05, and exactly at 0.8 of its share;
  - a missing control of either kind, or a slid control with no value, does not read.
- **The choice.**
  - Only the winner's lattice points inside the band are queried, for a winner that runs past it at both ends.
  - A winding folder without its meshes is not a winding.
  - Ties go by name.
  - `n` windings are read, and at least eight are listed with their counts.
  - The record states the rule with its `n` and its distance.
- **An arm with exactly 1,000 cells** is scored, with its share kept to four decimals.
- **The command.**
  - `choose` writes one winding a line, and prints its record without the counts.
  - Each step is measured once: an existing record or list stops it, and neither is touched.
  - `compare` needs a right and a wrong arm.
  - A comparison that does not run exits non-zero.

No code changed. No defect was found.

### Two mutants are left

- **Dropping the guard for a winding with no valid lattice points** changes nothing. A KD-tree of no points answers
  every query with an infinite distance, so such a winding still counts 0. The guard saves building that tree.
- **`<` for `<=` on the described "within 2 voxels"** cannot be told apart in practice. Bilinear interpolation
  leaves even a winding laid exactly 2 voxels off a few units in the last place away, so no measured distance is
  exactly 2. It is a described number, not a registered one.

## Verified, no change needed

- **The table is the registration's.** Each line is "at least", as the code compares. The thresholds are 0.05 below
  the right arm's r, 0.8 of its share, twice each control's absolute value, r 0.40 and share 0.25. #527's tests pin
  the constants, and read the table with finding 131's rerun standing in for a wrong arm that reads alike.
- **Amendment 1 is the script's.** A fit that never reaches the winner lists nothing and records `unreached`. An arm
  under 1,000 cells gets its share and no r, which the table reads as not reading.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_first_letters_0211_wrong_hand.py` gives 35 passed, against 21 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #234's run. It does not run the
  touched module.
- **The 322 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - One module is new: #633's `test_november_prize_submission_record.py`, with 7 cases, which pass.
  - 3,718 passed: round #234's 3,697, the 14 new cases, and #633's 7.
  - 4 xfailed, as in round #234.
- **The doc audit**, run alone, lists the same unresolved references as on `0f34b90`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`wrong_hand.py` is unchanged.** Its mutants were run in a worktree. The tests build small meshes under
  `tmp_path`. Two stand in for code beyond this script: finding 131's `scored`, for the arm at exactly 1,000 cells,
  and `compare_cmd`, for the exit code.
- **`compare_cmd` itself is not tested here.** It needs the winner's mesh, maps, render and Studio's maps. The run
  that made the report exercised it.
- **The mutants are a sample.** All 28 were run again with the new tests: 26 are killed, and the 2 above are not.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, the rest of #527, #535,
  #541, #542, #543, #545, #547, #549, #551, #553, #555, #557 and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #591, #593 to #597, #599 to #631,
  #633, #634 and #636.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
