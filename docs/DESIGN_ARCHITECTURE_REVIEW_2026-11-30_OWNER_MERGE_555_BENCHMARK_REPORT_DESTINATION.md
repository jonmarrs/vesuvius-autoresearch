# Design and architecture review — the owner's #555, the volume benchmark's report destination

Date: 2026-11-30. Baseline: `01d58e7` (main after the owner's #660).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 04:12 UTC firing on 2026-11-30. Since round #245's merge, the owner merged #660, which reuses
the blend accumulators in complete predictions. It is listed below for a later round.

It takes **#555**, which keeps the volume-read benchmark's optional JSON report out of the array it measures. The
local volume reads guide promised a report outside both the declared source and the selected array. The command
checked the declared root alone, so a group whose level 0 links elsewhere let a report be written into the selected
array. #555 changes `scripts/benchmark_volume_cartographer.py`'s command in two places:
- **Before timing**, it resolves the declared root and selects the array from it, without opening the array, and
  refuses a destination inside either.
- **At publication**, it also checks the root and the array that the measurement recorded. A link retargeted
  between planning and the benchmark's open cannot move the report into the array actually read.

The script is not registered. No defect was found, so it is unchanged.

## What changed

### The destination is tested at both checks (`tests/test_volume_read_benchmark_contracts.py`)

This round made 7 mutants of #555's change, and the module's 84 tests killed 2. Three new test functions, 5 cases,
kill 4 more. The last is equivalent, below.
- **A destination is refused before any timed read.** The benchmark is replaced by a stand-in that fails the test
  if it runs. Each case is refused with its own message:
  - a report in the declared group;
  - a report in the array its level 0 links to;
  - a report without a `.json` suffix.

  #555's linked-level test passes even without the array in the plan, because publication refuses the report
  after timing. This test needs the plan to catch it first. It also kills moving both checks after the timing.
- **An upper-case `.JSON` suffix is a JSON report.** The suffix check ignores case, and the report is published.
- **A report cannot land in a root selected after planning.** The declared root is a link, retargeted before the
  benchmark opens it to another group whose level 0 is the same array. The destination is inside the new group, so
  only the measured root contains it, not the measured array. It is refused, and nothing is written.

No code changed. No defect was found.

### One mutant is equivalent

**Not resolving the declared root before planning** changes nothing. `separate_paths` resolves both paths it
compares, and the array selector resolves its argument.

## Verified, no change needed

- **The guide states what the command does.** Both directories are checked, the linked level 0 among them, and
  publication checks the paths the measurement recorded.
- **Planning opens no array.** The selector reads only whether `.zarray` exists, so the benchmark's timed open is
  still the first open, as the audit entry says.
- **A bad input still fails as the command's own error.** A remote or malformed input raises
  `VolumeCartographerUnavailable`, a `RuntimeError`, which the command catches and reports with exit 1.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_volume_read_benchmark_contracts.py` gives 89 passed, against 84 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,134 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 290 failing ids as round #245's run. It runs the touched
  module, and the 5 new cases pass in it.
- **The 322 test modules outside the suite** give the same 23 failing ids, with 3,785 passed and 3 xfailed, as in
  round #245.
- **The doc audit**, run alone, lists the same unresolved references as on `01d58e7`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`benchmark_volume_cartographer.py` is unchanged.** Its mutants were run in a worktree, against the module's 84
  tests, and then the 5 new cases.
- **The mutants are a sample.** All 7 were run again with the new tests: 6 are killed, and the equivalent one is not.
- **Still not reviewed from the owner's merges since round #182:** #519's `audit_pickle.py`, #557 and #559.
- **Merged since round #232's baseline, and not reviewed:** #560 to #562, #564 to #631, #633, #634, #636, #638, #640,
  #642, #643, #645, #647, #649, #651, #653, #655, #657 and #660.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
