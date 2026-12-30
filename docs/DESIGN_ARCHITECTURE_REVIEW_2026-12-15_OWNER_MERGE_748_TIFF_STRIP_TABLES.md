# Design and architecture review — the owner's #748, strip tables in proofreader TIFF exports

Date: 2026-12-16, checked on 2026-12-30. Baseline: `7f93325` (main after the owner's #1351).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 21:12 UTC firing on 2026-12-16. The firings from 22:12 onward are left for later rounds.
Since round #382's baseline, `14d472d`, main gained the owner's #1350, round #382's own record and tests, and the
owner's #1351.

It takes **#748** (2026-12-01), the next merge in order. Before it, `_capture_tiff` in
`src/vesuvius_autoresearch/core/proofreader_session.py` checked a page's strips only in sum: their byte counts had to
add up to the page's size, and each strip had to lie inside the file. #748:
- added `_has_complete_tiff_strips`. It reads the declared `StripOffsets` and `StripByteCounts` tags, because
  tifffile's parsed tables drop extra entries. It requires one entry per strip of each plane and depth slice, the full
  size for every strip but the last of each plane, the shorter size for that last one, and every strip inside the
  file;
- made `_capture_tiff` check each page through `aspage()`;
- reworded the TIFF paragraph of `docs/PROOFREADER_SESSION_RECORDS.md`, and added an entry to
  `docs/REPOSITORY_AUDIT.md` and the test **`test_tiff_strip_sizes_follow_rows_per_strip`**.

The owner's #781 later added the refusal of a multivalued `RowsPerStrip` tag. None of this code is registered.

## What changed

- **Two tests for #748,** at the end of `tests/test_proofreader_session.py`, with a small helper:
  - **`test_each_strip_table_entry_must_match_the_page`**, with six malformed tables;
  - **`test_strips_of_other_valid_cube_layouts_are_accepted`**, with four valid layouts.
- **Three tests for #1350,** at the end of `tests/test_trace_projection.py`:
  - **`test_a_one_element_point_is_refused_rather_than_broadcast`**;
  - **`test_overflow_along_a_diagonal_normal_fails_instead_of_scoring`**;
  - **`test_a_large_finite_gap_is_scored_without_squaring_it`**.
- **One test for #1351,** **`test_each_side_of_the_region_flags_only_its_own_components`**, at the end of
  `tests/test_ink_components.py`.

Nothing else changed. No defect was found in #748's part.

## #748's part

This round made 21 mutants of #748's part of today's code, on `3458ffa`, and ran them against the 15 test modules
that reach the proofreader session, the file captures or the training promotion. With the placeholder described at the
end, 1,444 passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa.

Eight are killed. #748's own test kills five: **strips counted by floor division**, **every strip given the full
size**, **the strip index counted from 0**, **Boolean rows left unpadded**, and **the check dropped**. An older test
of approved label scans kills **the end of the file excluded**. Two fall to later tests, of separate planes and of a
TIFF cut inside its last strip: **the planes left out of the strip count** and **the end not checked**.

One is equivalent: **`RowsPerStrip` allowed above the image length**. Tifffile reads a larger value as the image
length, so the check can't see one.

Twelve survived:
- **a `RowsPerStrip` of 0 let through**, to a division by zero. The file then raises `ZeroDivisionError` rather than
  the refusal;
- **tifffile's parsed table used for the byte counts**, or **for the offsets**, or **the length check dropped for
  either**. #748's case with an extra strip extends both tables, so the other table's check still refuses it;
- **each strip allowed to be longer than its rows**, or **shorter**. #748's case with wrong sizes shortens one strip
  and lengthens the next, so each one-sided comparison still refuses it;
- **a strip at offset 0 allowed**;
- **the depth left out of the strip count**, **the samples left out of the row size**, or **only the very last strip
  allowed to be short**. No fixture stores a volumetric page, contiguous samples or separate planes with a short
  strip in each;
- **pages read without `aspage()`**. Tifffile yields `TiffFrame` objects after the first page of an OME-TIFF, and
  no fixture is one.

The two new tests kill all twelve:
- **`test_each_strip_table_entry_must_match_the_page`** edits the first page of a 9-voxel cube with four rows per
  strip. Its last strip one byte long or one byte short, an extra byte count, an extra offset, a first strip at
  offset 0 and a `RowsPerStrip` of 0 must each be refused as invalid strip data;
- **`test_strips_of_other_valid_cube_layouts_are_accepted`** writes one volumetric page of 27 strips, one page of nine
  separate planes, one page of nine contiguous samples, and an OME-TIFF. Each must decode to the cube.

### The owner's #1350

#1350 added `projection_gap` to `repro/fibers/trace_plane.py`. It measures how far apart the orthogonal projections
of one crossing onto two planes are, by subtracting the two displacements rather than the projected points, so small
offsets survive a large common position. Of 15 mutants, 11 are killed. One is equivalent: `invalid="raise"` dropped.
For planes from `local_plane`, a NaN needs an infinity first, and making one raises the overflow error. Three
survived:
- **`p.ndim != 1` in place of the shape check.** A one-element point broadcasts to all three coordinates and is
  scored;
- **`over="raise"` dropped.** The test's normal has zero terms, which turn the infinity into NaN, so `invalid` raises
  anyway. With a diagonal normal the mutant returns `inf`;
- **`np.linalg.norm` in place of `np.hypot.reduce`.** No test has a gap whose squares overflow.

The three new tests kill all three. Review 6557921806 found no defect, but miscounted the mutants, as noted at the
end.

### The owner's #1351

#1351 added `ink_component_maps` to `repro/sota_data/ink_agreement.py`. It labels four-connected components of the
full call map and gives each called cell its component's area and whether the component touches the region's
boundary. Of 15 mutants, ten are killed. One is equivalent: `minlength=count + 1` dropped, since the largest label is
`count`. Four survived, because every boundary component in the fixtures touches the last row or a corner:
- **the side columns not flagged**;
- **only the first column flagged**, or **only the last**;
- **only the last row flagged**, among the rows.

The new test puts one call at the middle of each side and one at the center, and kills all four. Review 6558252272
found no defect.

### Round #382's PR

#1349 merged onto `a7f4de3`, which already held the owner's #1350. Its record's checks ran on `a66383d` and
`14d472d`. Just before it merged, its diff was also checked on `a7f4de3`:
- the 24 modules that read the docs gave main's 48 failing ids and 919 passed;
- the doc audit listed the same unresolved references as main;
- the nine test files that round or #1347 and #1350 touch gave 615 passed against main's 610. The only added failure
  was the new #747 test, which needs villa;
- Ruff `check` and mypy were clean.

### The owner's open #1346 and #1348

Neither has moved since round #382 reviewed them, in 6556842099 and 6557402008.

## Verified, no change needed

- **The audit claim.** This round reproduced it in-process on `9508b36` and on `e592340`, with #748's 9-voxel
  fixtures of four rows per strip.
  - Before #748, the `uint16` cube with mis-sized strips and both cubes with an extra strip were accepted, with the
    voxels unchanged. The packed cube with mis-sized strips was refused, because tifffile could not read it.
  - After it, all four are refused as invalid strip data, and both valid cubes are accepted. Main gives the same.
- **Large `RowsPerStrip` values.** Tifffile reads a value above the image length, such as the TIFF default of
  `2**32 - 1`, as the image length. So such a file still has one strip per plane, and the check accepts it.
- **The docs paragraph** says each page must declare exactly the offsets and byte counts its strip layout needs,
  with a shorter final strip and packed Boolean row padding. That is what the check enforces.

## Observations for the owner (not changed)

None this round.

## Verification

All checks ran on `7f93325`, compared with main there:
- **The 15 modules** above give the same 222 failing ids as main, all for want of villa, with 1,308 passed against
  main's 1,298 and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves
    `tests/test_proofreader_session.py`, `tests/test_trace_projection.py` and `tests/test_ink_components.py`
    unchanged, on this branch and on main.
  - Mypy is clean over the worktree's 1,326 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 412 failing ids as main, with 9,163 passed against 9,153.
- **The 375 test modules outside the suite** give the same 23 failing ids as main, with 5,831 passed against main's
  5,827, 138 skipped and 2 xfailed.
- **The smoke test** gives 8 passed and 3 skipped.
- **The 24 modules that read the docs**, with this record's final text, give the same 48 failing ids as main,
  with the same 919 passed.
- **The doc audit** lists the same unresolved references as main. Only the summary counts differ. A full run leaves
  the LeJEPA launcher's ignored runner script behind, which four dated records cite, so the audit and mypy were run
  without it.

Every failing id is this container's, for want of villa, except the two that the owner's open #1348 mends. This round
ran its mutants for the owner's other merges outside the harness with `PYTHONDONTWRITEBYTECODE` set, and the branch's
worktree held no bytecode caches when its checks began.

## A note on this round's work

- **No code change.** The mutants were run in worktrees, and each was restored afterwards. No owner line changed.
- **The killing test for each of #748's mutants** is the first failure the harness met, which stops at the first
  failure. The mutants for the owner's other merges, and the survivors against the new tests, ran every test in
  their files, and a mutant counts as killed when an id fails that passes at baseline.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so the
  tests among the 15 modules that launch it fail here for that alone. For the mutants only, this round put an empty
  file at the Villa proofreader's path in its own worktree, as round #345 did. The launcher checks only that the file
  exists, and the tests replace the process it starts. The file was removed before the checks above, and nothing
  under villa was committed.
- **Corrections to two reviews.**
  - Review 6557921806, of #1350, counts 22 mutants with 18 killed. There were 15, with 11 killed. Its equivalent
    mutant and three survivors stand.
  - Review 6558252272, of #1351, says each boundary component in the fixtures touches the first row or a side next to
    it. One touches only the last row. Its list of survivors stands.
- **Merged since round #232's baseline, and not reviewed:** #749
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
