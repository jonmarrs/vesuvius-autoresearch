# Design and architecture review — the owner's #738, one read planner for every regular fill

Date: 2026-12-16, checked on 2026-12-29. Baseline: `67db5a2` (main after round #375).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 14:12 UTC firing on 2026-12-16. The firings from 15:12 onward are left for later rounds.
Since round #375's baseline, `6514df9`, main gained only round #375's own record and test.

It takes **#738** (2026-12-01), the next merge in order. Before it, only a regular scan with a fill in 0..255 used
the clipped extent and slab planning of #734 and #736. With an undefined or out-of-range fill, the scan confirmed
complete coverage and then read the older grid of up to 64 voxels per axis. #738 renamed the planner
`_regular_label_regions` and gave it a `skip_missing` flag. With the flag set, it walks the stored chunks as before.
Without it, it visits every chunk of the grid, so the scan plans every regular fill the same way.

Today this is the grid branch of `_regular_label_regions` and its call with `skip_missing=fill_in_range` in
`validate_input_arrays`, in `src/vesuvius_autoresearch/core/proofreader_session.py`. #738 made the call only when no
decoded-chunk cap was given, so a regular launch with `--max-file-bytes` kept the older grid. #747 later made the
call for every regular launch, and that condition is left to its round.

#738 extended **`test_unrecorded_label_scan_uses_the_in_bounds_chunk_extent`** in
`tests/test_proofreader_launcher.py` to fills 0, None and 256 over fully stored chunks.

None of this code is registered.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made six mutants of #738's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,432
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. All six are
killed:
- **the grid's origins taken per block** rather than per chunk, and **the grid's origins taken from its sizes**, by
  round #375's `test_a_chunk_too_wide_for_any_slab_keeps_the_block_grid`. Without it, #738's own extended test kills
  both, on its undefined fill;
- **the flag inverted**, **the flag always set** and **the flag never set**, by
  `test_regular_label_scan_reads_before_planning_later_chunks`, which pins which planner each fill draws from;
- **exceptional fills left on the older grid**, by #738's extended test.

## Verified, no change needed

- **The audit claim.** For fully stored `uint16` Zlib chunks declared as 64 by 128 by 128, with an undefined fill or a
  fill of 256, a 16-plane array took four decodes just before #738 and takes one today. A 17-plane array took four
  and takes two. With a fill of 0, both took what they take today. Every case accepts 255 and refuses 256 at the last
  voxel.
- **Coverage before the grid walk.** An undefined or out-of-range fill reaches the grid branch only after
  `_check_label_chunk_files` has confirmed every chunk file, as the comment in `_regular_label_regions` says, so the
  walk never reads a missing chunk as its fill.
- **The docs.** `docs/PROOFREADER_SESSION_RECORDS.md` says that with an undefined or out-of-range fill the regular
  launch scans the grid after confirming complete coverage, and that all regular scans plan reads alike. That holds.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `67db5a2`, all for want of villa, with the same
  1,287 passed and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,319 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 409 failing ids as on `67db5a2`, with the same
  9,134 passed.
- **The 369 test modules outside the suite** give the same 23 failing ids as on `67db5a2`, with the same
  5,659 passed, 138 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record's final text, give the same 48 failing ids as on
  `67db5a2`, with the same 916 passed.
- **The doc audit**, run with this record's final text, lists the same unresolved references as on `67db5a2`. Only
  the summary counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated
  records cite, so the audit and mypy were run without it.
- **The smoke test** gives 8 passed and 3 skipped.

Every failing id is this container's: it has no villa checkout.

The first run of the branch's checks failed round #375's test, alone among the ids. Two mutants run outside the
harness, without its `PYTHONDONTWRITEBYTECODE`, had left the bytecode of one cached in the worktree. The source was
restored within the same second and at the same size, so Python kept that bytecode. The worktree's caches were
cleared, and the branch's figures above are from the rerun. The harness itself writes no bytecode.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so the
  tests among the 15 modules that launch it fail here for that alone. For the mutants only, this round put an empty
  file at the Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file
  exists, and the tests replace the process it starts. The file was removed before the checks above, and nothing
  under villa was committed.
- **Merged since round #232's baseline, and not reviewed:** #740,
  #742, #744 to #772, #774 to #852, #854 to #865, #867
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
  reviewed just after it merged, in 6548470421, and needed no new test.
  The owner's #1304 was reviewed while open, in 6542604407, and merged during round #368 on the commit reviewed. Round
  #368 added six tests for it.
  The owner's #1287 and #1288 were reviewed while open, in 6537779870 and 6538165526, and merged on the commits
  reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
