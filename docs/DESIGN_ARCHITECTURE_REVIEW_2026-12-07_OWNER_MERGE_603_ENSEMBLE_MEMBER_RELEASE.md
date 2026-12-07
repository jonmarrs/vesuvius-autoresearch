# Design and architecture review — the owner's #603, releasing ensemble members before blend normalization

Date: 2026-12-07. Baseline: `fc913b5` (main after round #296's #914).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 05:12 UTC firing on 2026-12-07, which queued while this session was idle. The firings from
06:12 to 11:12 are left for later rounds. Since round #296's baseline, main gained only #914, round #296's own record.

It takes **#603** (2026-11-26), the next merge in order. The regional ensemble command still held every member, and
its parameters, during blend normalization, after the last tile had been predicted. #603 added one statement to
`scripts/inference/ensemble_predict.py`, after the tiling loop: `del models, model`. It drops the list of members and
the loop's reference to the final one. It also changed `docs/VOLUME_INFERENCE.md` in three places:
- **The cap's paragraph.** Members reside together during tiled prediction and are released before blend
  normalization and export.
- **The `inference_complete` row.** The ensemble command has released its members by then.
- **The open work.** Profiles decide whether to load ensemble members sequentially.

It added a test to `tests/test_volume_inference_contracts.py`, for a complete run and a shard. The test takes weak
references to both members and their parameters, requires all of them gone at each normalization, and compares every
saved ink and fiber probability.

Later merges kept the release in place:
- `f9e362c` ("Release regional tile buffers after their last use") added the tile window to the same `del`.
- `cd5dde0` made both normalizations divide in place.
- The test is now `test_regional_predictors_release_models_before_blend_normalization`. It covers the single-model
  command too, and follows each member's parameter storage, not the parameter object.

None of this code is registered.

## What changed

### Nothing beyond this record

This round made 7 mutants of today's release. It ran them against the 556 passing tests of the six modules that run
the ensemble command: `test_volume_inference_contracts.py`, `test_regional_memory_profile.py`,
`test_regional_artifact_plan.py`, `test_regional_resource_preflight.py`, `test_ranked_inference_planning.py` and
`test_submission_contracts.py`.

All 7 were killed, and #603's test alone kills each of them:
- the release dropped;
- only the list released, which leaves the final member held by the loop's name;
- only the loop's name released, which leaves the list holding every member;
- the release moved between the ink and fiber normalizations;
- the release moved after the `inference_complete` sample;
- the release made only for a complete run, or only for a shard.

With #603's test deselected, the two moved releases are still killed, by
`test_regional_releases_tile_buffers_before_next_read_and_blend`. That test, from `f9e362c`, checks the tile window,
which the same `del` releases, and not the members. The other five then survive. So #603's test is the only guard on
the members. It is in the curated standard suite.

No test was added, because no mutant survived.

No code changed. No defect was found.

## Verified, no change needed

- **No other name holds a member.** After construction, the members are reached only through the list of tuples, the
  construction loop's `model` and the tiling loop's `model`. Both loops bind the same name, so one `del` covers both,
  and the name is bound even if a shard had no tiles. `member_heads` keeps the heads' names, not the modules, and
  `configs` keeps the saved configurations.
- **The memory table is still true.** `models_loaded` is sampled after the last member is built and moved, with all
  of them resident. `inference_complete` is sampled after both normalizations and the shard weights' host copy. The
  killed mutants pin the release before both normalizations, so the members are gone by that sample too.
- **The test follows storage.** Since its later change, the test takes weak references to each member's parameter
  storage, not to the `Parameter` object. Another tensor that shares that storage would keep it alive, and the test
  would see it.

## Observations for the owner (not changed)

- **CI does not run the guard.** The `portable` workflow runs `run_validation_tests.py --profile portable`, a 20-module
  CPU subset. `test_volume_inference_contracts.py` is not in it, and neither is `test_production_predict.py`, which
  holds round #296's test. Both run only in the curated suite. This looks like the profile's intended scope, so it was
  left as it is.
- **The test runs with `--disable_tta`.** Each member then runs once per tile. With test-time augmentation, the
  default, `multitask_probabilities` runs each member four times on flipped views. It keeps no reference to the
  model, and the release does not depend on the option, so this was left as it is.

## Verification

- **The ensemble modules.** No test module changed. The six modules above give 556 passed and 19 skipped. They also give
  3 failures, each villa-dependent and the same on `fc913b5`.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,153 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `fc913b5`, with the same 7,231 tests
  passed.
- **The 332 test modules outside the suite** give the same 23 failing ids as on `fc913b5`, with the same 4,069
  passed, 150 skipped and 3 xfailed.
- **The baseline.** `fc913b5` has the same tree as round #296's branch, because #914 merged with nothing else on main.
  Its runs on that branch are the baseline here.
- **The doc audit**, run alone, lists the same unresolved references as on `fc913b5`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The ensemble command is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #604 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #901, #908 to #911 and #913.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
