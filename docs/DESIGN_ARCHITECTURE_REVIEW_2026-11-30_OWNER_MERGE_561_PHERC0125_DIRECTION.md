# Design and architecture review — the owner's #561, finding 139's declared direction for PHerc. 0125

Date: 2026-11-30. Baseline: `c9e53dc` (main after the owner's #671).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 09:12 UTC firing on 2026-11-30. Since round #250's merge, the owner merged #671, which binds
ensemble checkpoint digests to the loaded weights. It is listed below for a later round.

It takes **#561**, which registers finding 139: a band read of PHerc. 0125, by the band scripts and Studio. PHerc.
0125's winding direction is not published; the open-data catalog leaves its z direction null. So the band scripts'
`env.sh` gives it no default and stops unless `FL_SENSE` is set. The registration declares `FL_SENSE=CW`, villa's own
default, and says so as a declaration, not a measurement. #561 adds the registration and
`tests/test_first_letters_0125_band.py`, which checks:
- the scroll needs a declared direction;
- declared clockwise, it gets its scan's 9.362 µm voxels, its volume and axis stamp, and the middle 1,500 slices of
  its tracked range;
- the registration's command, its tools, its disk estimate and its terms.

`env.sh` is under `repro/first_letters/` and the registration is a dated record, so this round adds tests only.

## What changed

### An empty direction is tested as no direction (`tests/test_first_letters_0125_band.py`)

This round made 9 mutants of `env.sh` where it serves PHerc. 0125, and the 128 tests of the band modules that pass
here killed 8. One new test function, 1 case, kills the last:
- **An empty `FL_SENSE` is refused as an unset one is.** `${FL_SENSE:?...}` treats empty as unset, so setting the
  variable to nothing declares no direction. The script stops with the same message and prints nothing. This kills
  `${FL_SENSE?...}`, which refuses only an unset variable.

No code changed. No defect was found.

## Verified, no change needed

- **The registration's command is what the test checks.** It runs `FL_SCROLL=PHerc0125 FL_SENSE=CW
  FL_Z_BEGIN=10250 FL_Z_END=11750 FL_OVERLAP=1` through the controls wrapper, and those values give the band the test
  asserts.
- **The band is inside the scroll's axis.** z 10250 to 11750 lies within the published axis, z 2140 to 20354, and is
  the middle of the tracked range, z 4500 to 17500.

## Observations for the owner (not changed)

- **A declared direction is not checked to be `CW` or `ACW`.** `env.sh` accepts any non-empty `FL_SENSE` for PHerc.
  0125; `cw` and `clockwise` both pass. `setup/make_dataset.sh` writes the value into the dataset's
  `spiral_outward_sense` as given. Of the band scripts, only `run_sense.sh` limits it to `CW` or `ACW`, and
  `run_fit.sh`'s flip refuses anything else. Finding 139's registered command sets `CW` exactly, so its read is not
  affected. A later declaration made by hand could be. What villa does with another spelling was not checked here,
  as this container has no villa checkout. The scripts are registered, so this is noted rather than changed.

## Verification

- **The touched module.** `test_first_letters_0125_band.py` gives 6 passed and 1 skipped, against 5 and 1 before.
  The skip needs the villa submodule.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #250's run. It does not run the
  touched module.
- **The 322 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,795 passed: round #250's 3,794 and the new case.
  - 3 xfailed, as in round #250.
- **The doc audit**, run alone, lists the same unresolved references as on `c9e53dc`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`env.sh` is unchanged.** Its mutants were run in a worktree, against the 128 tests that pass here of the five
  band modules, `test_first_letters_0125_band.py`, `test_first_letters_0358_band.py`, `test_first_letters_0800_band.py`,
  `test_first_letters_0813_band.py` and `test_first_letters_eligible_band.py`, and then the new one.
- **The mutants are a sample.** All 9 were run again with the new test, and all 9 are killed.
- **Merged since round #232's baseline, and not reviewed:** #562, #564 to #631, #633, #634, #636, #638, #640, #642,
  #643, #645, #647, #649, #651, #653, #655, #657, #660, #663, #667, #669 and #671.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
