# Design and architecture review — the owner's #610, releasing the preview CT slice after its last use

Date: 2026-12-13. Baseline: `5e7867f` (main after the owner's #989).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 12:12 UTC firing on 2026-12-07. The container was replaced while the firings queued, and the
firings from 13:12 that day to 14:12 on 2026-12-13 are left for later rounds. Since round #303's merge, `3e0510a`,
main gained 62 of the owner's merges: #902, #928 and #930 to #989. Among them are the December prize filing draft
(#931, #945), finding 144 (#943), and review fixes to the study and render scripts.

It takes **#610** (2026-11-26), the next merge in order. Both regional commands read one CT slice at mid-depth for
the preview, drew it twice, and kept it until they returned. Single-model prediction also gave it to the optional
fiber coherence scorer after staging the outputs. #610 changed both commands:
- **`scripts/inference/ensemble_predict.py`** deletes the slice after the preview is saved.
- **`scripts/inference/predict.py`** does the same, but first keeps a second name for it,
  `coherence_slice = ct_slice if args.compute_coherence else None`. Scoring runs when that name is set, and deletes
  it after the score and before the metadata is staged again.

Its audit entry gives 64 MiB of host array storage for a 4096-by-4096 float32 slice. #610 added
`test_preview_ct_lifetime_follows_last_consumer` to `tests/test_volume_inference_contracts.py`, with three cases:
single without coherence, ensemble, and single with coherence. It reads the slice through a weak reference at export
and, with coherence, at the metadata. The coherence case also requires the scorer to get the original slice and the
score to reach the metadata.

One later merge moved the release. **#631** (`aceba8d`, "Release regional preview CT before rendering") deletes the
slice in both commands right after the second CT panel is drawn, so it is gone before layout and saving. Matplotlib
keeps its own copies of the image arrays. #631 also added a layout check to #610's test. The second name for
coherence, the condition on it and the delete after scoring are #610's and still in place. None of this code is
registered.

## What changed

### A test of the coherence case that runs without villa

This round made 13 mutants of today's code, aimed at #610's part of it. It ran them against the 1,119 passing tests
of 18 modules that run regional inference or check its outputs, with 6 villa-dependent ids deselected. Each of those
fails on main too.

#610's test kills 7 of them. They keep the slice, delete it after saving or before staging in either command, or
always keep the second name. One more, **coherence never kept**, is killed by
`test_a_coherence_score_rewrites_the_published_record_or_leaves_it` in `tests/test_regional_artifact_plan.py`.

Five survived. One is equivalent: **the condition on the flag**, `if args.compute_coherence:`, as before #610. The
second name is set exactly when the flag is. The other four are not equivalent, because each keeps a full-size slice
#610 does not:
- **a copy kept for coherence**, `ct_slice.copy()`, alive with the original until the original is deleted;
- **a copy scored**, `compute_coherence(coherence_slice.copy(), ...)`;
- **the slice kept** through the metadata, without the delete after scoring;
- **the delete moved** after the metadata is staged.

#610's coherence case catches all four, but it skips here. It imports `scripts/compute_fiber_coherence.py`, which
raises `ImportError` without the pinned villa source, as in any clone without submodules. The portable CPU workflow
does not run this module.

One test is appended to `tests/test_volume_inference_contracts.py` under a section comment.
**`test_preview_ct_lifetime_with_coherence_needs_no_villa`** puts a stand-in module in `sys.modules` under the
scorer's name, as the regional artifact test does. It then runs #610's coherence case, which installs its own
scorer on the stand-in. If the case ever stopped doing that, the stand-in's scorer would fail the test.

The new test alone kills 6 mutants: the four survivors, coherence never kept, and the slice kept in single-model
prediction. With it in the modules, 12 of the 13 are killed, and only the equivalent one survives. With #610's test
deselected, the other modules kill only coherence never kept, 1 of the 13.

### The release, as #631 left it

`docs/VOLUME_INFERENCE.md` said that ensemble and default single-model prediction release the original slice "at
that point", when the figure's image arrays are cleared before staging. That was #610's sentence. After #631 they
release it earlier, once both CT panels are drawn and before layout. The sentence now says so.

No defect was found in the code.

## Verified, no change needed

- **64 MiB.** `read_ct` returns float32, so a 4096-by-4096 slice holds 64 MiB, as #610's entry gives.
- **The release frees the slice.** In Matplotlib 3.10.8, `imshow` keeps a copy: the image's array does not share
  memory with the slice. Deleting the slice after the second panel frees it, and the panels still render.
- **One read.** Both commands read the slice once. #610's test counts the full-slice reads.
- **The ensemble has no coherence option**, so it needs no second name.
- **A failed score.** If the import or the scorer raises, the delete is skipped and the slice lives until the
  command returns. Only the completion messages follow, so nothing large is allocated meanwhile.

## Observations for the owner (not changed)

- **Other coherence tests skip without villa.** In `tests/test_volume_inference_contracts.py`, the enrichment case of
  `test_prediction_sidecar_never_exposes_an_interrupted_write` replaces the scorer with a constant, so it could use
  the same stand-in. `test_predict_records_the_fiber_coherence_it_is_asked_for` and the tests of the scorer itself
  need the real structure tensor, so they rightly need villa.

## Verification

- **The touched module.** `tests/test_volume_inference_contracts.py` gives 224 passed against 223 and the same
  19 skipped, with the same two villa-dependent failures as on main.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. The new test is format-clean, and
    the module keeps the same four format hunks it has on main.
  - Mypy is clean over the worktree's 1,180 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 262 modules, gives the same 397 failing ids as on `5e7867f`, with 7,999 tests passed
  against 7,998.
- **The 321 test modules outside the suite** give the same 23 failing ids as on `5e7867f`, with the same
  3,937 passed, 147 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run again with this record in place, give the same 40 failing ids as on
  `5e7867f`, with the same 735 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `5e7867f`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The commands are unchanged.** Their mutants were run in worktrees, and the harness restored each one.
- **This container is new.** Its clone was shallow, so history was deepened to 2026-11-15 to find #610. The doc audit
  counts commits it cannot reach in the shallow history on both sides alike.
- **Merged since round #232's baseline, and not reviewed:** #611 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928 and
  #930 to #989.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
