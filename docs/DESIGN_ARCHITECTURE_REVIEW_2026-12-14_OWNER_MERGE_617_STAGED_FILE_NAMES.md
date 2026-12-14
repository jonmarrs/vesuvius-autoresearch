# Design and architecture review — the owner's #617, staged files named after their output

Date: 2026-12-14. Baseline: `1c07728` (main after the owner's #1014).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 21:12 UTC firing on 2026-12-13. The firings from 22:12 that day to 05:12 on 2026-12-14 are
left for later rounds. Since round #310's baseline, main gained round #310's own record and six of the owner's
merges:
- **#1009** reports exact ties in the pooled fit-only noise ranking;
- **#1011** withholds pooled noise intervals and detectable effects at zero variance;
- **#1012** handles zero spread and undefined comparisons in the six-fit noise study;
- **#1015** verifies render provenance before reporting the six-fit noise floor;
- **#1013** registers and reports finding 145, the band fit's axis check;
- **#1014** adds PHerc. 0268 to the eligible-band recipe.

None of them touches file staging.

It takes **#617** (2026-11-28), the next merge in order. #579 had named every staged file `.staged-*`. That
silently disabled 20 leftover checks in five test files, which look for `.{stem}-*` beside an output. It also broke
three tests, which still injected failures into `Path.rename` after #579 began publishing with `Path.replace`. #617:
- **names staged files after their output again**, in `src/vesuvius_autoresearch/core/new_artifacts.py`.
  `staging_prefix(output)` gives `.{stem}-`, with the stem cut to `STAGING_STEM_LIMIT` (64) characters so that a
  long artifact stem still fits the 255-byte name limit. `staged_file` uses it.
- **fails whichever of `rename` and `replace` targets the output** in the two publication-failure tests.
- **drops the fiber loader** from `test_a_malicious_zip_is_refused_at_the_weights_only_false_sites`. Since #546
  that loader loads weights-only, so torch refuses the zip before the audit runs.
- **adds `tests/test_staged_file_naming.py`** to the standard suite.

Two later merges reworked `staging_prefix`. **#891** bounds the prefix in filesystem bytes rather than characters,
and gives directories the full name, suffix included. **#904** keeps a long suffix whole when the staged name would
be too long. Today `staging_prefix` cuts the name to 64 characters, then drops characters until it fits 64 bytes.
#617's constant, its stem default, the `.{name}-` form and `staged_file`'s call are still in place. None of this code
is registered.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made 10 mutants of today's `new_artifacts.py`, aimed at #617's part of it. It ran them against the 38 test
modules that use the staging helpers or look for a staged leftover: 2,635 passing tests, with 44 ids deselected that
fail on main in this container for want of villa. Nine are killed:
- **the limit at 128 or 32 characters**;
- **no cut at all**;
- **`staged_file` naming its sibling with the suffix**, or **`.staged-` again**;
- **the stem default replaced by the full name**;
- **no leading dot**, or **no trailing dash**;
- **keeping the stem's last 64 characters** rather than its first.

The survivor drops the character cut and keeps the byte loop. It is equivalent. Each character takes at least one
byte, so the longest prefix within 64 bytes has at most 64 characters. Cutting to 64 characters first changes nothing
but the time taken.

Run again without `tests/test_staged_file_naming.py`, the other 37 modules kill only three of the ten: no cut at all,
no leading dot and no trailing dash. A staged file named `.staged-*` again, or after the output's full name, leaves
every leftover glob matching nothing, and a leftover check that matches nothing passes. That is how #579 disabled
the 20 checks. #617's own test now pins the name: the `.export-` prefix, and the stem's first 64 characters. It is in
the standard suite.

## Verified, no change needed

- **The re-enabled leftover checks still see a leftover.** #617 tested them by removing `staged_file`'s cleanup.
  With the same mutant today, 53 tests in ten of the 38 modules fail on the staged file left beside the output,
  where #617 counted 20 in five files. Their globs, such as `.out-*`, `.export-*` and `.prediction-*`, match the
  names `staging_prefix` gives today.
- **The malicious-zip refusal is still tested.** `test_semantic_still_refuses_a_malicious_bundle` in
  `tests/test_fiber_workflow_contracts.py` covers the fiber loader. It and the trimmed test both pass here.
- **The patched publishers.** In both tests, every patched method's stand-in fails only when the destination is the
  output, and otherwise calls the original, bound as a default argument so that each stand-in keeps its own. A
  staging step that uses `rename` or `replace` elsewhere still works.
- **`tests/test_staged_file_naming.py` is in the standard suite.**

## Observations for the owner (not changed)

None this round.

## Verification

- **The 38 modules** above give 2,635 passed and 5 skipped, with the same 44 villa-dependent failures as main's full
  runs.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,185 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 269 modules, gives the same 397 failing ids as on `1c07728`, with the same
  8,198 tests passed.
- **The 317 test modules outside the suite** give the same 23 failing ids as on `1c07728`, with the same
  3,907 passed, 143 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 40 failing ids as on
  `1c07728`, with the same 735 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `1c07728`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The module is unchanged.** Its mutants were run in a worktree at `be7201e`, and the harness restored each one.
  Main then moved to `1c07728`. None of the six merges in between touches `new_artifacts.py` or the 38 modules'
  staging checks.
- **Main moved during validation.** The owner's #1016 to #1019 merged while the full runs above were on `1c07728`.
  None of them touches staging. On their merge, `8b7ba0f`, the 24 doc modules and the doc audit were run again with
  this record in place. They give the same 40 failing ids and 735 passed as main, and the same unresolved
  references.
- **Owner PRs reviewed during this round, with comments only:** #1013 (finding 145, the axis check) and #1014
  (PHerc. 0268 in the band recipe). Both were open at the time, and the owner has since merged them.
- **Merged since round #232's baseline, and not reviewed:** #618 to #631, #634, #636, #638, #640, #642, #643, #645,
  #647, #651, #653, #655, #657, #658, #660, #661, #663, #667, #669, #671, #673, #675, #676, #678, #680, #682, #684,
  #685, #688, #691, #693, #695, #698, #700, #702, #704, #706, #708, #710, #712, #714, #716, #718, #721, #723, #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867 to #875, #879 to
  #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923, #926, #928,
  #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009 and #1011 to #1015.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
