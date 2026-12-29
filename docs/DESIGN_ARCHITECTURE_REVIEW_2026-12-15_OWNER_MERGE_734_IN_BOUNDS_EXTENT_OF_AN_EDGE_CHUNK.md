# Design and architecture review — the owner's #734, the in-bounds extent of an edge chunk

Date: 2026-12-16, checked on 2026-12-29. Baseline: `f567f4d` (main after round #373).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 12:12 UTC firing on 2026-12-16. The firings from 13:12 onward are left for later rounds.
Since round #373's baseline, `7210151`, main gained only round #373's own record and tests.

It takes **#734** (2026-12-01), the next merge in order. When the regular scan walked the stored chunks of an array
whose declared chunk exceeds the 64³-voxel budget, it subdivided every such chunk, even a partial edge chunk whose
in-bounds part fits the budget. #734 reads such an edge chunk in one request of its in-bounds extent. #738 later made
the grid scan share the same planner.

Today this is the `math.prod(extent) <= _REGULAR_LABEL_SCAN_VOXELS` branch of `_regular_label_regions` in
`src/vesuvius_autoresearch/core/proofreader_session.py`, with the clipped extent computed just before it.

#734's test, **`test_unrecorded_label_scan_uses_the_in_bounds_chunk_extent`** in `tests/test_proofreader_launcher.py`,
counts Zlib decodes for edge chunks one plane on either side of the budget. #734 also corrected the last span that
`test_unrecorded_label_scan_keeps_bounded_reads_within_chunks` expects. Later merges extended the first test to three
shapes and three fills, and bounded every read in it to the budget.

None of this code is registered.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made seven mutants of #734's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,431
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Six are killed,
all by `test_unrecorded_label_scan_keeps_bounded_reads_within_chunks`:
- **the budget compared with the declared chunk** rather than its in-bounds extent;
- **the declared chunk read** in place of the extent;
- **the single read dropped**;
- **the budget doubled**;
- **the extent left unclipped**, and **the extent one voxel too long**.

One is equivalent: **the budget made strict**, so that an extent of exactly 64³ voxels is subdivided. Since #736,
`_regular_label_subdivision` plans such an extent as one slab of the same shape. This round checked all 190
extents of 64³ voxels, which are powers of two on each axis, each with six padded declared chunks. All 1,140 cases
plan the single read the branch yields. At #734 itself, #734's test killed this mutant.

## Verified, no change needed

- **The audit claim.** For a `uint16` Zlib array declared as 64 by 128 by 128 with a 16-plane edge, validation
  before #734 decoded four times, and today it decodes once. The 17-plane edge took four decodes then. It takes two
  today, after #736's slabs, which is what today's test expects.
- **The docs.** `docs/PROOFREADER_SESSION_RECORDS.md` says that all regular scans use the in-bounds extent of each
  chunk to decide whether it fits in one read. That holds for the stored walk that #734 changed and, since #738, for
  the grid scan.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `f567f4d`, all for want of villa, with the same
  1,286 passed and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,319 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 409 failing ids as on `f567f4d`, with the same
  9,133 passed.
- **The 369 test modules outside the suite** give the same 23 failing ids as on `f567f4d`, with the same
  5,659 passed, 138 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record's final text, give the same 48 failing ids as on
  `f567f4d`, with the same 916 passed.
- **The doc audit**, run with this record's final text, lists the same unresolved references as on `f567f4d`. Only
  the summary counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated
  records cite, so the audit and mypy were run without it.
- **The smoke test** gives 8 passed and 3 skipped.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so the
  tests among the 15 modules that launch it fail here for that alone. For the mutants only, this round put an empty
  file at the Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file
  exists, and the tests replace the process it starts. The file was removed before the checks above, and nothing
  under villa was committed.
- **Merged since round #232's baseline, and not reviewed:** #736,
  #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867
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
