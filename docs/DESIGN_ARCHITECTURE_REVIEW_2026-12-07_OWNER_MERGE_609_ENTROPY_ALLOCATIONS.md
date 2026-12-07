# Design and architecture review — the owner's #609, reducing the uncertainty entropy's allocations

Date: 2026-12-07. Baseline: `cc495cc` (main after round #302's #927).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 11:12 UTC firing on 2026-12-07, which queued while this session was idle. The firings from
12:12 to 17:12 are left for later rounds. Since round #302's baseline, main gained the owner's #926, which bounds the
experiment report's tail records, and #927, round #302's own record.

It takes **#609** (2026-11-26), the next merge in order. Before it, `calculate_entropy` in
`scripts/active_learning_sampler.py` returned `-torch.xlogy(probs, probs) - torch.xlogy(1 - probs, 1 - probs)`. That
formed the complement twice and gave the negation and the subtraction a full-size result each.
`identify_uncertain_patches` then kept the entropy alive while it converted the thresholded mask to float32. #609
changed three things:
- **one complement.** It computes `1 - probs` once, passes it to `xlogy` as both arguments, and deletes it before the
  second term.
- **in place.** It negates the second term's own output and subtracts the first term from it, so the scorer returns
  that output.
- **the entropy freed before conversion.** Mask generation deletes the entropy after thresholding and before the
  float32 conversion.

Its audit entry gives a traced peak of 256 MiB before and 128 MiB after, for a 4096-by-4096 float32 CPU map. #609
added two tests to `tests/test_active_learning_queue_contracts.py`:
- **`test_entropy_reuses_complement_and_preserves_probabilities`** wraps `torch.xlogy` and requires each call to pass
  one tensor as both arguments. It also compares the values exactly and checks that the input is unchanged.
- **`test_entropy_preserves_gradients_inside_probability_range`** compares the gradients with the formula's.

Two later merges reshaped the code:
- **#636** (`0f34b90`, "Bound regional uncertainty scoring scratch space") split the scorer into `_binary_entropy`
  and `_threshold_entropy`, and added a blocked path for large contiguous 2D float32 maps. Other maps are still scored
  whole. The `del` became a nested call, `_threshold_entropy(calculate_entropy(probs), threshold)`, so nothing holds
  the entropy once the threshold returns.
- **#640** (`6cb66af`, "Keep regional uncertainty masks boolean until staging") added `as_bool`, so the final
  conversion is now `.to(dtype=mask_dtype)`.

The scorer's body and the release before conversion are #609's and still in place. None of this code is registered.

## What changed

### Tests that the scorer and the mask free what #609 freed

This round made 5 mutants of today's code, aimed at #609's part of it. It ran them against the 600 passing tests of
seven modules that score entropy or build uncertainty masks, with 3 villa-dependent ids deselected. Each of those
fails on main too.

#609's first test kills one of them: **two complements**, the formula as it was before #609.

Four survived. None is equivalent, because each undoes an allocation #609 removed:
- **the complement kept** until the scorer returns;
- **the negation out of place**, `-torch.xlogy(probs, probs)`;
- **the subtraction out of place**, `entropy - complement_term`;
- **the entropy kept** in a local while the mask is converted.

Today, a 4096-by-4096 float32 map on the whole-map path peaks at 128 MiB of profiled CPU allocations, as #609's entry
gives. The first three survivors raise that to 192 MiB, and the fourth to 144 MiB. #609's tests check which tensors
reach `xlogy` and which values come out. They do not check what is still alive, so they cannot see these.

Two tests are appended to `tests/test_active_learning_queue_contracts.py` under a section comment. They hold weak
references, so they observe what is alive without keeping it alive:
- **`test_entropy_frees_its_complement_and_returns_its_own_output`**, for float32 and float64, wraps `torch.xlogy`.
  It requires the complement to be gone when the second term is computed, and the scorer to return the second call's
  own output.
- **`test_uncertainty_mask_frees_entropy_before_its_float_conversion`**, for a 2D and a 3D map, wraps the scorer, the
  threshold and `Tensor.to`. It requires the entropy to be gone when the boolean mask is converted, and the float32
  mask to match the one made without the wrappers.

The new tests alone kill the four survivors. With them in the modules, all five mutants are killed. With #609's two
tests deselected, the other modules kill none of the 5.

No code changed. No defect was found.

## Verified, no change needed

- **The figures hold today.** Profiled with `torch.profiler`, a transposed 4096-by-4096 float32 map and a
  1-by-4096-by-4096 map both peak at 128 MiB, two full-size float32 tensors at a time. The blocked path, which #636
  added for contiguous 2D float32 maps, peaks at 66 MiB, of which 64 MiB is the float32 mask.
- **The normalization needs no in-place pin.** `_threshold_entropy` divides and clamps in place, as the code did
  before #609. A sixth mutant, run on its own, divides out of place. It survives the seven modules with the new
  tests, but it is equivalent here: it peaks at the same 128 MiB, because rebinding the local frees the scorer's
  output.
- **The input is untouched.** The complement and both terms are fresh tensors, so the in-place work never writes to
  the caller's probabilities. #609's test checks this for a strided input.
- **Gradients.** #609's gradient test passes on today's code, so the in-place negation and subtraction do not
  disturb autograd.
- **3D maps.** For a C/H/W map, the 3D entropy is also gone at conversion. The new test covers this case, and a
  1-by-4096-by-4096 map peaks at the same 128 MiB.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `tests/test_active_learning_queue_contracts.py` gives 49 passed against 45, with no
  failures.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. The touched module is
    format-clean.
  - Mypy is clean over the worktree's 1,153 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `cc495cc`, with 7,257 tests
  passed against 7,253.
- **The 332 test modules outside the suite** give the same 23 failing ids as on `cc495cc`, with the same
  4,069 passed, 150 skipped and 3 xfailed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `cc495cc`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The scorer is unchanged.** Its mutants were run in worktrees, and the harness restored each one. The peaks were
  measured on copies of the module loaded from source.
- **Merged since round #232's baseline, and not reviewed:** #610 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #901, #908 to #911, #913, #915, #918 to #920, #922, #923 and #926.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
