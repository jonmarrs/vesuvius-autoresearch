# Design and architecture review — the owner's #608, bounding the proofreader mask's staging allocations

Date: 2026-12-07. Baseline: `f10268b` (main after round #301's #925).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 10:12 UTC firing on 2026-12-07, which queued while this session was idle. The firings from
11:12 to 16:12 are left for later rounds. Since round #301's baseline, main gained only #925, round #301's own record.

It takes **#608** (2026-11-26), the next merge in order. Before it, `stage_mask` in `scripts/uncertainty_artifacts.py`
copied the whole mask, ran `np.isin` over every value once per encoding, and compared the copy with zero. That made
several whole-mask temporaries before the boolean snapshot it publishes. #608 moved the work into
`_binary_mask_snapshot`:
- **blocks.** It iterates the mask with a buffered `np.nditer`, at most 262,144 elements per block, in C order.
- **one capture per block.** It copies each block once, then validates and converts that copy. Its comment: "Validate
  and convert the same captured values, even for direct views."
- **one encoding.** It tracks whether 0/1 or 0/255 still holds across all the blocks seen so far, so a mask that mixes
  them across blocks is refused.
- **one snapshot.** It writes each block's `!= 0` into a preallocated boolean array.

#608 also added two tests to `tests/test_uncertainty_handoff.py`:
- **`test_proofreader_mask_validates_in_bounded_blocks`** uses a byte-swapped, strided mask, so the iterator buffers
  it. It checks the block sizes and the stored voxels.
- **`test_mixed_mask_encodings_across_blocks_preserve_existing_store`** checks that a 1 in the first block and a 255
  in the last are refused, and that the previous store survives.

Two later merges rewrote the function:
- **#642** (`14a482d`, "Capture boolean proofreader masks in one pass") converts a boolean mask directly.
- **#645** (`72af465`, "Reuse numeric proofreader mask validation buffers") reuses one capture buffer and one
  validation buffer across blocks. It also fixes the encoding from the first nonzero value, instead of running
  `np.isin` twice.

#645 also changed #608's tests: the first now counts the blocks through `np.not_equal`, and the second is
parametrized over three mixtures, one with a NaN. The blocks, the per-block capture and the cross-block encoding are
#608's and still in place. None of this code is registered.

## What changed

### A test that a block's encoding is checked on the values that were converted

This round made 8 mutants of today's snapshot, aimed at #608's part of it. It ran them against the 599 passing tests
of seven modules that stage proofreader masks or run the regional uncertainty export, with 3 villa-dependent ids
deselected. Each of those fails on main too.

Five were killed, and #608's two tests alone kill each of them:
- blocks as large as the mask;
- the encoding fixed per block instead of across the mask;
- the iteration stopped at the first block without foreground;
- only the block that fixes the encoding checked;
- conversion stopped after the first checked block.

Three survived.
- **Each block allocated afresh**, for the capture or for the validation. These two are equivalent for #608, whose
  own capture was a fresh `copy()` of each block. The buffers' reuse is #645's, and is left to its round (see below).
- **The live source validated instead of the captured copy.** This one is not equivalent. For a native, contiguous
  mask, `np.nditer` yields views of the caller's array, not buffers. Without the capture, a value that changes after
  conversion is validated in its new form, while the old one is what was converted and gets published. A mask that
  another thread or a shared tensor is still writing could then publish a value that was never checked.

The new test, **`test_a_value_changed_after_conversion_is_still_validated_as_converted`**, is appended to
`tests/test_uncertainty_handoff.py` under a section comment. It stages a native `uint8` mask holding a 7, and wraps
`np.not_equal` so the 7 becomes a 1 straight after conversion. It requires:
- the export refused;
- exactly one converted foreground voxel;
- the previous store intact and alone in the directory.

The new test alone kills the survivor. With #608's two tests deselected, the other modules kill none of the 8.

No code changed. No defect was found.

## Verified, no change needed

- **The bound holds today.** For a sparse 4096-by-4096 float32 mask, the snapshot's traced peak is 17.3 MiB, of
  which 16 MiB is the boolean result. #608's entry gives about 18 MiB, with a copy per block.
- **Validation precedes staging.** `stage_mask` builds the snapshot before it validates the destination or opens a
  staging directory, so a refused mask leaves the previous store as it was.
- **Iteration order.** The mask and the snapshot are iterated together in C order, so each block's values land in
  the same positions however the input is strided.

## Observations for the owner (not changed)

- **A buffer-reuse check that cannot fail.** #645's form of `test_proofreader_mask_validates_in_bounded_blocks`
  asserts `checked[0].base is checked[1].base` for the validation buffer. A mutant that allocates a fresh validation
  array per block survives it, because two fresh arrays both have `base` None. Requiring the base to be the same
  non-None array would pin the reuse #645 describes. This is left to #645's round.

## Verification

- **The touched module.** `tests/test_uncertainty_handoff.py` gives 77 passed against 76, with no failures.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. The touched module is
    format-clean.
  - Mypy is clean over the worktree's 1,153 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `f10268b`, with 7,251 tests passed
  against 7,250.
- **The 332 test modules outside the suite** give the same 23 failing ids as on `f10268b`, with the same 4,069
  passed, 150 skipped and 3 xfailed.
- **The baseline.** `f10268b` has the same tree as round #301's branch, because #925 merged with nothing else on main.
  Its runs on that branch are the baseline here.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `f10268b`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The staging code is unchanged.** Its mutants were run in worktrees, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #609 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #901, #908 to #911, #913, #915, #918 to #920, #922 and #923.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
