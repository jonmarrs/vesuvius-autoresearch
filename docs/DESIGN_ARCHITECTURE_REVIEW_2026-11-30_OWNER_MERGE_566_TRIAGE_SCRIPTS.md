# Design and architecture review — the owner's #566, the triage's fetch and run scripts

Date: 2026-11-30. Baseline: `a0621a2` (main after round #257's merge).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 16:13 UTC firing on 2026-11-30. Since round #257's baseline, the owner merged #685, which
compares approved CT crops one storage chunk at a time. It is listed below for a later round.

It takes the last two parts of **#566**:
- **`repro/first_letters/triage/fetch_glyph.sh`** fetches the PHerc. 306B team's glyph weights from their
  repository at the commit `glyph.py` names, and checks them against `glyph.py`'s sha256.
- **`repro/first_letters/pherc0211_control/run_band_triage.sh`** runs finding 138 once, under
  `run_after_controls.sh`, as its registration's procedure lists it. Its steps are check, select, densify, read,
  glyph, place and verdict, each only if the one before exited 0.

Both scripts are under `repro/first_letters/`, so this round adds tests only.

## What changed

### Both scripts are run on stubs (`tests/test_first_letters_0211_band_triage.py`)

No test ran either script. This round made 27 mutants of them, 8 of the fetch and 19 of the run, and the module's
40 tests killed none. Eight new test functions, 18 cases, kill 25. The other 2 are equivalent, as described under
"Verified, no change needed".

**The fetch** runs with `curl` as a logging stub first on `PATH`. Where a test needs the check to pass, `sha256sum`
is a stub as well.
- **The file and the hash are `glyph.py`'s.** The URL is built from `glyph.py`'s repository, commit and weights
  path, and the checked line is `glyph.py`'s sha256 against the fetched file. The download is renamed from its
  `.part` file, and nothing else is left behind.
- **A failed download is never checked or kept.** When `curl` fails, the script stops with its exit, and there is
  no `gA.pt`.
- **Weights on disk are not fetched again**, and the real `sha256sum` refuses a file that does not match. The file
  is kept unchanged.
- **The fetch needs a destination**, and says so.

**The run** is a copy of `run_band_triage.sh`, beside copies of both `env.sh` files. The Python, `run_studio_band.sh`
and `fetch_glyph.sh` are logging stubs.
- **The seven steps run once, in order, with the registered arguments.** The checks cover:
  - the weights' folder;
  - the selection from finding 119's quality record;
  - each selected winding subdivided twice into arm fulldense;
  - the read with `FL_OVERLAP=1` on the selected list;
  - the glyph score at 9.362 um with the fetched weights;
  - the place against the winner's mesh, maps, render and Studio mask;
  - the verdict.

  Every gate records exit 0, and the verdict's log is printed at the end.
- **The first failing step stops the run with its exit.** A failing glyph score stops it with 3, and a failing
  densify of the first winding with 1. Each step before it has a gate of 0, and none after it has a gate.
- **It runs once, and never over an arm already read.** An existing triage folder, or any of the five fulldense
  work folders, stops it with exit 2 before any step runs.
- **The check comes first.** A missing quality record, a missing fit, or any of finding 133's three choices unset
  or different stops the check with 1. Nothing is fetched or selected.

The helpers run both scripts from the test's temporary directory. A mutant that defaulted the fetch's destination
to `.` would otherwise have written the weights into the checkout.

No code changed. No defect was found.

## Verified, no change needed

- **The densify factor is the check's.** The check requires `FL_DENSIFY=2`, so a hard-coded `--factor 2` gives
  the same run, and that mutant is equivalent.
- **The glyph score's resolution is PHerc. 0211's.** `env.sh` sets 9.362 um for this scroll's scan, so a
  hard-coded `--um 9.362` is equivalent too.
- **The steps are the registration's.** Its procedure lists check, select, densify and read, glyph, place and
  verdict, each run only if the one before exited 0, as the script does.

## Observations for the owner (not changed)

- **A download that fails the hash is kept as `gA.pt`.** The fetch renames the `.part` file before it checks it.
  So when a download is corrupt, the check fails, and every later run finds `gA.pt` on disk, skips the download and
  fails the check again, until someone deletes the file. This is safe, because the run stops each time and
  `glyph.load_model` checks the hash again. Checking the `.part` file before the rename would let a rerun fetch it
  again. The script is registered, so this is for the owner.

## Verification

- **The touched module.** `test_first_letters_0211_band_triage.py` gives 58 passed, against 40 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 295 failing ids as round #257. The suite does not run the
  touched module.
- **The 322 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,837 passed: round #257's 3,819 and the 18 new cases.
  - 3 xfailed, as in round #257.
- **The doc audit**, run alone, lists the same unresolved references as on `a0621a2`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Both scripts are unchanged.** Their mutants were run in a worktree, against the module's 40 tests, and then
  the 18 new cases.
- **The mutants are a sample.** All 27 were run again with the new tests: 25 are killed, and the 2 survivors are
  equivalent.
- **#566's code is now reviewed in full**, over rounds #255 to #258.
- **Merged since round #232's baseline, and not reviewed:** #567 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #660, #663, #667, #669, #671, #673, #675, #678, #680, #682, #684 and
  #685.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
