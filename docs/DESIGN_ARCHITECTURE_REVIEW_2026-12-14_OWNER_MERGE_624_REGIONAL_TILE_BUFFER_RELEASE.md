# Design and architecture review — the owner's #624, regional tile buffers released after their last use

Date: 2026-12-14, checked on 2026-12-20. Baseline: `becedeb` (main after the owner's #1115).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 04:12 UTC firing on 2026-12-14. The firings from 05:12 onward are left for later rounds.
Since round #317's baseline, main gained round #317's own record and the owner's #1115, which changes neither the
code nor the test modules below. The mutants were run on `80cc7a0`, and the checks under Verification on `becedeb`.

It takes **#624** (2026-11-29), the next merge in order. Both regional prediction loops,
`scripts/inference/predict.py` and `scripts/inference/ensemble_predict.py`, read a CT block per tile, prepare the
model input, predict ink and fiber probabilities, and add them, weighted by a blend window, into region-sized
accumulators. Each tile's CT block, input and probabilities stayed referenced until the next iteration rebound
their names, so they were live through the next tile's read. The window and the last tile stayed live through
blend normalization. #624 added `del` statements:
- in the single-model loop: the CT block once the input is prepared, the input after the forward pass, the
  probabilities after accumulation, and the window before normalization. It also stopped keeping the Gaussian
  blender, which caches the window, in a local;
- in the ensemble loop: the CT block once the input is prepared, each member's input slice and outputs once they
  are added to the tile sums, the batch after the last member, the tile sums after accumulation, and the window
  before normalization.

#624's test, `test_regional_releases_tile_buffers_before_next_read_and_blend`, wraps the read, the input
preparation, the forward pass, the window and normalization, and holds each buffer's storage by weak reference. It
requires that nothing from the previous tile is live at the next read, that only the input is live at each forward
pass, and that no tile buffer or window is live at normalization. It runs single and ensemble prediction, complete
with Hann blending and sharded with Gaussian.

Two later merges changed these loops. #634 reuses the ensemble's tile sums in place for the blend, and #655 skips
fiber work for ink-only exports. Every `del` #624 added is still there. None of this code is registered.

## What changed

Two tests (four cases) added to `tests/test_regional_memory_profile.py`. No other file changed, and no owner line
changed.

This round made 20 mutants of #624's part of today's code: each `del` dropped, each name of a multi-name `del`
kept in turn, four releases moved later, the window kept to normalization, and the blender kept in a local. It
ran them against the 18 test modules that import the two scripts: 1,294 passed and 19 skipped, with 6 ids
deselected that fail on main in this container for want of villa. Sixteen are killed, all by #624's own test.
Four survived:
- **The input released after the accumulation** in the single-model loop, instead of after the forward pass. The
  input is still gone before the next read, which is what #624's test checks, but it stays live while the tile's
  ink, fiber and weight are blended into the region.
- **The batch released after the accumulation** in the ensemble loop, with the same effect.
- **The ink tile sum kept**, and **the fiber tile sum kept**, in the ensemble loop. #624's test does not track the
  sums, which `torch.zeros_like` makes from the window. A kept sum lives until the next tile's sum replaces it,
  through the next read and input, and the last tile's lives through normalization.

The new tests:
- **`test_regional_releases_the_tile_input_before_blending_the_tile`** (single and ensemble) records the prepared
  input's storage, as #624's test does. It hooks the in-place additions into the region's accumulator views, which
  #634's test already picks out by shape and stride. Each of the three blends per tile must find the input gone.
  It kills both moved releases.
- **`test_ensemble_releases_tile_sums_before_next_read_and_blend`** (complete with Hann, sharded with Gaussian)
  records each tile sum `torch.zeros_like` makes at the window's shape. It requires none live at the next read or
  at either normalization. It kills both kept sums.

With them, all 20 mutants are killed.

## Verified, no change needed

- **A view keeps its parent's storage.** `prob_ink` is `ink_batch[0]`, and each member's `model_input` is a slice
  of `batch`. Each `del` names the view and its parent together, and the mutants that keep either one are killed.
- **The window's last owner.** `GaussianBlender` caches its window per device, so a blender kept in a local would
  keep the window live after `del weight_window`. The mutant that restores the local is killed by the Gaussian case.
- **`model` is always bound at the ensemble's final `del`.** The name is first bound when the members are built,
  before any tile is read, so a shard with no tiles does not reach an unbound name.
- **Ink-only exports.** Without a fiber head, `fiber_batch`, `fiber` and `fiber_sum` are `None`, and deleting a
  name bound to `None` is harmless.
- **The new tests cannot pass by recording nothing.** Each counts what it hooked: three blends for each tile's
  input, and two sums for each read. A loop that blended or allocated another way would fail them, not slip past.

## Observations for the owner (not changed)

None new. The audit entry's own open item stands: its savings are tracked-tensor counts from a synthetic run, and
representative GPU and process peaks remain unmeasured.

## Verification

- **The 18 modules** above give 1,298 passed and 19 skipped with the new cases (1,294 before), with the same 6
  villa-dependent failures as main's full runs.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `ruff format --check` passes
    on the changed test file.
  - Mypy is clean over the worktree's 1,190 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on
  `becedeb`, with 8,901 passed against main's 8,897 (the four new cases).
- **The 314 test modules outside the suite** give the same 23 failing ids as on `becedeb`, with the same
  4,026 passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `becedeb`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `becedeb`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #625 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025,
  #1027 to #1099, #1101 to #1103, #1105 to #1113 and #1115.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
