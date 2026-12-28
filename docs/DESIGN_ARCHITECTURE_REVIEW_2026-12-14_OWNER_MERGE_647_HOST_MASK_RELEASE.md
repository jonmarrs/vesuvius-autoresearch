# Design and architecture review — the owner's #647, the host mask released before staging

Date: 2026-12-14, checked on 2026-12-27. Baseline: `c462f9c` (main after the owner's #1248).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 19:12 UTC firing on 2026-12-14. The firings from 20:12 onward are left for later rounds.
Since round #332's baseline, main gained round #332's own record and, while this round's checks ran, the owner's
#1247 and #1248. #1247 checks ink recall at a false positive limit chosen on other regions, in
`repro/sota_data/ink_agreement.py`. #1248 bounds seam path distances in `scripts/afv_generator_block_seams.py`. Each
changes its test, the repository audit and the December prize filing draft, and adds a preregistration. Neither
touches the two scripts or the 16 modules below. The full checks under Verification were run on `6da56b4`. The 16
modules and the mutants before and after the new test were run again on `f75faf9`, after #1247. Ruff, mypy, the doc
audit and the modules that read the docs were run again on `c462f9c`, after #1248.

It takes **#647** (2026-11-29), the next merge in order. It follows the owner's #612, which released the regional
uncertainty mask's device tensor before Zarr staging. After #612, two references still kept the host copy of the mask
alive while the writer used its own boolean snapshot:
- `scripts/inference/predict.py` built the `stage_mask` context inside `enter_context` and deleted `host_mask` only
  after entering it;
- `stage_mask` in `scripts/uncertainty_artifacts.py` deleted its `mask` argument only just before it yielded.

#647 builds the context first, deletes `host_mask`, and then enters it. `stage_mask` deletes `mask` right after taking
the snapshot. `docs/REPOSITORY_AUDIT.md`'s entry for #647 measured a 4096 × 4096 boolean mask: it kept 16 MiB of host
array at Zarr creation before the change and none after. #647 extended the owner's regional release test to record,
at each destination check inside `stage_mask`, whether the host array object is still alive. None of this code is
registered.

## What changed

One test added to `tests/test_regional_memory_profile.py`, at its end. No other file changed, and no owner line
changed.

This round made 7 mutants of #647's part of today's code:
- in `stage_mask`: `del mask` dropped, moved after the first destination check, or moved back to just before the
  yield, as before #647;
- in the regional caller: `del host_mask` dropped, the context entered before `host_mask` is deleted, as before #647,
  a view of the host array kept, or the host tensor kept and the array taken from it.

It ran them against the 16 test modules that reach `scripts/active_learning_sampler.py`, either regional script or
`capture_stream`: 1,317 passed and 19 skipped, with 6 ids deselected that fail on main in this container for want of
villa. Six are killed, all by the score case of the owner's release test. A view keeps the host array object as its
base, so the owner's weak reference sees it.

One survived: **the host tensor kept.** If the caller keeps the tensor that `.cpu()` returns and takes the array from
it, the array object is freed when `stage_mask` drops it, but its storage is not. The owner's test follows the array
object, so it passes while the whole host copy stays allocated through staging.

The new test, **`test_single_releases_host_mask_storage_before_the_mask_destination_is_validated`**, runs the single
regional prediction with the mask exported. Like the owner's test, it makes the host copy a distinct tensor, then
follows that tensor's storage. The storage must be gone at both of `stage_mask`'s destination checks, and the export
must be recorded as `EXPORTED`.

With it, all 7 mutants are killed.

## Verified, no change needed

- **Entering the context releases the caller's arguments.** The context manager that `contextlib.contextmanager`
  returns keeps the call's arguments only until `__enter__`, which deletes them before the generator runs. After
  `del host_mask`, the generator's frame holds the only reference, and `del mask` after the snapshot releases it.
  `ExitStack.enter_context` keeps the context manager, which no longer holds them.
- **The audit's 16 MiB is the caller's order.** With today's `stage_mask`, a 4096 × 4096 boolean NumPy mask staged
  through an `ExitStack` was traced at the first destination check. Entering first and deleting after gave 32.00 MiB,
  the mask and its snapshot. #647's order gave 16.00 MiB, the snapshot alone. Both were measured on a second run, so
  that one-time allocations were left out.
- **The other paths are unchanged.** When the sampler cannot be imported, no mask is computed, and the branch sets
  `host_mask` to `None`. A shard or a skipped export never stages a mask, and the owner's test checks that no
  destination check runs then.

## Observations for the owner (not changed)

- **`export_for_proofreader` keeps its host copy through publication.** For a CUDA tensor, it copies the mask to the
  host and keeps that copy in its own frame and in `publish_mask`'s until the store is published. A bfloat16 tensor is
  also converted to float32 there. In the repository, only tests call it, and `docs/CHECKPOINT_ANALYSIS.md` documents
  it for Python callers. If it carries large masks, it could take #647's order.

## Verification

- **The 16 modules** above give 1,318 passed and 19 skipped on this branch at `f75faf9`, against 1,317 on `f75faf9`,
  with the same 6 villa-dependent failures. On `6da56b4` they gave the same.
- **The mutants**, run again on `f75faf9`, give the same results: 6 of 7 killed on main and 7 of 7 on this branch.
- **Ruff and mypy**, run on this branch at `c462f9c`.
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves the test
    file unchanged.
  - Mypy is clean over the worktree's 1,285 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on
  `6da56b4`, with 8,981 passed against main's 8,980 (the new test).
- **The 355 test modules outside the suite** give the same 23 failing ids as on `6da56b4`, with the same 5,237 passed,
  144 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `c462f9c`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `c462f9c`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #651, #653, #655, #657, #658, #660, #661, #663, #667,
  #669, #671, #673, #675, #676, #678, #680, #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706,
  #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772,
  #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913,
  #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to
  #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123,
  #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159,
  #1161, #1163 to #1245, #1247 and #1248. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898),
  #1117 in round #319, and #1142 in 6435586629, posted just after it merged. The owner's #1128, #1133, #1143 and #1154
  were reviewed while open, in 6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later commit in
  6438393083, and merged on the commits reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
