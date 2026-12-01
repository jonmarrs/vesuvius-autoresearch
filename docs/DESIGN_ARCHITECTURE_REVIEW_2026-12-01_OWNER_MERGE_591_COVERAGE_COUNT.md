# Design and architecture review — the owner's #591, regional coverage without an integer mask

Date: 2026-12-01. Baseline: `912be35` (main after the owner's #740).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 17:12 UTC firing on 2026-12-01. Since round #282's merge, the owner merged #740, which
chooses proofreader slab axes by read count. It is listed below for a later round.

It takes **#591**. Both regional commands reported coverage as `(weights > 0).sum() / numel`, which cast a boolean mask
to an int64 plane eight times its size. #591 added `blend_coverage_fraction`, in
`src/vesuvius_autoresearch/core/inference.py`:
- **A complete region** reports 1, since normalization has already validated every weight as positive.
- **A shard** counts the positive weights with `torch.count_nonzero`, without the integer cast.

Both commands now call it with the same `complete` flag they pass to normalization. #591's fixture forbids summing a
region-sized boolean mask in the complete-region and shard tests, and the shard test now requires a coverage strictly
between 0 and 1. A later merge, #638, added a blockwise count for large shards, which round #282 left for #638's
round. None of these files is registered, so a defect could be fixed here. None was found.

## What changed

### Coverage counts positive weights, and a complete region is not counted (`tests/test_volume_inference_contracts.py`)

This round made 5 mutants of #591's lines as they stand on `912be35`. The 412 passing tests of
`test_volume_inference_contracts.py`, `test_regional_memory_profile.py`, `test_production_predict.py` and
`test_regional_artifact_plan.py` killed 3:
- **Counting zero weights as covered**, by #591's shard test, whose coverage must stay under 1;
- **Either command reporting a shard as complete**, by the same test, in each command.

Two survived. Two new test functions kill both:
- **A small shard's coverage counts only positive weights.** A plane with positive, zero and negative weights reports
  3 of 6. Normalization treats a negative weight as uncovered, so coverage must too. Counting nonzero weights
  instead survived, since real weights are never negative. #638's test covers the blockwise path with negative
  weights, but not this one.
- **A complete region's coverage is reported without counting.** With `torch.count_nonzero` made to fail, a complete
  region still reports 1. This pins #591's point, that a complete region needs no second pass over its weights.
  Counting anyway returns the same 1 on validated weights, so only this test can see it.

The module was not format-clean before, so the new tests are appended as a separately formatted block, and the
owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **Coverage and normalization agree on what is covered.** Both use `weights > 0`, and the new test now pins the
  coverage side of that on small planes, as #638's test does on large ones.
- **The flag is shared.** Each command computes `complete` once, and passes it to normalization and to coverage.

## Observations for the owner (not changed)

- **A complete region's 1 rests on normalization having run first.** `blend_coverage_fraction` trusts its caller's
  validation, as its docstring says. Both commands call it right after normalization. A new caller would have to keep
  that order.

## Verification

- **The touched module.** `test_volume_inference_contracts.py` gives 213 passed, against 211 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `format` is clean on the
    appended block.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives 349 failing ids, against round #282's 343. The owner's #740 gave
  `test_unrecorded_label_scan_uses_the_in_bounds_chunk_extent` new shape and chunk parameters, so its 12 failing
  cases became 18. All run the proofreader launcher, which stops here on villa's missing proofreader. The touched
  module's 2 failing ids are its villa coherence tests, as before.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,910 passed, 143 skipped and
  3 xfailed, as in round #282.
- **The doc audit**, run alone, lists the same unresolved references as on `912be35`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The three source files are unchanged.** Their mutants were run in a worktree, against the 412 passing tests of
  the four modules, and then with the 2 new tests first. Three cases of those modules fail here with or without the
  mutants.
- **Merged since round #232's baseline, and not reviewed:** #592 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721,
  #723, #726, #728, #730, #732, #734, #736, #738 and #740.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
