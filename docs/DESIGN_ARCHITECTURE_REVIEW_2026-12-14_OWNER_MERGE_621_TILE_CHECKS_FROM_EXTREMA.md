# Design and architecture review — the owner's #621, tile and logit checks from extrema

Date: 2026-12-14. Baseline: `f44acef` (main after round #314's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 01:12 UTC firing on 2026-12-14. The firings from 02:12 to 15:12 are left for later rounds.
Since round #314's baseline, main gained only round #314's own record.

It takes **#621** (2026-11-29), the next merge in order. #619 had bounded the blend checks to a plane's extrema.
Regional inference still checked each input tile, and each mirror view's logits, with a full elementwise
`isfinite`. #621 renamed #619's helper `_validation_extent` and used it for the tile in `prepare_volume_input` and
for the logits in `_multitask_view_probabilities`.

It also changed the helper for strided views. The combined `aminmax` reduction can copy a noncontiguous tensor into a
contiguous buffer, so a strided view now takes `amin` and `amax` separately, and a contiguous tensor keeps the
combined reduction. #621 measured Torch 2.9.1 CPU cumulative operator allocations for one 16-by-256-by-256 float32
tile and its logits: 15.69 MiB before and 1.25 MiB after. A 4096-by-4096 strided blend fell from about 192 MiB to
64 MiB. It added a test that the tile and logit checks see only two-element extrema. It also made the blend extrema
test refuse `aminmax` on a strided plane.

#623 later moved the helper to `src/vesuvius_autoresearch/core/tensor_validation.py` as `validation_extent`, and
added `all_finite`, which the tile and logit checks now call. Round #313 mutated the helper's guards and its strided
reductions. This round takes the rest of #621's part. None of this code is registered.

## What changed

Two tests (ten cases) added to `tests/test_volume_inference_contracts.py`. No other file changed, and no owner line
changed.

This round made eight mutants of #621's part of today's code:
- in the tile check and the logit check;
- in the contiguity branch of `validation_extent`;
- in `all_finite`.

It ran them against round #314's 50 test modules, which reach the inference helpers, the regional predictors, the
loader, production prediction and the sampler: 2,082 passed and 28 skipped, with 147 ids deselected that fail on main
in this container for want of villa. Seven are killed:
- **the tile check dropped**, **made over the whole tile**, or **by `any`**;
- **the logit check made over the whole tensor**;
- **a strided view through `aminmax`**;
- **`all_finite` by `any`**, or **over the whole tensor**.

The survivor **always takes `amin` and `amax` separately**. It is equivalent here. Both branches return the same two
values in scalar-sized storage, and on a contiguous tensor the only difference is two reductions instead of one.

Three of the tile mutants are killed only by #621's allocation test, which counts the sizes `isfinite` sees. No test
gave `prepare_volume_input` a nonfinite tile. The regional NaN test stops earlier, at the loader's strict read, which
refuses nonfinite CT. So two more mutants that keep the counted sizes but check less were run:
- **only a tile's first channel**, which leaves the ridge channel unchecked;
- **only a view's first sample**.

Both survived. The new tests close them:
- **`test_volume_input_refuses_a_nonfinite_voxel_in_any_channel`** puts NaN, infinity or negative infinity in the last
  voxel of the last channel of a strided tile, with and without the ridge channel. It kills the first-channel mutant.
  Run alone, it also kills the dropped tile check and the check by `any`.
- **`test_view_logits_are_checked_in_every_sample`** puts NaN or infinity in the last value of the second sample's
  ink or fiber logits. It kills the first-sample mutant.

With them, nine of the ten mutants are killed, and the survivor is the equivalent one. The tile check over the whole
tile still falls only to the allocation test. It gives the same answers, so only that test can tell it apart.

## Verified, no change needed

- **Extrema see every nonfinite value.** Both reductions propagate NaN, and an infinity of either sign is the minimum
  or the maximum. The new tile test puts each in the last voxel of a strided view, which the separate reductions
  reach without a copy.
- **The tile is checked before it moves.** `prepare_volume_input` checks the tile on the loader's device, then adds
  the batch axis and moves it to the model's device. A refused tile is never copied.
- **The logit checks run before the sigmoids**, as round #314 recorded. A refused view adds nothing to the sums.
- **A strided blend avoids the contiguous copy.** #621's blend test replaces `aminmax` with a version that asserts a
  contiguous input, so the strided mutant fails there.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 50 modules** above give 2,092 passed and 28 skipped with the new cases (2,082 before), with the same 147
  villa-dependent failures as main's full runs.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves the added
    lines unchanged. The test file was not format-clean before this round, and its other lines are left as they were.
  - Mypy is clean over the worktree's 1,185 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 269 modules, includes the changed module. It gives the same 397 failing ids as
  on `f44acef`, with 8,272 passed against main's 8,262 (the ten new cases).
- **The 317 test modules outside the suite** give the same 23 failing ids as on `f44acef`, with the same
  3,936 passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 40 failing ids as on
  `f44acef`, with the same 735 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `f44acef`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #622 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009 and #1011 to #1019.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
