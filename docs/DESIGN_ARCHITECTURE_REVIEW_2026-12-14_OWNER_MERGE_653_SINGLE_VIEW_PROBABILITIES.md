# Design and architecture review — the owner's #653, single-view probabilities returned without a division

Date: 2026-12-14, checked on 2026-12-27. Baseline: `ca51ea8` (main after round #334's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 21:12 UTC firing on 2026-12-14. The firings from 22:12 onward are left for later rounds.
Since round #334's baseline, main gained only round #334's own record.

It takes **#653** (2026-11-29), the next merge in order. Regional single-model and ensemble prediction share
`multitask_probabilities` in `src/vesuvius_autoresearch/core/inference.py`. Without test-time augmentation it ran one
view through the same loop as the four mirrored ones, then divided both planes by the view count, one. The division
copied each validated probability plane for nothing. #653 runs the unmirrored view first, outside the loop. Without
augmentation it returns views of that view's planes directly. With augmentation it adds the same three mirrors in
their original order and divides by four. `docs/REPOSITORY_AUDIT.md`'s entry for #653 measured 512 KiB of output
allocation avoided on a 16-by-256-by-256 float32 tile, with both planes and their gradients unchanged. #653 added
**`test_single_view_inference_reuses_validated_probabilities`**: one forward, on the caller's own batch, and returned
planes that share the sigmoid outputs' storage.

Later merges kept this shape. #655 returns no fiber for ink-only exports, in this early return as well, and #657 sums
the views in place when gradients are off. None of this code is registered.

## What changed

One test (two cases) added to `tests/test_volume_inference_contracts.py`, at its end. No other file changed, and no
owner line changed.

This round made 9 mutants of #653's part of today's code. It ran them against the 50 test modules that reach the
inference helpers or the regional predictors, the set rounds #314 and #334 used: 2,276 passed and 28 skipped, with 155
ids deselected that fail or error on main in this container for want of villa. Eight are killed:
- **ink or fiber divided by one again**, or **ink copied**, without augmentation, by #653's test;
- **the first view run on a copy of the batch**, by #653's test;
- **fiber dropped** without augmentation, by the single predictor's regional test of custom artifact stems;
- **the mirrors run** without augmentation, **the unmirrored view run twice**, or **the sum divided by three**, by the
  regional test of complete regions.

One survived: **the mirrors in another order**, here y before x. The average holds the same four views, so every test
that compares with a tolerance, or with views that agree, passes. But float32 addition is not associative, and the
recipe that both predictors record in their metadata lists the mirrors as `none`, `x`, `y`, `xy`. In another order the
planes can differ in their last bit from those the recipe describes. The audit's entry for #653 says the mirrors are
added "in their original order".

The new test, **`test_mirrored_views_run_and_add_in_the_order_the_recipe_records`**, gives each view its own random
logits and records which view the model is given. With gradients on and off, the views must arrive in the recipe's
order, and both planes must equal, exactly, the sum of the views in that order divided by four. Swapping x and y
changes one fiber pixel of the test's twelve.

With it, all 9 mutants are killed.

## Verified, no change needed

- **The returned planes are only read.** Without augmentation, the caller now holds views of the sigmoid's outputs
  rather than copies. `scripts/inference/predict.py` adds the ink plane times the window into its sum, and
  `scripts/inference/ensemble_predict.py` adds it into a tile sum. Neither writes into the plane, and nothing else
  holds it.
- **Nothing about the planes changes but their storage.** Dividing by the integer one kept the dtype and the values,
  and the view `[:, 0]` of a one-channel plane is contiguous, as the quotient was.
- **The first view is the caller's batch.** It was before #653 too, and #653's test checks it.
- **Gradients flow as before.** The division by one was an identity for autograd.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 50 modules** above give 2,278 passed and 28 skipped on this branch, against 2,276 on `ca51ea8`, with the
  same 155 villa-dependent failing or erroring ids.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes none of the
    added lines. It would reformat 4 places in the owner's lines of the test file, as it does on main.
  - Mypy is clean over the worktree's 1,285 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids
  as on `ca51ea8`, with 8,986 passed against main's 8,984 (the new test, two cases).
- **The 355 test modules outside the suite** give the same 23 failing ids as on `ca51ea8`, with the same
  5,262 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `ca51ea8`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `ca51ea8`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **Merged since round #232's baseline, and not reviewed:** #655, #657, #658, #660, #661, #663, #667, #669, #671,
  #673, #675, #676, #678, #680, #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710,
  #712, #714, #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852,
  #854 to #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to
  #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009,
  #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127,
  #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to
  #1245, #1247 to #1249, #1251 and #1252. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898),
  #1117 in round #319, and #1142 in 6435586629, posted just after it merged. The owner's #1128, #1133, #1143 and #1154
  were reviewed while open, in 6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083,
  and merged on the commits reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
