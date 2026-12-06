# Design and architecture review — the owner's #633, the verified November prize submission

Date: 2026-12-06. Baseline: `3295a9c` (main after round #285's #876).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 16:12 UTC firing on 2026-12-06. The owner merged nothing since round #285. #875, merged
during that round, is listed below.

It takes **#633** out of order. The next merges, #594 to #631, change prediction code, and their tests import torch.
This container cannot install the locked torch wheel (see Verification), so they wait for a round that can run them.
#633 is a record, a filed document and their test, which the CI's portable tools can check in full.

#633 recorded the November entry, which the owner submitted on 2026-11-29:
- **`docs/PRIZE_FILING_2026-11_SUBMITTED.md`**, the filed entry. It gives the receipt's time, the deadline, the
  bundle, the two edits from the draft, the PRs left out, and the URL and contribution answers as received.
- **`reports/evidence/november_prize_submission_2026-11-29.json`**, the redacted record. It keeps the receipt times,
  the public answers and their hashes, the draft's hash and commit, the two edits, and the filing-day checks.
- **`README.md`** gained a paragraph pointing to the filed entry.
- **`tests/test_november_prize_submission_record.py`** binds the answers as received to the record and its hashes,
  and the record to the draft plus the two edits it lists.

None of these is registered. The filed entry and the record are the owner's dated records, so this round changes
neither, and only adds tests.

## What changed

### The filed entry's own statements are the record's (`tests/test_november_prize_submission_record.py`)

#633's test binds the answers themselves, but nothing the filed entry says around them. This round made 21 mutants of
#633's statements, as they stand on `3295a9c`, and ran them against the 110 tests of the module and of the four
other modules that read the README, the filed entry or the record, and that run on the portable tools. All 21
survived:
- in the filed entry: the receipt's Pacific day, its UTC day, the deadline's day, a PR in the bundle, a PR left
  out, the quoted words of each edit, the removed paragraph's name, the number of changes, and a scroll in the bundle;
- in the record: a verification time before the receipt, a merge date in the filing-day check, a PR left out, the
  verification flag, the status, the month, the form's title, the emailed copy, and the source commit;
- in the README: the filing day and a PR in the bundle.

Six new test functions kill 20 of them:
- **The receipt and the deadline.** The filed entry's sentence giving the receipt's Pacific date and time, its UTC
  date and time, and the deadline is rebuilt from the record's timestamps. The record's verification time falls
  between the receipt and the deadline, the emailed copy was received, and the README's filing day is the receipt's.
- **The form and the month.** The form's title and the filed entry's heading name the record's month.
- **The PRs and the scrolls.** The filed entry and the README name the record's merged PRs and the scrolls in its
  entry, and the filed entry the PRs the record lists as open at filing.
- **The merge dates.** The record's filing-day check names the merged PRs, with the merge dates the answer gives.
- **The two edits.** The filed entry names the removed paragraph and quotes the reworded licence line as the record
  gives them, and counts two changes.
- **The verification.** The record is `SUBMITTED_VERIFIED` with every prepared field matched, and the filed entry
  says the answers are byte-identical.

The 21st mutant, the record's source commit, survives. A test could check it only against git history, and the CI
checks out a single commit. It was checked by hand (below).

The module was format-clean, and stays so. The new tests use its existing imports, and its lines are unchanged.

No document or code changed. No defect was found.

## Verified, no change needed

- **The source commit holds the hashed draft.** The draft at `b7f02e4`, the record's source commit, has the SHA-256
  the record gives, and it is unchanged since.
- **The answers are the draft with the two edits.** #633's test checks this, and passes on `3295a9c`.
- **No email address is published**, in the record or the filed entry; #633's test checks this too.

## Observations for the owner (not changed)

- **The PRs left out have no record from the filing day.** The 2026-11-24 open-PR record shows villa #2465 and
  #2501 open, five days before the filing. No dated record shows them on 2026-11-29, or shows villa #2711 at all,
  as round #285 noted.

## Verification

This container cannot run the project's own venv. The owner's #771 moved the project to Python 3.11, and rebuilding
the venv with `uv sync --locked` fails: the network proxy refuses `download-r2.pytorch.org`, which serves the locked
torch wheel. So the checks ran on Python 3.11.18 with the CI's portable tools (`requirements/ci-cpu.txt`, installed
as the workflow installs them), and with the locked mypy in a separate venv:
- **The touched module.** `test_november_prize_submission_record.py` gives 13 passed, against 7 before. It is among
  the modules outside the standard suite.
- **The related modules.** With the four other modules the mutants ran against and the seam-trim draft's module,
  128 passed and 7 skipped. The README numbers module was left out: it needs SciPy.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy 2.4.1, the locked version, is clean over the whole repository, 1,143 files. Packages outside the portable
    tools count as missing imports, which the repository's mypy configuration ignores.
- **The portable profile** gives 649 passed and none failed.
- **The standard suite, the modules outside it and the smoke test** were not run: they need torch.
- **The doc audit**, run alone, lists the same unresolved references as on `3295a9c`.

## A note on this round's work

- **The filed entry, the record and the README are unchanged.** Their mutants were made in a worktree copy, and the
  harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #594 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682,
  #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723,
  #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865 and #867 to #875.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
