# Design and architecture review — the owner's #571, a single prediction's CT checks

Date: 2026-11-30. Baseline: `6e02d0f` (main after the owner's #698).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 21:12 UTC firing on 2026-11-30. Since round #262's merge, the owner merged #698, which stops
sorting the proofreader's edited-label preflight inventory. It is listed below for a later round.

It takes **#571**, the single prediction's counterpart of #570. `predict.py` now checks the planned CT at each step
from planning to publication:
- **Automatic depth.** When no z is given, the run opens the CT to choose one. It binds both the resolved group and
  its array, and refuses a plan that names another.
- **As the reader opens.** The array it opened must be the planned one.
- **Before model setup.** The planned CT is checked again.
- **After inference, and after staging.** The planned CT is checked again each time.

`predict.py` is not registered, so a defect could be fixed here. None was found.

## What changed

### Each of the single prediction's later CT checks is tested on its own (`tests/test_regional_resource_preflight.py`)

This round made 7 mutants of #571's lines, as they stand on `6e02d0f`. The 391 passing tests of
`test_regional_artifact_plan.py`, `test_volume_inference_contracts.py`, `test_regional_memory_profile.py` and
`test_regional_resource_preflight.py` killed 4: the binding of automatic depth's group and array, its check, the
reader's own check, and the check before model setup. Three new test functions, 4 cases, kill the other 3:
- **Automatic depth accepts a CT named by a relative path or a link.** The choice is compared with the plan's
  resolved CT, so another name for the same volume is the same choice. With no depth band, a 6-slice volume and
  2 layers start at z 2, and the record says so.
- **A CT link moved during inference** is refused after inference, before any output is staged, and the prior
  record is kept.
- **A CT link moved while the outputs are staged** is refused before anything is published, and the prior record is
  kept.

The last two reuse round #262's helper, which points the run at an OME group whose level 0 links to the volume.

No code changed. No defect was found.

## Verified, no change needed

- **Automatic depth reuses its reader.** The reader opened to choose z is the one inference reads, and its path is
  checked against the planned array before it is used, as #571's own tests check with the link moved after it
  opens.
- **Two groups with the same array are told apart.** #571's own test moves the requested link between two groups
  that share an array during automatic depth, and the run is refused before model setup. Round #262 tested the
  same rule in `validate_source_selection`.

## Observations for the owner (not changed)

- **The checks are snapshots, as #571's audit entry says.** A CT moved between the last check and publication is
  not caught.

## Verification

- **The touched module.** `test_regional_resource_preflight.py` gives 32 passed, against 28 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 295 failing ids as round #262. It runs the touched module,
  and none of that module's ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,903 passed, 143 skipped and
  3 xfailed, as in round #262. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `6e02d0f`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`predict.py` is unchanged.** Its mutants were run in a worktree, against the 391 passing tests of the four
  modules, and then the 4 new cases. Three cases of those modules fail here without villa.
- **The mutants are a sample.** All 7 were run again with the new tests, and all 7 are killed.
- **Merged since round #232's baseline, and not reviewed:** #572 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695 and #698.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
