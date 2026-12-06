# Design and architecture review — the owner's #594, quantizing prediction images in bounded blocks

Date: 2026-12-06. Baseline: `3619e39` (main after the owner's #881).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 17:12, 18:12 and 19:12 UTC firings on 2026-12-06. The first two waited for this container's
venv: the network proxy refused `download-r2.pytorch.org`, which serves the locked torch wheel, until the owner
allowed it. The venv was then rebuilt with `uv sync --locked` on Python 3.11.18, as #771 requires, so this round runs
the full checks again. Since round #286's merge, the owner merged #879 to #881. They are listed below for later
rounds.

It takes **#594**, the next merge in order, which #649 later revised:
- **#594** (2026-11-25) added `quantize_probabilities` to `src/vesuvius_autoresearch/core/inference.py`. It turns
  probabilities into 8-bit pixels in `np.nditer` blocks of 262,144 elements, instead of a clipped float copy of the
  whole array. The regional exports in `scripts/inference/predict.py` and `scripts/production_predict.py` call it.
- **#649** (2026-11-29) made a float32 input reuse one float32 scratch buffer for the clip and the scale. Any other
  dtype keeps #594's arithmetic.

This round reviews the function as it stands on `3619e39`, so it covers #649's change too. Neither is registered.

## What changed

### Quantizing other dtypes and empty arrays (`tests/test_volume_inference_contracts.py`)

This round made 11 mutants of `quantize_probabilities`, and ran them against the 380 passing tests of
`test_volume_inference_contracts.py`, `test_regional_artifact_plan.py` and `test_production_predict.py`. Five were
killed: a block one element larger, a doubled iterator buffer, float32 not using the scratch, the scratch's scale,
and the clip not written into the scratch. Six survived:
- the float32 scratch used for every floating dtype;
- the scale of the branch for other dtypes changed to 256;
- that branch falling through into the scratch code;
- `zerosize_ok` dropped from the iterator's flags;
- the scratch sized to a whole block for a small input;
- `subok=True` for the output.

The first three are in the branch for dtypes other than float32. The tests never reached it: they quantize float32
only. The regional callers always pass float32, but `production_predict.py` passes torch's default dtype (below),
and the helper is public, so that branch is its result for any other dtype.

Two new test functions, four cases, kill four of the six:
- **`test_other_dtypes_quantize_at_their_own_precision`**, on a contiguous and a strided float64 array. The pixels
  are the reference formula's, a float64 value just under 1 stays 254, where rounding it to float32 first would give
  255, and no clip writes into a scratch buffer.
- **`test_an_empty_array_quantizes_to_an_empty_image`**, for float32 and float64. An empty array gives an empty
  8-bit image of the same shape.

The other two are left. A whole-block scratch for a small input wastes at most 1 MiB, 262,144 float32 values, and
`subok=True` changes only an input that is an ndarray subclass, which no caller passes.

The module was not format-clean, so the new block was formatted on its own and appended. The owner's lines are
unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **What each caller passes.** `predict.py`'s ink and fiber outputs and the ensemble's come from float32 tensors
  through `normalize_blend`, so they take the scratch path. `production_predict.py` allocates its accumulator in
  `torch.get_default_dtype()`: float32 unless a caller changes torch's default, when it reaches the other branch.
- **Each PNG is the quantized probabilities.** The test that round #274 added compares each regional PNG with the
  quantized `.npy` beside it, and passes.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_volume_inference_contracts.py` gives 217 passed, 19 skipped and 2 failed, against
  213 passed before. The 2 failures are its villa coherence tests, as before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the whole repository, 1,143 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `3619e39`, with 7,178 tests passed
  against 7,174: the 4 new cases. Against round #285's run on `62339ef`, on Python 3.10, 43 more fail and one fewer.
  The 43 are the owner's new proofreader launcher and session tests, which stop on villa's missing proofreader. The
  one is `test_scan_quality.py`, which failed to load there and now passes.
- **The 326 test modules outside the suite** give the same 23 failing ids as on `3619e39` and as in round #285,
  with 3,943 passed, 143 skipped and 3 xfailed.
- **The doc audit**, run alone, lists the same unresolved references as on `3619e39`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`inference.py` is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #595 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875 and #879 to
  #881.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
