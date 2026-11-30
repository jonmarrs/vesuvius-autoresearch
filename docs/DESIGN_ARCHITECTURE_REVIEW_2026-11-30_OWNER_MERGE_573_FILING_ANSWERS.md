# Design and architecture review — the owner's #573, the filing's paste-ready answers

Date: 2026-11-30. Baseline: `6d282cc` (main after the owner's #702).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 23:12 UTC firing on 2026-11-30. Since round #264's merge, the owner merged #702, which skips
redundant proofreader label range scans. It is listed below for a later round.

It takes **#573**, which added to `docs/PRIZE_FILING_2026-11_DRAFT.md` the form's paste-ready answers ("What is your
contribution?"), the required disclosure, a "Do not add" note, and three corrections. The answers say: "Every number
in this section and the next is one the sections above state from a report or record, and a test holds them to the
same values." #573's test checks that each number in the answers appears somewhere in the body.

The draft is one of the owner's dated records, and the entry was filed on 2026-11-29: the submission record pins the
draft's sha256, and the submitted answer is the draft's section as plain text. So this round adds tests only.

## What changed

### The route's figures are held to their records (`tests/test_november_prize_draft.py`)

The answers' First Letters figures are stated in the body, but no test bound those body statements to their
records. #573's test only asks that each number in the answers appears somewhere in the body. So a number moved
from one claim to another, or a body figure that differs from its record, passed. This round made 12 mutants of the
draft in a worktree:
- seven in the answers, each moving a figure to another the body states (r 0.82 and 0.90 swapped, for example);
- five in the body, each changing a figure there.

The draft's own tests killed none of them. The submission record's hash test fails on any change to the draft, so
it was left out of this count: it pins the text, not the text's agreement with the records. Two new test functions,
2 cases, kill all 12:
- **The route's correlations.** Each is checked where the body states it and where the answers repeat it, at two
  places, from the registered record:
  - the end-to-end read at PHerc. 211: r 0.82, reversed planes −0.05, slid 0.11;
  - our own fit at PHerc. 343: r 0.90, reversed planes 0.18, slid 0.31;
  - the released readers at PHerc. 211: r 0.53, against controls of 0.09 and below.
- **The band's cost and its read.**
  - The fit's 30,000 steps and 1,500 slices, and its 3 h 32 min from the record's 12,733 seconds.
  - The whole-band read's 80 windings, from finding 138's record.

No code changed. No defect was found: every figure the new tests check matches its record.

## Verified, no change needed

- **The submitted answer is the draft's.** The submission record's tests pin the draft's sha256. They also check the
  submitted contribution against the draft's section as plain text, with its two listed edits, neither of which
  touches a figure. So holding the draft's figures to the records also holds the submitted ones.
- **The disclosure's predictions are the reports'.** #573's own test checks each failed prediction against its
  report's wording or record.

## Observations for the owner (not changed)

- **The answers' sentence about tests was stronger than the tests before this round.** "A test holds them to the
  same values" held for the figures already bound in the body: the wrong-direction fit, the triage's ranks, villa
  #2258's 0.34% and the orientation counts. For the route's correlations and the fit's cost, the only test was that
  the number appears somewhere in the body. With this round's tests the sentence holds for every figure of the
  route. The draft is filed and hashed, so it is not edited.
- **The fit's GPU memory is in the report's convention.** The body's "12.3 GB" is the record's 12,290 MiB read as
  megabytes, as the report's table states it. In decimal gigabytes it is 12.9, and in GiB 12.0. It is not in the
  answers, and this round does not bind it.

## Verification

- **The touched module.** `test_november_prize_draft.py` gives 38 passed and 7 skipped, against 36 and 7 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 295 failing ids as round #264. The suite does not run the
  touched module.
- **The 325 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,905 passed: round #264's 3,903 and the 2 new tests.
  - 143 skipped and 3 xfailed, as in round #264.
- **The doc audit**, run alone, lists the same unresolved references as on `6d282cc`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The draft is unchanged.** Its mutants were made in a worktree and run against the draft's own test module,
  without the new tests and then with them.
- **A first try shadowed a helper.** The new tests' record reader was first named `_record`, the name of the
  recorder tests' existing helper, and five of those tests failed. It is now `_report_record`, and the module passes
  in full.
- **Merged since round #232's baseline, and not reviewed:** #574 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700 and #702.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
