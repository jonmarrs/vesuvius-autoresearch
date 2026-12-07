# Design and architecture review — the owner's #604, releasing the regional blend buffers before the preview

Date: 2026-12-07. Baseline: `2a37c44` (main after round #297's #916).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 06:12 UTC firing on 2026-12-07, which queued while this session was idle. The firings from
07:12 to 12:12 are left for later rounds. Since round #297's baseline, main gained:
- **#915**, merged by the owner and listed below;
- **#916**, round #297's own record.

It takes **#604** (2026-11-26), the next merge in order. At the `inference_complete` observation, both regional
commands still held their blend-weight tensor, and the ensemble also held its raw ink and fiber planes. #604 changed:
- **`scripts/inference/ensemble_predict.py`:** `del full_ink` after the ink plane is normalized and copied to the
  host, `del full_fiber` after the fiber plane, and `del weights` after the coverage is computed;
- **`scripts/inference/predict.py`:** `del full_weight` after the coverage is computed.

In both commands, a shard now takes its host copy of the weights, `blend_weights`, before the release. Before #604,
the copy was taken at export. A complete run keeps no weights.

#604 also added a sentence to `docs/VOLUME_INFERENCE.md` and widened its `inference_complete` row. It added a test to
`tests/test_regional_memory_profile.py`, for both commands, complete and sharded. The test takes weak references to
the weight tensor and to the storage of the weights and of each raw plane, and checks them at `inference_complete`.

`cd5dde0` later made normalization divide in place, and changed the test, which is now
`test_regional_blend_buffer_lifetime_before_preview`. On CPU, each host array is now a view of the plane it was
normalized in, so the test expects the raw planes' storage to stay alive. It still requires the weight tensor gone,
and its storage gone for a complete run. None of this code is registered.

## What changed

### The ensemble's planes after their host copy (`tests/test_regional_memory_profile.py`)

This round made 9 mutants of #604's releases. It ran them against the 847 passing tests of the 11 modules that run
the regional commands, with 3 villa-dependent ids deselected. Each of those fails on main too.

Seven were killed:
- either command keeping its weight tensor;
- either command taking a host copy of the weights for a complete run as well;
- either command copying the shard's host weights instead of taking a view;
- the ensemble releasing its weights after the `inference_complete` sample.

Two survived, and neither is equivalent: **the ensemble keeping its raw ink plane, or its raw fiber plane, after the
host copy.** On CPU the host array is a view of that plane, so keeping it holds no extra storage, and the test above
expects the storage alive either way. On CUDA, `.cpu()` copies, and the kept device plane would stay resident through
the preview, the exports and the metadata. That is the buffer #604 set out to release.

The single-model command has the same release, from `c591168` ("Release normalized regional tensors after their last
device use"). Its test, `test_single_releases_normalized_tensors_after_last_device_use`, makes `.cpu()` return a copy
for the normalized planes, as a CUDA transfer does. The ensemble had no such test.

One new test kills both. **`test_ensemble_releases_normalized_planes_once_copied_to_the_host`**, complete and sharded,
does the same for the ensemble. It wraps `normalize_blend` to take weak references to each normalized plane's storage.
It also makes `.cpu()` return a copy for those planes only. It then requires:
- exactly two host copies, ink and fiber;
- both planes' storage gone at `inference_complete` and at `metadata_ready`;
- every saved ink and fiber probability, the shard's weights covering part of the region, and no weight file for a
  complete run.

Run alone against the 9 mutants, it kills the 2 survivors and the ensemble's host copy for a complete run. With the
new test in the 11 modules, all 9 are killed.

The module was format-clean, and stays so. The new test is appended, and the owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **The shard's weights are taken before the release.** Both commands set `blend_weights` from the weight plane before
  `del`, and pass that array to the export. On CPU it is a view, and the test above requires its storage to survive;
  the mutant that copies it instead is killed. The export then saves it and releases it.
- **A complete run keeps no weights.** `blend_weights` is `None`, and the test requires no weight file. The mutant that
  takes the host copy anyway is killed.
- **The coverage comes first.** `blend_coverage_fraction` reads the weight plane before either command releases it.

## Observations for the owner (not changed)

- **On CPU, the raw planes are no longer freed at this point.** #604's audit entry says complete ensemble runs with a
  fiber head release three 64 MiB buffers at 4096 × 4096 before the preview. That was right when #604 merged. Since
  `cd5dde0`, the ink and fiber host arrays are views of the raw planes on CPU, so only the weight plane is freed there.
  On CUDA all three device planes are still freed. Round #296 noted the same for the production command. The reuse is
  intended, so this was left as it is.

## Verification

- **The touched module.** `test_regional_memory_profile.py` gives 37 passed, against 35 before, with
  the same villa-dependent failure.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the worktree's 1,153 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `2a37c44`, with 7,235 tests passed
  against 7,233: the new cases.
- **The 332 test modules outside the suite** give the same 23 failing ids as on `2a37c44`, with the same 4,069
  passed, 150 skipped and 3 xfailed.
- **The doc audit**, run alone, lists the same unresolved references as on `2a37c44`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Both regional commands are unchanged.** Their mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #605 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #901, #908 to #911, #913 and #915.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
