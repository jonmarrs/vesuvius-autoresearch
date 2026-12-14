# Design and architecture review — the owner's #619, blend validation from extrema

Date: 2026-12-14. Baseline: `ca3cf0a` (main after round #312's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 23:12 UTC firing on 2026-12-13. The firings from 00:12 to 11:12 on 2026-12-14 are left for
later rounds. Since round #312's baseline, main gained only round #312's own record.

It takes **#619** (2026-11-28), the next merge in order. Before #619, `normalize_blend`, the normalizer that regional
and production inference share, allocated a full-plane finiteness check for the values and for the weights. A
complete blend also allocated a full-plane coverage mask. #619 added `_blend_validation_extent`, which reduces a
dense, nonempty floating-point plane on CPU or CUDA to its minimum and maximum. Both reductions propagate NaN. Any
other tensor is returned whole for a direct check. `normalize_blend` then checks:
- that the values' extrema are finite;
- that the weights' extrema are finite;
- for a complete blend, that the weights' minimum is positive.

A partial blend still divides through a per-pixel coverage mask. #619 measured Torch CPU allocations on a
4096-by-4096 float32 plane. They fell from about 304 MiB to 64 MiB for complete predictions, and from 368 MiB to
144 MiB for shards. It added four tests: exact division on strided planes for each supported dtype, nonfinite values
and weights, nonpositive weights, and empty and complex inputs.

The owner's #623 later moved the helper to `src/vesuvius_autoresearch/core/tensor_validation.py` as
`validation_extent`, and added `all_finite` beside it. It also takes a strided view's extrema with `amin` and `amax`,
which avoids the contiguous copy that `aminmax` can make. The helper is now shared with:
- the loader's strict reads;
- production prediction's logit and probability checks;
- the inference tile checks;
- the active-learning sampler.

Later merges reworked the partial-blend division into blocks. #619's checks are otherwise unchanged in today's
`normalize_blend`. None of this code is registered.

## What changed

One test (six cases) added to `tests/test_volume_inference_contracts.py`, with `tensor_validation` added to its
import. No other file changed, and no owner line changed.

This round made 20 mutants of #619's part of today's code, in `validation_extent` and `normalize_blend`. It ran them
against the 44 test modules that reach the inference helpers, the loader, production prediction or the sampler: 1,808
passed and 28 skipped, with 147 ids deselected that fail on main in this container for want of villa. Eighteen are
killed:
- **each supported dtype dropped**;
- **the empty-tensor and dtype guards dropped**;
- **the minimum or the maximum alone**, on contiguous and strided planes;
- **always checking the whole plane**;
- **not checking the values**, or **not checking the weights**;
- **finite weights by `any`**;
- **positivity with `>=`**, by `any`, or not at all;
- **the weights' extent taken from the values**;
- **a partial blend's mask with `>=`**.

Two survived: dropping the layout guard, and dropping the device guard. Through `all_finite` and `normalize_blend`
they change nothing here. A sparse tensor raises `NotImplementedError` from `aminmax` rather than from `isfinite`, and a
meta tensor raises the same `RuntimeError` either way. But `validation_extent`'s own contract is to return any tensor it
does not reduce, unchanged, for a direct check, and both mutants break it. On a backend without `aminmax`, or a layout
whose reductions differ, the check would then fail in the reduction instead of reaching the direct check.

The new test, **`test_validation_extent_returns_other_tensors_for_a_direct_check`**, gives the helper a sparse, a
meta, an int64, a bool, a complex and an empty tensor. It asserts that each comes back as the same object. With it,
all 20 mutants are killed: the sparse case kills the layout mutant, and the meta case the device mutant.

## Verified, no change needed

- **Extrema see every nonfinite sample.** Both reductions propagate NaN, and an infinity of either sign is the
  minimum or the maximum. The owner's tests put NaN, and each infinity, in the last sample of a strided plane, in the
  values and in the weights, and every case is refused.
- **Positivity from the minimum.** Every weight is positive exactly when the minimum is. `-0.0 > 0` is false, so a
  negative-zero weight counts as uncovered, as the owner's test checks.
- **Other tensors keep the direct check.** Integer, bool, complex, empty and sparse tensors, and tensors on other
  devices, are checked whole, as before #619. A complex plane is divided, not refused.
- **The shared helper's other callers** are covered by their own extrema tests:
  `test_production_tensor_validation_checks_only_extrema` and `test_inference_tile_checks_use_scalar_extrema`.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 44 modules** above give 1,814 passed and 28 skipped with the new cases (1,808 before), with the same 147
  villa-dependent failures as main's full runs.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves the added
    lines unchanged. The test file was not format-clean before this round, and its other lines are left as they were.
  - Mypy is clean over the worktree's 1,185 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 269 modules, includes the changed module. It gives the same 397 failing ids as
  on `ca3cf0a`, with 8,249 passed against main's 8,243 (the six new cases).
- **The 317 test modules outside the suite** give the same 23 failing ids as on `ca3cf0a`, with the same
  3,936 passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 40 failing ids as on
  `ca3cf0a`, with the same 735 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `ca3cf0a`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #620 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009 and #1011 to #1019.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
