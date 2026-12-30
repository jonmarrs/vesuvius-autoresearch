# Design and architecture review — the owner's #749, CT coverage of approved crops checked first

Date: 2026-12-16, checked on 2026-12-30. Baseline: `2b70b83` (main after the owner's #1352).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 22:12 UTC firing on 2026-12-16. The firings from 23:12 onward are left for later rounds.
Since round #383's baseline, `7f93325`, main gained round #383's own record and tests, and the owner's #1352. The
owner's #1354 merged during this round, after the full checks had started, as `42839df`.

It takes **#749** (2026-12-01), the next merge in order. Before it, when the recorded CT Zarr had no defined fill
value, `_ct_crop_matches` in `src/vesuvius_autoresearch/core/proofreader_session.py` checked that each CT chunk was
stored only as it read that chunk. So an older receipt whose approved crop lacked its last chunk was refused only
after the image TIFF had been decoded and an earlier chunk read. #749:
- added `_check_approved_ct_coverage`, which `_verify_exports` calls before it captures any TIFF. When the CT fill is
  undefined, it requires every CT chunk that meets each approved crop, looked up in the inventory captured for the
  recorded array;
- moved the presence check into `_require_ct_chunk`, which both that check and each read now use, and the chunk
  starts along one axis into `_crop_axis_chunk_starts`;
- passed the inventory from `verify_record` through `_progress_summary` to `_verify_exports`;
- extended **`test_historical_export_requires_defined_ct_for_approved_crop`** to nested chunk keys, a directory where
  a chunk should be, and no TIFF or CT read before the refusal. It also reworded one paragraph of
  `docs/PROOFREADER_SESSION_RECORDS.md` and added an entry to `docs/REPOSITORY_AUDIT.md`.

Later owner merges reshaped this code. #763 and #764 made the inventory a pair of entries and a key prefix, from
`_selected_array_inventory`, so an array stored inside the recorded source directory is found too. #776 replaced the
product of axis starts with `_crop_chunk_origins`. None of this code is registered.

## What changed

Four tests for #749, at the end of `tests/test_proofreader_session.py`, with two small helpers:
- **`test_a_crop_ending_one_voxel_into_a_chunk_needs_that_chunk`**;
- **`test_every_approved_crop_is_covered_before_any_is_read`**;
- **`test_without_an_inventory_a_directory_is_not_a_chunk`**;
- **`test_a_chunk_removed_after_the_coverage_check_is_refused_when_read`**.

Nothing else changed. No defect was found in #749's part.

## #749's part

This round made 13 mutants of #749's part of today's code, on `2b70b83`, and ran them against the 15 test modules
that reach the proofreader session, the file captures or the training promotion. With the placeholder described at the
end, 1,454 passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa.

Nine are killed. #749's own test, as later extended, kills five: **the coverage check dropped**, **the key prefix
left out of the inventory lookup**, **a directory in the inventory counted as a chunk**, **the inventory not taken in
`verify_record`**, and **the inventory not passed on by `_progress_summary`**. Other tests kill the other four:
**an axis's chunk starts not aligned to the chunk grid**, **one chunk too many past the crop's end**, and **the skip
for a defined fill dropped** or **inverted**.

Four survived:
- **the axis's chunk starts stopped one voxel short of the crop's end.** Every fixture's crop ends on a chunk face, or
  well inside a chunk. Only a crop whose last voxel is the first voxel of a chunk would lose that chunk. The mutant
  then also skips that layer when comparing the crop;
- **only the first approved crop covered.** Every fixture with a missing chunk has a single approved crop;
- **`exists()` in place of `is_file()` when no inventory is given.** That path serves each read's recheck, and a CT
  array outside the recorded directory. #749's directory fixture is refused earlier, by the inventory;
- **the recheck at each read dropped.** No fixture removes a chunk after the coverage check.

The four new tests kill all four:
- **`test_a_crop_ending_one_voxel_into_a_chunk_needs_that_chunk`** takes a 9-voxel crop at the origin over 8-voxel
  chunks. All eight chunks are needed, and a difference in its last voxel must be found;
- **`test_every_approved_crop_is_covered_before_any_is_read`** has two approved crops, and only the second one's chunk
  is missing;
- **`test_without_an_inventory_a_directory_is_not_a_chunk`** puts a directory, then an empty file, at the only chunk's
  key;
- **`test_a_chunk_removed_after_the_coverage_check_is_refused_when_read`** compares a crop of a real CT Zarr with no
  defined fill value, then removes one of its chunks and compares again.

### The owner's #1352

#1352 added `ink_removal_frontier` to `repro/sota_data/ink_agreement.py`. It's the Pareto frontier of a 0/1 knapsack:
for each number of ink cells lost, the most false cells that rejecting some detections removes. It came with
`tests/test_ink_pruning.py`, a preregistration and entries in the audit and the filing draft. Review 6558890216 made
14 mutants and found 11 killed. The three survivors are equivalent:
- **detections with no false calls not skipped.** They add only states that pruning drops;
- **a default of -1 for an unseen cost.** Every new removal count is positive;
- **the new states built from the updated table.** Before the loop, it holds the same states as the frontier.

The review found no defect, and #1352 merged on the commit reviewed.

### Round #383's PR

#1353 merged onto `7f93325`, where its record's checks had run. Main had not moved.

### The owner's #1354

#1354, opened and merged during this round, lets `grid_pieces` in `repro/fibers/trace_plane.py` take a shifted grid
origin. The cells and crossings are found relative to the origin, and the endpoints stay in the input frame. It also
adds a preregistration and entries in the audit and the filing draft. Review 6559441288 made ten mutants, all killed,
and found no defect. #1354 merged on the commit reviewed.

### The owner's open #1346 and #1348

Neither has moved since round #382 reviewed them, in 6556842099 and 6557402008.

## Verified, no change needed

- **The audit claim.** This round ran #749's version of its test against the code just before it, `e592340`. The
  four cases with a missing chunk in the crop decode the image TIFF and read one 4 by 8 by 8 CT chunk before they
  refuse. At #749, all eight cases pass, and those four read nothing first.
- **The recheck at each read** looks at the file system, not the captured inventory, so a chunk removed after the
  capture is still refused. The code says so, and the fourth new test now checks it.
- **The docs paragraph** says the checker confirms that each approved crop has all its CT chunks before it decodes any
  TIFF or CT voxels, and checks each chunk again when reading it. That is what the code does.

## Observations for the owner (not changed)

None this round.

## Verification

The full checks ran on `2b70b83`, compared with main there. The owner's #1354 then merged, and touches none of this
branch's files. So the checks it could change were run again on `42839df`, on both sides, as noted below.
- **The 15 modules** above give the same 222 failing ids as main, all for want of villa, with 1,312 passed against
  main's 1,308 and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves
    `tests/test_proofreader_session.py` unchanged, on this branch and on main.
  - Mypy is clean over the worktree's 1,327 files with `--python-executable ./.venv/bin/python`.
  - On `42839df`, Ruff `check` and mypy, over 1,328 files, are clean again.
- **The standard suite**, 278 modules, gives the same 412 failing ids as main, with 9,167 passed against 9,163.
- **The 376 test modules outside the suite** give the same 23 failing ids as main, with the same 5,839 passed, 138
  skipped and 2 xfailed.
- **The smoke test** gives 8 passed and 3 skipped.
- **On `42839df`**, `tests/test_proofreader_session.py` and the five files that import `repro/fibers/trace_plane.py`
  give 297 passed against main's 293, with the same 109 failing ids.
- **The 24 modules that read the docs**, with this record's final text and on `42839df`, give the same 48 failing ids
  as main, with the same 919 passed.
- **The doc audit**, on `42839df`, lists the same unresolved references as main. Only the summary counts differ. A
  full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite, so the audit and
  mypy were run without it.

Every failing id is this container's, for want of villa, except the two that the owner's open #1348 mends. This round
ran its mutants for the owner's #1352 and #1354 outside the harness with `PYTHONDONTWRITEBYTECODE` set, and the
branch's worktree held no bytecode caches when its checks began.

## A note on this round's work

- **No code change.** The mutants were run in worktrees, and each was restored afterwards. No owner line changed.
- **The killing test for each of #749's mutants** is the first failure the harness met, which stops at the first
  failure. The mutants for the owner's PRs, and the survivors against the new tests, ran every test in their files,
  and a mutant counts as killed when an id fails that passes at baseline.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so the
  tests among the 15 modules that launch it fail here for that alone. For the mutants only, this round put an empty
  file at the Villa proofreader's path in its own worktree, as round #345 did. The launcher checks only that the file
  exists, and the tests replace the process it starts. The file was removed before the checks above, and nothing
  under villa was committed.
- **Merged since round #232's baseline, and not reviewed:** #750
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
