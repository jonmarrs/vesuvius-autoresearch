# Design and architecture review — the owner's #640, regional uncertainty masks kept boolean until staging

Date: 2026-12-14, checked on 2026-12-21. Baseline: `fb45107` (main after the owner's #1157).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 15:12 UTC firing on 2026-12-14. The firings from 16:12 onward are left for later rounds.
Since round #328's baseline, main gained round #328's own record and tests and, while this round's checks ran, seven
of the owner's merges:
- #1128, #1133 and #1143: the look page's First Letters list and findings 148 and 149, under `repro/first_letters/`;
- #1153 and #1155: the December prize filing draft and the repository audit, with the draft's test;
- #1156 and #1157: two fiber checks, in `scripts/afv_generator_block_seams.py` and `scripts/afv_generator_join_line.py`.

None touches the code below or the 16 modules below. The mutants were run on `f08cfd4`, whose code is `360c402`'s. Of
the 16 modules, only `tests/test_volume_inference_contracts.py` differs there, without round #328's tests, which do
not reach the code below. The full checks under Verification were run on `360c402`. The nine test modules the
owner's merges changed or added, the doc audit, the modules that read the docs, ruff and mypy were run again on
`fb45107`.

It takes **#640** (2026-11-29), the next merge in order. Single-model regional prediction scores its uncertain
pixels with `identify_uncertain_patches` in `scripts/active_learning_sampler.py`, copies the mask to the host and
stages it as a proofreader store. The scorer returned a float32 0/1 mask, four bytes a pixel, and the writer then
built its own boolean snapshot of it. #640 added a keyword-only `as_bool` option: both of the scorer's paths, the
blocks that #636 added and the general one, return a boolean mask when it is set. `scripts/inference/predict.py`
now sets it. The default return stays float32, and the store keeps its float32 0/1 encoding.

#640 ran #636's test, `test_large_regional_uncertainty_bounds_entropy_scratch`, for both mask types. It requires the
block path's mask to have the requested type, its reference from the general path to be float32, and the two to
agree exactly. #640 also made the regional memory-profile test,
`test_single_releases_normalized_tensors_after_last_device_use`, require the mask staged from a scored region to be
boolean. None of this code is registered.

## What changed

No code and no test changed. This record is the round's only file.

This round made 6 mutants of #640's part of today's code:
- in the shared choice of type: always float32, or always boolean;
- in the block path: the mask allocated as float32 whatever was asked;
- in the general path: the mask converted to float32, or to boolean, whatever was asked;
- in the regional command: no boolean mask requested.

It ran them against the 16 test modules that reach `scripts/active_learning_sampler.py`, either regional script or
`capture_stream`: 1,306 passed and 19 skipped, with 6 ids deselected that fail on main in this container for want of
villa. **All 6 are killed**, by the two tests #640 changed. Its large-map test kills the three that change a default
mask or the block path's requested one. The regional test kills the three that leave the command's staged mask
float32: always float32, the general path converted to float32, and no boolean mask requested. No test was needed.

## Verified, no change needed

- **The decisions are unchanged.** The large-map test compares the boolean mask, cast to float32, with the general
  path's float32 mask exactly, for a map scored in two blocks, of 262,144 and 512 elements.
- **The store keeps its encoding.** The writer publishes any binary mask, boolean ones included, as a bare float32
  0/1 Zarr array with chunks of 1 × 64 × 64. `tests/test_uncertainty_handoff.py`'s
  `test_binary_masks_round_trip_with_declared_axes` requires this for boolean, uint8 and float32 masks, and
  `docs/CHECKPOINT_ANALYSIS.md` states it.
- **Only the regional command asks for a boolean mask.** It is the scorer's only caller outside the tests, and the
  default stays float32, which the large-map test requires of the general path.
- **The guide matches.** `docs/VOLUME_INFERENCE.md` says that single-model prediction releases the uncertainty mask
  tensor after copying it to the host and before staging its store, which holds for the boolean mask.

## Observations for the owner (not changed)

- **None this round.**

## Verification

- **The 16 modules** above give the same 6 villa-dependent failures, with 1,310 passed and 19 skipped, on `360c402`
  and on this branch.
- **Ruff and mypy**, run on this branch at `fb45107`.
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,209 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, gives the same 405 failing ids on `360c402` and on this branch, with the same
  8,959 passed.
- **The 319 test modules outside the suite** give the same 23 failing ids on `360c402` and on this branch, with the
  same 4,183 passed, 143 skipped and 2 xfailed.
- **The nine test modules the owner's merges changed or added** give 178 passed and 2 skipped on `fb45107` and on
  this branch.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `fb45107`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `fb45107`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #642, #643, #645, #647, #651, #653, #655, #657, #658, #660,
  #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684, #685, #688, #691, #693, #695, #698, #700,
  #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740,
  #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902,
  #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001,
  #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to
  #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153 and #1155 to
  #1157. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in
  6435586629, posted just after it merged. The owner's #1128, #1133 and #1143 were reviewed while open, in 6433370903,
  6434020487 and 6435586764 and #1143's later commit in 6438393083, and merged on the commits reviewed. The owner's
  #1154, still open, was reviewed in 6443043855.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
