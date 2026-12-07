# Design and architecture review — the owner's #607, releasing the regional preview's image arrays before export

Date: 2026-12-07. Baseline: `1b2b487` (main after round #300's #924).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 09:12 UTC firing on 2026-12-07, which queued while this session was idle. The firings from
10:12 to 16:12 are left for later rounds. Since round #300's baseline, main gained the owner's #922 and #923 and
#924, round #300's own record. #922 and #923 touch the UTF-8 text snapshot and the experiment report's results table,
not the regional commands, and are left for later rounds.

It takes **#607** (2026-11-26), the next merge in order. Both regional commands render their preview inside
`regional_preview_figure`, the context in `scripts/inference/predict.py` that the ensemble command imports. Since
#577 (`cc45cd4`, "Close regional preview figures when rendering fails"), it has closed the figure in a `finally`
clause. But `with ... as (figure, axes)` leaves both names bound in the caller, so the closed figure's axes still
held the two CT images and the ink and fiber images while the numeric exports were staged.

#607 added one statement after the `yield`: **`figure.clear()`**, which clears each axes and removes it from the
figure. It runs only after rendering succeeds; the `finally` clause still closes the figure either way. #607 also
updated the context's docstring, `docs/VOLUME_INFERENCE.md` and the audit, and added
`test_preview_releases_image_arrays_before_export` to `tests/test_volume_inference_contracts.py`, for both commands.
That test wraps `Axes.imshow` to weak-reference each image's array, and requires all four gone when
`stage_regional_outputs` is called. It also checks that the preview PNG is well formed.

The context and the test are unchanged since #607. None of this code is registered.

## What changed

### A test that a successful run closes its preview figure

This round made 5 mutants of the context and ran them against the 1,114 passing tests of 18 modules that run the
regional commands, with 6 villa-dependent ids deselected. Each of those fails on main too.

Three were killed, and #607's test alone kills each of them:
- the figure not cleared;
- the figure cleared before rendering, so the panels are drawn on detached axes;
- the axes removed from the figure instead of cleared, so the caller's `axes` still hold the images.

Two survived.
- **The figure cleared in the `finally` clause.** This one is equivalent: after a successful render it does the same
  as #607, and after a failed render the figure is closed either way.
- **The figure closed only when rendering raises.** This one is not equivalent. After a successful run, the cleared
  figure stays registered with pyplot, so a process that runs the commands repeatedly accumulates one figure per run.
  Run against `test_volume_inference_contracts.py` alone, it raises Matplotlib's warning that more than 20 figures
  are open.
  `test_failed_preview_render_preserves_prior_outputs_and_closes_figure` checks the close only on the failure path.

The new test, **`test_successful_preview_render_closes_its_figure`**, is appended to
`tests/test_volume_inference_contracts.py` under a section comment, for both commands. It opens an unrelated figure
first, runs the command, and requires pyplot's figures to be exactly those from before: the preview's closed, and
the unrelated one still open. It also wraps `Figure.savefig` and requires that the save drew a new figure holding
one image in each of the first two panels and two in the overlay.

The new test alone kills the survivor, and also the clear made before rendering, since that figure has no axes when
it is saved. With it, the 18 modules kill all four non-equivalent mutants. With #607's test deselected, the other
modules kill none of the 5 mutants.

No code changed. No defect was found.

## Verified, no change needed

- **The images are copies.** `read_ct` returns float32, and Matplotlib copies each array it is given into the image.
  So the four images held their own float32 storage, as #607's entry says: 64 MiB at 2048 by 2048. The single command
  keeps the original CT slice for coherence, which the images never shared.
- **A failed render is closed without the clear.** The clear follows the `yield`, so it is skipped when the body
  raises; the `finally` clause still closes the figure, and the error propagates with the previous outputs in place.
- **The ensemble shares the context.** `ensemble_predict.py` imports `regional_preview_figure` from the single
  command, so #607's statement covers both, as its test does.

## Observations for the owner (not changed)

- **Nothing checks what the preview shows.** #607's test checks that the PNG is well formed. The new test checks the
  panel structure at the save, but no test reads the preview's pixels. A preview rendered from the wrong arrays would
  still pass.

## Verification

- **The touched module.** `tests/test_volume_inference_contracts.py` gives 223 passed against 221, with the same 2
  villa-dependent failures.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. The touched module's `format`
    differences are the same four owner hunks as on main, none in the new section.
  - Mypy is clean over the worktree's 1,153 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 397 failing ids as on `1b2b487`, with 7,250 tests passed
  against 7,248.
- **The 332 test modules outside the suite** give the same 23 failing ids as on `1b2b487`, with the same 4,069
  passed, 150 skipped and 3 xfailed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `1b2b487`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **Neither command changed.** The context's mutants were run in worktrees, and the harness restored each one.
- **Merged since round #232's baseline, and not reviewed:** #608 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #901, #908 to #911, #913, #915, #918 to #920, #922 and #923.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
