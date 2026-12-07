# Design and architecture review — the owner's #606, releasing single prediction models before blend normalization

Date: 2026-12-07. Baseline: `d05d921` (main after round #299's #921).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 08:12 UTC firing on 2026-12-07, which queued while this session was idle. The firings from
09:12 to 15:12 are left for later rounds. Since round #299's baseline, main gained the owner's #918 to #920 and
#921, round #299's own record. #918 to #920 touch the proofreader's directory walks and ranked inference planning,
not the commands reviewed here, and are left for later rounds.

It takes **#606** (2026-11-26), the next merge in order. The ensemble already released its members before blend
normalization. The single-model regional command and production still held their model, and its parameter storage,
while they normalized. #606 added a release to each:
- **`scripts/inference/predict.py`** deletes `model` after the last tile, before the ink plane is normalized;
- **`scripts/production_predict.py`** passes the model into its `flush` helper as a parameter, instead of closing
  over it, and deletes it after the remainder batch is flushed, before normalization.

It also updated `docs/VOLUME_INFERENCE.md` and the audit, and added two tests:
- **`test_production_releases_model_before_blend_normalization`**, in `tests/test_production_predict.py`. It
  weak-references the model and its parameter storage, and requires both gone when `normalize_blend` is called. It
  also checks the batch sizes, 4 and then 2, and the pixels.
- **`test_regional_predictors_release_models_before_blend_normalization`**, in
  `tests/test_volume_inference_contracts.py`. It does the same for the single and ensemble commands, for a complete
  run and a shard, at both the ink and fiber normalizations, and checks the saved probabilities.

Later merges kept both releases in place:
- **#622** (`b4d576a`, "Reuse the production inference host batch buffer") gave `flush` the reused host batch.
  Production now deletes `model` and `host_batch` together.
- **#624** (`f9e362c`, "Release regional tile buffers after their last use") made the single command delete
  `weight_window` with the model.
- **#660** (`cd5dde0`, "Reuse blend accumulators in complete predictions") added `reuse_values=True` to each
  normalization. Both tests' wrappers now pass keyword arguments through. That is their only change since #606.

None of this code is registered.

## What changed

### A test for production's release when the last batch is full

This round made 10 mutants of #606's releases. It ran them against the 1,052 passing tests of 15 inference modules,
with 6 villa-dependent ids deselected. Each of those fails on main too.

Eight were killed, and #606's two tests alone kill each of them:
- the single command keeping its model, or releasing it after the ink normalization or after both;
- the single command releasing its model only for a complete run, or only for a shard;
- production keeping its model, or releasing it after normalization;
- production's `flush` holding the model as a default argument.

Two survived.
- **Production releasing its model only after a partial batch.** This one is not equivalent. When the tile count is
  a multiple of the batch capacity, the loop flushes the last batch itself and `if coords:` is false. The mutant then
  keeps the model through normalization and the host copy. #606's test always has a remainder: six tiles in batches
  of four.
- **`flush` reading the model from the enclosing scope again**, with its parameter renamed. This one is equivalent.
  `del model` clears the enclosing cell, so nothing holds the model once the last batch is flushed.

The new test, **`test_production_releases_the_model_when_the_last_batch_is_full`**, is appended to
`tests/test_production_predict.py` under a section comment. It runs #606's test's checks with a batch size of 3,
giving batches of 3 and 3, and with the default 16, clamped to one batch of the six tiles. It requires the model and
its storage gone at normalization, the batch sizes, and the pixels.

The new test alone kills the survivor and the other three non-equivalent production mutants. With it, the 15 modules
kill all nine non-equivalent mutants. With #606's two tests deselected, the other modules kill none of the 10. The new
test runs where #606's tests do: in the curated suite, but not in the `portable` profile.

No code changed. No defect was found: today's code releases the model after the `if coords:` block, whether or not
there was a remainder.

## Verified, no change needed

- **Nothing else holds the single command's model.** After loading, it keeps only `heads`, a sorted list of the
  model's task names. The regional test's weak references confirm the release for a complete run and a shard.
- **`flush` holds no reference after it returns.** Its body closes over `window`, `coords`, `device` and `size`, not
  the model, which arrives as a parameter.
- **The release precedes `inference_complete`.** Both commands sample that phase after normalization and the host
  copies, so `docs/VOLUME_INFERENCE.md`'s "Models have been released" holds there.

## Observations for the owner (not changed)

- **The audit's wording.** #606's audit entry says production "releases it after flushing the remainder". The
  release does not depend on there being a remainder, which the new test now pins. The dated entry was left as it is.

## Verification

- **The touched module.** `tests/test_production_predict.py` gives 33 passed against 31, with no failures.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. The touched module is
    format-clean.
  - Mypy is clean over the worktree's 1,153 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `d05d921`, with 7,242 tests passed
  against 7,240.
- **The 332 test modules outside the suite** give the same 23 failing ids as on `d05d921`, with the same 4,069
  passed, 150 skipped and 3 xfailed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `d05d921`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Neither command changed.** Their mutants were run in worktrees, and the harness restored each one.
- **A rerun.** Two harness runs briefly shared one temporary directory. The four mutants of the first run that
  overlapped it, and the new test's own check, were run again on their own. The results above are from those runs.
- **Merged since round #232's baseline, and not reviewed:** #607 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #901, #908 to #911, #913, #915 and #918 to #920.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
