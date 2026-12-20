# Design and architecture review — the owner's #626, shard coverage counted through one bounded mask

Date: 2026-12-14, checked on 2026-12-20. Baseline: `a65b7c9` (main after the owner's #1123).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 06:12 UTC firing on 2026-12-14. The firings from 07:12 onward are left for later rounds.
Since round #319's baseline, main gained round #319's own record and the owner's #1123, which changes neither the
code nor the test modules below. The mutants were run on `3f4bf16`, and the checks under Verification on `a65b7c9`.

It takes **#626** (2026-11-29), the next merge in order. `blend_coverage_fraction` in
`src/vesuvius_autoresearch/core/inference.py` reports the share of a shard's pixels that received any blend weight.
Both regional loops, `scripts/inference/predict.py` and `scripts/inference/ensemble_predict.py`, record it in the
prediction's metadata. A complete region reports 1.0 without counting. A shard counted `weights > 0`, a boolean
plane the size of the region, held next to the weights, values and fiber planes. #626 counts a contiguous plane of
more than 1,048,576 elements in blocks of that size, comparing each into one reused boolean mask with `out=` and
adding the blocks' counts. It detaches the weights first, since an `out=` comparison takes no forward-mode
gradient. A smaller or non-contiguous plane keeps the plain count. Its test counts a 1025 x 2048 plane through a
hooked `torch.count_nonzero`. It requires the plain count, masks covering the plane, none over 1,048,576 elements,
and one storage for all.

One later merge changed this code: #638 named the block size `_SHARD_MASK_BLOCK_ELEMENTS` and shares it with shard
normalization's mask. None of this code is registered.

## What changed

Two tests (four cases) added to `tests/test_volume_inference_contracts.py`. No other file changed, and no owner
line changed.

This round made 11 mutants of #626's part of today's code. They drop the block path, take it for every plane, drop
the contiguity check, move the threshold, change the mask's dtype or its slicing, compare without detaching, count
zero weights, halve the blocks, or drop the last block. It ran them against the 18 test modules that import the
two regional scripts: 1,306 passed and 19 skipped, with 6 ids deselected that fail on main in this container for
want of villa. Five are killed, all by #626's own test. Six survived:
- **The contiguity check dropped.** A transposed plane of more than one block then reaches `view(-1)`, which
  raises. #626's test counts only a contiguous plane.
- **The comparison without detaching.** A forward-mode dual plane then reaches the `out=` comparison, which raises
  ("Trying to use forward AD with gt_out that does not support it"). No test counts a dual plane.
- **The mask in the weights' dtype.** A float32 mask holds the same comparison at four times the bytes. #626's test
  checks the masks' sizes in elements, not their dtype.
- **The block path for every plane.** A plane of 15 pixels then allocates a mask of 1,048,576 bytes. No test counts
  a small shard's masks.
- **The threshold moved** from `<=` to `<`. This is equivalent: a plane of exactly one block is counted through a
  mask of the same size either way.
- **Half-size blocks.** This is equivalent: the count is the same, and each mask is smaller still.

The new tests:
- **`test_shard_coverage_counts_strided_and_dual_planes`** (a transposed plane, and a dual one) requires the plain
  count from a plane of more than one block. It kills the dropped contiguity check and the comparison without
  detaching.
- **`test_shard_coverage_masks_are_boolean_and_no_larger_than_the_plane`** (15 pixels, and 1025 x 2048) hooks
  `torch.count_nonzero` as #626's test does. It requires the plain count, boolean masks, and no mask storage larger
  than the plane or one block, whichever is smaller. It kills the float32 mask and the block path for every plane.

With them, all 9 non-equivalent mutants are killed.

## Verified, no change needed

- **A short last block counts only its own pixels.** Each comparison writes into a slice of the mask as long as its
  block, so no stale entry from the previous block is counted. Writing into the whole mask instead resizes it, and
  #626's test kills that mutant: every hooked mask is then one tensor, resized to the last block.
- **The count is exact.** `torch.count_nonzero` gives an integer tensor per block, and the sum stays an integer
  before the one division.
- **Non-finite and empty planes.** Normalization rejects non-finite weights before the loops count coverage. A
  shard's planes have the whole region's extent, and the geometry checks reject a zero or negative width or height
  (`test_bad_geometry_fails_before_model_setup`), so the plain path's division never meets an empty plane.
- **The regional loops' planes take the block path.** Both allocate their weights with `torch.zeros`, so the plane
  is contiguous, and a region of more than 1,048,576 pixels is counted in blocks.

## Observations for the owner (not changed)

- **A strided plane is still counted whole.** Its comparison allocates a boolean plane the size of the region, as
  before #626. The regional loops never pass one, so this costs nothing today. A caller that did would get the
  pre-#626 transient, not an error.

## Verification

- **The 18 modules** above give 1,310 passed and 19 skipped with the new cases (1,306 before), with the same 6
  villa-dependent failures as main's full runs.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. On
    `tests/test_volume_inference_contracts.py`, `ruff format --check` lists only the same four owner hunks as on
    main.
  - Mypy is clean over the worktree's 1,197 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on `a65b7c9`,
  with 8,918 passed against main's 8,914 (the four new cases).
- **The 318 test modules outside the suite** give the same 23 failing ids as on `a65b7c9`, with the same 4,080
  passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `a65b7c9`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `a65b7c9`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #627 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025,
  #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121 and #1123. #1100 and #1104 were reviewed
  while open (reviews 6431081004 and 6430810898), and #1117 in round #319.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
