# Design and architecture review — the owner's #574, the villa-only submission draft

Date: 2026-12-01. Baseline: `27f2b7f` (main after the owner's #704).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 00:13 UTC firing on 2026-12-01. Since round #265's merge, the owner merged #704, which aligns
regular proofreader label scans with storage chunks. It is listed below for a later round.

It takes **#574**, which added `docs/PRIZE_FILING_2026-11_SUBMIT_DRAFT.md`, a narrower draft of the November entry:
- **The bundle.** Villa #2463 and #2258 only, "not a First Letters submission".
- **The fields.** A URL field and the four parts of the contribution answer.
- **Review notes.** The merge days and UTC stamps, and what the owner supplies.

The entry filed on 2026-11-29 is the main draft's fuller one, with the First Letters route. #574's draft is the
owner's document, so this round adds tests only.

## What changed

### The villa-only draft is held to the records (`tests/test_november_prize_draft.py`)

No test read #574's draft, so any of its figures could change unseen. This round made 11 mutants of it in a
worktree, and the existing tests killed none. Two new test functions, 2 cases, kill all 11:
- **Villa #2258's seeding figures are its record's,** as the main draft's are:
  - the three masks' seed counts at the fractional spacing (1,589 → 1,590, 11,213 → 11,175 and 1,154 → 1,151) and
    the worst change, 0.34%;
  - the Scrolls they come from (1, 3 and 5);
  - the spacing, 52.7333 voxels, and the Scroll 1 mask's first three planes (z0, z52, z104, then z0, z52, z105);
  - the default 64-voxel seeding, identical before and after.
- **Its URLs and merge times are the records'.**
  - The URL field is the filed entry's two merges.
  - Each merge's Pacific day is its UTC stamp's.
  - Each stamp is the one the main draft gives. For #2463 it is also the open-PR record's.

No code or document changed. No defect was found: every figure the new tests check matches its record.

## Verified, no change needed

- **The two drafts agree.** The seeding figures, the merge days and the stamps are the same in both drafts. The main
  draft's own tests bind its seeding figures to the record and #2463's stamp to the open-PR record.
- **The URL field is the filed one.** The submission record lists villa #2258 and #2463, the two URLs in #574's
  field.

## Observations for the owner (not changed)

- **#574's draft does not say it was superseded.** It still opens "Draft only. Not submitted." and calls the entry
  "not a First Letters submission". The entry filed on 2026-11-29 was the main draft's, with the First Letters route,
  as `docs/PRIZE_FILING_2026-11_SUBMITTED.md` records. A line at its top pointing there would keep a later reader
  from taking it for the filing.
- **Two of its figures have no record here.**
  - The regression suite going from 3 of 20 passing to 20 of 20 comes from villa #2258's PR.
  - #2258's merge stamp is stated only in the two drafts.

  The new tests hold the stamp to the main draft. They cannot hold the 3 of 20.

## Verification

- **The touched module.** `test_november_prize_draft.py` gives 40 passed and 7 skipped, against 38 and 7 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 297 failing ids: round #265's 295, and 2 cases of the owner's new
  `test_unrecorded_label_scan_keeps_bounded_reads_within_chunks` from #704. They run the proofreader launcher,
  which stops here on villa's missing proofreader. The suite does not run the touched module.
- **The 325 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,907 passed: round #265's 3,905 and the 2 new tests.
  - 143 skipped and 3 xfailed, as in round #265.
- **The doc audit**, run alone, lists the same unresolved references as on `27f2b7f`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **#574's draft is unchanged.** Its mutants were made in a worktree and run against the draft tests' module,
  without the new tests and then with them. No other test reads it.
- **Merged since round #232's baseline, and not reviewed:** #575 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702 and #704.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
