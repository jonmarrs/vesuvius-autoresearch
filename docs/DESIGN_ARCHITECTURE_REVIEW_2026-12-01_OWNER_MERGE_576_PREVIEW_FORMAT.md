# Design and architecture review — the owner's #576, the preview's format in the output plan

Date: 2026-12-01. Baseline: `df578b1` (main after the owner's #708).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 02:13 UTC firing on 2026-12-01. Since round #267's merge, the owner merged #708, which measures
the proofreader's verification resources on demand. It is listed below for a later round.

It takes **#576**. The shared output plan now settles the preview's format before any model is built, and writes it
explicitly. `_image_destination`:
- **Takes the format** from the filename's suffix, or else from Matplotlib's default, and lowercases it.
- **Accepts it** if a registered writer exists. If not, it loads the active backend, which can register more
  writers, and checks again. It also accepts the format if that backend's canvas has a print method for it.
- **Refuses anything else**, naming the registered formats.
- **Names a file with no suffix** with the default format, as given, after trailing dots.

`regional_prediction_artifacts.py` is not registered, so a defect could be fixed here. None was found.

## What changed

### The format check's three untested rules (`tests/test_regional_artifact_plan.py`)

This round made 8 mutants of `_image_destination`, as it stands on `df578b1`. The 397 passing tests of
`test_regional_artifact_plan.py`, `test_volume_inference_contracts.py`, `test_regional_memory_profile.py` and
`test_regional_resource_preflight.py` killed 4:
- the lowercasing;
- the default format read from Matplotlib;
- loading the active backend;
- stripping trailing dots.

Of the other 4, one is equivalent, as described under "Verified, no change needed". Three new test functions, 3
cases, kill the other 3. Each calls the plan directly, without a model:
- **A format the active canvas can print is accepted, though never registered.** The test's backend loads a canvas
  with a print method for "canvasonly" and registers nothing. The plan accepts `view.canvasonly`.
- **A default format in capitals names the file as given.** With `savefig.format` set to "PNG", a name with no
  suffix becomes `view.PNG`, and the format written is "png".
- **An unsupported format is refused with the registered formats.** The test checks the whole message, which lists
  them sorted, and that nothing is created.

The module was not format-clean before, so the new tests are appended as a separately formatted block, and the
owner's lines are unchanged.

No code changed. No defect was found.

## Verified, no change needed

- **Reading the registry again after loading the backend changes nothing in Matplotlib today.** `register_backend`
  adds a format to `_default_filetypes`, which is the same dict that `FigureCanvasBase.get_supported_filetypes`
  returns. So the first lookup already sees a format the backend registers on import, and dropping the second
  lookup is an equivalent mutant. #576's own test of a backend that registers on import still passes without it.
  The second lookup would matter only if a backend replaced that dict.
- **The format is checked before any model.** #576's own tests refuse an unsupported format, from the name or the
  default, with no model built and the prior outputs kept.

## Observations for the owner (not changed)

None this round.

## Verification

- **The touched module.** `test_regional_artifact_plan.py` gives 122 passed, against 119 before.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the whole repository, 1,141 files, with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 237 modules, gives the same 297 failing ids as round #267. It runs the touched module,
  and none of that module's ids fail.
- **The 325 test modules outside the suite** give the same 23 failing ids, with 3,907 passed, 143 skipped and
  3 xfailed, as in round #267. The touched module is in the suite.
- **The doc audit**, run alone, lists the same unresolved references as on `df578b1`.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **`regional_prediction_artifacts.py` is unchanged.** Its mutants were run in a worktree, against the 397 passing
  tests of the four modules, and then the 3 new ones. Three cases of those modules fail here without villa.
- **The mutants are a sample.** All 8 were run again with the new tests: 7 are killed, and the survivor
  is the equivalent second lookup.
- **Merged since round #232's baseline, and not reviewed:** #577 to #631, #633, #634, #636, #638, #640, #642, #643,
  #645, #647, #649, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680,
  #682, #684, #685, #688, #691, #693, #695, #698, #700, #702, #704, #706 and #708.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
