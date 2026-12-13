# Design and architecture review — the owner's #611, releasing the normalized regional tensors

Date: 2026-12-13. Baseline: `b9eb95f` (main after round #304's #992).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 15:12 UTC firing on 2026-12-13. The firings that queued from 13:12 on 2026-12-07 to 14:12 on
2026-12-13 are left for later rounds. Since round #304's baseline, main gained the owner's #990, which requires a
replicated group before writing a noise-floor report, and #992, round #304's own record.

It takes **#611** (2026-11-26), the next merge in order. After blend normalization, single-model prediction copied
the normalized ink and fiber tensors to the host and kept both tensors until it returned. Uncertainty scoring read
the ink tensor while the outputs were staged. #611 changed `scripts/inference/predict.py` in four places:
- **the ink tensor.** After its host copy, the command keeps it under a second name,
  `uncertainty_input = full_prob_ink if export_uncertainty else None`, and deletes the original.
- **the fiber tensor.** It is deleted after its host copy.
- **after scoring.** The second name is cleared as soon as the scorer returns.
- **after a failed import.** If the scorer cannot be imported, the second name is cleared in the handler.

Scoring runs when the second name is set. Its audit entry gives 64 MiB per 4096-by-4096 float32 plane when the device
and host copies are distinct. #611 added `test_single_releases_normalized_tensors_after_last_device_use` to
`tests/test_regional_memory_profile.py`, for skipped uncertainty, a complete mask and a shard. It gives the host
copies of the normalized planes their own storage, as a CUDA transfer would, and reads each plane's storage through a
weak reference at scoring and at two profiling phases: when inference completes and when metadata is ready.

Three later merges reshaped the scoring block:
- **#612** (`1cf3a9e`, "Release the uncertainty mask tensor before Zarr staging") copies the mask to the host right
  after scoring and deletes the device mask before staging.
- **#640** (`6cb66af`, "Keep regional uncertainty masks boolean until staging") asks the scorer for a boolean mask.
- **#647** (`fe4f082`, "Release the host uncertainty mask after capture") deletes the host mask once its stage has
  captured it.

The second name, its clearing after scoring and in the handler, and both deletes are #611's and still in place.
None of this code is registered.

## What changed

### A test that the ink tensor is gone at the mask's host copy and after a failed import

This round made 12 mutants of today's code, aimed at #611's part of it. It ran them against the 1,120 passing tests
of 18 modules that run regional inference or check its outputs, with 6 villa-dependent ids deselected. Each of those
fails on main too.

#611's test kills 8 of them. They keep either tensor, or delete it only after the completion sample. They set the
second name without a planned export, with either condition. Or they keep the ink tensor after scoring, or score a
clone of it. Four survived.

Three of the survivors are not equivalent. Each keeps the ink tensor alive where #611 does not, 64 MiB for a
4096-by-4096 region:
- **cleared after the mask copy**: the ink tensor is still alive while the mask is copied to the host;
- **cleared after staging**: it is also alive through the mask's Zarr staging;
- **kept after a failed import**: it stays alive through metadata staging and coherence scoring.

#611's test observes the tensor at scoring and when metadata is ready, and never imports the scorer unsuccessfully,
so it cannot see these. The fourth survivor is equivalent: **the condition on the flag**, as before #611. The second
name is set exactly when the flag is, and nothing clears it before the condition.

One test is appended to `tests/test_regional_memory_profile.py` under a section comment.
**`test_single_drops_the_ink_tensor_before_the_mask_copy_or_after_a_failed_import`** gives the host copies of the
normalized planes their own storage, as #611's test does, and watches the ink plane's storage through a weak
reference:
- **with the scorer**, it requires the storage to be gone when the mask is copied to the host and when the metadata
  is staged, and the mask to be exported;
- **with the scorer's module set to `None` in `sys.modules`**, so its import fails, it requires the storage to be gone
  when the metadata is staged, and the export to be recorded as unavailable.

The new test alone kills 5 mutants: the three survivors, the ink tensor kept, and the ink tensor kept after scoring.
With it in the modules, 11 of the 12 are killed, and only the equivalent one survives. With #611's test deselected,
the other modules kill only the second name set without a planned export, 1 of the 12.

No code changed. No defect was found.

## Verified, no change needed

- **64 MiB.** Each normalized plane is float32 at the region's size, so a 4096-by-4096 plane holds 64 MiB, as #611's
  entry gives.
- **On CPU** the host arrays share the tensors' storage, as `docs/VOLUME_INFERENCE.md` says. The release then matters
  once the host arrays are gone: the command deletes the ink array after its statistics, before scoring.
- **Shards and skipped uncertainty** plan no export, so the second name is never set and the ink tensor goes with its
  host copy. #611's test covers both.
- **The doc.** `docs/VOLUME_INFERENCE.md` says the tensor is released as soon as scoring ends, then the mask tensor
  after its host copy and before Zarr staging. That matches the code since #612.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `tests/test_regional_memory_profile.py` gives 39 passed against 37, with the same
  villa-dependent failure as on main.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. The touched module is
    format-clean.
  - Mypy is clean over the worktree's 1,180 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 262 modules, gives the same 397 failing ids as on `b9eb95f`, with 8,005 tests passed
  against 8,003.
- **The 321 test modules outside the suite** give the same 23 failing ids as on `b9eb95f`, with the same
  3,937 passed, 147 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 40 failing ids as on
  `b9eb95f`, with the same 735 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `b9eb95f`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The command is unchanged.** Its mutants were run in worktrees, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #612 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928 and
  #930 to #990.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
