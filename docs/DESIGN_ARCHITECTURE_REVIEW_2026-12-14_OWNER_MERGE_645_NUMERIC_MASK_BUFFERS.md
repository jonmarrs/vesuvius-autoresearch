# Design and architecture review — the owner's #645, numeric proofreader masks checked with reused buffers

Date: 2026-12-14, checked on 2026-12-27. Baseline: `9f6c1e5` (main after the owner's #1245).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 18:12 UTC firing on 2026-12-14. The firings from 19:12 onward are left for later rounds.
Since round #331's baseline, main gained round #331's own record and 84 merges of the owner's: #1154 and #1163 to
#1245. They add preregistrations, reports and research records, add or change 19 scripts,
`src/vesuvius_autoresearch/detector/metrics.py` and their tests, and bump numcodecs in `uv.lock`. None of them touches
`scripts/uncertainty_artifacts.py` or the 16 modules below. The mutants were run on `a2abda1`, round #331's merge,
whose script and modules are `9f6c1e5`'s. Everything under Verification was run on `9f6c1e5`.

It takes **#645** (2026-11-29), the next merge in order. `_binary_mask_snapshot` in `scripts/uncertainty_artifacts.py`
takes the independent boolean snapshot of a proofreader mask that `stage_mask` publishes. A numeric mask is read in
blocks of 262,144 values through `np.nditer`, and each block is checked to be encoded as 0/1 or 0/255. Before #645,
each block was copied, and two `np.isin` membership tests allocated arrays of its size, one for each encoding. #645
copies each block into one capture buffer of the mask's dtype, allocated once and no larger than the mask. The first
nonzero value fixes the encoding. Every nonzero value after it must equal it, and it must be 1 or 255. The comparison
is written into one boolean buffer, also allocated once. `docs/REPOSITORY_AUDIT.md`'s entry for #645 measured the
capture of a 4096 × 4096 mask:
- sparse float32 0/1 fell from about 80 ms to 28 ms, and its traced peak from 18.00 MiB to 17.25 MiB;
- mixed uint8 0/255 fell from 106 ms to 7 ms, and its peak from 19.25 MiB to 16.50 MiB.

#645 rewrote the owner's block test to watch the comparison buffer, and added a float32 NaN case to the mixed-encoding
test. None of this code is registered.

## What changed

Two tests added to `tests/test_uncertainty_handoff.py`, at its end. No other file changed, and no owner line changed.

This round made 14 mutants of #645's part of today's code:
- the capture buffer: a full block for any mask, a fresh copy of each block, a float64 buffer, or the block read in
  place;
- the comparison buffer: a fresh array for each block;
- the encoding: read from the start of the block, fixed again in each block, read from the source, or checked against
  1 alone;
- the check: the zero-block skip removed, the 1-or-255 test dropped or joined with `and`, the background not masked
  out, or every block compared with 1.

It ran them against the 16 test modules that reach `scripts/active_learning_sampler.py`, either regional script or
`capture_stream`: 1,313 passed and 19 skipped, with 6 ids deselected that fail on main in this container for want of
villa. Ten are killed, by the owner's block, mixed-encoding, invalid-mask, 255 and failed-write tests, and by round
#302's test of a value changed after conversion.

Four survived:
- **Three cost only memory.** A full 262,144-value block for a small mask, a fresh copy of each block, and a float64
  capture buffer give the same snapshot. But each adds a block-sized allocation that #645 was written to remove, and
  no test measured the numeric path's peak.
- **The encoding read from the source.** For a native, contiguous mask the iterator hands over a view of the caller's
  array. If the caller changes a valid value after conversion, the mutant reads the new value and rejects a snapshot
  whose converted values were valid. Round #302's test covers the opposite change, which both versions reject.

The new tests:
- **`test_numeric_snapshot_allocates_one_block_of_each_buffer_sized_to_the_mask`** traces the snapshot of a
  three-block uint8 0/255 mask, a three-block float32 0/1 mask and a 1,000-value float64 mask. The peak must be at
  least the snapshot plus one capture block and one comparison block, each no larger than the mask, and under that
  plus 64 KiB. Today's peaks are 2.7 to 3.2 KB over it. A copy per block adds a whole block, the float64 buffer adds
  1.75 MiB on the uint8 mask, and full blocks for the small mask add over 2 MiB.
- **`test_a_value_changed_to_an_invalid_one_after_conversion_is_not_read_back`** changes a 1 to 7 after the
  conversion. The store must hold the converted 1 and count one uncertain voxel.

With them, all 14 mutants are killed.

## Verified, no change needed

- **The same masks are accepted.** Before #645, every value had to be in {0, 1}, or every value in {0, 255}. Now
  every nonzero value must equal the first, which must be 1 or 255. Both accept exactly the masks whose nonzero values
  are all 1 or all 255.
- **Non-finite values are rejected wherever they fall.** NaN counts as nonzero and equals nothing, and an infinity is
  neither 1 nor 255. The owner's tests cover a NaN-filled mask and a NaN after a 1 in a later block. A negative zero
  counts as background, as it did before.
- **Skipping the leading zero blocks loses nothing.** Until the first nonzero value, every block holds only zeros. The
  block where it is found is checked in full, including the values before it.
- **Other dtypes never reach the loop.** `stage_mask` rejects any dtype that is not boolean, integer or float before
  the snapshot, and a boolean mask takes #642's single pass.
- **The audit entry's peaks are this layout.** The snapshot of a 4096 × 4096 mask is 16 MiB. One float32 capture
  block and one comparison block add 1.25 MiB, giving 17.25 MiB. One uint8 capture block and one comparison block
  add 0.50 MiB, giving 16.50 MiB.

## Observations for the owner (not changed)

None this round. Round #330 already noted that #642's test still replaces `np.isin`, which #645 took out of the loop.

## Verification

- **The 16 modules** above give 1,317 passed and 19 skipped with the new tests, against 1,313 on `9f6c1e5`, with the
  same 6 villa-dependent failures.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves the test
    file unchanged.
  - Mypy is clean over the worktree's 1,285 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on
  `9f6c1e5`, with 8,980 passed against main's 8,976 (the new tests, four cases).
- **The 355 test modules outside the suite** give the same 23 failing ids as on `9f6c1e5`, with the same 5,237 passed,
  144 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `9f6c1e5`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `9f6c1e5`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #647, #651, #653, #655, #657, #658, #660, #661, #663, #667,
  #669, #671, #673, #675, #676, #678, #680, #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706,
  #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772,
  #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913,
  #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to
  #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123,
  #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159,
  #1161 and #1163 to #1245. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round
  #319, and #1142 in 6435586629, posted just after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed
  while open, in 6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged
  on the commits reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
