# Design and architecture review — the owner's #524, the villa open-PR recorder

Date: 2026-11-29. Baseline: `eec78e2` (main after the owner's #634).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 16:12 UTC firing on 2026-11-29. Since round #233's merge, the owner merged #634, which reuses
the ensemble's tile sums while blending. It is listed below for a later round, with #631, which merged while round
#233 was open.

It takes **#524**, which updates the November filing draft. Among its changes:
- **`scripts/record_villa_open_prs.py`** reads, with `gh` and read-only, the facts the draft quotes:
  - the state of our three villa PRs, and when villa's review last recommended each for merging;
  - from villa #2501, its recomputed correlations, the reporter's AUC line, its credit line and the review's line on
    the port;
  - villa #2107 and #2256, and the replies on the recipe's orientation issue.
- **`reports/evidence/villa_open_prs_2026-11-23.json`** is the script's first record. A later merge added the
  2026-11-24 record, when villa #2463 merged.
- **`tests/test_november_prize_draft.py`** binds the draft's open list to the record.

The draft is the owner's dated record, and is not changed. The script is not registered.

## What changed

### The recorder is run against a stand-in for `gh` (`tests/test_november_prize_draft.py`)

No test ran the script: the draft's tests read the record it wrote, not the script. All 29 of this round's mutants
of it survived them. Six new test functions, 8 cases, run it against canned `gh` replies. The stand-in keeps only the
`--json` fields each call asks for, as `gh` does, so a field the script reads without asking for it fails. The tests
kill 28 mutants; the last is equivalent, below.
- **The record is what `gh` reports.**
  - A PR's recommendation date is villa's review's latest comment that recommends merging. Another author's
    recommendation, and a later review without one, do not count. A PR with none records `null`.
  - The port line comes from the review's latest comment on villa #2501, not an earlier one or another author's.
  - Each pooled correlation is its table row's last cell, as a number.
  - Quoted lines are stripped.
  - The orientation issue's comments are counted.
  - The check time is UTC, in whole seconds, with a `Z`.
- **The file** ends in a newline, keeps the `×` of the table's labels, and is what the script prints.
- **Every call is a view**, of exactly the six objects the record names.
- **An author without a name** is recorded as `null`.
- **A quoted line must be the only one.** None, or two, stops the script with the needle and the count.
- **`gh`** parses the command's JSON and stops when the command fails, rather than parsing an empty reply.
- **Both committed records** have the recorder's shape: the same keys at every level, and the same `how`.

No code changed. No defect was found.

### One mutant is equivalent

**Returning the last matching line instead of the first** changes nothing: `line_with` has already refused anything
but exactly one.

## Verified, no change needed

- **The draft's open list is the record's.** The draft's tests check the check time, each PR's recommendation date in
  Pacific time, the merged PR moved to "Merged in November", and the orientation issue's state.
- **The script is read-only.** It runs `gh pr view` and `gh issue view` and nothing else, as its `how` says.

## Observations for the owner (not changed)

- **The recorder reads villa #2501 three times:** once with the other PRs, then for its body, then for its comments.
  A comment posted between those reads could give a recommendation date and a review line from different moments.
  One read of #2501, asking for its body and comments with the other fields, would take all three from the same
  reply.

## Verification

- **The touched module.** `test_november_prize_draft.py` gives 33 passed and 7 skipped, against 25 and 7 before. The
  7 need villa.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,133 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives round #233's 290 failing ids, without the loop-coverage case that round
  fixed.
- **The 321 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,697 passed: round #233's 3,802, less the 113 cases of the checkpoint-gate module, now in the suite, and with
    the 8 new ones.
  - 4 xfailed, as in round #233.
- **The doc audit**, run alone, lists the same unresolved references as on `eec78e2`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`record_villa_open_prs.py` is unchanged.** Its mutants were run in a worktree. The tests never run the real
  `gh`: one stand-in replaces the module's `gh` function, and the other is a `gh` script under `tmp_path`, put first
  on the test's `PATH`.
- **The mutants are a sample.** All 29 were run again with the new tests: 28 are killed, and the equivalent one is
  not.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, #527, #535, #541, #542,
  #543, #545, #547, #549, #551, #553, #555, #557 and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #591, #593 to #597, #599 to #631,
  and #634.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
