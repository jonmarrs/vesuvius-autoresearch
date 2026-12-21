# Design and architecture review — the owner's #638, shard normalization through a bounded mask

Date: 2026-12-14, checked on 2026-12-21. Baseline: `f08cfd4` (main after the owner's #1151).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 14:12 UTC firing on 2026-12-14. The firings from 15:12 onward are left for later rounds.
Since round #327's baseline, main gained round #327's own record and tests and, while this round's checks ran, the
owner's #1151, which changes the ink review-tile measure under `repro/sota_data/`, its test and the audit. #1151
touches neither `normalize_blend` nor the 19 modules below. The mutants were run on `a8c09b9`, whose code is
`4a6c4ac`'s. Of the 19 modules, only `tests/test_uncertainty_handoff.py` differs there, without round #327's tests,
which do not reach the code below. The full checks under Verification were run on `4a6c4ac`. The module #1151
changed, the doc audit, the modules that read the docs, ruff, mypy and the changed module were run again on
`f08cfd4`.

It takes **#638** (2026-11-29), the next merge in order. `normalize_blend` in
`src/vesuvius_autoresearch/core/inference.py` divides a blended probability plane by its blend weights. For a shard,
a region that is not complete, uncovered pixels take a denominator of one. An earlier merge had let a float32 shard
reuse the denominator's storage for the quotient, but the denominator was still selected through a full-size boolean
comparison. #638 made three changes:
- a contiguous float32 shard plane on CPU or CUDA with more than 1,048,576 elements selects its denominator block by
  block, through one boolean mask of 1,048,576 elements that every block reuses, writing each block into the
  denominator;
- the denominator is reused for the quotient only when neither plane needs gradients, by backward or forward mode;
  before, only backward-mode gradients were checked, on the values and the denominator;
- the finiteness checks read detached planes, so that forward-mode tangents reach the ordinary division.

#638's tests require a 1,025 × 2,048 shard to use masks of 1,048,576, 1,048,576 and 2,048 elements in one storage,
the selections to lie in the output's storage, and the quotient to be exact with the inputs unchanged. They also
require forward-mode tangents to come through for an empty plane and for a plane of four columns. The owner's #660
and #663 later added `reuse_values`, which divides into the caller's values plane, and moved the block selection into
`_select_shard_block`, which the new in-place path shares. None of this code is registered.

## What changed

Two tests added to `tests/test_volume_inference_contracts.py`. No other file changed, and no owner line changed.

This round made 19 mutants of #638's part of today's code:
- in the finiteness checks: either plane validated with its tangent;
- in the reuse guard: gradients, tangents, emptiness, the shape or the float32 dtype left unchecked;
- in the block guard: any device, strided weights, a plane of exactly one block, every plane, or none taking the
  blocks;
- in the selection: zero weights counted as covered, a fallback of zero, the whole mask written for a short block,
  blocks of 4,096 elements, or a new mask for each block;
- in the quotient: a new tensor in place of the denominator, or a strided denominator reused.

It ran them against the 19 test modules that reach `normalize_blend` through the inference helpers, either regional
script or production prediction: 1,469 passed and 19 skipped, with 6 ids deselected that fail on main in this
container for want of villa. 15 are killed, all by the shard tests in `tests/test_volume_inference_contracts.py`. For
nine of them the first test to fail is one of #638's own two, as #663 left them. Four survived:
- **The float32 dtype.** Reuse writes the quotient into a plane of the operands' dtype. For two floating planes of
  one dtype that changes only which storage holds the quotient. Two integer planes, which the signature admits,
  would raise, since an integer plane cannot hold a float quotient; today's code returns plain division's float
  quotient. No test has integer planes.
- **Emptiness** is equivalent in effect. An empty plane gives an empty quotient of the same shape and dtype either
  way, and an empty dual plane still carries a tangent, so the tangent check keeps it off the reused path.
- **A plane of exactly one block** is equivalent in effect. Its one block is the whole plane, so the selection, the
  storage and the quotient are the same as the full-size path's.
- **Any device** cannot be killed here: this container has only the CPU, and the finiteness check raises on a meta
  tensor before the guard is reached.

Two more mutants test the reuse guard on the default call, where `reuse_values` is false: the gradient check, or
the tangent check, made to apply only when `reuse_values` is true. Both survive. #638's gradient tests ran the
default call, but #663 moved both to `reuse_values=True`, so no gradient-bearing plane now reaches the default call.
Without the check, a plane that needs gradients there would go to `torch.div(..., out=...)`, which autograd refuses,
and forward mode raises `NotImplementedError`.

The new tests:
- **`test_shard_normalization_keeps_gradients_without_reusing_values`** runs the default call on a four-column shard
  with an uncovered pixel and a negative weight, once with both planes requiring gradients and once with forward-mode
  tangents on both. The quotient and its gradients, or its tangent, must equal plain division's. It kills both
  default-call mutants.
- **`test_integer_shard_planes_divide_as_plain_division`** divides two int64 planes, with and without
  `reuse_values`. The quotient must be plain division's float32 quotient, with the inputs unchanged. It kills the
  dtype survivor.

With them, all 18 mutants that this container can kill and that are not equivalent are killed.

## Verified, no change needed

- **The mask is bounded and reused.** One boolean mask of 1,048,576 elements serves every block, a short last block
  writes into its leading part, and each selection writes into the denominator's matching block. #638's test
  observes all three.
- **Zero and negative weights take the fallback.** The block selection keeps a weight only where it is positive, as
  the full-size path does, and #638's test plane cycles through -3 to 3.
- **The quotient keeps plain division's layout.** The denominator is reused only when it is contiguous, so a strided
  plane gets the layout of plain division, which round #319's strided test requires.
- **The documented behavior matches.** `docs/REPOSITORY_AUDIT.md`'s entry for #638 describes the bounded mask, the
  reuse without gradients and the detached validation, as the code does.

## Observations for the owner (not changed)

- **None this round.**

## Verification

- **The 19 modules** above give 1,478 passed and 19 skipped with the new tests, against 1,474 on `4a6c4ac`, with
  the same 6 villa-dependent failures.
- **Ruff and mypy**, run on this branch at `f08cfd4`.
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves the added
    lines unchanged. The test file was not format-clean before this round, and its other lines are left as they were.
  - Mypy is clean over the worktree's 1,199 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on `4a6c4ac`,
  with 8,959 passed against main's 8,955 (the new tests, four cases).
- **The 319 test modules outside the suite** give the same 23 failing ids as on `4a6c4ac`, with the same 4,171
  passed, 143 skipped and 2 xfailed.
- **The module #1151 changed**, `tests/test_ink_review_tiles.py`, gives 29 passed on `f08cfd4` and on this branch.
- **The changed module**, `tests/test_volume_inference_contracts.py`, gives 269 passed and 19 skipped on this branch
  against 265 on `f08cfd4`, with the same 2 villa-dependent failures.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `f08cfd4`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `f08cfd4`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #640, #642, #643, #645, #647, #651, #653, #655, #657,
  #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684, #685, #688, #691, #693, #695,
  #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736,
  #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895
  to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998,
  #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113,
  #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149 and #1151.
  #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in
  6435586629, posted just after it merged. The owner's #1128, #1133 and #1143, still open, were reviewed in
  6433370903, 6434020487 and 6435586764, and #1143's later commit in 6438393083.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
