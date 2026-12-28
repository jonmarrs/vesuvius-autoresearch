# Design and architecture review — the owner's #669, production batches weighted in place when the dtype holds

Date: 2026-12-15, checked on 2026-12-28. Baseline: `132a384` (main after round #342's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 05:12 UTC firing on 2026-12-15. The firings from 06:12 onward are left for later rounds.
Since round #342's baseline, main gained only round #342's own record.

It takes **#669** (2026-11-30), the next merge in order. `scripts/production_predict.py` runs its model on a batch of
tiles, takes the sigmoid of the ink logits, and adds each probability tile, weighted by a Hann window, into a blend.
It kept the logits through the blend and made a new weighted tile for each tile. #669 deletes the logits after the
sigmoid, before the probabilities are checked. It then weights the whole probability batch in place when the product
keeps the batch's dtype, and adds each weighted tile as it is. A batch whose product would promote, such as float16
probabilities and a float32 window, is weighted into a new tile for each tile, as before. `docs/REPOSITORY_AUDIT.md`'s
entry counted one multiplication and no output allocation for sixteen 256-by-256 float32 tiles, against sixteen and
4 MiB before, with the same normalized values and pixels.

#669's test, **`test_production_weights_owned_probabilities_without_losing_precision`**, runs float32 and float16
logits. It requires each float32 batch weighted in place and each float16 batch left as the sigmoid made it, the
logits gone when the probabilities are checked, and the same published pixels. None of this code is registered.

## What changed

One test (2 cases) added to `tests/test_production_predict.py`, at its end. No other file changed, and no owner line
changed.

This round made 9 mutants of #669's part of today's flush and ran them against the 50 test modules round #339 used:
2,303 passed and 28 skipped, with the same 155 ids deselected that fail or error on main in this container for want
of villa. Eight are killed:
- **never weighting in place**, **the logits kept**, **the logits released after the check** and **the batch weighted
  into a new tensor**, by #669's test's float32 case;
- **always weighting in place**, **the promotion judged by the window's dtype** and **the tiles left unweighted when
  the product promotes**, by its float16 case;
- **the in-place tiles weighted again**, by the owner's test of the checkpoint, volume edges and metadata.

One survived: **weighting in place only when the two dtypes are the same**. A float64 batch weighted by a float32
window keeps float64, so #669's rule weights it in place, but under the mutant it gets a new tile for each tile. The
values are the same; only the allocations differ. No test runs a batch of higher precision than the window.

The new test, **`test_production_weights_in_place_by_the_dtype_the_product_keeps`**, runs float64 logits under the
float32 default, which are weighted in place, and float32 logits under a float64 default, whose window is then
float64, which are not. Both publish the same pixels as #669's test.

With it, all 9 mutants are killed.

## Verified, no change needed

- **The values are the old ones.** When the product keeps the batch's dtype, weighting the batch in place rounds each
  product once to that dtype, as the tile-by-tile product did, and the same tiles are added to the blend. The weights
  are added to the coverage plane for every tile, as before.
- **The batch is the command's own.** The sigmoid makes a new tensor even after a resize, and the batch is a view of
  it; neither the model nor the caller holds it, so weighting it in place changes nothing else.
- **The checks come first.** The logits are checked finite, and the probabilities after them, before any weighting.
  The window is finite and positive, so a checked batch stays finite once weighted.
- **Precision follows the accumulators.** The window takes the default dtype, as the accumulators do. Under a float64
  default, float32 probabilities are weighted into new float64 tiles, so no product is rounded to float32 first.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 50 modules** above give 2,305 passed and 28 skipped on this branch, against 2,303 on `132a384`, with the
  same 155 villa-dependent failing or erroring ids.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on
  `132a384`, with 9,013 passed against main's 9,011 (the new test, 2 cases).
- **The 363 test modules outside the suite** give the same 23 failing ids as on `132a384`, with the same
  5,397 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `132a384`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `132a384`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **Merged since round #232's baseline, and not reviewed:** #671, #673, #675, #676, #678, #680, #682, #684, #685, #688,
  #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730,
  #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889,
  #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994,
  #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105
  to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135, #1138 to #1140, #1146 to #1149,
  #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247 to #1249, #1251 to #1253, #1260, #1262. #1100 and
  #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in 6435586629,
  posted just after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed while open, in 6433370903,
  6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged on the commits reviewed.
  #1253 was reviewed while open, in 6522923273, and merged with one more commit, which loads
  `repro/new_reconstruction/compare.py` by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
