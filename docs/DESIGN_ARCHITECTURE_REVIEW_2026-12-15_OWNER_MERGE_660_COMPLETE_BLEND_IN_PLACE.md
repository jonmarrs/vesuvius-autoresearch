# Design and architecture review — the owner's #660, complete blends divided in place, exactly in every dtype

Date: 2026-12-15, checked on 2026-12-28. Baseline: `f8d0943` (main after round #338's record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 01:12 UTC firing on 2026-12-15. The firings from 02:12 onward are left for later rounds.
Since round #338's baseline, main gained only round #338's own record.

It takes **#660** (2026-11-30), the next merge in order. `normalize_blend` in
`src/vesuvius_autoresearch/core/inference.py` divides a blend's accumulated values by its weights. For a complete
prediction it made a new quotient plane. #660 adds a keyword, `reuse_values`. With it, a complete prediction's values
are divided by the weights in place, after the finite and coverage checks, and the values plane is returned. The
regional single-model and ensemble commands, `scripts/inference/predict.py` and `scripts/inference/ensemble_predict.py`,
pass it for the ink plane and the fiber plane, and `scripts/production_predict.py` for its one plane. The default
keeps the inputs intact. `docs/REPOSITORY_AUDIT.md`'s entry for #660 measured no allocation for the division of a
4096-by-4096 float32 plane, against 64 MiB before, with every value the same.

#660 made **`test_complete_blend_rejects_nonpositive_weights`** run with and without the keyword, and require the
values unchanged after the error. It made the production test require the returned plane to be the values plane, and
the regional preview test require it for a complete region and not for a shard. Four other tests now pass the keyword
through their wrappers.

The owner's #663, two merges later, reused the values for shards too. The complete branch is as #660 left it. None of
this code is registered.

## What changed

One test (4 cases) added to `tests/test_volume_inference_contracts.py`, at its end. No other file changed, and no
owner line changed.

This round made 12 mutants of #660's code and ran them against the 50 test modules that reach the inference helpers
or the regional predictors, the set rounds #314 and #334 to #337 used: 2,296 passed and 28 skipped, with 155 ids
deselected that fail or error on main in this container for want of villa. Eleven are killed:
- **the keyword ignored**, **the quotient made in a new plane**, and **the production command not passing it**, by
  #660's production test, which requires the values plane back;
- **in place without the keyword**, by an owner test that requires the inputs intact by default;
- **the division before the coverage check**, by #660's test of uncovered weights;
- **the quotient written into the weights**, by a regional test of the single command, which then finds no published
  prediction to score;
- **the ink or fiber plane of either regional command not passing it**, four mutants, by #660's preview test;
- **the reciprocal multiplied instead of divided**, by a regional test that compares the published planes to the bit:
  7 of 143 pixels differ in the last place.

One survived: **the values divided by a float32 copy of the weights**. Both regional commands accumulate in float32,
where the copy is the weights themselves, even under a float64 default, as `tests/test_regional_resource_preflight.py`
checks. But the production command accumulates in the default dtype and records it in its resource plan, so a caller
that sets a float64 default gets float64 planes. Divided by rounded weights, they would differ in their last bits. No
test divides a plane other than float32 in place.

The new test, **`test_complete_blend_divides_in_place_exactly_in_each_floating_dtype`**, runs float16, bfloat16,
float32 and float64 planes, transposed. Each must come back as the values plane, with its storage, strides and dtype,
equal to the bit to the plain quotient, and with the weights unchanged.

With it, all 12 mutants are killed.

## Verified, no change needed

- **The checks come first.** The values and the weights are checked finite, and the weights positive, before the
  division, so a refused plane is left as it was. #660's test pins the coverage case.
- **The weights are read, not written.** With fiber, each regional command divides two planes by one weight plane.
  The fiber plane is divided by the same weights as the ink plane, and the coverage fraction is computed from them
  afterwards.
- **The callers no longer need the sums.** Each command takes the returned plane to the host as a NumPy array and
  then deletes its accumulator's name. Nothing reads the raw sums after the division: the single command's
  uncertainty input is the normalized ink plane, as before.
- **The in-place division has the old values.** For planes of one shape and dtype, dividing in place and dividing
  into a new plane round each quotient once, the same way, so the published planes are unchanged.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 50 modules** above give 2,300 passed and 28 skipped on this branch, against 2,296 on `f8d0943`, with the
  same 155 villa-dependent failing or erroring ids.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes none of the
    added lines. It would reformat 4 places in the owner's lines of the test file, as it does on main.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on
  `f8d0943`, with 9,008 passed against main's 9,004 (the new test, 4 cases).
- **The 363 test modules outside the suite** give the same 23 failing ids as on `f8d0943`, with the same
  5,354 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `f8d0943`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `f8d0943`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **Merged since round #232's baseline, and not reviewed:** #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721,
  #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875,
  #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to
  #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135,
  #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247 to #1249, #1251 to
  #1253. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round #319, and #1142 in
  6435586629, posted just after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed while open, in
  6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged on the commits
  reviewed. #1253 was reviewed while open, in 6522923273, and merged with one more commit, which loads
  `repro/new_reconstruction/compare.py` by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
