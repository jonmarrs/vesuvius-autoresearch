# Design and architecture review — the owner's #655, fiber probabilities skipped for ink-only exports

Date: 2026-12-14, checked on 2026-12-27. Baseline: `85f8b59` (main after the owner's #1253).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 22:12 UTC firing on 2026-12-14. The firings from 23:12 onward are left for later rounds.
Since round #335's baseline, main gained round #335's own record and the owner's #1253. #1253 corrects findings 158
and 159, whose ink labels were 7 pixels out of place, and adds findings 160 and 161, in `repro/new_reconstruction`,
its tests, reports and docs. It touches neither `src/vesuvius_autoresearch/core/inference.py`, the two predictors nor
the 50 modules below. The mutants were run on `510709b`, before it merged; every other check below ran on `85f8b59`.

It takes **#655** (2026-11-29), the next merge in order. A regional run publishes a fiber plane only when its model
has a fiber head, or, for an ensemble, when every member has one. Ink-only runs had already stopped allocating the
fiber accumulator, but `multitask_probabilities` in `src/vesuvius_autoresearch/core/inference.py` still reduced each
view's fiber logits over depth, took their sigmoid and averaged them, on every tile. #655 adds `include_fiber`. When
it is false, each view returns `None` for fiber, and the mirror loop and both returns pass it on. The forward still
asks for fiber, and both logits are still validated. `scripts/inference/predict.py` and
`scripts/inference/ensemble_predict.py` pass `include_fiber=has_fiber`. `docs/REPOSITORY_AUDIT.md`'s entry for #655
measured 512 KiB less allocation per tile with one view and 3.75 MiB with four, on a 16-by-256-by-256 float32 tile.

#655 added **`test_ink_only_inference_still_rejects_nonfinite_fiber_logits`**, NaN fiber logits in an ink-only call.
It also made the two ink-only regional tests count the sigmoid calls: one per forward, for ink alone.

Later merges sum the views in place when gradients are off, and release each view's probabilities by the next forward.
None of this code is registered.

## What changed

One test (16 cases) added to `tests/test_volume_inference_contracts.py`, at its end. No other file changed, and no
owner line changed.

This round made 11 mutants of #655's part of today's code: 7 in the inference helpers and 2 in each predictor. It ran
them against the 50 test modules that reach the inference helpers or the regional predictors, the set rounds #314,
#334 and #335 used: 2,278 passed and 28 skipped, with 155 ids deselected that fail or error on main in this container
for want of villa. Nine are killed:
- **fiber's probability always made**, in the helper, or **always asked for**, by either predictor, by the ink-only
  regional test's count of sigmoid calls;
- **fiber's probability never made**, in the helper, or **never asked for**, by either predictor, by the first
  regional run of a model with a fiber head, which then has no fiber plane to add to its accumulator;
- **ink-only by default**, by the mirror test that averages fiber;
- **an ink-only call that checks only ink's logits**, or **skips fiber's finiteness check**, by #655's test.

Two survived, both in the checks #655 kept for ink-only calls:
- **fiber's shape unchecked** when fiber is not asked for;
- **fiber's dtype unchecked** when fiber is not asked for.

Neither would change a published plane, since an ink-only run never reads fiber. But #655's audit entry says the
validation still checks both logits, and the checks are how a run notices a checkpoint that is not the model it takes
it for. Without them, a model whose fiber head returned integer logits, or a plane of the wrong size, would be refused
by a fiber run and accepted by an ink-only run of the same checkpoint.

The new test, **`test_ink_only_inference_still_refuses_malformed_fiber_logits`**, gives an ink-only call eight
malformed fiber outputs, with and without augmentation:
- **integer logits, and infinite ones**;
- **no depth axis, and a sixth axis**;
- **the wrong batch, and two channels**;
- **no slices, and the wrong width**.

Each must be refused with the helper's own message, after the first forward and before any other.

With it, all 11 mutants are killed.

## Verified, no change needed

- **A run asks for fiber exactly when it publishes it.** The single predictor sets `has_fiber` from its model's heads
  and the ensemble from every member's. Each allocates its fiber accumulator, and passes `include_fiber`, from the same
  flag. So a returned `None` never meets an accumulator, and a fiber plane is never made for nothing.
- **A mixed ensemble still validates the fiber heads it has.** Members with a fiber head are called with
  `include_fiber=False` like the rest, and their fiber logits are still checked.
- **Without fiber, the mirror loop does nothing for it.** The view returns `None`, the loop skips the flip and the
  addition, and the `del` releases nothing.
- **Ink is unchanged.** Its probability, mirrors and average do not depend on `include_fiber`.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 50 modules** above give 2,294 passed and 28 skipped on this branch, against 2,278 on `85f8b59`, with the
  same 155 villa-dependent failing or erroring ids.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes none of the
    added lines. It would reformat 4 places in the owner's lines of the test file, as it does on main.
  - Mypy is clean over the worktree's 1,304 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, includes the changed module. It gives the same 405 failing ids
  as on `85f8b59`, with 9,002 passed against main's 8,986 (the new test, 16 cases).
- **The 363 test modules outside the suite**, now with #1253's eight new ones, give the same 23 failing ids as on
  `85f8b59`, with the same 5,336 passed, 142 skipped and 2 xfailed. None of #1253's modules fails.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `85f8b59`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `85f8b59`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **My review of #1253 missed a failure its later commit fixed.** I ran its ten test modules alone. The owner's last
  commit says that in the full run another study's module of the same name as `repro/new_reconstruction/compare.py`
  was loaded first, so the placement test patched the wrong one. It now loads that file by its path. Running a PR's
  new modules together with the rest would have shown it.
- **Merged since round #232's baseline, and not reviewed:** #657, #658, #660, #661, #663, #667, #669, #671, #673, #675,
  #676, #678, #680, #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714,
  #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to
  #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920,
  #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to
  #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to
  #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247
  to #1249, #1251 to #1253. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898), #1117 in round
  #319, and #1142 in 6435586629, posted just after it merged. The owner's #1128, #1133, #1143 and #1154 were reviewed
  while open, in 6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083, and merged on
  the commits reviewed. #1253 was reviewed while open, in 6522923273, and merged with one more commit, which loads
  `repro/new_reconstruction/compare.py` by its path in one test.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
