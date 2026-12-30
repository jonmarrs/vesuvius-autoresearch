# Design and architecture review — the owner's #751, strict label reads in both proofreader launches

Date: 2026-12-17, checked on 2026-12-30. Baseline: `3fd97a5` (main after the owner's #1359), rechecked on `a12237b`
and `780d011`.
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 00:12 UTC firing on 2026-12-17. The firings from 01:12 onward are left for later rounds.
Since round #385's baseline, `301c4fc`, main gained the owner's #1357, round #385's own record and test, and the
owner's #1359. During this round the owner's #1360, #1361 and #1362 merged too, then #1348 and #1346, and main
reached `780d011`.

It takes **#751** (2026-12-01), the next merge in order. Both proofreader launches scan the label array's range when
its dtype is wider than one byte. They check up front that every label chunk is stored when the fill is undefined, but
they opened the array permissively. So a chunk removed after that check left Zarr's output buffer as it was. #751:
- opened the label reader with `require_defined_chunks=True`, the strict option of #750, in the preflight of
  `scripts/launch_proofreader.py` and in `prepare_record` in `src/vesuvius_autoresearch/core/proofreader_session.py`;
- added **`test_label_range_scan_refuses_chunk_removed_after_coverage`**, for both launches and both chunk-key
  separators;
- adjusted two older tests for the strict opening: one ignores the probe for `.zarray` that it makes, and one stand-in
  reader accepts the new keyword;
- reworded a paragraph of `docs/PROOFREADER_SESSION_RECORDS.md` and added an entry to `docs/REPOSITORY_AUDIT.md`.

None of this code is registered.

## What changed

- **Two tests for the owner's #1357,** at the end of `tests/test_trace_projection.py`:
  - **`test_overflow_at_one_end_of_an_edge_fails_instead_of_scoring`**;
  - **`test_motion_far_from_the_origin_matches_the_same_motion_near_it`**.
- **Two tests for the owner's #1362,** at the end of `tests/test_ink_shifts.py`:
  - **`test_shift_counts_refuse_a_list_or_wrong_rank_even_when_aligned`**, for a list, a 1D map and a 0D map;
  - **`test_shift_counts_reject_one_ambiguous_count_among_exact_ones`**.

Nothing else changed. No defect was found in #751's part, and #751 needed no new test.

## #751's part

This round made two mutants of #751's part of today's code, on `3fd97a5`, and ran them against the 15 test modules
that reach the proofreader session, the file captures or the training promotion. With the placeholder described at the
end, 1,458 passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa.

Both are killed by #751's own test: **the label reader opened permissively in the launcher's preflight**, and **in
`prepare_record`**. The cases with dot-separated keys fail first, for the regular and the recorded launch.

### The owner's #1357

#1357 added `projection_rms` to `repro/fibers/trace_plane.py`. It scores how far apart two fixed planes' projections
of a straight edge are, as an RMS over the edge, from the gaps at its two ends. It shares the relative displacement of
`projection_gap`, now `_displacement`. Review 6561031548, posted just after it merged, made 13 mutants and found ten
killed. One is equivalent: `invalid="raise"` dropped, since a NaN from finite planes and points needs an infinity
first. Two survived:
- **`over="raise"` dropped.** The test's overflow goes through the zero terms of an axis normal, so `invalid` raises
  anyway;
- **the center not subtracted before the dot product.** The test of large positions uses an axis normal, for which
  both forms are exact.

The two new tests kill both:
- **`test_overflow_at_one_end_of_an_edge_fails_instead_of_scoring`** uses a diagonal normal and an edge that
  overflows at one end only. Without the error state, the score is `inf`;
- **`test_motion_far_from_the_origin_matches_the_same_motion_near_it`** scores the same two planes and edge near the
  origin and at `2**60` along each axis, with a normal that mixes two axes. Both must give the same score, 1,280. The
  mutant's far score is 1,536.

The review found no defect.

### The owner's #1359

#1359 added `leave_two_out_joint_thresholds` to `repro/sota_data/ink_agreement.py`. For each pair of regions, it
refits the pooled joint cutoffs with both left out. `held_out_joint_thresholds` now shares the same fold loop with
folds of one region. Review 6561447656, posted just after it merged, made 11 mutants and found ten killed. The
survivor is equivalent: the regional loop removing only a fold's first region, since only
`held_out_joint_thresholds` passes a regional target, and its folds hold one region. The review found no defect.

### The owner's #1360

#1360 added `per_region_fp` to `held_out_joint_thresholds`. It requires the same cutoffs to meet the false positive
limit in every training region, and gives None if any training region lacks known bare cells. Review 6561797773,
posted just after it merged, made 10 mutants and found all killed. It found no defect.

### The owner's #1361

#1361 added `LocalPlane.near_interval` to `repro/fibers/trace_plane.py`. It returns the part of a straight edge
within a tolerance of a fitted plane, as exact fractions of the edge. Review 6561827275, posted while it was open,
made 14 mutants and found ten killed. One is equivalent: `invalid="raise"` dropped, as for #1357. Three survived, and
the review proposed a test for each:
- **the upper clamp dropped**, since every test interval ended at exactly 1;
- **`over="raise"` dropped**, which gives `OverflowError` where the projections raise `FloatingPointError`;
- **the center not subtracted before the dot product.**

The owner added versions of all three tests before it merged, in `d73ca0e`. This round checked on `a4909f4` that they
kill the three survivors, and that the tests for #1357 still kill theirs after them.

### The owner's #1362

#1362 added `ink_shift_counts` to `repro/sota_data/ink_agreement.py`. It counts ink hits and bare false positives at
every circular displacement of a call map, by FFT cross-correlation. Review 6562290802, posted just after it merged,
made 14 mutants and found ten killed. One is equivalent: the size check dropped, since numpy's FFT refuses zero points
with `ValueError` too. Three survived. In each rejection test the other two masks are misaligned, so `_check_mask`
refuses first:
- **the type check dropped.** A list of calls with aligned labels gets `AttributeError`;
- **the rank check dropped.** Aligned 1D or 0D maps get `IndexError`, since `_check_mask` checks only shape, dtype
  and masking;
- **`np.all` changed to `np.any` in the check for ambiguous counts.** The rounding test makes every count ambiguous.

The two new tests kill all three, with aligned labels and with one ambiguous count among exact ones. The review found
no defect.

### Round #385's PR

#1358 merged onto `5f001c6`, which already held the owner's #1357. Its record's checks ran on `301c4fc`. Just before it
merged, its diff was also checked on `5f001c6`:
- the 24 modules that read the docs gave main's 48 failing ids and the same 919 passed;
- the doc audit listed the same unresolved references as main;
- `tests/test_volume_read_contracts.py` and the five files that import `repro/fibers/trace_plane.py` gave 168 passed
  against main's 166;
- Ruff `check`, the format check and mypy, over 1,328 files, were clean.

### The owner's #1346 and #1348

Both merged after this round's checks, on the heads that round #382 reviewed, in 6556842099 and 6557402008. Neither
touches this branch's files. #1348 mends the two tests that failed on main for a reason other than villa.

That review of #1346 found four surviving mutants that bear on its registered rules, and proposed tests for them.
#1346 merged without those tests. Round #387 is to add them, after checking them again on main.

## Verified, no change needed

- **The audit claim.** This round ran #751's test against the code just before it, `008b794`. The regular launch
  accepted the seeded labels and started the child, with both separators. The recorded launch read all eight label
  chunks and refused only at its final check, as labels that changed during receipt creation. At `dea6619`, all four
  cases stop at the first label read and name the missing key, without starting Villa or writing a receipt.
- **The CT reader can stay permissive.** The preflight checks the CT's chunk coverage from its inventory but reads no
  CT voxels. The checker reads CT voxels only to compare approved crops, through a strict reader of its own.
- **The docs paragraph** says the range scan's reader checks each chunk at fetch time and names a missing key when the
  fill is undefined. That is what the code does.

## Observations for the owner (not changed)

None this round.

## Verification

The full checks ran on `3fd97a5`, compared with main there. The owner's #1360, #1361 and #1362 then merged. #1361
added tests at the end of `tests/test_trace_projection.py`, so this round's tests for #1357 were added again after
them. The checks that these merges could change were run again on `a12237b`, on both sides, as noted below.
- **The 15 modules** above give the same 222 failing ids as main, all for want of villa, with the same 1,312 passed
  and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves
    `tests/test_trace_projection.py` unchanged, on this branch and on main, and on `a12237b` also
    `tests/test_ink_shifts.py`.
  - Mypy is clean over the worktree's 1,328 files with `--python-executable ./.venv/bin/python`.
  - On `a12237b`, Ruff `check` and mypy, over 1,329 files, are clean again.
- **The standard suite**, 278 modules, gives the same 412 failing ids as main, with the same 9,169 passed.
- **The 377 test modules outside the suite** give the same 23 failing ids as main, with 5,857 passed against 5,855,
  138 skipped and 2 xfailed.
- **The smoke test** gives 8 passed and 3 skipped.
- **On `a12237b`**, the ten files that import `repro/sota_data/ink_agreement.py` or `repro/fibers/trace_plane.py`
  give 281 passed against main's 275, with no failures.
- **The 24 modules that read the docs**, with this record's final text and on `a12237b`, give the same 48
  failing ids as main, with 919 passed against 919.
- **The doc audit**, on `a12237b`, lists the same unresolved references as main. Only the summary counts differ. A
  full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite, so the audit and
  mypy were run without it.

The owner's #1348 and #1346 then merged, just before this branch's first commit was pushed. So its diff was applied
on `780d011`, and the same checks were run there on both sides:
- the ten files above and the five that #1348's review ran give 649 passed against main's 643, with the
  same two failing ids, which need villa's structure-tensor source. The two tests that #1348 mends pass on
  both sides;
- the 24 modules that read the docs, with this record's final text, give the same 48 failing ids as main,
  with 919 passed against 919;
- the doc audit lists the same unresolved references as main;
- Ruff `check`, the format check and mypy, over 1,345 files, are clean.

Every failing id is this container's, for want of villa, except the two that the owner's #1348 mends. This round
ran its mutants for the owner's #1357, #1359, #1360, #1361 and #1362 outside the harness with
`PYTHONDONTWRITEBYTECODE` set, and the branch's worktree held no bytecode caches when its checks began.

## A note on this round's work

- **No code change.** The mutants were run in worktrees, and each was restored afterwards. No owner line changed.
- **The killing test for each of #751's mutants** is the first failure the harness met, which stops at the first
  failure. The mutants for the owner's PRs, and the survivors against the new tests, ran every test in their files,
  and a mutant counts as killed when an id fails that passes at baseline.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so the
  tests among the 15 modules that launch it fail here for that alone. For the mutants only, this round put an empty
  file at the Villa proofreader's path in its own worktree, as round #345 did. The launcher checks only that the file
  exists, and the tests replace the process it starts. The file was removed before the checks above, and nothing
  under villa was committed.
- **Merged since round #232's baseline, and not reviewed:** #752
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
  round #386 on the commits reviewed. #1348 needed no new test. Round #387 is to add the tests that the review
  proposed for #1346.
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
