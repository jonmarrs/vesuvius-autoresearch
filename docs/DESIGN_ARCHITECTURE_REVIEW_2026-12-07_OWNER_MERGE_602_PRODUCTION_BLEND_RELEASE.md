# Design and architecture review — the owner's #602, releasing the production blend planes before export

Date: 2026-12-07. Baseline: `a9e2c2d` (main after the owner's #913).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 04:12 UTC firing on 2026-12-07, which queued while this session was idle. The firings from
05:12 to 11:12 are left for later rounds. Since round #295's baseline, main gained:
- **#912**, round #295's own record;
- **#913**, merged by the owner and listed below.

This session also reviewed the newest commit on the owner's open **#902**, finding 143's record builder, in a
comment. The review found that the builder applies the registered kill line to a mean already rounded to four places.
#902 is left unmerged, because the PR asks to be merged only on the owner's word.

It takes **#602** (2026-11-26), the next merge in order. The production command kept both blend planes, the values
and the weights, alive after the normalized result had been copied to the host. A fixture found both still live when
the uint8 conversion started. #602 changed `scripts/production_predict.py` in two ways:
- **The release.** `del full_prob, full_count` follows the host copy, ahead of the `inference_complete` sample and
  quantization.
- **The flush.** The batch flush takes both planes as arguments, where it had used the enclosing names.

#602 also added a sentence to `docs/VOLUME_INFERENCE.md` and a test to `tests/test_production_predict.py`. The
sentence says production releases both accumulators "before sampling `inference_complete` and converting the result
to uint8". The entry in `docs/REPOSITORY_AUDIT.md` gives the same order, and the PR body says a probe confirmed that
both samples follow the release.

Later merges kept the release in place. One of them, `cd5dde0` ("Reuse blend accumulators in complete predictions"),
moved and changed #602's test. It is now `test_production_reuses_blend_values_and_releases_weights`. It checks that
normalization divides in place and that neither plane is live at quantization. None of this code is registered.

## What changed

### The release before `inference_complete` (`tests/test_production_predict.py`)

This round made 7 mutants of today's release. It ran them against the 209 passing tests of
`test_production_predict.py`, `test_production_artifact_plan.py`, `test_volume_read_contracts.py` and
`test_regional_memory_profile.py`.

Four were killed:
- the release dropped;
- only the values plane released;
- only the weights plane released;
- the release moved after quantization.

Three survived, and two of them are equivalent:
- **The release moved inside `torch.inference_mode()`.** The context holds no reference to either plane, so both
  are released at the same point.
- **The flush using the enclosing names again**, as before #602. `del` empties the closure's cells, so the flush keeps
  neither plane alive.

The third is not equivalent: **the release moved after the `inference_complete` sample.** Both planes are then live
when that observation is taken, which the documentation and the audit entry say does not happen. The planes are still
released before quantization, so `cd5dde0`'s test passes. Round #294's ordering test records each sample's place among
the model calls, but not the planes.

One new test kills it. **`test_both_blend_planes_are_released_before_inference_complete_is_sampled`** runs with
`--profile-memory`. It takes weak references to both planes as they reach `normalize_blend`, and it records which are
live at each memory sample. It requires both to be gone at `inference_complete` and at `metadata_ready`, and it checks
every saved pixel. Run alone against the 7 mutants, it kills the 4 already killed and the survivor. The 2 equivalent
mutants pass it. With the new test in the four modules, 5 of the 7 are killed, and only the 2 equivalent ones
survive.

The module was format-clean, and stays so. The new test is appended, and the owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **The samples before inference see no planes.** `before_models` and `models_loaded` come before the planes are
  created. The new test's record for them is empty, as expected.
- **The release follows the last use.** The host copy is taken inside `torch.inference_mode()`. After that only the
  host array is used, for the statistics and quantization. The release cannot reach a plane that is still needed.
- **The planes reach the normalizer once.** The new test also checks that exactly two planes are recorded, so a second
  normalization would fail it.

## Observations for the owner (not changed)

- **On CPU, the host array is the values plane's storage.** Since `cd5dde0`, normalization divides the values plane
  in place, and on CPU `.cpu().numpy()` returns a view of it. A probe in a worktree found the host array at the same
  data address as the values plane. So on CPU the release frees only the weights plane, and the values storage lives
  on as the host array until `del final_prob` before staging. On CUDA, `.cpu()` copies, and both device planes are
  freed. #602's audit entry puts the saving at 128 MiB for two 4096 × 4096 float32 planes, which was right on
  `7dcaa085`. On CPU since `cd5dde0`, it is the weights plane's 64 MiB, and the values plane no longer needs a second
  host copy. Both tests use weak references, which follow the tensor objects and not their storage, so they cannot
  show this. This was left as it is, because the reuse is intended.

## Verification

- **The touched module.** `test_production_predict.py` gives 31 passed, against 30 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    touched module.
  - Mypy is clean over the worktree's 1,153 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `a9e2c2d`, with 7,231 tests passed
  against 7,230: the new case.
- **The 332 test modules outside the suite** give the same 23 failing ids as on `a9e2c2d`, with the same 4,069
  passed, 150 skipped and 3 xfailed.
- **The doc audit**, run alone, lists the same unresolved references as on `a9e2c2d`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The production command is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #603 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #901, #908 to #911 and #913.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
