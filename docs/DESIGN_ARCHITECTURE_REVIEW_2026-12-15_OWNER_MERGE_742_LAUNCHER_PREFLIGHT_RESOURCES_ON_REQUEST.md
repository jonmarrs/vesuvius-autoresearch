# Design and architecture review — the owner's #742, launcher preflight resources on request

Date: 2026-12-16, checked on 2026-12-30. Baseline: `2808a0a` (main after round #377).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 16:12 UTC firing on 2026-12-16. The firings from 17:12 onward are left for later rounds.
Since round #377's baseline, `dc4e6ae`, main gained only round #377's own record and test.

It takes **#742** (2026-12-01), the next merge in order. It added `--profile-resources` to
`scripts/launch_proofreader.py`. With the flag, the launcher starts a clock just after parsing its arguments. After
the input checks, the config and any initial receipt, it writes one JSON line to stderr with `elapsed_seconds` and
`process_lifetime_peak_rss_bytes`, before the GUI starts. The peak comes from the existing helper in
`src/vesuvius_autoresearch/core/regional_memory.py`.

Today this is the `started` assignment in `main` and the block under `if started is not None:`. Since #744 the
block also runs before a `--preflight-only` launch returns, and that path is left to #744's round.

#742's test, **`test_profile_resources_reports_preflight_before_launched_child`** in
`tests/test_proofreader_launcher.py`, checks the JSON line for a regular and a recorded launch before the stubbed
child starts. It also checks that nothing more reaches stderr afterwards.

None of this code is registered.

## What changed

One test added at the end of `tests/test_proofreader_launcher.py`. No code changed, and no owner line changed.

This round made eight mutants of #742's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,435
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Five are killed
by #742's test:
- **the profile never written**;
- **the elapsed time reversed**, and **the elapsed time measured from zero**;
- **the profile written to stdout**;
- **the peak RSS left out**.

Two are equivalent:
- **the line not flushed.** On Python 3.11 the launcher's stderr writes through to an unbuffered file, so the line
  reaches the descriptor before the child starts. This round checked that with a child that writes to the same
  stderr;
- **non-finite numbers allowed in the JSON.** The elapsed time is the difference of two `perf_counter` readings, and
  the peak is an integer or `None`.

One survived: **the clock started without the flag**, which writes the profile on every launch. #742's test always
passes the flag, and no test checked stderr on a launch without it.

**`test_a_launch_without_profile_resources_writes_nothing_to_stderr`** runs a regular launch without the flag and
requires an empty stderr, both when the stubbed child starts and afterwards. It points `launcher.ROOT` at a temporary
tree with an empty proofreader script, so it needs no villa. It passes today, and run alone it kills that mutant.

## Verified, no change needed

- **The audit claim.** This round repeated the audit's measurement in fresh processes. It used a 65-by-96-by-96 CT
  and `uint16` labels with Zlib and 64-by-96-by-96 chunks, and an empty proofreader script as the child. The regular
  launch reported 0.169 seconds and 47,083,520 bytes, and the recorded launch 0.171 seconds and 47,710,208 bytes,
  with its receipt written. Those are the same order as the audit's single observations. Without the flag, stderr
  stayed empty.
- **The docs.** `docs/PROOFREADER_SESSION_RECORDS.md` says that the flag emits one JSON line on stderr after setup and
  before the GUI. It also says that `elapsed_seconds` starts after argument parsing and that the peak is `null` off
  Linux and macOS. That holds.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `2808a0a`, all for want of villa, with 1,291
  passed against main's 1,290 and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the changed test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,319 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 409 failing ids as on `2808a0a`, with 9,138
  passed against main's 9,137.
- **The 369 test modules outside the suite** give the same 23 failing ids as on `2808a0a`, with the same
  5,659 passed, 138 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record's final text, give the same 48 failing ids as on
  `2808a0a`, with the same 916 passed.
- **The doc audit**, run with this record's final text, lists the same unresolved references as on `2808a0a`. Only
  the summary counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated
  records cite, so the audit and mypy were run without it.
- **The smoke test** gives 8 passed and 3 skipped.

Every failing id is this container's: it has no villa checkout. This round ran its mutants outside the harness with
`PYTHONDONTWRITEBYTECODE` set, and the branch's worktree held no bytecode caches when its checks began.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so the
  tests among the 15 modules that launch it fail here for that alone. For the mutants only, this round put an empty
  file at the Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file
  exists, and the tests replace the process it starts. The file was removed before the checks above, and nothing
  under villa was committed.
- **Merged since round #232's baseline, and not reviewed:** #744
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
  reviewed just after it merged, in 6548470421, and needed no new test.
  The owner's #1304 was reviewed while open, in 6542604407, and merged during round #368 on the commit reviewed. Round
  #368 added six tests for it.
  The owner's #1287 and #1288 were reviewed while open, in 6537779870 and 6538165526, and merged on the commits
  reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
