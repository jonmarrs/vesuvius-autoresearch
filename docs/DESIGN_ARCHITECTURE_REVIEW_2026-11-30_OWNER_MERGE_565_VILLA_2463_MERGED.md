# Design and architecture review — the owner's #565, villa #2463 recorded as merged

Date: 2026-11-30. Baseline: `78d80d2` (main after the owner's #678).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 12:12 UTC firing on 2026-11-30. Since round #253's merge, the owner merged #678, which releases
decoded proofreader crops after comparison. It is listed below for a later round.

It takes **#565**, which records that villa #2463 merged on 2026-11-24. It adds a new open-PR record,
`reports/evidence/villa_open_prs_2026-11-24.json`, and from it updates three places:
- **The November filing draft.**
  - #2463 moves from the open list to "Merged in November", with its Pacific date, its UTC timestamp, who merged it,
    its merge commit and its recommendation date.
  - Its URL joins the URL field.
  - The open list's check stamp now says #2463 has merged and the other two have not.
  - The orientation issue's check time moves to the new record's, and #2258 becomes "the first of November's two
    merges so far".
- **The research strategy's upstream note.** It gives the merge's time and short commit, and the check's time, and
  names the two PRs still open.
- **The draft's test**, which now reads the new record.

#565 changes no code. The draft, the strategy and the record are the owner's, so this round adds tests only.

## What changed

### The draft and the strategy are held to the record (`tests/test_november_prize_draft.py`)

With no code to mutate, this round made 11 mutants of #565's text: each changes one claim in the draft or the
strategy. The module's tests killed 4, all in the draft: the merge's date and timestamp, the URL field and the check
stamp. Three new test functions, 3 cases, kill 6 more. The last cannot be checked here, below.
- **A merged PR keeps the record's recommendation date.** #2463's entry says it was recommended on the day the
  record gives, in Pacific time.
- **The draft counts its November merges.** "The first of November's two merges so far" must name as many merges
  as "Merged in November" lists. The list is read up to the open list's lead, which shares its section.
- **The strategy states the record's times.**
  - The merge's Pacific time, 06:10, and the check's, 12:36, are the record's.
  - The PRs the record shows open are named in the sentence that says they were open.
  - The strategy's short merge commit is the start of the one the draft links.

No code changed. No defect was found.

### One mutant cannot be checked here

**Changing who merged #2463** passes every test. The open-PR record holds when each PR merged, not who merged it or
its merge commit, so the draft's name and commit have nothing committed to be checked against.

## Verified, no change needed

- **The record's timestamps give the draft's Pacific dates.** #2463 merged at 14:10 UTC on 2026-11-24, which is
  06:10 Pacific the same day. It was recommended at 20:28 UTC on 2026-11-20, 12:28 Pacific the same day.
- **The URL field lists exactly the merged PRs**, #2258 and #2463, as the module's earlier test checks.
- **The new record has the recorder's shape**, as round #234's test checks for both committed records.

## Observations for the owner (not changed)

- **The draft names who merged each November PR, and its merge commit, from nothing committed.** The open-PR
  recorder keeps a PR's `merged_at` but not its merger or merge commit. The filing-day check,
  `check_filing_upstream_claims.py`, compares only the merge dates with villa. A merge record that kept both, read
  by the draft's test, would let them be checked as the dates are. The strategy's short commit now at least has to
  agree with the draft's.

## Verification

- **The touched module.** `test_november_prize_draft.py` gives 36 passed and 7 skipped, against 33 and 7 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #253's run. It does not run the
  touched module.
- **The 322 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,798 passed: round #253's 3,795 and the 3 new cases.
  - 3 xfailed, as in round #253.
- **The doc audit**, run alone, lists the same unresolved references as on `78d80d2`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The draft and the strategy are unchanged.** Their mutants were run in a worktree, against the module's tests, then
  again with the new ones: 4 killed before, 10 after.
- **#566, the next merge, is a slice of its own.** It adds finding 138's triage code, report and records.
- **Merged since round #232's baseline, and not reviewed:** #566 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #660, #663, #667, #669, #671, #673, #675 and #678.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
