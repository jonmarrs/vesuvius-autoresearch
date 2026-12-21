# Design and architecture review — the owner's #642, boolean proofreader masks captured in one pass

Date: 2026-12-14, checked on 2026-12-21. Baseline: `7512469` (main after the owner's #1159).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 16:12 UTC firing on 2026-12-14. The firings from 17:12 onward are left for later rounds.
Since round #329's baseline, main gained round #329's own record and, while this round's checks ran, the owner's
#1159, which adds to the December prize filing draft, the repository audit and the draft's test. #1159 touches
neither `scripts/uncertainty_artifacts.py` nor the 16 modules below. The mutants were run on `a82370f`, round #329's
record commit, whose files are `adfc6fe`'s. The full checks under Verification were run on `adfc6fe`. The module
#1159 changed, the doc audit, the modules that read the docs, ruff, mypy and the changed module were run again on
`7512469`.

It takes **#642** (2026-11-29), the next merge in order. `stage_mask` in `scripts/uncertainty_artifacts.py` stages
an uncertainty mask as a proofreader store. Single-model regional prediction calls it directly, and
`export_for_proofreader` in `scripts/active_learning_sampler.py` calls it through `publish_mask`. Before writing,
it takes an independent boolean snapshot of the mask with `_binary_mask_snapshot`. That function used to send every
mask through its numeric validation, which checks block by block that the mask is encoded as 0/1 or 0/255. Boolean
masks went through it too, although a boolean mask has no encoding to check. #642 reshapes the mask once, at the
start. A boolean mask is then written into the snapshot in one pass, with `np.not_equal(mask, False, out=values)`.
Numeric masks still take the blocks.

#642's test, `test_strided_boolean_mask_is_captured_without_numeric_validation`, stages a strided boolean view of a
uint8 array whose true bytes are 2 and 255. While it runs, `np.isin` is replaced by a function that fails the test,
and each chunk write clears the source. The test requires the store to hold the view's values as float32 0/1, and
the record to count two uncertain voxels. The owner's #645, the next merge, rebuilt the numeric validation around
reused buffers, and it no longer calls `np.isin`. None of this code is registered.

## What changed

Two tests added to `tests/test_uncertainty_handoff.py`. No other file changed, and no owner line changed.

This round made 6 mutants of #642's part of today's code:
- the boolean branch removed, so that boolean masks take the numeric blocks;
- in the boolean branch: `np.equal` in place of `np.not_equal`, the source returned as the snapshot, a copy of the
  source, or a new array in place of the preallocated snapshot;
- the reshape left out.

It ran them against the 16 test modules that reach `scripts/active_learning_sampler.py`, either regional script or
`capture_stream`: 1,310 passed and 19 skipped, with 6 ids deselected that fail on main in this container for want of
villa. Three are killed:
- `np.equal` stages the inverse mask, which `tests/test_regional_artifact_plan.py` then reports as empty;
- the source returned as the snapshot keeps the host mask alive when the store's destination is validated, which the
  regional memory-profile test refuses;
- without the reshape, the boolean four-dimensional case of `test_binary_masks_round_trip_with_declared_axes`
  fails.

Three survived:
- **The boolean branch removed.** The numeric blocks give the same snapshot for a boolean mask, so only time and
  memory change. `docs/REPOSITORY_AUDIT.md`'s entry for #642 measured the capture of a 4096 × 4096 mask at about
  170 ms through the blocks and 4 ms in one pass. #642's test was written to catch this: it fails if `np.isin` is
  called. Since #645 the numeric path no longer calls `np.isin`, so the guard cannot fire. The test now passes with
  the branch removed.
- **A copy of the source** gives the same store and count. Staging casts the snapshot to float32 and counts its
  nonzero values, and both read the copied bytes 2 and 255 as true. But the copy is a second array of the mask's
  size beside the preallocated snapshot, which is left unused.
- **A new array** in place of the preallocated snapshot gives the same values and also leaves the snapshot unused.

The new tests:
- **`test_boolean_mask_is_captured_without_the_numeric_block_loop`** stages a boolean H/W mask and a boolean
  singleton-channel C/Z/Y/X mask while `np.nditer`, which the numeric validation iterates with, fails the test. Each
  store must hold the mask as float32 0/1 and count its three uncertain voxels. Both cases kill the removed branch.
  The numeric path calls `np.nditer` once for a uint8 mask, so the guard reaches the loop that #645 left.
- **`test_boolean_snapshot_allocates_only_its_own_mask_sized_array`** traces the allocations of
  `_binary_mask_snapshot` for a boolean mask of 1 MiB. The snapshot must not share memory with the mask and must
  equal it, and the traced peak must be at least the mask's size and less than 1.5 times it. Today's peak is
  1,049,025 bytes. The test kills the copy, the new array and the removed branch, whose block buffers and iterator
  bring the peak to 1,641,464 bytes.

With them, all 6 mutants are killed.

## Verified, no change needed

- **A boolean snapshot is independent.** `np.not_equal` writes into the preallocated array, so a later change to the
  source does not reach the store. #642's test changes the source during each chunk write, and the regional
  memory-profile test requires the host mask to be released before the store's destination is validated.
- **Non-canonical true bytes stay true.** A boolean view whose true bytes are 2 or 255 is captured as 1, as
  #642's test requires.
- **Numeric masks keep their checks.** A uint8 or float mask still takes the blocks, which accept only 0/1 or 0/255.
  #642 changed only where the reshape happens, and the round-trip test covers the four-dimensional shapes.
- **The documented behavior matches.** `docs/REPOSITORY_AUDIT.md`'s entry for #642 describes the one-pass capture
  for boolean inputs and the bounded validation for numeric ones, as the code does.

## Observations for the owner (not changed)

- **#642's guard against numeric validation is stale.** Its test,
  `test_strided_boolean_mask_is_captured_without_numeric_validation`, still replaces `np.isin`, which the numeric
  path stopped calling in #645. This round's first test guards `np.nditer` instead. The owner may want to drop the
  `np.isin` replacement or point it at `np.nditer`. This round did not change the owner's test.

## Verification

- **The 16 modules** above give 1,313 passed and 19 skipped with the new tests, against 1,310 on `adfc6fe`, with
  the same 6 villa-dependent failures.
- **Ruff and mypy**, run on this branch at `7512469`.
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves the test
    file unchanged.
  - Mypy is clean over the worktree's 1,209 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on `adfc6fe`,
  with 8,962 passed against main's 8,959 (the new tests, three cases).
- **The 324 test modules outside the suite** give the same 23 failing ids as on `adfc6fe`, with the same 4,254
  passed, 143 skipped and 2 xfailed.
- **The module #1159 changed**, `tests/test_december_prize_draft.py`, gives 24 passed on `7512469` and on
  this branch.
- **The changed module**, `tests/test_uncertainty_handoff.py`, gives 85 passed on this branch against 82 on
  `7512469`.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `7512469`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `7512469`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #643, #645, #647, #651, #653, #655, #657, #658, #660, #661,
  #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684, #685, #688, #691, #693, #695, #698, #700, #702,
  #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744
  to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911,
  #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005
  to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123,
  #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157 and #1159.
  #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in
  6435586629, posted just after it merged. The owner's #1128, #1133 and #1143 were reviewed while open, in 6433370903,
  6434020487 and 6435586764 and #1143's later commit in 6438393083, and merged on the commits reviewed. The owner's
  #1154, still open, was reviewed in 6443043855.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
