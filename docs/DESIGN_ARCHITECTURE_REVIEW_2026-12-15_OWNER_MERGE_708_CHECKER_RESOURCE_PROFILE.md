# Design and architecture review — the owner's #708, the checker's resource profile

Date: 2026-12-16, checked on 2026-12-29. Baseline: `8da17fb` (main after the owner's #1300).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 00:12 UTC firing on 2026-12-16. The firings from 01:12 onward are left for later rounds.
Since round #361's baseline, `c9f0db4`, main gained the owner's #1298, round #361's own record and tests, and the
owner's #1288, #1287 and #1300.

It takes **#708** (2026-12-01), the next merge in order. It adds `--profile-resources` to
`scripts/check_proofreader_session.py`. With the flag, the checker times verification through the report's
serialization, and on success writes one JSON line to stderr with `elapsed_seconds` and
`process_lifetime_peak_rss_bytes`. The report on stdout is unchanged, and a failed check prints no profile. #708 also
makes the peak helper in `src/vesuvius_autoresearch/core/regional_memory.py` public, as
`process_lifetime_peak_rss_bytes`, and documents the measurement in `docs/PROOFREADER_SESSION_RECORDS.md`.

#708's test: **`test_checker_profiles_resources_without_changing_the_report`** runs the checker on a session without
villa, with a known peak and with none. It checks that the plain run writes nothing to stderr, that the profiled run
writes the same report and the expected profile, and that a failed check writes only its error.
`tests/test_regional_memory_profile.py` follows the rename.

None of this code is registered.

## What changed

One test added at the end of `tests/test_proofreader_session.py` for #708, and one at the end of
`tests/test_afv_generator_join_identity.py` for the owner's #1300, which merged at the start of this round. No code
changed, and no owner line changed.

This round made 10 mutants of #708's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,417
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Six are killed,
all by #708's test:
- **the profile written without the flag**, **an absolute time in place of the elapsed one**, **the profile on
  stdout**, **the peak dropped**, **a profile line written on failure** and **the flag inverted**.

Four survived. Two are equivalent:
- **the profile written after the report** goes to the other stream, so the two orders differ only where stdout and
  stderr share one file, which the documented command does not do;
- **NaN allowed in the profile's JSON** changes nothing, as the elapsed time is a difference of two clock readings
  and the peak is an integer or `null`.

Two are not. The records say that elapsed time covers verification through report serialization, but the test's
clock does not show when it is read. So **the clock started after verification** and **the clock stopped before the
report is serialized** both pass it, though each leaves out part of what the profile claims to time.

The new test, **`test_checker_clock_spans_verification_and_the_report`**, replaces the clock, the verification and
the checker's JSON encoder with ones that log their calls. It checks that the clock is read before verification and
again after the report is encoded, and before the profile is, and that the profile's elapsed time is the difference
of the two readings. It does not need the proofreader.

With it, 1,418 passed, and only the two equivalent mutants survive.

### The owner's #1300

#1300 added `strip_spacing_edges` and `strip_placement_count` to `scripts/afv_generator_join_identity.py`. The first
marks the forward steps of a strip that meet both of the fitter's float32 spacing minima. The second counts the
placements of a given number of points between the strip's ends that use only those steps. This round made 30
mutants of them and ran them against their 7 tests. 25 are killed. Four survivors are equivalent:
- either bound of the count's pruning dropped, since the entries it leaves out are zero or cannot reach the end;
- the count kept as a NumPy integer, since the counts stay Python integers either way;
- the first pass measured in ZYX order, since on this NumPy a float32 norm of a 3-vector did not depend on the axis
  order in 500,000 random vectors.

One is not: Boolean points let through, which none of the invalid-input cases tries. The new test,
**`test_spacing_rejects_boolean_points`**, fails under that mutant and passes on today's code.

## Verified, no change needed

- **The plain report is unchanged.** Without the flag the clock is never read and nothing goes to stderr. With it,
  the report is encoded once, as before, and printed after the profile.
- **A failed check prints no profile.** Verification and the report's encoding both run before the profile is
  written, so an error in either reaches the existing handler first. Run as a fresh process on a session that does
  not exist, the checker exits with status 1, writes nothing to stdout, and writes only its error to stderr.
- **The rename is complete.** Outside dated records, no code, test or doc names the helper's old private name.
- **The profile does not load PyTorch.** `regional_memory` imports only `sys` and `time` at module level, and the
  checker imports it after the clock is read. Neither `torch` nor `psutil` is loaded after the import.
- **The docs.** The command in `docs/PROOFREADER_SESSION_RECORDS.md` uses the checker's flags as they are, and the
  link in the audit section to the unmeasured process peak resolves.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `8da17fb`, all for want of villa, with 1,273
  passed and 3 skipped against main's 1,272 and 3. The one more passing is the new test.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,310 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, the changed test module among them, gives the same 409 failing ids as
  on `8da17fb`, with 9,120 passed against main's 9,119. The suite guard noted in round #357's record now passes,
  as the owner's #1288 lists the default-zone test.
- **The 364 test modules outside the suite** give the same 23 failing ids as on `8da17fb`, with the same
  5,504 passed, 138 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `8da17fb`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `8da17fb`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.
- **The test for #1300**, added after the runs above, was checked on `8da17fb`.
  - `tests/test_afv_generator_join_identity.py` gives 50 passed and 1 skipped here, against 49 passed and 1
    skipped on main, with no failure on either side.
  - Ruff `check` and `format --check` are clean on the file, and mypy is clean over the worktree's 1,310 files.
  - The 24 doc modules and the doc audit, run with this record's final text, give the same failing ids and the same
    unresolved references as main there.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 145 of
  the 15 modules' tests on main fail here for that alone. For the mutants only, this round put an empty file at the
  Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file exists, and
  the tests replace the process it starts. The file was removed before the checks below, and nothing under villa was
  committed. Neither #708's test nor the new one launches the proofreader, so both run either way.
- **The #708 mutants were run on `3bfe16c`**, before the owner's #1300 merged as `8da17fb`. #1300 adds a spacing ceiling
  for fiber strip support to `scripts/afv_generator_join_identity.py`, and touches neither the checker nor the 15
  modules. Every other check above was run on `8da17fb`.
- **A stale ref in the first audit run.** The worktrees' local `main` ref still named `3bfe16c` there, so the audit
  listed this record's citation of `8da17fb` as not on main. With the ref updated, the audit run with this record's
  final text lists the same unresolved references as main.
- **Merged since round #232's baseline, and not reviewed:** #710, #712, #714, #716,
  #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to #865, #867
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
  The owner's #1287 and #1288 were reviewed while open, in 6537779870 and 6538165526, and merged on the commits
  reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
