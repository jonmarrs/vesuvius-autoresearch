# Design and architecture review — the owner's #752, strict CT reads in the export checks

Date: 2026-12-17, checked on 2026-12-30. Baseline: `8d0ee8c` (main after round #386's PR).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 01:12 UTC firing on 2026-12-17. The firings from 02:12 onward are left for later rounds.
Round #386's record stopped at `780d011`. Since then main gained the owner's #1363 and #1364, and round #386's own
record and tests, as #1365. During this round's checks it gained the owner's #1366 and #1367, as `dc58ff5` and
`06aa702`.

It takes **#752** (2026-12-02), the next merge in order. When the checker compares approved crops or edited labels
with the CT, it first checks that each approved crop's CT chunks are stored if the fill is undefined. But it opened
the CT permissively. So a chunk removed between that check and Zarr's fetch left the seeded output buffer in place,
and the comparison went on. #752:
- opened the checker's CT reader in `verify_record`, in `src/vesuvius_autoresearch/core/proofreader_session.py`,
  with `require_defined_chunks=True` whenever an export check runs;
- added **`test_export_refuses_ct_chunk_removed_during_fetch`**, for both export checks and both chunk-key
  separators, and gave `_session_without_villa` an option for the CT's fill;
- reworded a paragraph of `docs/PROOFREADER_SESSION_RECORDS.md` and added an entry to `docs/REPOSITORY_AUDIT.md`.

None of this code is registered.

## What changed

- **A test for the owner's #1363,** at the end of `tests/test_ink_call_offsets.py`:
  **`test_call_offsets_refuse_a_list_of_calls_with_aligned_labels`**.
- **Four tests for the owner's #1346:**
  - at the end of `tests/test_new_reconstruction_known_text_chance.py`:
    **`test_two_runs_on_one_winding_are_not_a_pair`**,
    **`test_a_winding_with_exactly_a_tenth_of_the_letters_is_one_of_theirs`** and
    **`test_a_p_of_exactly_the_line_has_support`**;
  - at the end of `tests/test_new_reconstruction_band_v5.py`:
    **`test_a_window_level_with_the_top_reversed_one_is_not_above_it`**.

Nothing else changed. No defect was found in #752's part, and #752 needed no new test.

## #752's part

This round made three mutants of #752's part of today's code, on `8d0ee8c`, and ran them against the 15 test modules
that reach the proofreader session, the file captures or the training promotion. With the placeholder described at the
end, 1,458 passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa.

Two are killed:
- **the CT reader opened permissively**, by #752's own test, with dot-separated keys first;
- **strict reads without an export check**, which also hands the CT to the progress summary, by
  `test_receipt_is_an_initial_record_even_if_gui_has_no_progress`.

One is equivalent: **every reader strict.** Strict opening changes only chunk fetches, and `verify_record` reads no
voxels through the label reader, or through the CT reader when no export check runs.

### The owner's #1346

Round #382's review of #1346, 6556842099, found four surviving mutants that bear on its rules, and proposed tests for
them. #1346 merged on the head reviewed, without those tests. Its two modules and their test files have not changed
since. This round added four tests, which pass on `8d0ee8c` with `-W error`, and each kills one mutant:
- **runs on one winding paired.** The registration pairs runs "on two other windings", but every fixture winding has
  one run. The new test gives each of the 16 free windings a second run;
- **`>` in place of `>=` for `MAIN_SHARE`.** The code's comment calls a winding that holds that share of the letters'
  cells one of the letters' windings. The new test puts exactly a tenth on a third winding, so the read is refused;
- **`p < LINE` in place of `<=`.** The registration says "p at most 0.05". The new test sets p at the line;
- **`v >= top` in place of `v > top`.** The band registration counts the windows that the glyph network puts "above
  every reversed window". The new test puts a reading window level with the top reversed one. Its log is empty, so the
  record skips the map comparisons.

Round #382's review also gave "at least a tenth" as the amendment's words. No registration on main has them.

### The owner's #1363

#1363 added `ink_call_offsets` to `repro/sota_data/ink_agreement.py`. At each small offset, it counts the binary
ink calls at fixed labeled centers against their neighbours', without wrapping. Review 6562874303, posted just after
it merged, made 13 mutants and found eight killed. Four are equivalent: the rank and size checks, the sign check on the
radius, and `>=` made `>` in the window check. With aligned maps each still ends in `ValueError`. One survived:
**the type check dropped**, so a list of calls with aligned labels gets `AttributeError`. The new test kills it. The
review found no defect.

### The owner's #1364

#1364 made `depth_band_for` refuse a corrupt recorded volume field, such as a dict, bytes or a nested list, and allow a
list only under `uris`. The writers record `uri` and `val_uri` as single paths. Review 6562874461, posted just after it
merged, made 7 mutants and found all killed. It found no defect.

### Round #386's PR

#1365 merged as `8d0ee8c`, onto `d50569d`, which held the owner's #1363 and #1364. Just before it merged, its diff was
checked on `d50569d`, as its self-review, 6562879541, says:
- the 24 modules that read the docs gave main's 48 failing ids and the same 919 passed;
- the 16 files that import the ink and trace modules, or that #1348's review ran, gave 663 passed against 657, with
  the same two failures, which need villa's structure-tensor source;
- the doc audit listed the same unresolved references as main;
- Ruff `check`, the format check and mypy, over 1,346 files, were clean.

### The owner's #1366

#1366 made `write_prediction`, in `src/vesuvius_autoresearch/detector/prediction.py`, check a result's maps before it
replaces the previous prediction. A probability map must be a nonempty finite 2D map of real numbers in [0, 1], and
the coverage and fragment-mask maps must be boolean maps of its shape. A direct result is checked before the staging
file is opened, and a producer's result just after the call. The one producer, `detector/infer.py`, clips its map to
[0, 1] and leaves uncovered pixels at zero, so it is refused only for a non-finite model output.

Review 6563455330, posted just after it merged, made 13 mutants and ran them against the writer's test file. It found
eight killed, and no defect. Two are equivalent: dropping the rank or the size check. `coverage_summary` requires a
nonempty 2D coverage map, and the shape check then makes the probability map match it. Three survived:
- **the dtype check dropped,** so a complex or `timedelta64` map is written, and an object map gets `TypeError`;
- **`probability >= 1` in place of `> 1`,** since no test writes a probability of exactly 0 or 1;
- **`except KeyError` in place of `except AttributeError`,** so a result without maps escapes as `AttributeError`.

The review proposed a test for each. This round's checks had begun when #1366 merged, so round #388 is to add them.

### The owner's #1367

#1367 added a replay to `repro/fibers/seam_cost.py`. With two pending slots, it compares two rules for which seam fits
to keep: by rank, as before, or by the time already spent preparing each fit, with rank breaking ties. It added a
registration, `docs/preregistration/2026-12-30_timed_eviction.md`, an entry in `docs/REPOSITORY_AUDIT.md` whose snippet
prints `eviction_table()`, a paragraph of the filing draft and three tests. The ranked runner is unchanged.

Review 6563672048, posted just after it merged, read the replay against its registration and found no defect. It made
19 mutants:
- **The 10 in `_refits`, `_reprice`, `_repeat_bounds` and `_paired_refit_bounds` are killed.** The tests compare the
  timed rule with an independent prefix model over every arrival order, and both bounds with every choice of timing.
- **All 9 in `_eviction_rows` and `eviction_table` survive,** because no test calls either. Six change the printed
  table on the recorded data. The other three would break the registration's rules: no credit for a tie, and a
  definite saving only when the upper bound is below zero.

The review proposed two tests that kill all nine, and round #388 is to add them. This record leaves the table's
results to the owner's review, as #1367 asks.

No owner PR is open.

## Verified, no change needed

- **The audit claim.** This round ran #752's test against the code just before it, `dea6619`. All four cases compared
  the seeded buffer with the TIFF and refused only at the final inventory check, as a recorded CT that changed during
  export verification. At `e111ada`, all four name the missing key, after decoding only the image TIFF.
- **The docs paragraph** says the checker checks each required chunk before reading it, and that the Zarr v2 reader
  also rejects a chunk missing at fetch time. That is what the code does.

## Observations for the owner (not changed)

None this round.

## Verification

The full checks ran on `8d0ee8c`, compared with main there:
- **The 15 modules** above give the same 222 failing ids as main, all for want of villa, with the same 1,312 passed
  and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves the three
    changed test files unchanged, on this branch and on main.
  - Mypy is clean over the worktree's 1,346 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 279 modules, gives the same 410 failing ids as main, with the same 9,192 passed. None of
  the changed test files is in it.
- **The 386 test modules outside the suite** give the same 23 failing ids as main, with 5,973 passed against 5,968,
  138 skipped and 2 xfailed. The five added passes are this round's tests.
- **The smoke test** gives 8 passed and 3 skipped.
- **The 24 modules that read the docs** give the same 48 failing ids as main, with 919 passed against 919, and
  **the doc audit** lists the same unresolved references as main. Both were run again on `06aa702` with this
  record's final text, as below. A full run leaves the LeJEPA launcher's ignored runner script behind, which four
  dated records cite, so the audit and mypy were run without it.

**Main moved to `06aa702`,** through `dc58ff5`, after these checks began. The branch's changes were then checked on it,
compared with main there:
- the 24 modules that read the docs give the same 48 failing ids, with 919 passed against
  919;
- the three changed test files, with those of #1366 and #1367 and the detector CLI's, give 219 passed
  against 214, and none fail;
- the doc audit lists the same unresolved references as main;
- Ruff `check`, the format check of the three changed files, and mypy over 1,346 files are clean.

Every failing id is this container's, for want of villa. This round ran its mutants for the owner's #1346 outside the
harness with `PYTHONDONTWRITEBYTECODE` set, and the branch's worktree held no bytecode caches when its checks began.

## A note on this round's work

- **No code change.** The mutants were run in worktrees, and each was restored afterwards. No owner line changed.
- **The killing test for each of #752's mutants** is the first failure the harness met, which stops at the first
  failure. The mutants for the owner's PRs, and the survivors against the new tests, ran every test in their files,
  and a mutant counts as killed when an id fails that passes at baseline.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so the
  tests among the 15 modules that launch it fail here for that alone. For the mutants only, this round put an empty
  file at the Villa proofreader's path in its own worktree, as round #345 did. The launcher checks only that the file
  exists, and the tests replace the process it starts. The file was removed before the checks above, and nothing
  under villa was committed.
- **Merged since round #232's baseline, and not reviewed:** #753
  to #772, #774 to #852, #854 to #865, #867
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
  just after it merged, in 6538165410. The owner's #1293, which merged during round #360, was reviewed just after it
  merged, in 6539572874, and #1294, #1295 and #1296, which merged during round #360 too, in 6539670216,
  6539778880 and 6539837702. Round #360 added a test for #1296. The owner's #1298, which merged during round #361,
  was reviewed just after it merged, in 6540406455, and round #361 added five tests for it.
  The owner's #1300, which merged at the start of round #362, was reviewed just after it merged, in 6541332556, and
  round #362 added a test for it.
  The owner's #1302 and #1303, which merged between rounds #362 and #363, were reviewed after they merged, in
  6542544922 and 6542545063, and round #363 added tests for both. The owner's #1305, which merged during round
  #363, was reviewed just after it merged, in 6542658015, and round #363 added a test for it.
  The owner's #1306, which merged during round #364, was reviewed just after it merged, in 6542940556, and
  needed no new test. The owner's #1308, which merged during round #364 too, was reviewed just after it merged, in
  6543723215, and round #364 added a test for it. The owner's #1310, which merged during round #365, was reviewed just
  after it merged, in 6544611299, and round #365 added two tests for it. The owner's #1312, which merged during round
  #366, was reviewed just after it merged, in 6545434260, and round #366 added a test for it. The owner's #1313, which
  merged during round #366 too, was reviewed just after it merged, in 6545736919, and round #366 added two tests for
  it. The owner's #1315, which merged during round #367, was reviewed just after it merged, in 6546704599, and round
  #367 added four tests for it. The owner's #1317, which merged during round #368, was reviewed just after it merged,
  in 6547611806, and round #368 added four tests for it. The owner's #1319, which merged during round #369, was
  reviewed just after it merged, in 6548470421, and needed no new test. The owner's #1331, which merged during round
  #379, was reviewed just after it merged, in 6554574826, and round #379 added two tests for it.
  The owner's #1333, which merged during round #380, was reviewed just after it merged, in 6555078230, and round
  #380 added three tests for it.
  The owner's #1334, which merged during round #380, was reviewed just after it merged, in 6555256238, and round
  #380 added one test for it.
  The owner's #1337 and #1338, which merged between rounds #380 and #381, were reviewed just after they merged, in
  6555857441 and 6555857580. Round #381 added two tests for #1337, and a test and a small change for #1338.
  The owner's #1339, #1341 and #1342, which merged during round #381, were reviewed just after they merged, in
  6555984836, 6556140969 and 6556337553. Round #381 added two tests for #1339, one for #1341 and four for #1342.
  The owner's #1343 and #1345, which merged between rounds #381 and #382, were reviewed after they merged, in
  6556837655 and 6556837766. Round #382 added two tests for #1343. The owner's open #1348, which mends an older test
  that #1345 left failing, was reviewed in 6557402008. The owner's #1347, which merged during round #382, was reviewed
  just after it merged, in 6557013486, and round #382 added three tests for it.
  The owner's #1350, which merged during round #382, and #1351, which merged during round #383, were reviewed after
  they merged, in 6557921806 and 6558252272. Round #383 added three tests for #1350 and one for #1351.
  The owner's #1352 was reviewed while open, in 6558890216, and merged between rounds #383 and #384 on the commit
  reviewed. #1354 was reviewed while open, in 6559441288, and merged during round #384 on the commit reviewed.
  Neither needed a new test.
  The owner's #1356, which merged during round #385, was reviewed just after it merged, in 6560441053, and needed no
  new test.
  The owner's #1357, which merged during round #385, and #1359, which merged between rounds #385 and #386, were
  reviewed just after they merged, in 6561031548 and 6561447656. Round #386 added two tests for #1357, and #1359
  needed no new test.
  The owner's #1360, #1361 and #1362 merged during round #386. #1360 and #1362 were reviewed just after they merged,
  in 6561797773 and 6562290802, and #1361 while it was open, in 6561827275. #1360 needed no new test. The owner added
  versions of the three tests proposed for #1361 before it merged, and round #386 added two tests for #1362.
  The owner's #1346 and #1348, which round #382 reviewed while open, in 6556842099 and 6557402008, merged during
  round #386 on the commits reviewed. #1348 needed no new test, and round #387 added four tests for #1346.
  The owner's #1363 and #1364 merged during round #386, after its record's checks, and were reviewed just after they
  merged, in 6562874303 and 6562874461. Round #387 added a test for #1363, and #1364 needed no new test.
  The owner's #1366 merged during round #387, after its checks began, and was reviewed just after it merged, in
  6563455330. Round #388 is to add the three tests that review proposed.
  The owner's #1367 merged during round #387 too, and was reviewed just after it merged, in 6563672048. Round #388
  is to add the two tests that review proposed.
  The owner's #1304 was reviewed while open, in 6542604407, and merged during round #368 on the commit reviewed. Round
  #368 added six tests for it.
  The owner's #1321 was reviewed while open, in 6549348840, 6549618029, 6550094776, 6553272573 and 6554545746,
  and merged during round #380 on the commit last reviewed. It needed no new test.
  The owner's #1335 was reviewed while open, in 6555360552, and merged between rounds #380 and #381 on the commit
  reviewed. The test that review proposed came with the owner's #1340, which was reviewed while open, in 6555975790,
  and merged during round #381 on the commit reviewed. It needed no new test.
  The owner's #1287 and #1288 were reviewed while open, in 6537779870 and 6538165526, and merged on the commits
  reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
