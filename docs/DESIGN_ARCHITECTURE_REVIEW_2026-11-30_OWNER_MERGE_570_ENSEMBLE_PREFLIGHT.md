# Design and architecture review — the owner's #570, the ensemble's preflight and CT checks

Date: 2026-11-30. Baseline: `3ced6ed` (main after the owner's #695).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 20:12 UTC firing on 2026-11-30. Since round #261's merge, the owner merged #695, which checks
the proofreader's files during directory iteration. It is listed below for a later round.

It takes **#570**. The ensemble now plans its region and outputs as soon as it knows the first member's patch size,
before any model is built. It then checks the planned CT again at each later step:
- **The plan.** It checks the region's geometry, the shard and the output paths, and builds the lazy tile plan, so
  a shard with no tiles is refused before any model is built.
- **Before the reader opens.** The planned CT is checked again.
- **As the reader opens.** The array it opened must be the planned one.
- **The volume's bounds.** They are checked against the deepest member's layers.
- **After inference, and after staging.** The planned CT is checked again each time.

`validate_source_selection` refuses a requested CT that now resolves to another group or another array.
`ensemble_predict.py` and `regional_prediction_artifacts.py` are not registered, so a defect could be fixed here.
None was found.

## What changed

### Each of the ensemble's later checks is tested on its own (`tests/test_regional_resource_preflight.py`)

This round made 11 mutants of #570's lines, as they stand on `3ced6ed`. The 385 passing tests of
`test_regional_artifact_plan.py`, `test_volume_inference_contracts.py`, `test_regional_memory_profile.py` and
`test_regional_resource_preflight.py` killed 5: the early plan, the shard suffix, the width default, the check
before the reader, and the array half of `validate_source_selection`. #570's own test moves the CT link during
inference, so either of the two checks after it refuses the run. Five new test functions, 6 cases, kill the other
6:
- **A region past the volume is refused before inference**, with both models built and neither run:
  - x 12 with width 13 ends past the 24-voxel volume;
  - with members of 3 and 2 layers, z 4 holds the last member's 2 but not the deepest's 3. The bounds are the
    deepest member's.
- **A volume replaced as the reader opens it** is refused, naming the opening, before inference.
- **A CT link moved during inference** is refused after inference, before any output is staged. The prior record
  is kept.
- **A CT link moved while the outputs are staged** is refused before anything is published, and the prior record
  is kept.
- **The plan refuses another group with the same level 0.** Two OME groups link their level 0 to one array. Moving
  the requested link from one group to the other changes the source the plan protects, though the array read would
  be the same.

No code changed. No defect was found.

## Verified, no change needed

- **The plan comes before any model.** `_plan_region` runs on the first member's patch size and layers, and
  `region_tiles` builds the tile plan there, as #570's fixtures check: invalid geometry and an empty shard are
  refused with no model built.
- **The reader opens the planned array by its resolved path.** `FastVesuviusVolume` is given
  `artifacts.source_array`, and its `vol.path` is the array it resolved, so a swap at the opening is seen.

## Observations for the owner (not changed)

- **The checks are snapshots, as #570's audit entry says.** A CT moved between the last check and publication is
  not caught.

## Verification

- **The touched module.** `test_regional_resource_preflight.py` gives 28 passed, against 22 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 295 failing ids as round #261. It runs the touched module,
  and none of that module's ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,903 passed, 143 skipped and
  3 xfailed, as in round #261. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `3ced6ed`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Both files are unchanged.** Their mutants were run in a worktree, against the 385 passing tests of the four
  modules, and then the 6 new cases. Three cases of those modules fail here without villa.
- **The mutants are a sample.** All 11 were run again with the new tests, and all 11 are killed.
- **The tile plan's place is not mutated.** Moving `region_tiles` after model setup is not a single replacement;
  #570's own fixture covers an empty shard refused before any member is built.
- **Merged since round #232's baseline, and not reviewed:** #571 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693 and #695.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
