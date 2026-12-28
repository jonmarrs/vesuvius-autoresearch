# Design and architecture review — the owner's #663, shard blends divided in place through bounded scratch

Date: 2026-12-15, checked on 2026-12-28. Baseline: `79573ca` (main after round #340's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 03:12 UTC firing on 2026-12-15. The firings from 04:12 onward are left for later rounds.
Since round #340's baseline, main gained the owner's #1260 and round #340's own record.

It takes **#663** (2026-11-30), the next merge in order. `normalize_blend` in
`src/vesuvius_autoresearch/core/inference.py` divides a blend's accumulated values by its weights, and by one where a
shard's pixel has no positive weight. #660 let a complete prediction divide its values in place. For a shard, the
`reuse_values` keyword still made a new denominator plane. #663 divides a shard's values in place too, block by block,
when both planes are contiguous float32 on CPU or CUDA, of one shape and without gradients. A new helper,
`_normalize_shard_in_place`, reuses one denominator and one mask of at most a block, 1024 by 1024 elements, for every
block, and `_select_shard_block` writes each block's selection. Both regional commands already passed the keyword for
their ink and fiber planes, so their shards now divide in place. `docs/REPOSITORY_AUDIT.md`'s entry for #663 measured
5 MiB of allocation for a 4096-by-4096 plane, against about 65 MiB before, with every value the same.

#663 made the owner's tests of gradients, forward gradients, broadcasting and promotion pass the keyword and require
a new plane, and ran the bounded-mask test with and without it. With it, that test requires the values plane back,
one block of scratch, the weights unchanged, and a weight that is not finite in the last block refused before any
value is divided. The preview test now requires both regional commands' planes to be divided in place for a shard as
well. None of this code is registered.

## What changed

Two tests (3 cases) added to `tests/test_volume_inference_contracts.py`, at its end. No other file changed, and no
owner line changed.

This round made 19 mutants of #663's code and ran them against the 50 test modules round #339 used: 2,300 passed and
28 skipped, with the same 155 ids deselected that fail or error on main in this container for want of villa.
Seventeen are killed:
- **the in-place path taken without the keyword**, by the owner's test that a shard's quotient reuses its
  denominator's storage by default;
- **the keyword alone deciding**, **a strided plane of either kind divided in place**, and **planes of two shapes
  divided in place**, by #663's tests of gradients and broadcasting and the owner's test of strided planes;
- **any dtype shared by both planes divided in place**, by round #328's test of integer planes, which then raise;
- **the scratch the whole plane**, **the values divided by the raw weights**, **a copy returned**, **zero weights
  counted as covered**, **a float mask**, **a float64 denominator**, **a new mask or denominator for each block**,
  **the quotient written into the scratch** and **the default path's blocks not selected**, by #663's bounded-mask
  test;
- **the whole mask passed for every block**, by the same test: PyTorch resizes the mask to the short last block, and
  the test's records of that one mask then all have the last block's length.

Two survived:
- **The scratch always a full block.** A plane smaller than one block would take a 4 MiB denominator and a 1 MiB mask
  instead of scratch of its own size. Its values are the same. The bounded-mask test's plane is larger than a block.
- **The whole denominator passed for the short last block.** PyTorch resizes the denominator to the block's length,
  warning that the resize is deprecated and that a future release will not resize such outputs. The values are the
  same today, and the test's records of the selections do not include their lengths.

The new tests:
- **`test_small_shard_divides_in_place_with_scratch_no_larger_than_the_plane`**, a 3-by-5 plane of positive,
  negative and zero weights: one comparison into 15 bytes of mask, one selection into 60 bytes of denominator, the
  values plane back, the plain quotient to the bit and the weights unchanged;
- **`test_shard_blocks_write_only_their_own_slice_of_the_scratch`**, with and without the keyword, on a plane of one
  block and 1,024 elements: no warning, comparisons and selections that write 1,048,576 and then 1,024 elements, a
  1 MiB mask, a 4 MiB denominator in place or a whole-plane one without the keyword, and the plain quotient.

With them, all 19 mutants are killed.

## Verified, no change needed

- **The checks come first.** Both planes are checked finite before any block is divided, so a refused shard is left
  as it was. #663's test puts a weight that is not finite in the last block and finds every value unchanged.
- **The weights are read, not written.** Each block's selection is written to the scratch, and the coverage fraction
  and the exported weights are read from the weights afterwards. With fiber, both planes are divided by the same
  weights.
- **The planes are independent, as the docstring requires.** Each regional command allocates its ink, fiber and
  weight planes separately, so no values plane shares storage with the weights.
- **The values are the old ones.** Each block divides by the same selected denominator the whole-plane path made, so
  the published planes and the shards' weights are unchanged. The shards publish normalized planes with their
  weights, as before; nothing reads the raw sums.
- **The scratch is bounded.** A 4 MiB float32 denominator and a 1 MiB mask, 5 MiB as the audit entry says, are made
  on the weights' device once and reused for every block.
- **Other planes keep plain division.** Gradients, forward gradients, broadcasting, promotion, strides and integer
  planes still get a new quotient. Other floating planes of one dtype would divide exactly in place too, but only
  float32 is reused, as the owner's comment states; the commands accumulate shards in float32, so nothing depends on
  it.

## Observations for the owner (not changed)

None this round. This container has no GPU, so the CUDA path is checked only through its CPU twin.

## Verification

- **The 50 modules** above give 2,303 passed and 28 skipped on this branch, against 2,300 on `79573ca`, with the
  same 155 villa-dependent failing or erroring ids.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes none of the
    added lines. It would reformat 4 places in the owner's lines of the test file, as it does on main.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on
  `79573ca`, with 9,011 passed against main's 9,008 (the new tests, 3 cases).
- **The 363 test modules outside the suite** give the same 23 failing ids as on `79573ca`, with the same
  5,392 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `79573ca`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `79573ca`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **Main moved during validation.** The owner's #1262 merged while the full runs above were on `79573ca`. It
  releases fitted fiber blocks in the seam-repair runner, and touches neither the inference helpers nor their tests.
  On its merge, `7c8410c`, the 24 doc modules and the doc audit were run again with this record in place, and the 50
  modules above, with the runner's test module, with the new tests. They give the same failing ids as main there, the
  same passed counts but for the new tests, and the same unresolved references.
- **Merged since round #232's baseline, and not reviewed:** #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883,
  #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991,
  #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to
  #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140,
  #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247 to #1249, #1251 to #1253, #1260,
  #1262. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in
  6435586629, posted just after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed while open, in
  6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged on the commits
  reviewed. #1253 was reviewed while open, in 6522923273, and merged with one more commit, which loads
  `repro/new_reconstruction/compare.py` by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
