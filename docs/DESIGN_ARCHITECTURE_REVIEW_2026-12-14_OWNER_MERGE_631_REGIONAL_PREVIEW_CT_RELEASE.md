# Design and architecture review — the owner's #631, regional preview CT released before rendering

Date: 2026-12-14, checked on 2026-12-21. Baseline: `e20c687` (main after round #324's own record).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 11:12 UTC firing on 2026-12-14. The firings from 12:12 onward are left for later rounds.
Since round #324's baseline, main gained only round #324's own record. The mutants and the checks under
Verification were run on `e20c687`.

It takes **#631** (2026-11-29), the next merge in order. Both regional commands read one normalized CT slice for
the preview and draw it in two panels. They kept that slice through layout and rendering, after Matplotlib had
copied it for both panels, and released it only once the figure was closed. #631 moved the release in
`scripts/inference/predict.py` and `scripts/inference/ensemble_predict.py` to just after the second CT panel is
drawn. Single-model prediction keeps the slice past that point only when fiber coherence is requested, because
coherence scores the original slice after the exports. #631 added a check at layout to #610's test,
`test_preview_ct_lifetime_follows_last_consumer`. The array read for the preview must be gone at layout and at
export unless coherence is requested, and gone in any case when coherence's result is staged.

Later merges kept these lines. Round #304's review of #610 (`59e417c`) ran the test's coherence case without villa,
through a stand-in scorer, and updated `docs/VOLUME_INFERENCE.md` to say that the slice is released before layout.
None of this code is registered.

## What changed

No code and no test changed. This record is the round's only file.

This round made 8 mutants of #631's part of today's code, six in single-model prediction and two in the ensemble:
- in either command, the slice kept for the rest of the preview, or released only after the figure is saved;
- for one model, the slice kept for coherence whether or not it is requested, or never kept; a copy kept for
  coherence instead of the original; or the ink plane kept in its place.

It ran them against the 13 test modules that reach either regional script or `capture_stream`: 1,170 passed and 19
skipped, with 6 ids deselected that fail on main in this container for want of villa. **All 8 are killed.** Five
are killed by #631's own test, in its single-model and ensemble cases without coherence. Its coherence case skips
here for want of villa, so the three that change what coherence scores are killed by round #304's
`test_preview_ct_lifetime_with_coherence_needs_no_villa`, which runs that case with a stand-in scorer. No test was
needed.

## Verified, no change needed

- **Matplotlib owns what it draws.** The new comment says so, and it holds: an image stores a masked copy of the
  array it is given, in Matplotlib 3.10.8, the oldest version `pyproject.toml` allows. The test confirms it. The
  array read for the preview, of which the slice is a view, is gone at layout although both panels still show it.
- **Nothing reads the slice after its release.** The test runs both commands to the end, and a later read would
  raise.
- **Coherence scores the original.** With coherence requested, the scorer must receive memory shared with the
  array read for the preview, so a copy or another plane is caught. The slice is still gone when the coherence
  result is staged.
- **The guide matches.** `docs/VOLUME_INFERENCE.md` says that ensemble and default single-model prediction release
  the slice once both CT panels are drawn and before layout. It also says that coherence, when requested, scores
  that slice and releases it before updating the metadata.

## Observations for the owner (not changed)

- **None this round.** The one gap #631 left in this container, its coherence case skipping without villa, was
  closed by round #304's stand-in before this round began.

## Verification

- **The 13 modules** above give the same 6 villa-dependent failures, 1,170 passed and 19 skipped on main and on
  this branch.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,197 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 274 modules, gives the same 405 failing ids as on `e20c687`, with the same 8,948 passed.
- **The 318 test modules outside the suite** give the same 23 failing ids as on `e20c687`, with the same 4,128
  passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `e20c687`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `e20c687`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #634, #636, #638, #640, #642, #643, #645, #647, #651, #653,
  #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684, #685, #688, #691,
  #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726, #728, #730, #732,
  #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to #883, #887, #889, #891
  to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928, #930 to #991, #993, #994, #996
  to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to
  #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134, #1135 and #1138 to #1140. #1100 and #1104
  were reviewed while open (reviews 6431081004 and 6430810898), and #1117 in round #319. The owner's #1128 and #1133,
  still open, were reviewed in 6433370903 and 6434020487.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
