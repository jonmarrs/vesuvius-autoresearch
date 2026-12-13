# Design and architecture review — the owner's #613, releasing the production export arrays after their last use

Date: 2026-12-13. Baseline: `27a7aa5` (main after the owner's #1000).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 17:12 UTC firing on 2026-12-13. The firings from 18:12 to 20:12 that day are left for later
rounds. Since round #306's baseline, main gained round #306's own record, #999, and the owner's #1000, which has the
confirmation audit hash and parse the same captured copies of its logs. Neither touches production prediction.

It takes **#613** (2026-11-26), the next merge in order. Production prediction quantized the normalized probability
array to a uint8 image, then kept both arrays while it staged the Zarr store and the completion metadata. It took
the metadata's mean and maximum from the normalized array at that late point. #613 changed
`scripts/production_predict.py` in three places:
- **the statistics.** The mean and maximum are taken into `ink_stats` right after quantization.
- **the normalized array.** `final_prob` is deleted before the Zarr store is staged.
- **the uint8 image.** `final_uint8` is deleted once the store is prepared, before the metadata is staged.

Its audit entry gives 64 MiB and 16 MiB of host storage for the two arrays at 4096 by 4096. #613 added
`test_production_releases_host_arrays_after_their_last_use` to `tests/test_production_predict.py`. The test reads
both arrays through weak references when the store is requested and when the metadata is requested. It also checks
the store's pixels and the published statistics.

The release of the image also depends on `stage_vc3d_zarr` in `scripts/inference/predict.py`, which drops its own
reference to the array before it yields. That predates #613. One later merge changed what the normalized array is:
- **#660** (`01d58e7`, "Reuse blend accumulators in complete predictions") divides the blend in place, so on CPU
  the normalized array shares the accumulator's storage.

All three of #613's lines are still in place. None of this code is registered.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made 8 mutants of today's code, aimed at #613's part of it. It ran them against the 1,122 passing tests of
18 modules that run regional and production inference or check their outputs, with 6 villa-dependent ids
deselected. Each of those fails on main too.

#613's test kills all 8:
- **the normalized array kept**, or deleted **after the store is entered** or **after both stages**;
- **the uint8 image kept**, or deleted **after the metadata stage is entered** or **after both stages**;
- **the statistics taken from the uint8 image**;
- **the store keeping its own reference** through its `yield`.

With #613's test deselected, the other modules kill none of the 8. #613's test is the only one that pins these
lifetimes and the published statistics, and it pins all of them, so no test is added.

## Verified, no change needed

- **The order.** Quantization is the normalized array's last use apart from the statistics, which are taken next.
  The array is deleted before the plan is revalidated and the store is staged. The image is deleted as the first
  statement inside the stage, after `stage_vc3d_zarr` has written it and dropped its own reference.
- **On CPU** the normalized array shares the blend accumulator's storage since #660, and `del full_prob` frees
  nothing. `del final_prob` then frees that storage too. With a separate device, the accumulator goes with
  `del full_prob` and the host copy with `del final_prob`.
- **64 MiB and 16 MiB.** The normalized array is float32 and the image uint8 at the region's size, so at 4096 by
  4096 they hold 64 MiB and 16 MiB, as the audit entry gives.
- **The statistics.** `ink_stats` holds two Python floats, so it keeps nothing of the array alive. The fixture's
  published mean and maximum are 0.5 and 0.5, from the normalized array, not the image.
- **The doc.** `docs/VOLUME_INFERENCE.md` says production computes the statistics and releases the normalized array
  before Zarr staging, and releases the uint8 image before `metadata_ready`, once the store is staged. That matches
  the code.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 18 modules** above give 1,122 passed and 20 skipped, with the same 6 villa-dependent failures as on main.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,180 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 265 modules, was first run on both sides at once. Seven tests that refuse to start beside
  another GPU job then failed, five on main and two on this branch. Their two modules, rerun alone, give 43 passed
  on each side. Counting them that way, both sides have the same 397 failing ids and 8,095 tests passed.
- **The 318 test modules outside the suite** give the same 23 failing ids as on `27a7aa5`, with the same
  3,906 passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 40 failing ids as on
  `27a7aa5`, with the same 735 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `27a7aa5`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The command is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Owner PRs.** This session reviewed the owner's #1000 with a comment only, before the owner merged it. The owner's
  last commit there adopted both of its optional notes: a test that replaces the sprint log, and an error that names
  the original log rather than its temporary copy.
- **Merged since round #232's baseline, and not reviewed:** #614 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994 and #996 to #998.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
