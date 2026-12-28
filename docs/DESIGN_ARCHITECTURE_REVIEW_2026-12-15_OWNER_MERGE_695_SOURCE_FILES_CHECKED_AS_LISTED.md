# Design and architecture review — the owner's #695, proofreader source files checked as their directory is listed

Date: 2026-12-15, checked on 2026-12-28. Baseline: `e024af1` (main after round #355).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 18:12 UTC firing on 2026-12-15. The firings from 19:12 onward are left for later rounds.
Since round #355's baseline, main gained only round #355's own record.

It takes **#695** (2026-11-30), the next merge in order. The bounded walk of a proofreader source tree in
`src/vesuvius_autoresearch/core/proofreader_session.py` used to push every entry it listed onto a stack, and
checked each one only when it popped it. #695 checks each file as its directory is listed:
- `entry.is_dir(follow_symlinks=False)` decides which entries are queued, so a link is never queued;
- each other entry is examined with `entry.stat(follow_symlinks=False)` and must be a regular file without hard
  links, within the file limit and within the running total;
- each queued directory is checked with `lstat` again when the walk reaches it, and must still be a directory;
- the root counts as the first entry, and every listed entry counts against the entry limit.

`docs/PROOFREADER_SESSION_RECORDS.md` says the walk validates files as they are discovered and queues only
directories.

Later merges queue directory names under their parent's prefix instead of paths, and moved the file checks into
`_check_source_file`.

#695's tests:
- **`test_source_recheck_validates_files_as_directory_entries_are_read`** wraps `os.scandir` and requires each file
  to be validated before the walk reads the next entry.
- **`test_source_fingerprint_streams_files_and_keeps_the_receipt_format`** gained a nested file, ordered by path.

None of this code is registered.

## What changed

Two tests added at the end of `tests/test_proofreader_session.py`, four cases in all. No other file changed, and
no owner line changed.

This round made 11 mutants of #695's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,407
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Seven are
killed:
- **the root not counted** and **the entry limit made inclusive**, by the owner's test that a late recheck stops at
  the stricter entry limit;
- **file stats that follow links** and **files not checked**, by the owner's test that a source with a link is
  refused;
- **the running total not summed**, by the owner's test of the launch's source limits;
- **files checked only after the listing**, by #695's first test;
- **directories also checked as files**, by #695's nested file.

Four survived:
- **The visit check dropped.** A directory swapped for a link after its parent is listed is then walked through the
  link. Checked by hand: the fingerprint lists the link's target and hashes the file in it, and only its closing
  recheck, which meets the link as a file, refuses the tree.
- **Links queued as directories** (`entry.is_dir()`). The visit check refuses such a link, so only the diagnostic
  changes. But the walk then queues a link, where `docs/PROOFREADER_SESSION_RECORDS.md` says it queues only
  directories.
- **The file limit made inclusive** and **the total made inclusive.** The tests refuse sources one byte over each
  limit, but none admits a source that meets one.

The new tests:
- **`test_a_directory_link_in_a_source_is_never_walked`** fingerprints a tree with a link to a directory outside it,
  present when the root is listed or swapped in for a directory just after. The first must be refused as a file
  that is not regular and the second as a directory that is no longer one, both naming the link. The root must be
  the only directory listed.
- **`test_a_source_that_meets_a_byte_limit_is_fingerprinted`** fingerprints two files of 2 and 6 bytes with the file
  limit at 6 and with the total at 8, and requires a refusal one byte under each.

With them, all 11 are killed.

## Verified, no change needed

- **The checks run before the entry is passed on.** A file is checked, its size added and the total compared before
  the walk yields it, so neither the inventory nor a recheck sees a state the walk has not checked.
- **Only directory names are held.** A listed file is checked and passed on at once. For each directory still to
  visit, the walk keeps only the names of its child directories.
- **A file swapped for a link before it is hashed is still refused.** The fingerprint opens each file by its
  resolved path, so it would read through a link. But it reads only names the inventory recorded as regular files,
  and its closing recheck, which compares every state, then meets the link and refuses it as a file that is not
  regular.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `e024af1`, all for want of villa, with 1,266 passed
  and 3 skipped against main's 1,262 and 3. The four more passing are the new tests' cases.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,307 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 277 modules, the changed test module among them, gives the same 409 failing ids as on
  `e024af1`, with 9,065 passed against main's 9,061.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `e024af1`, with the same
  5,414 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `e024af1`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `e024af1`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one. The by-hand run
  of the visit-check mutant imported the worktree's code and was restored with `git checkout`.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 145 of
  the 15 modules' tests on main fail here for that alone. For the mutants only, this round put an empty file at the
  Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file exists, and
  the tests replace the process it starts. The file was removed before the checks below, and nothing under villa was
  committed. The new tests do not launch the proofreader, so they run either way.
- **Main moved during validation.** The owner's #1281, #1282 and #1283 merged while the full runs above were on
  `e024af1`. They bind and verify the cached fiber predictions that the default-zone and join-line seam comparisons
  reuse, in `scripts/afv_generator_default_zone.py` and `scripts/afv_generator_join_line.py`, and touch neither the
  proofreader session nor the file captures. On the last merge, `0a3122d`, the 24 doc modules and the doc audit were
  run again with this record in place, and the 15 modules above, with those scripts' two test modules. They give the
  same failing ids as main there, the same passed counts and the same unresolved references.
- **Merged since round #232's baseline, and not reviewed:** #698, #700, #702, #704, #706, #708, #710, #712, #714, #716,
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
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
