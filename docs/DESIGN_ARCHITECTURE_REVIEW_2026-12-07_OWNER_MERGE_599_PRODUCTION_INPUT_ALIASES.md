# Design and architecture review — the owner's #599, rechecking the requested inputs before publication

Date: 2026-12-07. Baseline: `6093500` (main after the owner's #900).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 00:12 UTC firing on 2026-12-07. The firings from 01:12 to 05:12 queued while this session was
idle, and are left for later rounds. Since round #291's merge, the owner merged #895 to #900, which are listed below.
The owner also merged the finding 140 stack, #689, #696, #719, #724, #866 and #885, before round #291's own merge.
This session reviewed that stack in a comment on #689 after the merge.

It takes **#599** (2026-11-25), the next merge in order. Three production reruns had published an output after a
requested CT group link, level-0 link or checkpoint link was repointed at an output during staging. The plan checked
only the inputs it had resolved at the start. #599 made the plan recheck the request:
- **`ProductionArtifactPlan.validate`**, in `scripts/production_artifacts.py`, takes the requested CT and checkpoint.
  It refuses when the CT no longer resolves to the planned group, or the group no longer selects the planned array.
  It also adds the checkpoint link's current target to the check that no output collides with an input.
- **`scripts/production_predict.py`** passes both to the check before staging and to the one before installation.
- **`docs/VOLUME_INFERENCE.md`** says that these checks run before and after staging.
- **`tests/test_production_artifact_plan.py`** repoints each of the three links at an output during staging, and
  requires a refusal, the previous output byte for byte, and no staging leftovers.

Later merges moved the calls without changing them: #601 moved the record's preparation, and #613 released the
quantized image before staging. None of this code is registered.

## What changed

### Inputs rechecked before staging, and the group with its array (`tests/test_production_artifact_plan.py`)

This round made 14 mutants of the plan's recheck and of the production command's two calls. It ran them against the
166 passing tests of `test_production_artifact_plan.py`, `test_production_predict.py` and
`test_volume_read_contracts.py`.

11 were killed:
- the CT recheck switched off;
- the group and the array required to differ together instead of either;
- the array's half of the recheck dropped;
- the requested CT compared without resolving it;
- the checkpoint link's target left out of the collision check;
- the plan's first check, when it is created, dropped;
- the check before staging dropped entirely;
- the check before installation called without the CT, without the checkpoint, or not at all;
- the checkpoint link taken from the resolved path the run planned instead of the path requested.

Three survived, and none is equivalent.
- **The group's half of the recheck dropped.** The array's half still catches every group change that changes the
  array. It misses a group retargeted to another group whose level 0 is the same array. #599's description says its
  author probed that case, but no test kept it. The output would then be published while the request named a group
  other than the one the record lists as `source_local_path`.
- **The check before staging called without the CT, or without the checkpoint.** The check before installation still
  refuses and the previous output survives, but only after a full store has been staged beside it.
  `VOLUME_INFERENCE.md` says the checks run before staging as well. #599's tests retarget the links during staging, so
  only the later check saw them.

Two new tests kill all three.
- **`test_production_rechecks_requested_input_links_before_staging`** runs production through a link to each input,
  then reruns it with the link retargeted at an output during inference. For the CT group, the CT level and the
  checkpoint, it requires the refusal, no call to `stage_vc3d_zarr`, the previous output byte for byte, and no
  staging leftovers. Without either argument to the earlier check, the two matching cases fail at the staging
  assertion.
- **`test_a_ct_group_retargeted_to_one_with_the_same_level_0_is_refused`** requests a group whose level 0 links to
  the fixture's array. It reruns with the request retargeted during staging at a second group whose level 0 links to
  the same array, and requires the refusal and the previous output.

A helper beside them sets up each link as #599's test does, without changing that test. The module was format-clean,
and stays so. Formatting touched only the new block, and the owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **The checkpoint link is checked as requested.** The command keeps `args.checkpoint` for the check, not the resolved
  path the run planned, so a link retargeted after planning is seen. The mutant that swaps them fails #599's test.
- **The bytes recorded are the bytes loaded.** A checkpoint link retargeted at a file that is not an output passes the
  check, as #599's description says. The record's digest still describes the captured bytes, which
  `test_metadata_hash_describes_captured_checkpoint_despite_later_replacement` checks.
- **The checks are snapshots, as the docs say.** A link retargeted after the check before installation is not seen.
  `VOLUME_INFERENCE.md` asks for stable source paths and one writer per artifact.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_production_artifact_plan.py` gives 57 passed, against 53 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the worktree's 1,153 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `6093500`, with 7,208 tests passed
  against 7,204: the new cases.
- **The 332 test modules outside the suite** give the same 23 failing ids as on `6093500`, with the same 4,069
  passed, 150 skipped and 3 xfailed.
- **The doc audit**, run alone, lists the same unresolved references as on `6093500`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The production command and the plan are unchanged.** Their mutants were run in a worktree, and the harness
  restored each one.
- **Merged since round #232's baseline, and not reviewed:** #600 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893 and #895 to #900.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
