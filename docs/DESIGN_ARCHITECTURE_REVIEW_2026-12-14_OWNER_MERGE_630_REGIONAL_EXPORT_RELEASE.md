# Design and architecture review — the owner's #630, regional export arrays released before metadata

Date: 2026-12-14, checked on 2026-12-21. Baseline: `dc712af` (main after the owner's #1140).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 10:12 UTC firing on 2026-12-14. The firings from 11:12 onward are left for later rounds.
Since round #323's baseline, main gained round #323's own record and the owner's #1138 to #1140. None of them
touches either regional script, the shared inference module or the 13 modules below. The mutants were run on
`853259e`. The full checks under Verification were run on `3447104`. The module #1139 and #1140 changed, the doc
audit, the modules that read the docs, ruff, mypy and the changed module were run again on `dc712af`.

It takes **#630** (2026-11-29), the next merge in order. Both regional commands held their full host probability
planes, and a shard's blend weights, while they staged the metadata, only to take three scalar statistics from each
plane. #630 applied production's export lifetime to `scripts/inference/predict.py` and
`scripts/inference/ensemble_predict.py`:
- `stage_regional_outputs` drops each plane and its 8-bit image once the plane's files are staged, then the
  output map itself;
- each caller drops its own references to the outputs and the weights once the exports are entered, takes the
  mean, standard deviation and maximum of each plane through a new `probability_stats` in
  `src/vesuvius_autoresearch/core/inference.py`, and drops the plane;
- the metadata, and single-model prediction's later coherence update, are staged from those statistics.

#630's test runs both commands, whole and as one shard of two. It tracks the planes and the weights by weak
reference, requires all of them to be gone when the metadata is staged, and requires each recorded statistic to
match the saved plane's. None of this code is registered.

## What changed

One test added to `tests/test_regional_memory_profile.py`. No other file changed, and no owner line changed.

This round made 16 mutants of #630's part of today's code:
- in `stage_regional_outputs`, the last plane or the output map kept while the exports are open;
- in each caller, the outputs, the weights, the ink plane or the fiber plane kept; the fiber statistics dropped;
  or the ink plane's statistics recorded as the fiber plane's;
- in `probability_stats`, the variance recorded as the standard deviation, or the minimum as the maximum.

It ran them against the 13 test modules that reach either regional script or `capture_stream`: 1,168 passed and 19
skipped, with 6 ids deselected that fail on main in this container for want of villa. Fourteen are killed: twelve
by #630's own test, and the two dropped fiber statistics by older export tests. Two survived:
- **The ink plane's statistics recorded as the fiber plane's**, in either command. The test fixture's model gives
  the ink and fiber heads the same constant logits, so the two planes, and so their statistics, are identical. A
  record that gave the fiber plane the ink plane's numbers matched the saved fiber plane exactly.

The new test:
- **`test_regional_records_each_planes_own_statistics`**, for one model and for an ensemble, shifts the fiber
  logits by 1 so that the two planes differ. It requires the fiber plane's mean to exceed the ink plane's, and each
  recorded statistic to match its own saved plane. It kills both survivors.

With it, all 16 mutants are killed.

## Verified, no change needed

- **The planes are gone before the metadata is staged.** Each kept reference, in the staging function or in
  either caller, is caught by #630's test, and the shard weights are caught in its shard case.
- **The statistics are taken before the plane is dropped.** Each comes from the float plane, not the 8-bit image,
  and the saved array is the plane the statistics describe.
- **Single-model coherence reuses the statistics.** Its later metadata update is staged from the same closure,
  which holds the three numbers per plane and no array.
- **The documented behavior matches.** `docs/VOLUME_INFERENCE.md`'s `metadata_ready` row says that the exports
  are staged and the scalar statistics are ready before the initial JSON write.

## Observations for the owner (not changed)

- **The shared fixture cannot tell its two heads apart.** `ConstantHeads` in
  `tests/test_volume_inference_contracts.py` returns the same logits for ink and fiber, so every test built on it
  sees identical planes. The new test shifts the fiber logits only for itself. A fixture option for a distinct
  fiber head would let other export tests check that each plane reaches its own files.

## Verification

- **The 13 modules** above give 1,170 passed and 19 skipped with the new tests (1,168 before), with the same 6
  villa-dependent failures as before.
- **Ruff and mypy**, run on this branch at `dc712af`.
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it, and `ruff format --check` passes
    on the changed test file.
  - Mypy is clean over the worktree's 1,197 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids as on `3447104`,
  with 8,940 passed against main's 8,938 (the new test, in two modes).
- **The 318 test modules outside the suite** give the same 23 failing ids as on `3447104`, with the same 4,128
  passed, 143 skipped and 2 xfailed.
- **The module #1139 and #1140 changed**, `tests/test_ink_pyramid_depth.py`, gives 136 passed on `dc712af` and on
  this branch.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `dc712af`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `dc712af`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #631, #634, #636, #638, #640, #642, #643, #645, #647,
  #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684, #685,
  #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728,
  #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883,
  #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to
  #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to
  #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134,
  #1135 and #1138 to #1140. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), and #1117 in
  round #319. The owner's #1128 and #1133, still open, were reviewed in 6433370903 and 6434020487.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
