# Design and architecture review — the owner's #747, a decoded label budget for regular launches

Date: 2026-12-16, checked on 2026-12-30. Baseline: `14d472d` (main after the owner's #1347).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 20:12 UTC firing on 2026-12-16. The firings from 21:12 onward are left for later rounds.
Since round #381's baseline, `df9ff68`, main gained round #381's own record and tests, two owner merges between the
rounds, #1343 and #1345, and one during this round, #1347.

It takes **#747** (2026-12-01), the next merge in order. Before it, `validate_input_arrays` in
`src/vesuvius_autoresearch/core/proofreader_session.py` took a decoded chunk limit as the sign of a recorded launch,
so a regular launch could not pass one. A regular preflight with `--max-file-bytes 4096` still decoded a 2 MiB storage
chunk of wide labels. #747:
- added a `recorded` keyword to `validate_input_arrays`, which `prepare_record` sets. The recorded inventory and the
  regular scan now branch on it, and the chunk limit applies to either kind of launch;
- made `scripts/launch_proofreader.py` pass `--max-file-bytes` to the regular check only when it is given. Its
  default became `None`, and the session budget still falls back to `DEFAULT_LIMITS`, 64 MiB;
- kept the regular scan's 64³-voxel reads, now also when a limit is given;
- added a paragraph to `docs/PROOFREADER_SESSION_RECORDS.md`, an entry to `docs/REPOSITORY_AUDIT.md` and the test
  **`test_regular_preflight_bounds_decoded_label_chunks_when_requested`**.

Later merges reshaped the function around these branches. None of this code is registered.

## What changed

- **A test for #747.** **`test_regular_preflight_has_no_default_decoded_label_chunk_cap`**, at the end of
  `tests/test_proofreader_launcher.py`. See "#747's part" below.
- **Two tests for #1343,** at the end of `tests/test_ink_edge_matches.py`:
  - **`test_two_calls_sharing_one_miss_leave_a_third_call_its_own`**;
  - **`test_misses_at_opposite_ends_of_a_wide_region_stay_distinct`**.
- **Three tests for #1347,** at the end of `tests/test_trace_grid.py`:
  - **`test_an_edge_inside_cells_is_cut_only_at_faces_between_its_ends`**;
  - **`test_a_boolean_side_is_refused`**;
  - **`test_pieces_too_short_for_float64_are_refused`**.

Nothing else changed. No defect was found in #747's part.

## #747's part

This round made 15 mutants of #747's part of today's code, on `a66383d`, and ran them against the 15 test modules
that reach the proofreader session, the file captures or the training promotion. With the placeholder described at the
end, 1,443 passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa.

Thirteen are killed. #747's own test kills five, the recorded launch's earlier budget tests four, and four more fall to
tests of the recorded scan, the regular scan and the session budgets:
- **the limit applied to `uint8` labels too**, **never applied**, **applied at its exact size**, or **computed from the
  array's shape rather than its chunk**;
- **one byte a voxel**, **the regular scan not subdivided when a limit is given**, or **subdivided for a recorded
  launch too**;
- **the regular regions chosen by the limit rather than by `recorded`**, **`recorded` on by default**, or **left off in
  `prepare_record`**;
- **the limit not passed by `main`**, **not passed on by `_inputs`**, or **the session budget no longer taking the
  flag**.

Two survived:
- **the label inventory used without `recorded`.** Only `prepare_record` passes `label_entries`, always with
  `recorded=True`, so this is equivalent for every caller;
- **a regular launch without the flag capped at the recorded default of 64 MiB.** The paragraph #747 added says the
  regular launch applies the cap only when the flag is given. #747's test without the flag uses a 2 MiB chunk, under
  64 MiB.

**`test_regular_preflight_has_no_default_decoded_label_chunk_cap`** declares a 128 MiB chunk of `uint16` labels and
stores none, so the regular scan decodes nothing. Without the flag the preflight passes. With
`--max-file-bytes 67108864` it is refused, naming the limit. It kills the second survivor.

### The owner's #1343

#1343 added `ink_edge_matches` to `repro/sota_data/ink_agreement.py`. It counts the known false ink calls with a missed
known ink cell beside them, and the most of them that can each move onto a different miss. It links calls to misses
in a padded copy of the region and takes scipy's maximum bipartite matching. Its exhaustive test checks every 2 by 3
layout against a brute force.

Of 16 mutants, 13 are killed. One is equivalent: `perm_type="row"` counts the same matching from the misses' side.
Two survived, because no 2 by 3 layout can tell them apart:
- **the matching replaced by the smaller of the calls with a neighbour and the neighbouring misses.** It takes two
  calls that can only use one miss, and a third call with two misses of its own;
- **the column id built from the padded height, not the width.** On a region at least three cells wider than it is
  tall, two misses then share an id.

The two new tests kill both, on a 1 by 7 and a 2 by 5 region. Review 6556837655 found no defect.

### The owner's #1345

#1345 made `depth_band_for` in `src/vesuvius_autoresearch/core/inference_constants.py` refuse a saved band unless it is
`None` or `[start, end)` with `0 <= start < end`, as `ExperimentConfig` already requires. Before, `[]`, `0` and `False`
were read as the whole depth.

An older test still asserted that reading:
`test_depth_band_for_matches_recorded_volumes_by_path` expected `depth_band_for` to return `None` for `[]`. It fails on
`a66383d` and passes on `739ff80`. Its file is in the curated validation list of `scripts/run_validation_tests.py`, but
not in the portable profile, so the `portable` check did not run it. The new `tests/test_depth_band_for.py` requires
`[]` to be refused, and `ExperimentConfig` refuses it too. No saved config or other test in the repository uses an
empty or other falsy band.

Of five mutants of #1345's check, all are killed. Review 6556837766 raised the stale assertion. This round first
changed it to expect `ValueError` naming `depth_band`.

The owner's open #1348, opened during this round, makes the same fix, and also lists `tests/test_depth_band_for.py` in
the standard suite, which `test_every_test_of_the_loops_code_is_in_the_standard_suite` requires. Both tests fail on
`14d472d` and pass on its head. With `if not band` in place of `if band is None`, its version of the test fails too.
So that the two don't conflict, this round dropped its own change and left the test to #1348. Review 6557402008 found
no problems.

### The owner's #1347

#1347 added `grid_pieces` to `repro/fibers/trace_plane.py`. It splits a hand edge at every grid face strictly between
its ends, with exact `Fraction` arithmetic on the float64 inputs, and keys each piece by the cell holding its midpoint.
Of 16 mutants, ten are killed. Two are equivalent, because the face at the far end and a zero-length axis both yield
nothing new. Four survived:
- **the face at or below the start included.** Every test edge starts on a face, where that crossing repeats the start
  and is skipped. From inside a cell it adds a piece behind the start;
- **the refusal of coinciding endpoints removed.** No test reaches it. Float64 values are 2 apart at `2**53`, so the
  face of an edge from `2**53` to `2**53 + 2` rounds onto the start;
- **`side=True` accepted.** The test passes only `False`, which `side <= 0` refuses anyway;
- **each cut rounded term by term.** A coordinate then moves by an ulp, within the test's `assert_allclose`.

The three new tests kill all four. Review 6557013486 found no defect.

### The owner's open #1346

#1346 reads four bands again with Reader V5, and PHerc. 211's band with known letters. It is open, and its head was
reviewed in 6556842099. Its eight test files give 64 passed. Of 31 mutants of its statistics and record helpers, 17
are killed. Four survivors bear on registered rules, and the review proposes a test for each. They are not added here,
because the code is not on main.

## Verified, no change needed

- **The audit claim.** This round reproduced it in-process on `b34e4c67` and on `a66383d`, with a 17 by 128 by 128
  `uint16` label array in one 2 MiB zlib chunk, counting decodes.
  - Before #747, the preflight passed with no flag, with `--max-file-bytes 4096` and with a limit of 2,097,152,
    decoding twice each time.
  - On main, 4096 is refused before any decode, naming the chunk's 2,097,152 bytes. The other two pass with two
    decodes.
- **The flag's two meanings.** For a recorded launch `--max-file-bytes` caps captured files and decoded label chunks,
  with a 64 MiB default. For a regular launch it caps decoded label chunks only when given. The help text and the
  docs paragraph say so. The table in `docs/PROOFREADER_SESSION_RECORDS.md` gives 64 MiB as the flag's default for
  both commands, and the paragraph under it qualifies that for regular launches.
- **The limit is validated first.** A regular launch's value also goes through `limits`, so a value below 1 is refused
  before any input is opened.

## Observations for the owner (not changed)

None this round.

## Verification

The full checks ran on `a66383d`, before #1347 merged, and with the changed assertion this round later dropped. The
branch was then brought up to `14d472d`, the assertion was dropped, and the docs, the doc audit, Ruff, mypy and the
eight test files the round touches, or that #1347 touches, were run again there:
- `tests/test_ink_edge_matches.py`, `tests/test_proofreader_launcher.py`, `tests/test_volume_inference_contracts.py`,
  `tests/test_trace_grid.py`, `tests/test_depth_band_for.py`, `tests/test_local_trace_plane.py`,
  `tests/test_trace_plane.py` and `tests/test_proofreader_session.py` give 611 passed against main's 606. The branch
  has main's 194 failing ids and the new #747 test, which needs villa;
- Ruff `check` is clean over the repository, and mypy is clean over 1,324 files;
- `ruff format` leaves `tests/test_trace_grid.py` unchanged too;
- the docs and the doc audit below were run there.

On `a66383d`:
- **The 15 modules** above give the same 221 failing ids as main, all for want of villa, with the same 1,298 passed
  and 3 skipped. The branch has one more, the new #747 test, which needs the proofreader too. With the placeholder
  described at the end, it passes.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves
    `tests/test_ink_edge_matches.py` and `tests/test_proofreader_launcher.py` unchanged.
  - Mypy is clean over the worktree's 1,323 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives 411 failing ids on each side, with 9,154 passed against main's 9,153. The
  two sides differ in two ids. `test_depth_band_for_matches_recorded_volumes_by_path` failed on main only, before the
  changed assertion was dropped. The new #747 test fails on this branch only, for want of villa.
- **The 372 test modules outside the suite** give the same 23 failing ids as main, with 5,810 passed against main's
  5,808, 138 skipped and 2 xfailed.
- **The smoke test** gives 8 passed and 3 skipped.

On `14d472d`, with this record's final text:
- **The 24 modules that read the docs** give the same 48 failing ids as main, with the same 919 passed.
- **The doc audit** lists the same unresolved references as main. Only the summary counts differ. A full run leaves
  the LeJEPA launcher's ignored runner script behind, which four dated records cite, so the audit and mypy were run
  without it.

Every failing id is this container's, for want of villa, except the two that #1348 mends. This round ran its mutants for
the owner's other merges outside the harness with `PYTHONDONTWRITEBYTECODE` set, and the branch's worktree held no
bytecode caches when its checks began.

## A note on this round's work

- **No code change.** The mutants were run in worktrees, and each was restored afterwards. No owner line changed.
- **The killing test for each of #747's mutants** is the first failure the harness met, which stops at the first
  failure. The mutants for the owner's other merges ran every test in their files, and a mutant counts as killed when
  an id fails that passes at baseline.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so the
  tests among the 15 modules that launch it fail here for that alone. For the mutants and the new test only, this
  round put an empty file at the Villa proofreader's path in its own worktree, as round #345 did: the launcher checks
  only that the file exists, and the tests replace the process it starts. The file was removed before the checks
  above, and nothing under villa was committed.
- **Merged since round #232's baseline, and not reviewed:** #748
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
