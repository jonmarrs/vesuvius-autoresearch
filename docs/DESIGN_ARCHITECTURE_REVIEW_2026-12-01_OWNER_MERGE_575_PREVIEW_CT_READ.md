# Design and architecture review — the owner's #575, the regional preview's CT read

Date: 2026-12-01. Baseline: `c42d3e6` (main after the owner's #706).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 01:12 UTC firing on 2026-12-01. Since round #266's merge, the owner merged #706, which checks
only the proofreader's applicable label bounds. It is listed below for a later round.

It takes **#575**. A shard reads only its own tiles, but its preview reads one CT slice across the whole region.
So a damaged chunk outside the shard's tiles was found only after outputs had been replaced. #575 reads the preview
slice in both regional commands before the final checks and any publication. The slice is the region's middle: z
plus half the layers, which for an ensemble are the deepest member's. `predict.py` and `ensemble_predict.py` are not
registered, so a defect could be fixed here. None was found.

## What changed

### The preview's slice and its title are tested in both commands (`tests/test_regional_artifact_plan.py`)

This round made 7 mutants of #575's lines, as they stand on `c42d3e6`, in both commands:
- the slice read at the region's start instead of its middle;
- the region's width and height swapped;
- the CT panel titled with the region's start;
- for the ensemble, the slice taken from its last member's layers instead of its deepest member's.

The 395 passing tests of `test_regional_artifact_plan.py`, `test_volume_inference_contracts.py`,
`test_regional_memory_profile.py` and `test_regional_resource_preflight.py` killed 4. #575's own test kills the
start-of-region mutants, as its damaged chunk lies only under the middle slice. Nothing checked the panel's title,
or an ensemble whose last member is not its deepest. One new test function, 2 cases, kills the other 3:
- **The preview reads one slice, at the middle of the deepest member.** The test records every one-slice CT read.
  The region starts at z 1 and is 13 wide by 11 high, so it expects one read, across the whole region:
  - at z 2 for the single model's 2 layers;
  - at z 3 for an ensemble of 4 then 2 layers, where the last member would give z 2.
- **The CT panel is titled with that slice.** The test wraps the preview figure and reads the panel titles before
  the figure is cleared.

The module was not format-clean before, so the new test is appended as a separately formatted block, and the
owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **The read comes before any publication.** The preview is staged with the outputs and published with them, so
  its slice is read before anything is replaced. #575's own test checks that a failing preview read leaves the prior
  outputs byte for byte.
- **The read is one slice.** The new test sees exactly one one-slice read per run, so the preview reads nothing
  else.

## Observations for the owner (not changed)

- **The preview slice stays in memory during export, as #575's audit entry says.** For a large region it is one
  float32 plane, height by width.

## Verification

- **The touched module.** `test_regional_artifact_plan.py` gives 119 passed, against 117 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 297 failing ids as round #266. It runs the touched module,
  and none of that module's ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #266. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `c42d3e6`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Both commands are unchanged.** Their mutants were run in a worktree, against the 395 passing tests of the four
  modules, and then with the 2 new cases. Three cases of those modules fail here without villa.
- **The mutants are a sample.** All 7 were run again with the new test, and all 7 are killed.
- **Merged since round #232's baseline, and not reviewed:** #576 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704 and #706.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
