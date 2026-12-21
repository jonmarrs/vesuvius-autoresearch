# Design and architecture review — the owner's #636, regional uncertainty entropy scored in blocks

Date: 2026-12-14, checked on 2026-12-21. Baseline: `a8c09b9` (main after the owner's #1149).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 13:12 UTC firing on 2026-12-14. The firings from 14:12 onward are left for later rounds.
Since round #326's baseline, main gained round #326's own record and, while this round's checks ran, the owner's
#1146 to #1149. None of those four touches `scripts/active_learning_sampler.py`, either regional script or the 16
modules below. The mutants and the full checks under Verification were run on `a6882bf`. The five modules #1146 to
#1149 changed, the doc audit, the modules that read the docs, ruff, mypy and the changed module were run again on
`a8c09b9`.

It takes **#636** (2026-11-29), the next merge in order. Single-model regional prediction can mark its uncertain
pixels for proofreading. `identify_uncertain_patches` in `scripts/active_learning_sampler.py` computed the entropy
of the whole probability plane at once, then scaled and thresholded it, so a full plane needed several plane-sized
float temporaries. #636 added a second path for a contiguous float32 H/W map on CPU or CUDA with more than 262,144
elements. It checks the whole map's range once, from its extrema, and then scores the map in blocks of 262,144
elements, writing each block's mask into one preallocated mask. Every other map keeps the general path. The entropy,
the range check and the scaled threshold became helpers that both paths share.

#636's test, `test_large_regional_uncertainty_bounds_entropy_scratch`, scores a 513 × 512 map holding 0, 0.5 and 1.
It requires the entropy to be computed in two blocks, of 262,144 and 512 elements, and the mask to equal the general
path's on a strided copy of the map. It also requires the input to be unchanged, and a NaN to be refused before any
block is scored. The owner's #640 later added a boolean mask option, which the block path honours, and ran the test
for both mask types. None of this code is registered.

## What changed

Two tests added to `tests/test_uncertainty_handoff.py`. No other file changed, and no owner line changed.

This round made 15 mutants of #636's part of today's code:
- in the block path: the range check skipped or made per block; the whole map scored as one block; or the
  threshold fixed at 0.2 instead of the caller's;
- in its guard: maps of any rank, any type or any layout taking the blocks, or small maps taking them;
- in the shared helpers: an inclusive threshold; no scaling by ln 2, no clamp, or twice ln 2; the channels combined by
  their maximum instead of their mean; the complement's term dropped; and a range check that lets NaN through.

It ran them against the 16 test modules that reach `scripts/active_learning_sampler.py`, either regional script or
`capture_stream`: 1,301 passed and 19 skipped, with 6 ids deselected that fail on main in this container for want of
villa. Nine are killed: five by #636's own test, and four by older tests. Six survived:
- **The caller's threshold, the map's rank and its type**, in the block path. #636's test scores one float32 H/W
  map at 0.2, so a block path that fixed the threshold at 0.2, or took a C/H/W or float16 map, went unseen. A C/H/W
  map in the blocks would come back C/H/W, unaveraged, and a float16 map would be scored without its promotion.
- **No scaling by ln 2, and the channels' maximum**, in the shared helpers. #636's test compares the two paths, which
  share these helpers and so change together, and no older test has a value or a channel pair between the lines.
- **No clamp** is equivalent in effect. The scaled entropy cannot fall below 0, since both of its terms come from
  `torch.xlogy` of a value in [0, 1] and are at most 0. On 2,000,001 values around 0.5, in float32 and float64, its
  maximum is exactly 1, at 0.5.

The new tests:
- **`test_large_uncertainty_maps_score_as_the_general_path`** scores four maps of more than one block: float32 H/W
  maps at thresholds 0.05 and 0.6, a float32 map of two channels at 0.2, and a float16 map at 0.2. Each must give an
  H/W mask equal to the general path's on a strided copy, with both classes present. It kills the three block-path
  survivors.
- **`test_entropy_is_scaled_to_one_bit_and_averaged_over_channels`** needs no second path. Scaled by ln 2, p = 0.03
  scores 0.194 and p = 0.04 scores 0.242, either side of 0.2, where unscaled both fall below it. Channels of 0.5 and
  0 average to 0.5, which is below 0.6 and above 0.4. It kills the two helper survivors.

With them, all 14 mutants that are not equivalent are killed.

## Verified, no change needed

- **One range check, before any block.** The block path checks the whole map's extrema once, and #636's test
  requires a NaN in the last row to be refused before any entropy is computed.
- **The mask is filled in place.** Only a contiguous map takes the blocks, so its flat view and the new mask's are
  views, not copies, and the blocks pair up one for one under `strict=True`.
- **The input is not changed.** The in-place scaling and clamp act on each block's new entropy tensor, and #636's
  test compares the input with a copy afterwards.
- **The one caller is unaffected by the survivors.** Single-model prediction scores a float32 H/W plane at the
  threshold 0.2. The survivors bear on the function's other inputs, which its signature and its tests admit.

## Observations for the owner (not changed)

- **None this round.**

## Verification

- **The 16 modules** above give 1,306 passed and 19 skipped with the new tests (1,301 before), with the same 6
  villa-dependent failures as before.
- **Ruff and mypy**, run on this branch at `a8c09b9`.
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `ruff format --check` passes
    on the changed test file.
  - Mypy is clean over the worktree's 1,199 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on `a6882bf`,
  with 8,955 passed against main's 8,950 (the new tests, five cases).
- **The 318 test modules outside the suite** give the same 23 failing ids as on `a6882bf`, with the same 4,136
  passed, 143 skipped and 2 xfailed.
- **The five modules #1146 to #1149 changed** give 147 passed and 2 skipped on `a8c09b9` and on this branch.
- **The changed module**, `tests/test_uncertainty_handoff.py`, gives 82 passed on this branch at `a8c09b9`.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `a8c09b9`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `a8c09b9`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **A correction to round #326's record.** It says that since round #325's baseline main had gained only round
  #325's own record. Main had also gained the owner's #1142, merged just before round #325's record, so round #326's
  mutants and checks ran with #1142 in place. #1142 changes the AFV reader, its tests and the audit, none of which
  round #326's modules reach. That record also lists #1142 among the owner's open PRs; review 6435586629 was posted
  eight minutes after it merged.
- **Merged since round #232's baseline, and not reviewed:** #638, #640, #642, #643, #645, #647, #651, #653, #655, #657,
  #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684, #685, #688, #691, #693, #695,
  #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736,
  #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895
  to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998,
  #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113,
  #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140 and #1146 to #1149.
  #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in
  6435586629, posted just after it merged. The owner's #1128, #1133 and #1143, still open, were reviewed in
  6433370903, 6434020487 and 6435586764. #1143 has gained a commit since its review.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
