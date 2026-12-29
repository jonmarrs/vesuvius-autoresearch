# Design and architecture review — the owner's #732, stored regular label chunks walked

Date: 2026-12-16, checked on 2026-12-29. Baseline: `7210151` (main after round #372).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 11:12 UTC firing on 2026-12-16. The firings from 12:12 onward are left for later rounds.
Since round #372's baseline, `6a8921f`, main gained only round #372's own record and test.

It takes **#732** (2026-12-01), the next merge in order. With a label fill in 0..255, the regular range scan from #730
still checked the expected path of every logical chunk to find the stored ones. #732 lists the label directory
instead. Dot keys are read from one listing. Slash keys descend only through canonical, in-grid directory names, to
the chunk depth. If a listing is denied, the scan falls back to checking the expected paths, so chunks that can be
read directly are still validated.

Today this is `_regular_stored_label_origins` and `_slash_label_origins` in
`src/vesuvius_autoresearch/core/proofreader_session.py`. Later merges moved the per-name check into the shared
`_chunk_axis_origin` (#745) and confined a denied slash listing to its own directory, in `_slash_axis_entries`
(#779). Those parts are left for their rounds.

#732 extended #730's test in `tests/test_proofreader_launcher.py` with a noncanonical key, a key outside the grid and
a check that no expected path is probed. It also added **`test_unrecorded_label_scan_can_read_chunks_without_listing`**,
which denies one listing for each separator and still requires the out-of-range label to be found.

None of this code is registered.

## What changed

Two tests added at the end of `tests/test_proofreader_launcher.py`. No code changed, and no owner line changed.

This round made 12 mutants of #732's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,428
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Ten are killed:
- **files descended into as directories**, and **a denied listing that propagates or reads nothing**, by #732's
  `test_unrecorded_label_scan_can_read_chunks_without_listing`;
- **a directory at a slash leaf counted as stored**, by #779's `test_denied_slash_listing_only_probes_that_subtree`;
- **the walk stopped a level early**, **the axes reversed**, **a bare name passed where a path is needed**, and **the
  leaf origin placed first**, by #730's `test_unrecorded_label_scan_skips_missing_chunks_with_valid_fill`;
- **the two listing kinds swapped**, by `test_label_scan_reads_before_planning_later_blocks`;
- **only the first dot entry used**, by `test_the_input_arrays_must_suit_the_pinned_proofreader`.

Two are not, and both cost reads without changing the verdict:
- **A directory at a canonical dot key counted as stored.** Zarr reads a directory at a chunk key as the fill, which
  this round checked for both separators, so the scan would decode a fill-valued chunk it should skip. The slash
  listing has the same check, but only #779's fallback test pinned it.
- **The fallback for a denied listing reading every chunk** rather than the stored ones. The missing chunks would
  read as the fill, again in range, and #732's test does not count the reads.

The new **`test_a_directory_at_a_chunk_key_is_not_read`** stores the first four of eight chunks of a `uint16` array
with fill 0, puts a directory at key `1.0.0` or `1/0/0`, and requires exactly the four stored reads. The new
**`test_a_denied_listing_reads_only_the_stored_chunks`** denies the listing of the same dot-keyed array and requires
the four stored reads in grid order. They pass today, with warnings as errors, and kill both mutants. The first also
kills five of the slash mutants above.

## Verified, no change needed

- **The audit claim.** For #730's four sparse cases, validation before #732 probed 129 expected paths. Today it probes
  none and still reads the two stored chunks, or one when the listing meets the invalid last chunk first.
- **The docs.** `docs/PROOFREADER_SESSION_RECORDS.md` says that with a fill in range the regular launch walks the
  canonical stored chunks in directory order, and falls back to checking expected paths if listing is denied. Both
  hold, and the tests above pin them.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `7210151`, all for want of villa, with 1,286
  passed against main's 1,283 and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the changed test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,319 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 409 failing ids as on `7210151`, with 9,133
  passed against main's 9,130.
- **The 369 test modules outside the suite** give the same 23 failing ids as on `7210151`, with the same
  5,659 passed, 138 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record's final text, give the same 48 failing ids as on
  `7210151`, with the same 916 passed.
- **The doc audit**, run with this record's final text, lists the same unresolved references as on `7210151`. Only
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
- **Merged since round #232's baseline, and not reviewed:** #734,
  #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867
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
