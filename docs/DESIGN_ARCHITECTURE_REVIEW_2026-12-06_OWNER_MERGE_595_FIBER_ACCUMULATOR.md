# Design and architecture review — the owner's #595, no fiber plane without a fiber head

Date: 2026-12-06. Baseline: `e07879c` (main after round #287's #884).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 20:12 UTC firing on 2026-12-06. During round #287 the owner merged #882 and #883, which are
listed below for later rounds.

It takes **#595** (2026-11-25), the next merge in order. Before it, both regional predictors allocated a full-region
fiber plane, accumulated into it and normalized it even when the run exported no fiber. #595 made the plane depend on
the fiber head:
- **`scripts/inference/predict.py`** allocates, accumulates and normalizes the fiber plane only when the model
  declares a fiber head.
- **`scripts/inference/ensemble_predict.py`** does the same when every member declares one, including each tile's
  fiber sum.
- **`src/vesuvius_autoresearch/core/regional_resources.py`** and **`docs/VOLUME_INFERENCE.md`** say that preflight
  still budgets three planes, while an ink-only run allocates two.
- **`tests/test_volume_inference_contracts.py`** counts the full-region planes that the predictors' no-fiber tests
  allocate.

Later merges revised the same loops: #634 reuses the ensemble's tile sums, #655 skips the fiber probabilities of an
ink-only run, and #660 normalizes complete blends in place. This round reviews the fiber plane as it stands on
`e07879c`, so its mutants run on their code too, but those merges stay listed for their own rounds. None of this
code is registered.

## What changed

### Only a declared fiber head makes a fiber plane (`tests/test_volume_inference_contracts.py`)

This round made 20 mutants of the fiber plane's allocation, accumulation and normalization in both predictors, and of
the three-plane budget. It ran them against the 432 passing tests of `test_volume_inference_contracts.py`,
`test_regional_resource_preflight.py`, `test_regional_memory_profile.py` and `test_regional_artifact_plan.py`.

19 were killed:
- the plane always or never allocated, in either predictor;
- the ensemble's tile sum always or never allocated;
- the ensemble's fiber made from any member's fiber head instead of every member's;
- the fiber accumulated from the ink, without the blend window, or not at all;
- the ensemble's fiber taken from the last member alone, or not averaged over the members;
- the fiber not normalized, or normalized as a complete region in a shard;
- the budget cut to two planes.

One survived: the single-model predictor's `"fiber" in heads` changed to "any head at all". Its ensemble twin, every
member declaring any head, also survives the 432 tests. The tests' models declare either no heads or all three, so
neither change shows. A model that declares QC or ST heads without a fiber head would then export its placeholder
"fiber", which is its ink logits, as a fiber prediction. That is the mix-up #595's own tests guard against.

No model in `vesuvius_model.py` declares heads without a fiber head today. They declare all three, none, or, for the
TimeSformer, fiber and QC. `task_heads()` accepts any subset, though, and the predictors' comments state the rule as
the fiber head itself.

One new test function, four cases, kills both. **`test_only_a_declared_fiber_head_allocates_and_exports_a_fiber_plane`**
runs both predictors on a model that declares QC and ST heads only, and on one that declares the TimeSformer's fiber
and QC heads. For each run it checks:
- the number of full-region planes allocated: the blend weights alone without a fiber head, and the fiber plane too
  with one;
- the sigmoid calls per tile;
- the heads recorded in the metadata;
- that a fiber prediction, its store and its statistics are exported exactly when a fiber head is declared;
- that an exported fiber prediction is the model's 0.5.

The module was not format-clean, so the new block was formatted on its own and appended. The owner's lines are
unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **The budget is three planes by design.** `plan_regional_accumulators` runs before the models are built, so the
  heads are not known yet. It budgets ink, fiber and blend weights at `width * height * 12` bytes, and records that
  budget in `resource_plan`, as `VOLUME_INFERENCE.md` says. An ink-only run uses two thirds of it.
- **The ensemble's guard is redundant, not wrong.** `if full_fiber is not None and fiber_sum is not None` repeats a
  condition that the tile sum's allocation already ties to the plane. The second half narrows the type for mypy.
- **An ink-only run allocates two planes, as the docs say.** They are the ink plane, which `torch.zeros` makes, and
  the blend weights. #595's no-fiber tests count the second, and pass.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_volume_inference_contracts.py` gives 221 passed, 19 skipped and 2 failed, against
  217 passed before. The 2 failures are its villa coherence tests, as before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,142 files with `--python-executable ./.venv/bin/python`. That is every
    tracked file. Earlier rounds' 1,143 included an ignored local script in the main checkout, and mypy is clean on
    that checkout too.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `e07879c`, with 7,185 tests passed
  against 7,181: the 4 new cases.
- **The 326 test modules outside the suite** give the same 23 failing ids as on `e07879c`, with 3,943 passed, 143
  skipped and 3 xfailed.
- **The doc audit**, run alone, lists the same unresolved references as on `e07879c`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The predictors and the budget are unchanged.** Their mutants were run in a worktree, and the harness restored
  each one.
- **Merged since round #232's baseline, and not reviewed:** #596 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875 and #879 to
  #883.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
