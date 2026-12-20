# Design and architecture review — the owner's #623, shared finiteness checks from extrema

Date: 2026-12-14, checked on 2026-12-20. Baseline: `e9e2d20` (main after the owner's #1113).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 03:12 UTC firing on 2026-12-14. The firings from 04:12 onward are left for later rounds.
Since round #316's baseline, main gained round #316's own record and 86 of the owner's merges: #1025, #1027 to
#1099, #1101 to #1103 and #1105 to #1113. None of them changes the code or the six test modules below. The
mutants were run on `292f74a`, and the checks under Verification on `e9e2d20`.

It takes **#623** (2026-11-29), the next merge in order. #619 and #621 had checked blends, volume tiles and view
logits for NaN and infinity through their extrema, a two-element tensor, instead of a full-size boolean mask. That
helper was private to `src/vesuvius_autoresearch/core/inference.py`. #623 moved it to a new module,
`src/vesuvius_autoresearch/core/tensor_validation.py`, as `validation_extent`, and added `all_finite`, which
returns whether a tensor's extent is finite. Three more checks now use `all_finite`:
- production prediction's check of each batch's ink logits, before the sigmoid;
- its check of the probabilities, after any resize;
- the strict loader's check of a normalized model input, in `FastVesuviusVolume.normalize`.

#623 added a production test that records the size of every tensor `torch.isfinite` sees, with and without a logit
resize, and requires none larger than two elements. It added a second test in which the resize returns NaN.

Later merges kept the helpers. #636 uses `validation_extent` to score uncertainty in
`scripts/active_learning_sampler.py`, and production now drops the logits before checking the probabilities. The
module and the three checks are as #623 left them. None of this code is registered.

## What changed

Two tests (four cases) added to `tests/test_production_predict.py`, and two tests (four cases) added to
`tests/test_volume_read_contracts.py`. No other file changed, and no owner line changed.

This round made 15 mutants of #623's part of today's code: the new module and the three checks that call it. It ran
them against the six test modules that name these files: 471 passed and 19 skipped, with 3 ids deselected that fail
on main in this container for want of villa. Twelve are killed. Nine fail a test of the values or of the sizes
the checks see:
- in `all_finite`, **any finite extremum** instead of both, and **the direct check** of the whole tensor;
- in `validation_extent`, **no guard for an empty tensor**, **the minimum twice** for a view, and **the minimum
  alone** for a contiguous tensor;
- **no logit check** and **no probability check** in production;
- **no check** in strict normalization, and **the check before the float conversion**.

The other three were killed only by `test_production_weights_owned_probabilities_without_losing_precision`. That
test tells the two production checks apart by the rank of the tensor `all_finite` receives, so any mutant that
passes a slice fails it, whatever the values. Run without it, they survive:
- **Only the first tile's logits checked.** A tile later in the batch with a +inf or -inf logit passes the sigmoid
  as a probability of 1 or 0 and is blended into the export.
- **Only the first row of each tile's logits checked**, with the same effect for a bad value in a later row.
- **Only the first tile's probabilities checked.** A resize that produced NaN in a later tile would be blended in.

Three more survived:
- **The extrema on CPU tensors only.** A CUDA tensor would be checked whole: the same answer, with a full-size
  mask. This container has no GPU, so neither path can be run on CUDA here.
- **The check in permissive normalization too.** The class docstring says permissive mode keeps the legacy
  fallbacks, and the check is written for strict reads only. This mutant refuses non-finite values in both modes,
  and no test reads a permissive volume through `normalize`.
- **No check of a NumPy patch.** `normalize` takes a tensor or an array. The one existing test passes a tensor, so
  an array with NaN or infinity would pass strict normalization unchecked.

The new tests:
- **`test_production_checks_every_logit_in_the_batch`** puts one +inf, -inf or NaN logit in the last row of the
  last tile of each batch and requires the logit error. It kills both logit mutants above.
- **`test_production_checks_every_probability_in_the_batch`** makes the resize return one NaN in the last tile and
  requires the probability error. It kills the probability mutant.
- **`test_strict_normalization_refuses_a_nonfinite_numpy_patch`** passes an array with NaN, infinity, or a value
  too large for float32, and requires the strict error. It kills the NumPy mutant.
- **`test_permissive_normalization_leaves_nonfinite_values_to_the_caller`** reads the same values through a
  permissive volume and requires them back as float32. It kills the permissive mutant.

With them, 14 of the 15 mutants are killed, and the three production mutants are killed without the rank test too.
The survivor is the CUDA one, which changes only temporary memory.

## Verified, no change needed

- **Two extrema find every non-finite value.** `aminmax`, `amin` and `amax` all propagate NaN, and +inf or -inf
  becomes the maximum or minimum. `all_finite` needs both to be finite, so one bad element in any position fails it.
- **Other tensors are checked whole.** Sparse, integer, boolean, complex and empty tensors, and tensors on other
  devices, go to `torch.isfinite` directly. Round #313 added a test for each. An integer or boolean tensor holds no
  NaN or infinity, so passing it is right. The production and tile checks also refuse a tensor that is not floating
  point before they check it, and strict normalization converts to float32 first.
- **The strict check runs after the float conversion.** A float64 value beyond float32's range becomes infinite in
  the conversion, and the check refuses it. The owner's overflow test and this round's NumPy test both pin that.
- **All three inference scripts open strict volumes.** Production, single-model and ensemble prediction pass
  `strict_reads=True`, so the permissive pass-through cannot reach a model in them. All three also check each tile
  again in `prepare_volume_input`.
- **The probability check guards the resize.** Once the logits are finite, the sigmoid's output is finite, and a
  bilinear resize of finite logits is finite. So the second check can only fail through the resize, which is the case
  #623's NaN test builds.

## Observations for the owner (not changed)

- **A rank test reads as a value test.** `test_production_weights_owned_probabilities_without_losing_precision`
  finds the probability check by `tensor.ndim == 3`. It is right for what it checks, that the logits are released
  before the probabilities are checked. But it also fails for any change in what the checks receive, so a mutant
  table that counts its kills overstates what the value tests pinned. This round reports those kills apart.

## Verification

- **The six modules** above give 479 passed and 19 skipped with the new cases (471 before), with the same 3
  villa-dependent failures as main's full runs.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `ruff format --check` passes
    on the two changed test files.
  - Mypy is clean over the worktree's 1,190 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes both changed modules. It gives the same 405 failing ids as on
  `e9e2d20`, with 8,897 passed against main's 8,889 (the eight new cases).
- **The 314 test modules outside the suite** give the same 23 failing ids as on `e9e2d20`, with the same
  4,019 passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `e9e2d20`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `e9e2d20`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #624 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025,
  #1027 to #1099, #1101 to #1103 and #1105 to #1113.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
