# Design and architecture review — the owner's #698, the edited-label inventory taken without sorting

Date: 2026-12-15, checked on 2026-12-28. Baseline: `f2bbd53` (main after round #356).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 19:12 UTC firing on 2026-12-15. The firings from 20:12 onward are left for later rounds.
Since round #356's baseline, `e024af1`, main gained the owner's #1281 to #1285 and round #356's own record.

It takes **#698** (2026-11-30), the next merge in order. With `--verify-edited-labels`, the checker reads an
edited-label Zarr before it compares the approved label TIFFs with it, and checks the directory again after. In
`src/vesuvius_autoresearch/core/proofreader_session.py`, that preflight took the directory's states from the
inventory that the source fingerprint uses, which also listed every file and returned the list sorted. #698
renames that inventory `_fingerprint_inventory` and builds the edited directory's states straight from the bounded
walk, `_source_entries`, so the preflight no longer gathers or sorts a list of files it never reads.
`docs/PROOFREADER_SESSION_RECORDS.md` now says the checker saves the edited directory's file states for the final
inventory check.

Later merges moved the sort into `_hash_source_files`, so `_fingerprint_inventory` no longer sorts either. They
also bound the directory and the `.zarray` the preflight opened to the states it saves.

#698's test: **`test_approved_labels_equal_to_the_edited_zarr_crops_are_reported`** now replaces `sorted` in the
session module with a failure while it verifies an edited store.

None of this code is registered.

## What changed

Two tests and their store helper added at the end of `tests/test_proofreader_session.py`. No other file changed,
and no owner line changed.

This round made 4 mutants of #698's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,411
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Two are
killed, both by #698's test:
- **the walk sorted again**, by its replaced `sorted`;
- **directories left out of the states**, which leaves out the root, so the preflight refuses the store as changed.

Two survived:
- **The states taken from `_fingerprint_inventory`.** Equivalent today: it records the same states and only adds up
  sizes that the preflight then drops. It no longer sorts, and #698's test would catch a sort put back there.
- **Nested entries left out of the states.** The separator check accepts `/`, so the chunk files of an edited
  store can be nested, as in `1/1/0`. The final check would then meet names that the saved states lack, and refuse
  a store that nothing changed. Every edited store in the tests uses `.`, so none has a nested entry.

The new tests:
- **`test_an_edited_zarr_with_nested_chunk_files_is_verified`** writes the two approved crops into a store with `/`
  separators and requires both pairs and both crops verified.
- **`test_a_nested_edited_chunk_touched_during_verification_is_detected`** moves one nested chunk's modification
  time on by a second as each label TIFF is captured, leaving its bytes as they were. It requires the final check's
  exact refusal. Checked by hand: with that check dropped, it fails, and so does the owner's test that a metadata
  file written during the comparison is detected.

With them, 1,413 passed, and three of the four are killed. The equivalent one survives.

## Verified, no change needed

- **The preflight holds one state per entry and nothing more.** `_source_entries` checks each file as its directory
  is listed (#695), and the preflight keeps only the states it yields, keyed by their names in the store.
- **The saved states cover every chunk that is read.** The comparison reads chunks through Zarr, by key, from the
  same directory. Every chunk file is in the saved states, nested or not. The final check compares every state and
  the count, so a chunk rewritten, added or removed during the comparison is refused.
- **The opened metadata is bound to the saved states.** The preflight takes the states of the directory and its
  `.zarray` before it opens the array, and requires the walk to find the same ones. A `.zarray` swapped between
  those first states and the walk is refused there, and one swapped after the walk by the final check.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `f2bbd53`, all for want of villa, with 1,268 passed
  and 3 skipped against main's 1,266 and 3. The two more passing are the new tests.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,307 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 277 modules, the changed test module among them, gives the same 410 failing ids as
  on `f2bbd53`, with 9,066 passed against main's 9,064. That is one more than round #356 found on `e024af1`. Since
  the owner's #1281, `tests/test_validation_suite_covers_the_loop.py` fails on main: its guard asks for
  `tests/test_afv_generator_default_zone.py` in the standard suite, because that test writes a stand-in named
  `predict.py`, the name of the loop's own predictor. The owner's open #1288 lists it.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `f2bbd53`, with the same
  5,488 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `f2bbd53`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `f2bbd53`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one. The by-hand run
  that dropped the final check was restored with `git checkout`.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 145 of
  the 15 modules' tests on main fail here for that alone. For the mutants only, this round put an empty file at the
  Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file exists, and
  the tests replace the process it starts. The file was removed before the checks below, and nothing under villa was
  committed. The new tests do not launch the proofreader, so they run either way.
- **A correction to round #356.** Its record notes the owner's #1281 reviewed just after it merged, in 6537348258,
  which found no problems. That review did not run the suite guard above, which #1281 made fail. This round's
  review of #1288, in 6538165526, says so.
- **Main moved during validation.** The owner's #1289 merged as `aba2435` after the full runs above, on `f2bbd53`.
  It checks the fitted splines and their geometry before the ranked seam runner trims a refitted winner, in
  `scripts/afv_generator_seam_repair.py`, and touches neither the proofreader session nor the file captures. On
  `aba2435`, the 24 doc modules and the doc audit were run again with this record in place, and the 15 modules
  above with `tests/test_afv_generator_seam_repair.py`. They give the same failing ids as main there and the same
  unresolved references. The doc modules pass the same tests, and the 15 modules the two new ones more.
- **Merged since round #232's baseline, and not reviewed:** #700, #702, #704, #706, #708, #710, #712, #714, #716,
  #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867
  to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920, #922, #923,
  #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to #1019, #1025,
  #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to #1131, #1134,
  #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247 to #1249,
  #1251 to #1253, #1260, #1262, #1267. #1100 and #1104 were reviewed while open (reviews 6431081004 and 6430810898),
  #1117 in round #319, and #1142 in 6435586629, posted just after it merged. The owner's #1128, #1133, #1143 and #1154
  were reviewed while open, in 6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later commit in 6438393083,
  and merged on the commits reviewed. #1253 was reviewed while open, in 6522923273, and merged with one more commit,
  which loads `repro/new_reconstruction/compare.py` by its path in one test. The owner's #1275 was reviewed while open,
  in 6532801576, and merged on the commit reviewed, and #1277 in 6533888990, posted just after it merged. The owner's
  #1281, #1282 and #1283, which merged during this round, were reviewed just after they merged, in 6537348258,
  6537348346 and 6537348439.
  #1284, which merged during round #356, was reviewed just after it merged, in 6537463426, and #1285 while open, in
  6537463561, and merged on the commit reviewed. The owner's #1289, which merged during this round, was reviewed
  just after it merged, in 6538165410.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
