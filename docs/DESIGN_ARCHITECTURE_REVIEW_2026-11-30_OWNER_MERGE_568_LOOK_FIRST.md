# Design and architecture review — the owner's #568, the look-first page

Date: 2026-11-30. Baseline: `be37e85` (main after the owner's #691).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 18:13 UTC firing on 2026-11-30. Since round #259's merge, the owner merged #691, which maps
contiguous proofreader TIFF snapshots. It is listed below for a later round.

It takes **#568**, finding 138's registered consequence. Each eligible band's page gets its windows in the glyph
network's order, with the first 10 shown first:
- **`repro/first_letters/triage/look_first.py`** ranks every scored window of a band read with `glyph.rank`. It
  crops the first windows from the band page's reading images at their columns, mirrored where the image is. It
  writes `look_first.html`, the crops and `look_first.json` into the page's folder, and nowhere else.
- **`repro/first_letters/triage/run_look_first.sh`** scores one read arm with `glyph.py score`, then writes that
  page. It refuses a read whose page has no reading images yet.

Both are under `repro/first_letters/`, so this round adds tests only. The near-axis mark that #676 later added to
`look_first.py` is left for #676's round.

## What changed

### The command, its record, its page and its run script are tested (`tests/test_look_first.py`)

This round made 27 mutants, 18 of `look_first.py` and 9 of `run_look_first.sh`. The module's 6 tests killed 9.
They check the order, the crops' columns, the files written and the page's counts by calling `build`. Nothing ran
the command, read the record's contents, built a page twice, or ran the script. Seven new test functions, 7 cases,
kill the other 18.
- **The command writes the record it builds.**
  - With `--first 1`, only the first window is cropped, and the record says so.
  - The first entry's rank, winding, x0, columns and glyph score are checked, and the scores of all five, which
    stay in the record and off the page.
  - The command prints the page's path, the count of windows and the count of crops.
- **The command crops the first 10 by default.**
- **A page built again** gives the same record and page, and replaces its crops.
- **The page gives each window's columns in the reading image**, in its figure captions and in every row of its
  table, mirrored for the mirrored winding.
- **The run script on a logging Python stub**, from a copy beside a copy of the band `env.sh`:
  - it scores the arm's maps and renders with the fetched weights at the scan's resolution, then writes the page;
  - PHerc. 0125 runs without a direction, as the script's default allows, and PHerc. 0800 is scored at its own
    8.64 um;
  - a failing score stops it with its exit, before the page;
  - it needs the band page's reading images, and an arm.

No code changed. No defect was found.

## Verified, no change needed

- **The order is the one finding 138 tested.** `look_first.py` ranks with `glyph.rank`, the function round #257
  tested, and drops no scored window.
- **The page orders and does not score.** The page shows ranks and columns, and the glyph scores stay in the
  record, as #568's own test checks.
- **The script's direction default is harmless.** `env.sh` asks for `FL_SENSE` only for PHerc. 0125, and the
  scoring does not use the direction.

## Observations for the owner (not changed)

- **A page built again keeps the crops of a longer first list.** `build` writes its crops into `look_first/`
  without clearing it. A rebuild with a smaller `--first`, or after the order changes, leaves older crops beside the
  new ones. The page and the record name only the new ones, so nothing wrong is shown, but the folder can hold
  crops that no page links to.

## Verification

- **The touched module.** `test_look_first.py` gives 13 passed, against 6 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 295 failing ids as round #259. The suite does not run the
  touched module.
- **The 325 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,903 passed: round #259's 3,896 and the 7 new cases.
  - 143 skipped and 3 xfailed, as in round #259.
- **The doc audit**, run alone, lists the same unresolved references as on `be37e85`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Both files are unchanged.** Their mutants were run in a worktree, against the module's 6 tests, and then the 7
  new ones.
- **The mutants are a sample.** All 27 were run again with the new tests, and all 27 are killed.
- **Merged since round #232's baseline, and not reviewed:** #569 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688 and #691.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
