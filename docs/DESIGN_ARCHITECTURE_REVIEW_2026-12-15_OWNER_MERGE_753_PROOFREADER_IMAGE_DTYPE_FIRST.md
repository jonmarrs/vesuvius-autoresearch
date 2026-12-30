# Design and architecture review — the owner's #753, the image dtype checked before decoding

Date: 2026-12-17, checked on 2026-12-30. Baseline: `39f2974` (main after round #387's PR), then `93da2ab`.
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 02:12 UTC firing on 2026-12-17. The firings from 03:12 onward are left for later rounds.
Round #387's record stopped at `06aa702`. Since then main gained the owner's #1368, #1369 and #1371, and round
#387's own record and tests, as #1370. During this round's checks it gained the owner's #1372 to #1379 as well, and
this round's commit is built on `93da2ab`, after all eight.

It takes **#753** (2026-12-02), the next merge in order. When the checker compared an approved image TIFF with the
CT, a TIFF of another dtype was refused only after it had decoded the TIFF and read a CT chunk. #753:
- gave `_capture_tiff`, in `src/vesuvius_autoresearch/core/proofreader_session.py`, an `expected_dtype`, compared
  with the TIFF's dtype in either byte order before any voxel is decoded, and passed the CT's dtype for each image;
- added **`test_export_refuses_image_dtype_mismatch_before_voxel_decoding`**, for both export checks, and let the
  wrappers in other tests pass the new keyword on;
- reworded a paragraph of `docs/PROOFREADER_SESSION_RECORDS.md` and added an entry to `docs/REPOSITORY_AUDIT.md`.

The owner's #766 later moved the check before the page checks and renamed the test
**`test_export_refuses_image_dtype_mismatch_before_strip_validation`**. None of this code is registered.

## What changed

- **Three tests for the owner's #1366,** at the end of `tests/test_detector_prediction_artifacts.py`:
  **`test_prediction_writer_refuses_a_map_of_other_than_real_numbers`**,
  **`test_prediction_writer_accepts_probabilities_of_exactly_zero_and_one`** and
  **`test_prediction_writer_refuses_a_result_without_maps`**.
- **Two tests for the owner's #1367,** at the end of `tests/test_seam_cost.py`:
  **`test_eviction_table_recounts_every_order_for_both_rankings`** and
  **`test_eviction_rows_give_no_credit_for_a_tie`**.
- **Two tests for the owner's #1369,** at the end of `tests/test_patch_catalog_shape.py`:
  **`test_a_corrupt_leading_dimension_is_refused`** and **`test_a_numpy_shape_is_named_in_plain_integers`**.

Nothing else changed. No defect was found in #753's part, and #753 needed no new test. This round also found main's
guard red, and the owner's #1378 fixed it first, as below.

## Main's guard was red

**`test_every_test_of_the_loops_code_is_in_the_standard_suite`**, in
`tests/test_validation_suite_covers_the_loop.py`, asks for every test of the loop's code to be in `VALIDATION_TESTS`.
The owner's #1369 added `tests/test_patch_catalog_shape.py`, which tests `read_patch_catalog` in
`src/vesuvius_autoresearch/core/patch_catalog.py`, and did not list it. The guard passes at `6eb8c64`, just before
#1369, and fails from its merge, `e440d3f`, through `edabf36`. The CPU workflow runs only the portable profile,
which leaves the guard out, so `portable` stayed green.

Round #387's recheck on `e440d3f` ran the test files that #1369 changed but not the guard, and its review of #1369,
6564260238, missed this too. This round's full run on `39f2974` found it, and the round listed the module after
`tests/test_coordinate_cache_publication.py`, as `fff95fc` did for another module the guard asked for. Before this
round's PR opened, the owner's #1378 listed the module at the end of the list, so this round dropped its own line. On
`aa46b05`, #1378's merge, the guard passes, and so do `tests/test_validation_runner.py` and
`tests/test_preserved_source_policy.py`, which also read the list.

## #753's part

This round made five mutants of #753's part of today's code, on `39f2974`, and ran them against the 15 test modules
that reach the proofreader session, the file captures or the training promotion. With the placeholder described at the
end, 1,458 passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa.

Four are killed:
- **the dtype check dropped,** **the CT's dtype not passed,** and **only the kinds compared,** by #753's own test, in
  the approved-patch mode;
- **the CT's byte order kept,** so a big-endian CT is refused, by
  `test_approved_image_and_label_comparisons_use_bounded_blocks`.

One is equivalent: **the TIFF's byte order kept.** The tifffile installed here, 2025.5.10, reports a series' dtype in
native byte order even for a big-endian file, so normalizing that side changes nothing with it.

### The owner's PRs

Round #387 proposed tests for three of the owner's PRs that merged during its checks. This round added them. On
`39f2974`, the three files and `tests/test_eviction_timers.py` give 230 passed and 2 skipped with `-W error`. Each
test kills the mutant it was written for. The code of #1366 and #1369 has not changed since, and #1367's 19 mutants
were run again on `39f2974`'s `repro/fibers/seam_cost.py`, which #1368 extended: all 19 are killed. #1379 later only
added lines to that file.
- **#1366** made the prediction writer check a result's maps before it replaces the previous prediction. Review
  6563455330 found three survivors: the dtype check dropped, so a complex or `timedelta64` map is written; `>= 1` in
  place of `> 1`; and `KeyError` caught in place of `AttributeError`.
- **#1367** added a replay comparing two rules for which seam fits to keep. Review 6563672048 found that no test
  calls `_eviction_rows` or `eviction_table`, and all 9 of its mutants there survived. The first new test recounts
  every order and compares the counts with the printed table. The second sets the bounds to touch zero, where the
  registration gives no credit.
- **#1369** made `read_patch_catalog` refuse a corrupt shape. Review 6564260238 found two survivors: only the YX
  extent checked, so a corrupt leading dimension passes; and the message naming a NumPy shape as NumPy scalars. The
  review first gave the number of test files its mutants ran against as 29, and was corrected to 8.

Two more of the owner's PRs merged during round #387, after its PR opened, and needed no new test:
- **#1368** added `refit_scenarios` to `repro/fibers/seam_cost.py`, which finds every refit set that some preparation
  times within given bounds allow. Review 6564260104 made 15 mutants and found all killed, by the comparison with
  every integer assignment of times.
- **#1371** made `ranked_joins`, in `scripts/afv_generator_seam_repair.py`, check each job's scored paths before a
  retained winner's trim and at batch return. Review 6564326373 made 5 mutants and found all killed. It noted that if
  the pinned Villa `joins.trim_zone` edited the untrimmed paths in place, the check at return would refuse real
  batches. That cannot be checked here, and the registration's run on the cached jobs would show it.

### Round #387's PR

#1370 was opened on `06aa702` after its checks, and merged as `39f2974`. Before it merged, its diff was applied on
`e440d3f`, after #1368 and #1369, and on `85220f1`, after #1371, as its self-review, 6564360212, says. On each,
compared with main:
- the 24 modules that read the docs gave the same 48 failing ids, with 919 passed against 919;
- the doc audit listed the same unresolved references;
- the changed test files and those of the owner's new PRs gave 249 passed against 244 on `e440d3f`, and 185 against
  180 on `85220f1`, with none failing;
- Ruff `check`, the format check and mypy, over 1,348 files, were clean.

### The owner's PRs during this round

Eight of the owner's PRs merged during this round's checks. Each was reviewed at the head that merged, and each
review was posted after its merge. The next round is to add the tests those reviews proposed.
- **#1372** added `joint_cutoff_tradeoff` to `repro/sota_data/ink_agreement.py`, which counts shared cutoff pairs by
  the regions that exceed the false positive cap and those that meet both targets. Review 6564811582 made 20 mutants
  and found 15 killed. The 5 survivors each drop one input check: either percentage, either map's byte check, or the
  ink mask's. Each lets a bad input through without an error. The review proposed three tests that kill all five.
  The audit's example runs as written.
- **#1373** made `main_checkout`, in `scripts/sibling_checkouts.py`, refuse a corrupt `.git` file or `commondir`.
  Review 6565059757 made 11 mutants and found 6 killed and one equivalent. Of the 4 survivors, two accept a bad
  `.git` file whose first line names a real gitdir. The other two refuse a gitdir line with blank lines around it, and
  resolve a relative gitdir against the working directory. The review proposed two tests that kill all four.
- **#1374** gave `LocalPlane.near_interval`, in `repro/fibers/trace_plane.py`, an optional bound on the sine of an
  edge's angle to the plane. Review 6565352649 made 10 mutants and found 9 killed. The survivor checks the sine even at
  a bound of one. It looks equivalent but is not: for 26 of 200 random unit normals here, an edge along the normal
  has a computed sine of 1.0000000000000002, and the mutant drops it. The review proposed a test that kills it.
- **#1375** made the soft-count readers, `scripts/soft_count_sums.py` and `scripts/soft_count_thresholds.py`, refuse
  a map that is not a nonempty 2D float map with finite values in [0, 1]. Review 6565330921 made 12 mutants and
  found 10 killed and one equivalent for the float16 maps that the 2026-10-04 preregistration names. The survivor
  drops the float-kind check, so a `uint8` or boolean map of 0s and 1s is counted as probabilities. The review
  proposed a test that kills it. On 15 valid float16 maps, both readers give results identical to `f97d11a`'s.
- **#1376** made `pooled_pixel_auc`, in `scripts/pixel_auc.py`, refuse corrupt probability and label patches. Review
  6565872647 made 17 mutants and found 4 killed and 7 equivalent, where the input is still refused. Of the 6
  survivors, two refuse a probability of exactly 0 or 1, which a saturated float32 sigmoid gives, and one refuses an
  empty patch beside nonempty ones. The other three let a NaN score with one label class return 0.5, let complex
  labels pass, or raise `TypeError` for a non-iterable. The review proposed two tests that kill all six. It also notes
  that `validate_targets` accepts any target in [0, 1]. A validation set with soft labels would now make each of the
  trainer's curve points log "eval failed" and NaN, where it used to threshold at 0.5.
- **#1377** made `src/vesuvius_autoresearch/core/surface_volume_import.py` re-read each captured file and compare its
  digest when planning, import and verification recheck it, so a same-size rewrite that leaves the stat unchanged is
  refused. Review 6566145483 made 12 mutants and found 3 killed and 6 equivalent. Of the 3 survivors, two put
  planning or import back on the stat check alone, since the new test covers only verification. The third, which
  predates #1377, drops the check of the store and fragment directories. The review proposed two tests that kill all
  three.
- **#1378** listed `tests/test_patch_catalog_shape.py` in the standard suite, as above. Review 6566147867 found no
  problem, and it needs no test.
- **#1379** added `trim_coverage` to `repro/fibers/seam_cost.py`, which separates the newly covered length a skipped
  trim gives up from the losses it avoids. Review 6566154730 made 17 mutants and found 16 killed. The survivor keeps
  float lengths in place of `Fraction`s, which the tests cannot tell because their lengths sum exactly in binary. The
  review proposed a test with lengths of 0.1 and 0.2 that kills it.

The owner's #1380 opened as this round's PR was prepared, and a later review covers it.

## Verified, no change needed

- **The audit claim.** This round ran #753's test against the code just before it, `e111ada`. In both modes, the
  mismatched TIFF was refused only after one TIFF decode and one CT read. At `4fd7947`, neither happens.
- **Either byte order.** On `39f2974`, a big-endian image TIFF of a native CT is accepted in both modes, as the docs
  paragraph and the audit entry say. A big-endian CT is accepted too, by the test that kills the mutant above.

## Observations for the owner (not changed)

None this round.

## Verification

The full checks first ran on `39f2974`, compared with main there, and found main's guard red. With this round's own
list line, the standard suite and the modules outside it were run again on `f97d11a`. #1378 then made the same
change, and the rest were rechecked on `93da2ab`. #1379 added tests in the middle of `tests/test_seam_cost.py`, and
this branch's tests at its end apply after them unchanged. The owner's other PRs since touch none of this branch's
files.
- **On `39f2974`.**
  - The 15 modules above give the same 222 failing ids as main, all for want of villa, with 1,312 passed and 3
    skipped. This branch adds no test to them.
  - The smoke test gives 8 passed and 3 skipped.
- **On `f97d11a`, with this round's list line.**
  - **The standard suite**, 280 modules on this branch and 279 on main, gives 9,254 passed against 9,223. Main's
    failing ids are this branch's, plus the guard. The 31 more passes are the guard, the prediction writer's 10 new
    ids and the catalog file's 20.
  - **The test modules outside the suite**, 387 on this branch and 388 on main, give the same 23 failing ids, with
    6,012 passed against 6,026, 138 skipped and 2 xfailed. The catalog file's 16 ids on main moved into the suite,
    and #1367's 2 new ids are outside it.
- **On `93da2ab`, the rest,** compared with main there.
  - **The 41 changed and affected test files** give 1,523 passed against 1,507, with the same
    28 failing ids, all for want of villa. They are the changed files, the guard and the two other modules
    that read the list, `tests/test_eviction_timers.py`, and the test files of #1372 to #1379 with the other modules
    that import their code.
  - **The 24 modules that read the docs**, with this record's final text, give the same 48 failing ids as
    main, with 919 passed against 919.
  - **The doc audit** lists the same unresolved references as main. Only the summary counts differ. A full run
    leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite, so the audit and mypy
    were run without it.
  - **Ruff 0.9.10** `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves the three
    changed files unchanged, on this branch and on main.
  - **Mypy** is clean over the worktree's 1,348 files with `--python-executable ./.venv/bin/python`.

Apart from the guard on main before #1378, every failing id is this container's, for want of villa. This round ran
its checks of the carried-over tests, of #753's audit claim and of the guard outside the harness with
`PYTHONDONTWRITEBYTECODE` set, and each worktree held no bytecode caches when its checks began.

## A note on this round's work

- **No code change.** The mutants were run in worktrees, and each was restored afterwards. No owner line changed.
- **The killing test for each of #753's mutants** is the first failure the harness met, which stops at the first
  failure. The mutants for the owner's PRs, and the survivors against the new tests, ran every test in their files,
  and a mutant counts as killed when an id fails that passes at baseline.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so the
  tests among the 15 modules that launch it fail here for that alone. For the mutants only, this round put an empty
  file at the Villa proofreader's path in its own worktree, as round #345 did. The launcher checks only that the file
  exists, and the tests replace the process it starts. The file was removed before the checks above, and nothing
  under villa was committed.
- **Merged since round #232's baseline, and not reviewed:** #754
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
  6563455330. Round #388 added the three tests that review proposed.
  The owner's #1367 merged during round #387 too, and was reviewed just after it merged, in 6563672048. Round #388
  added the two tests that review proposed.
  The owner's #1368, #1369 and #1371 merged during round #387, after its PR opened, and were reviewed just after
  they merged, in 6564260104, 6564260238 and 6564326373. Round #388 added two tests for #1369, and #1368 and #1371
  needed no new test.
  The owner's #1372 to #1379 merged during round #388, after its checks began, and were reviewed at the heads that
  merged, in 6564811582, 6565059757, 6565352649, 6565330921, 6565872647, 6566145483, 6566147867 and 6566154730.
  Round #389 is to add the tests those reviews proposed. #1378, which listed #1369's test file in the standard suite
  as the guard asked, needed no new test.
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
