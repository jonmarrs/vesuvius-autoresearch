# Design and architecture review — the owner's #612, releasing the uncertainty mask tensor before Zarr staging

Date: 2026-12-13. Baseline: `4cf8c4f` (main after the owner's #998).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 16:12 UTC firing on 2026-12-13. The firings from 17:12 to 19:12 that day are left for later
rounds. Since round #305's baseline, main gained round #305's own record, #995, and six of the owner's merges: #991,
which keeps every scored directory in the arm coverage audit, #993, #994, #996 and #997, which tighten the render
provenance checks, and #998, which keeps confirmation sprint logs under the requested directory. None of them
touches the single-model command or its tests.

It takes **#612** (2026-11-26), the next merge in order. After uncertainty scoring, single-model prediction copied
the mask to the host inside the call that staged it, and deleted the device mask only after the Zarr store was
written. #612 changed `scripts/inference/predict.py` in three places:
- **the host copy.** The scorer's result is named `device_mask`. It is copied to the host as `host_mask`, and the
  device mask is deleted before staging.
- **after staging.** The host mask is deleted where the device mask was.
- **after a failed import.** The handler sets `host_mask = None`.

Its audit entry gives 64 MiB for a 4096-by-4096 float32 mask when the device and host copies are distinct. #612
extended #611's `test_single_releases_normalized_tensors_after_last_device_use` in
`tests/test_regional_memory_profile.py`. The test now reads the mask's storage through a weak reference when the
stage is requested, and requires the host mask to be gone when metadata is ready.

Two later merges reshaped the block:
- **#640** (`6cb66af`, "Keep regional uncertainty masks boolean until staging") asks the scorer for a boolean mask.
- **#647** (`fe4f082`, "Release the host uncertainty mask after capture") creates the stage first, deletes the host
  mask, and only then enters the stage, so the command's own reference is gone before the stage takes its snapshot.
  Its test change requires the host mask to be gone at both of the stage's destination checks.

The device mask, its host copy, its delete before staging and the handler's assignment are #612's and still in
place. None of this code is registered.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made 7 mutants of today's code, aimed at #612's part of it. It ran them against the 1,122 passing tests of
18 modules that run regional inference or check its outputs, with 6 villa-dependent ids deselected. Each of those
fails on main too.

The test that #611 added and #612, #640 and #647 extended kills 6 of them:
- **the device mask kept** until the command returns;
- **the device mask deleted after the stage is created**, or **after it is entered**;
- **the host mask kept**;
- **the host mask deleted after the stage is entered**, or **after the threshold is recorded**.

The seventh, **no reset after a failed import**, survives and is equivalent. Since #647, nothing that can raise
`ImportError` runs while `host_mask` is bound. The scorer's import comes before it. Creating the stage only builds
the generator, and its body, including the Zarr writer, runs once the stage is entered, after `del host_mask`. So the
handler's `host_mask = None` binds a name that nothing reads.

With #612's test deselected, the other modules kill none of the 7.

## Verified, no change needed

- **The order.** The device mask is deleted right after its host copy, before the stage is created. The host mask is
  deleted before the stage is entered. Entering drops the stage's saved arguments, and the stage drops its own
  reference once it has taken its boolean snapshot. That snapshot is then the only copy while the Zarr store is
  written.
- **On CPU** the NumPy mask shares the tensor's storage, so the device delete frees nothing there, as #612's
  description and `docs/VOLUME_INFERENCE.md` say. Since #647 the shared storage goes once the snapshot is taken.
- **16 MiB.** #640 made the mask boolean, so a 4096-by-4096 mask now holds 16 MiB rather than #612's 64 MiB. #640's
  audit entry records that drop.
- **Shards and skipped uncertainty** score no mask. #612's test covers both, and its stage observer records no call.
- **The test's check is strict.** It reads the device mask's storage when the stage is requested, which is earlier
  than the snapshot. A device delete just after the stage is created frees the tensor before the snapshot too, but
  the test still fails it. That is stricter than the memory effect needs, and keeps the order pinned.
- **The doc.** `docs/VOLUME_INFERENCE.md` says the mask tensor is released after its host copy and before Zarr
  staging. That matches the code.

## Observations for the owner (not changed)

- **The handler's `host_mask = None` has been dead since #647.** It is harmless. If the handler is next touched, the
  line could go, since nothing after it reads `host_mask`.

## Verification

- **The 18 modules** above give 1,122 passed and 20 skipped, with the same 6 villa-dependent failures as on main.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,180 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 265 modules, gives the same 397 failing ids as on `4cf8c4f`, with the same 8,091 tests
  passed.
- **The 318 test modules outside the suite** give the same 23 failing ids as on `4cf8c4f`, with the same
  3,906 passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 40 failing ids as on
  `4cf8c4f`, with the same 735 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `4cf8c4f`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The command is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #613 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994 and #996 to #998.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
