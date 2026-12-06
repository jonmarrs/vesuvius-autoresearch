# Design and architecture review — the owner's #593, recording villa #2711 as posted

Date: 2026-12-06. Baseline: `8ad7bc3` (main after the owner's #874).
Reviewer: Claude (Anthropic), at the owner's request.

This round began with the 19:12 UTC firing on 2026-12-01, on `62339ef` (main after the owner's #744). The session's
worker then stopped until 2026-12-06, and the owner merged #745 to #874 meanwhile. The round was finished on
`8ad7bc3`. Neither draft, nor either draft's test module, changed between the two commits, so the mutant runs made
on `62339ef` stand. The checks below were rerun on `8ad7bc3`. The merges since #744 are listed below for later
rounds.

It takes **#593**, a change to two documents. It records that the fiber generator's seam trim was posted on
2026-11-25 as villa #2711:
- **`docs/VILLA_DRAFT_afv_generator_seam_trim.md`** changed its header from "NOT POSTED" to "POSTED 2026-11-25 as
  villa #2711". It says what was posted: the trim alone, without finding 108's change, and with finding 109's
  Scroll 1 and 5 figures.
- **`docs/PRIZE_FILING_2026-11_DRAFT.md`** gained an open entry for villa #2711. Its seam-trim item now says the trim
  was posted, on the owner's decision.

Later merges revised both entries after villa's review of #2711. This round reviews what #593 added as it stands on
`62339ef`, and on `8ad7bc3`, which has the same two drafts. Neither document is registered. The prize draft is the
owner's filed draft, so this round changes neither document, and only adds a test.

## What changed

### The two drafts record the same posting (`tests/test_villa_draft_afv_generator_seam_trim.py`)

This round made 9 mutants of #593's statements, as they stand on `62339ef`. It ran them against the 51 passing tests
of the villa draft's test module and the prize draft's. That left out the prize submission record's test, whose hash
of the whole prize draft fails on any change to it, as a changed file rather than as a disagreement. One mutant was
killed: the villa draft's posting date, which its own test reads. Eight survived:
- in the prize draft: the posting date, in either of its two places, the PR number, the link's PR, and the finding
  whose figures were posted;
- in the villa draft: the link's PR, the finding whose figures were posted, and the finding whose change was left
  out.

One new test function kills all 9. It reads the villa draft's header for the posting's date and PR, and requires
its link to open that PR. It finds the confirmation finding and the cross-block finding by the reports each draft
links them to, and requires the two drafts to agree on both. It then requires:
- the villa draft's account of what was posted to name those two findings;
- the prize draft's open entry to give the same date, and to link the same PR;
- the prize draft's seam-trim item to state the same date, PR and findings.

No record holds villa #2711 itself. The open-PR evidence, `reports/evidence/villa_open_prs_2026-11-24.json`, was taken
the day before the posting. So the test ties the two drafts to each other, and each finding to its report, rather
than to a record of the PR.

The module was format-clean, and stays so. The test uses the module's existing imports, so the owner's lines are
unchanged.

No document or code changed. No defect was found.

## Verified, no change needed

- **Each finding is the report the drafts link.** Finding 109 is `afv_generator_seam_confirmation.md` and finding
  108 is `afv_generator_cross_block_duplicates.md`, in both drafts.
- **The prize draft's later entries stand on #593's.** The open entry's heading still begins "Open, posted
  2026-11-25", and the seam-trim item still says "Posted 2026-11-25 as villa #2711".

## Observations for the owner (not changed)

- **The posting has no dated record.** The prize draft's other open and merged villa PRs are checked against dated
  records of `gh` output. A record of villa #2711, like the 2026-11-24 one, would let its date and state be checked
  against GitHub's own.

## Verification

The owner's #771 moved the project to Python 3.11.5 or later. This container's venv was still Python 3.10, where the
modules that import `datetime.UTC` fail to load. Rebuilding it with `uv sync --locked` failed: the network proxy
refused `download-r2.pytorch.org`, which serves the locked torch wheel. So the checks ran in two ways:
- **On Python 3.11.18**, with the CI's portable tools (`requirements/ci-cpu.txt`, installed as the workflow
  installs them):
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - `test_villa_draft_afv_generator_seam_trim.py` gives 12 passed, against 11 before. It is among the modules
    outside the standard suite, and needs no more than these tools.
  - The portable profile gives 649 passed and none failed.
- **On the old Python 3.10 venv**, before it was replaced, on the same merged commit:
  - Mypy is clean over the whole repository, 1,143 files. Its configuration checks against Python 3.11.
  - The smoke test gives 8 passed, 3 skipped and none failed.
- **The standard suite and the modules outside it** were not run on Python 3.11, since torch could not be
  installed. They were run on Python 3.10 twice:
  - On `62339ef`, before #771, with this round's test: the suite gave 355 failing ids, round #284's 351 and 4 cases
    of #744's new preflight test, which stops on villa's missing proofreader. The 325 outside modules gave the same
    23 failing ids as round #284, with 3,911 passed, one more than before.
  - On the merged commit, the suite gave 520 failing ids and the 326 outside modules 65. Of their tracebacks, 52
    stop on importing `datetime.UTC`, which Python 3.10 lacks. The run is on a Python the project no longer
    supports, so it was not classified further.
- **The doc audit**, run alone, lists the same unresolved references as on `8ad7bc3`.

## A note on this round's work

- **Both drafts are unchanged.** Their mutants were made in a worktree copy, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #594 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721,
  #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865 and #867 to
  #874.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
