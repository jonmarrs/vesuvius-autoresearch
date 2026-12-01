# Design and architecture review — the owner's #577, closing the regional preview's figure

Date: 2026-12-01. Baseline: `01a4ff7` (main after the owner's #710).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 03:12 UTC firing on 2026-12-01. Since round #268's merge, the owner merged #710, which
generates the proofreader's label scan regions on demand. It is listed below for a later round.

It takes **#577**. Both regional commands leaked a Matplotlib figure when layout or saving raised. #577 draws the
preview inside `regional_preview_figure`, a context manager in `predict.py` that both commands use:
- **It yields** a new figure and its three axes.
- **On success** it clears the figure, which releases the images on its axes.
- **In every case** it closes the figure.
- **Layout and saving** call the figure itself, not pyplot's current figure.

`predict.py` is not registered, so a defect could be fixed here. None was found.

## What changed

Nothing but this record. This round made 4 mutants of `regional_preview_figure`, as it stands on `01a4ff7`. The 400
passing tests of `test_regional_artifact_plan.py`, `test_volume_inference_contracts.py`,
`test_regional_memory_profile.py` and `test_regional_resource_preflight.py` kill the 3 that change behaviour:
- **Never closing the figure.** #577's test of a failed layout or save finds the figure still open.
- **Closing it only on success.** The same test catches it.
- **Not clearing it.** `test_preview_releases_image_arrays_before_export` finds the preview's image arrays still
  alive when the outputs are staged.

The fourth closes pyplot's current figure, `plt.close()`, instead of the preview's own. It is equivalent, as
described below. A test written this round, that a finished run leaves the figure cleared and closed, killed nothing
the existing tests do not, so it was not added.

No code or test changed. No defect was found.

## Verified, no change needed

- **Closing the current figure is the same as closing the preview's, here.** The preview's figure is created by
  `plt.figure`, so it becomes current. Nothing inside the block makes another figure current: the axes come from
  the figure's own `subplots`, and layout and saving call the figure itself. #577's test creates another figure
  before the run, and `plt.close()` still closes the preview's.
- **Layout and saving use the preview's figure.** Both commands call `figure.tight_layout()` and `figure.savefig`,
  as #577's audit entry says. Their pyplot forms would act on the current figure, which here is the same one.
- **A failure leaves no figure open.** #577's test fails layout and then saving, in both commands, with another
  figure open, and checks that only that figure remains.

## Observations for the owner (not changed)

None this round.

## Verification

- **No test module changed**, so there is no touched module to report.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 297 failing ids as round #268.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #268.
- **The doc audit**, run alone, lists the same unresolved references as on `01a4ff7`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`predict.py` is unchanged.** Its mutants were run in a worktree, against the 400 passing tests of the four
  modules. Three cases of those modules fail here without villa.
- **The harness reads the passing ids as a list.** Some ids hold spaces and brackets, so passing them through a
  shell splits them and runs nothing. One check this round did that by mistake, and was run again from Python.
- **Merged since round #232's baseline, and not reviewed:** #578 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708 and #710.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
