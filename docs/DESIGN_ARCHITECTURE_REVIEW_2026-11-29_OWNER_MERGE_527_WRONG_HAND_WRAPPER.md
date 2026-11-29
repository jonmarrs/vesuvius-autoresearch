# Design and architecture review — the owner's #527, finding 137's wrapper

Date: 2026-11-29. Baseline: `6cb66af` (main after the owner's #640).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 19:13 UTC firing on 2026-11-29. Since round #236's merge, the owner merged #640, which keeps
the regional uncertainty masks boolean until staging. It is listed below for a later round.

It finishes **#527**, finding 137, with `repro/first_letters/pherc0211_control/run_wrong_hand.sh`. The wrapper runs
the registered chain once, each step only if the one before exited 0:
- **check** the Studio weights and the winner's `inference.py` against their sums;
- **fit** the band with only the direction declared the other way;
- **choose** the windings, then **snap** and **flatten** them;
- **orient** each render, then **render**;
- **planes** and **infer** with the winner's command;
- **compare** the wrong arm with finding 124's right arm.

When the chosen list is empty (amendment 1), it records `unreached` instead. #527's one-line change to
`eligible_band/run_fit.sh`, the `full-otherhand` arm, is already tested by #527. The wrapper is under
`repro/first_letters/`, so this round adds tests only.

## What changed

### The wrapper is run block by block (`tests/test_first_letters_0211_wrong_hand.py`)

No test ran the wrapper, so none of this round's 30 mutants of it was killed. Eleven new test functions, 24 cases,
kill all 30. As round #227 did for finding 136's wrapper, each takes a block or a function from the script's text
and runs it under `bash -u` with stand-in commands:
- **The inputs.** Nothing runs if any is missing: the run directory or the fit already made, finding 123's
  environment, any of finding 121's or 124's four windings, or finding 124's map of the winner's surface. Then the
  list of the right arm's windings is written.
- **A failed step** writes its gate with its exit and stops the run.
- **The check** sums the weights and the winner's `inference.py`, each against its own value.
- **The steps.**
  - `choose` reads the fit's one mesh folder, and stops without it.
  - `flatten` takes each winding, and stops at a failure.
  - `orient` is given each flattened winding.
  - `render` flips or keeps each render as orient decided, and stops on a winding with no decision.
  - `planes` writes each winding's layers in both orders, and stops at a failure.
- **`infer`.**
  - It runs the winner's command from the winner's folder without `PYTHONPATH`, with `--stride 64 --blend hann`.
  - It removes each plane once its map is made.
  - It stops at the first failure, records the GPU peak, and stops the GPU sampler either way.
- **The run.**
  - A fit that reaches nothing records `unreached` and stops after it.
  - A fit that reaches the winner is linked under the read's arm name, read through every step, and compared:
    finding 124's windings, renders and maps as the right arm, against this fit's.

No code changed. No defect was found.

## Verified, no change needed

- **The chain is the registration's**, step for step: check, fit, choose, snap, flatten, orient, render, planes,
  infer, compare. Amendment 1's empty list goes to `unreached` instead of to snap.
- **The sampler is stopped on a failure too.** The loop breaks out of both windings and both planes, and `kill`
  runs after it. Round #225 found that the depth sweep's wrapper does not stop its sampler after a failed step.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_first_letters_0211_wrong_hand.py` gives 59 passed, against 35 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #236's run. It does not run the
  touched module.
- **The 322 test modules outside the suite** give the same 23 failing ids. They ran with the touched module.
  - 3,752 passed: round #236's 3,728 and the 24 new cases.
  - 4 xfailed, as in round #236.
  - No stand-in sampler was left running afterwards.
- **The doc audit**, run alone, lists the same unresolved references as on `6cb66af`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`run_wrong_hand.sh` is unchanged.** Its mutants were run in a worktree. The tests write their stand-ins and
  inputs under `tmp_path`. The stand-in GPU sampler closes its output streams, and is killed in a `finally` if it is
  still running.
- **#527 is now reviewed**, in rounds #235 to #237.
- **The mutants are a sample.** All 30 were run again with the new tests, and all 30 are killed.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, #535, #541, #542, #543,
  #545, #547, #549, #551, #553, #555, #557 and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #591, #593 to #597, #599 to #631,
  #633, #634, #636, #638 and #640.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
