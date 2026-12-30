# Design and architecture review — the owner's #723, recorded labels with an out-of-range fill need every chunk

Date: 2026-12-16, checked on 2026-12-29. Baseline: `f6e123b` (main after the owner's #1319).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 07:12 UTC firing on 2026-12-16. The firings from 08:12 onward are left for later rounds.
Since round #368's baseline, `c75ad8f`, main gained round #368's own record and tests, and the owner's #1319, which
merged during this round.

It takes **#723** (2026-12-01), the next merge in order. A recorded launch with a label fill outside 0..255 refused
missing chunks only when the inventory had fewer entries than logical chunks. Metadata, directories and unused keys
could make the count reach the chunk count with a chunk still missing, and the launch then read voxels before failing.
#723 checks those launches with the canonical coverage check that undefined fills already used, so a missing chunk
fails before any voxel read. A complete array may still declare such a fill, and its stored labels are scanned.

Today the check is `_has_all_chunks` in `src/vesuvius_autoresearch/core/proofreader_session.py`, which the CT coverage
check shares, over the canonical keys that `_stored_chunk_origins` and `_chunk_axis_origin` accept. The out-of-range
branch of `validate_input_arrays` calls it.

#723's test, **`test_recorded_out_of_range_fill_requires_all_label_chunks`** in `tests/test_proofreader_session.py`,
covers a negative and an above-255 fill with both separators. Its incomplete arrays replace the last chunk with a
directory and add two unused keys, one with a leading zero and one past the grid.

None of this code is registered.

## What changed

Nothing but this record. No code or test changed, and no defect was found.

This round made 12 mutants of #723's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,423
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Eight are
killed:
- **any stored chunk counted as coverage**, **the entry count alone counted**, **a directory counted as a chunk**
  and **a key past the grid counted**, by #723's test;
- **the out-of-range coverage check skipped** and **the fill left out of its refusal**, by
  `test_recorded_sparse_label_scan_uses_the_declared_fill`;
- **a leading-zero key counted**, by the same test;
- **the branch taken without a chunk count**, by `test_label_scan_reads_before_planning_later_blocks`, as regular
  launches and receipts that select a level of an OME group have none.

Run alone, #723's test kills each of them but the last, which only a launch without the captured inventory can show.

Four are equivalent:
- **the entry-count shortcut dropped**, and **the shortcut made strict**. The shortcut only saves the key scan. Every
  caller passes an inventory that holds `.zarray`, so a complete array always has more entries than chunks;
- **the canonical count allowed to exceed the chunk count.** Each canonical key names one chunk in the grid, so the
  count can never exceed it;
- **the branch taken for an undefined fill too.** An undefined fill with a missing chunk was refused before it.

### The owner's #1319

#1319 added `min_regional_recall_percent` to `held_out_joint_thresholds` in `repro/sota_data/ink_agreement.py`. With it,
each omitted region's cutoffs first maximize how many training regions meet the recall floor and the false positive
cap on their own labels, under the pooled cap, and the pooled rule breaks ties. This round made 13 mutants of it and
ran them against `tests/test_ink_agreement.py`. Twelve are killed. Run alone, the extended brute-force test over
targets None, 0, 20 and 100 kills ten of them. The other two let a training region without both classes through, and
`test_regional_target_ignores_missing_class_only_in_omitted_region` kills them. One is equivalent: **the upfront check
of the target dropped**. `joint_cutoff_mask` checks the same target for every region, and there are always at least
two.

The audit section's example runs as written. With the third region omitted, a cutoff of 100 calls all five training
ink cells and one bare cell in 15, which is one in six in the first region. A cutoff of 210 calls one ink cell in each
region and no bare cell, so both meet a 20% floor, three ink cells short. Review 6548470421 found no defect, and this
round adds no test for it.

## Verified, no change needed

- **The docs.** `docs/PROOFREADER_SESSION_RECORDS.md` says the launcher checks canonical coverage in the captured
  inventory when a recorded fill is outside 0..255, that missing chunks fail before voxel decoding, and that a
  complete array can use such a fill if its stored labels are in range. #723's test requires each: no reads before
  the refusal for the incomplete arrays, and all eight chunks read and the session recorded for the complete ones.

## Observations for the owner (not changed)

None this round.

## Verification

The full checks ran on `7bcb185`, before #1319 merged. The branch was then brought up to `f6e123b`, where the docs,
the doc audit, mypy and `tests/test_ink_agreement.py` were run again:
- `tests/test_ink_agreement.py` gives 107 passed on both;
- mypy is clean over 1,319 files;
- the docs and the doc audit below were run there.

- **The 15 modules** above give the same 221 failing ids as on `7bcb185`, all for want of villa, with the same
  1,278 passed and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,319 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 409 failing ids as on `7bcb185`, with the same
  9,125 passed.
- **The 369 test modules outside the suite** give the same 23 failing ids as on `7bcb185`, with the same
  5,633 passed, 138 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record's final text, give the same 48 failing ids as on
  `f6e123b`, with the same 916 passed.
- **The doc audit**, run with this record's final text, lists the same unresolved references as on `f6e123b`. Only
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
  exists, and the tests replace the process it starts. The file was removed before the checks below, and nothing
  under villa was committed.
- **The mutants of #1319** were run in a separate worktree on `f6e123b`.
- **Merged since round #232's baseline, and not reviewed:** #726,
  #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867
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
