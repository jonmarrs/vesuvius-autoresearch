# Design and architecture review — the owner's #589, the report of finding 139 (PHerc. 0125's band)

Date: 2026-12-01. Baseline: `9067f81` (main after the owner's #736).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 15:13 UTC firing on 2026-12-01. Since round #280's merge, the owner merged #736, which reduces
proofreader label decodes with bounded slabs. It is listed below for a later round.

It takes **#589**, the report of finding 139: PHerc. 0125's band, declared clockwise, fits `ON_SHEETS`, and Studio
read all 98 selected windings. The merge adds:
- the report, `reports/first_letters_0125_studio_band.md`;
- its two records, `first_letters_0125_studio_band.json` and `first_letters_0125_described.json`;
- an entry in `docs/RESEARCH_STRATEGY.md`;
- `tests/test_first_letters_0125_studio_band_report.py`, which ties the report's numbers to the records.

The report and its records are the owner's dated outputs, and this round does not change them. The test module is
not registered, so tests could be added to it.

## What changed

### The report's remaining numbers, each tied to its record (`tests/test_first_letters_0125_studio_band_report.py`)

The module's 7 tests tie most of the report to its records. This round made 22 mutants of the report itself, each
changing one number or name that no test read, and ran the module against each. All 22 survived. Three new test
functions tie each of them to its record:
- **The fit and the described split.**
  - The 120 windings scored, from the full fit's record.
  - The described table's header counts, 98 and 22.
  - The "moved 6 voxels" row and the median-distance row, from the described record's split by the sign of the
    excess.
- **Orientation, trust, the snap and coverage.**
  - "Kept: 98" and the 98 read both mirrored and upside down.
  - The most inward winding, w078 at 0.0991, found from the windings' own records.
  - The band-centre measure, and the share on the snapped triangles.
  - The trusted share's spread, 0.1622 to 0.9495, from the windings.
  - The three passes' median moves, and the share covered by two or more windings.
  - PHerc. 0813's coverage, from finding 133's described record.
- **The remaining costs.**
  - The five steps of the chain the costs test left out, and the snap, orient and summarise times.
  - The 3.1 minutes per winding and the overlapped read's 0.69 of its steps' time, both derived from the step times.
  - The 300-step fit's GPU peak.
  - The registered costs, about 3 hours, 6 to 10 hours and 9 to 13 hours, which the registration states as
    "about 3 h of fit and 6 to 10 h of read: 9 to 13 h".

With the new tests, all 22 mutants are killed. Every derived number matched its record; nothing in the report was
wrong. The module was format-clean, and stays so.

No code, report or record changed. No defect was found.

## Verified, no change needed

- **The report claims nothing about the direction or the letters.** The module's own tests hold the report to that:
  no verdict in the record, no image linked, and the strategy saying the fit says nothing about the direction.
- **The selection is the fit's positive windings.** The module's test derives the 22 dropped windings from the
  record's windings, and checks them against the described record.

## Observations for the owner (not changed)

- **One number has no record.** "The read started with 145 GB free" is in neither record, so no test can tie it.

## Verification

- **The touched module.** `test_first_letters_0125_studio_band_report.py` gives 10 passed, against 7 before. It is
  among the modules outside the standard suite.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 335 failing ids, as many as round #280. The owner's #736 changed the
  parameters of two failing cases of `test_unrecorded_label_scan_uses_the_in_bounds_chunk_extent`, which still stop
  here on villa's missing proofreader.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,910 passed, 143 skipped and
  3 xfailed. The 3 more passes than round #280's 3,907 are the new tests.
- **The doc audit**, run alone, lists the same unresolved references as on `9067f81`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The report is unchanged.** Its mutants were made in a worktree copy, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #590 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721,
  #723, #726, #728, #730, #732, #734 and #736.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
