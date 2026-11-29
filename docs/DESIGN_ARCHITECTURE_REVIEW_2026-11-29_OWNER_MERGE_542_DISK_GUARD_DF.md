# Design and architecture review — the owner's #542, the disk guard's stand-in df

Date: 2026-11-29. Baseline: `fe4f082` (main after the owner's #647).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 22:12 UTC firing on 2026-11-29. Since round #239's merge, the owner merged #647, which releases
the host uncertainty mask after capture. It is listed below for a later round.

It takes **#542**, a change to one test. `run_studio_band.sh`'s `room_for_render` refuses a render when the run
directory's disk has less than `FL_MIN_FREE_GB` free, 50 GB by default. Its test had used the real disk, so the
default case passed or failed with the machine; it failed with 37 GB free. #542 puts a stand-in `df` on the path that
prints a set number. The test then checks the default, its edge at 50 and 49, and an explicit limit on any machine.

The script is under `repro/first_letters/`, so this round adds tests only.

## What changed

### The guard is held to what it asks df (`tests/test_first_letters_0813_band.py`)

#542's stand-in prints its number whatever it is asked, so the test no longer saw what the guard asks for. Of this
round's 10 mutants of the guard and its use in `render_one`, #542's test killed 5. These survived:
- asking in megabytes;
- asking for the disk of `/` rather than the run directory;
- asking for the size column rather than the free space;
- keeping the unit;
- passing the render when `df` fails.

One new test function kills all five. Its stand-in records its arguments and prints as the real `df` does: a header,
then the number padded and with its unit (`  60G`).
- The guard asks for `-B1G --output=avail` of `R/work`.
- It reads 60 through the unit, and passes at a limit of 50.
- When `df` fails and prints nothing, the render is refused.

No code changed. No defect was found.

## Verified, no change needed

- **#542's stand-in output is read as the real output is.** The guard keeps the last line's digits, so `60` and
  `  60G` give the same number.
- **The edge is the script's comment.** "Has FL_MIN_FREE_GB free" is `-ge`: 50 free passes the default and 49 does
  not, as #542's cases check.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_first_letters_0813_band.py` gives 11 passed, against 10 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #239's run. It does not run the
  touched module.
- **The 322 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,761 passed: round #239's 3,760 and the new case.
  - 4 xfailed, as in round #239.
- **The doc audit**, run alone, lists the same unresolved references as on `fe4f082`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`run_studio_band.sh` is unchanged.** Its mutants were run in a worktree. The new stand-in `df` lives under
  `tmp_path` and is found first on the test's `PATH`.
- **The mutants are a sample.** All 10 were run again with the new test, and all 10 are killed.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, #543, #545, #547, #549,
  #551, #553, #555, #557 and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #591, #593 to #597, #599 to #631,
  #633, #634, #636, #638, #640, #642, #645 and #647.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
