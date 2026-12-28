# Design and architecture review — the owner's #693, proofreader source rechecks streamed against the saved inventory

Date: 2026-12-15, checked on 2026-12-28. Baseline: `33ab7fb` (main after round #354).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 17:12 UTC firing on 2026-12-15. The firings from 18:12 onward are left for later rounds.
Since round #354's baseline, main gained only round #354's own record.

It takes **#693** (2026-11-30), the next merge in order. `src/vesuvius_autoresearch/core/proofreader_session.py`
saves an inventory of each source tree (the CT, the labels and the pinned proofreader source): one stat tuple per
entry, keyed by its relative name. Before #693, each recheck took a second full inventory and compared the two
dictionaries, so it held two copies of every state. #693 splits the bounded walk into a generator and adds
`_inventory_matches`, which compares each entry against the saved inventory as the walk yields it. It goes on after a
mismatch, so a changed tree still receives the same limits and file checks, and it compares the number of entries
walked with the number saved, which catches an entry that is gone. The fingerprint now returns the inventory it
checked against, not a second one. The source rechecks before publication and the edited-label recheck at the end
of export verification use the new comparison. `docs/PROOFREADER_SESSION_RECORDS.md` says each recheck walks the
tree within the same limits and compares entries against the saved inventory one at a time.

Later merges changed the walk to yield relative names and to check each file as its directory is read, moved the
comparison into `_entries_match`, and used it for the exports too.

#693's test is **`test_source_fingerprint_rechecks_without_retaining_duplicate_states`**. It wraps each state in an
object it tracks by weak reference and fingerprints a CT of 33 entries. It requires exactly two states per entry,
no more than one entry's state beyond the saved inventory alive at once, and none left alive afterwards.

None of this code is registered.

## What changed

One test added at the end of `tests/test_proofreader_session.py`. No other file changed, and no owner line changed.

This round made 8 mutants of #693's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,406
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Seven are
killed:
- **stopping the walk at the first mismatch**, by the owner's test that an export changed while it is read is
  refused as unlisted. On the source side, the owner's test that a late recheck stops at the stricter entry limit
  fails too, checked by hand: a CT that grew is reported as changed instead of too large;
- **counting entries from zero**, which refuses every unchanged tree, by the receipt tests;
- **comparing names only**, by #693's own test, which counts the states taken. A ninth mutant compared names only
  but still took each state. The owner's test that a CT changed during label capture refuses the launch killed it;
- **skipping the fingerprint's recheck**, **returning a fresh inventory from the fingerprint**, by #693's test,
  which counts two states per entry;
- **skipping the source rechecks before publication**, by the owner's test that a source changed during capture
  refuses publication;
- **skipping the edited-label recheck**, by the owner's test that an edited Zarr changed while its crops are read is
  refused.

One survived: **the number of entries walked not compared with the number saved.** The owner's test that removes a
CT chunk after a launch is refused all the same, because the removal changes the directory's times. On this
container's ext4, 2,000 removals in a row all changed them, and the times here are fine-grained. On a file system
whose times advance once per clock tick, a removal in the same tick as the directory's last change need not change
its stat: removing a file changes neither the directory's link count nor, on ext4, its size. Then every entry
walked still matches, and only the count shows that one is gone.

The new test, **`test_a_source_recheck_refuses_a_tree_that_lost_an_entry_its_parent_does_not_show`**, fingerprints a
tree of two chunks and adds a third name to the saved inventory, with the state of one that is still there. The
recheck must find the unchanged inventory still matching and the one with the extra name not, and the source recheck
must refuse it with the CT's own diagnostic. With it, all 8 are killed.

## Verified, no change needed

- **The fingerprint can return the inventory it checked against.** The recheck has just found every entry unchanged
  and the count equal, so a second inventory would hold the same states, and #693's test counts two walks, not three.
- **Going on after a mismatch costs nothing a refusal needs.** The walk keeps the same limits as the first one, so
  a tree that grew is refused for its size, as the late-recheck test requires, and a changed one is still refused.
- **The edited-label recheck compares against the inventory bound at preflight.** Preflight takes the inventory
  after opening the array and requires its root and `.zarray` states to match the ones it opened, so the final
  recheck cannot compare against a tree that changed in between.
- **Only one walk's states are alive at once.** The comparison takes one state per entry and drops it, and #693's
  test bounds the peak to the saved inventory and one more.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `33ab7fb`, all for want of villa, with 1,262 passed
  and 3 skipped against main's 1,261 and 3. The one more passing is the new test.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,307 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 277 modules, the changed test module among them, gives the same 409 failing ids as on
  `33ab7fb`, with 9,061 passed against main's 9,060.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `33ab7fb`, with the same
  5,414 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `33ab7fb`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `33ab7fb`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one. The by-hand run
  of the late-recheck test was restored with `git checkout`.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 145 of
  the 15 modules' tests on main fail here for that alone. For the mutants only, this round put an empty file at the
  Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file exists, and
  the tests replace the process it starts. The file was removed before the checks below, and nothing under villa was
  committed. The new test does not launch the proofreader, so it runs either way.
- **A correction to four earlier records.** The records of #684, #685, #688 and #691 say that 141 of these tests
  fail on main here for want of the proofreader alone. That was round #345's count. Tests added since raised it to
  143 on round #351's baseline and to 145 on the baselines of rounds #352 to #354, as each round's failing ids with
  and without the placeholder show. Their other counts were taken in their own rounds and stand.
- **Merged since round #232's baseline, and not reviewed:** #695, #698, #700, #702, #704, #706, #708, #710, #712, #714,
  #716, #718, #721, #723, #726, #728, #730, #732, #734, #736, #738, #740, #742, #744 to #772, #774 to #852, #854 to
  #865, #867 to #875, #879 to #883, #887, #889, #891 to #893, #895 to #902, #908 to #911, #913, #915, #918 to #920,
  #922, #923, #926, #928, #930 to #991, #993, #994, #996 to #998, #1000, #1001, #1003, #1005 to #1007, #1009, #1011 to
  #1019, #1025, #1027 to #1099, #1101 to #1103, #1105 to #1113, #1115, #1118 to #1121, #1123, #1125 to #1127, #1129 to
  #1131, #1134, #1135, #1138 to #1140, #1146 to #1149, #1151, #1153, #1155 to #1157, #1159, #1161, #1163 to #1245, #1247
  to #1249, #1251 to #1253, #1260, #1262, #1267. #1100 and #1104 were reviewed while open (reviews 6431081004 and
  6430810898), #1117 in round #319, and #1142 in 6435586629, posted just after it merged. The owner's #1128, #1133,
  #1143 and #1154 were reviewed while open, in 6433370903, 6434020487, 6435586764 and 6443043855 and #1143's later
  commit in 6438393083, and merged on the commits reviewed. #1253 was reviewed while open, in 6522923273, and merged
  with one more commit, which loads `repro/new_reconstruction/compare.py` by its path in one test. The owner's #1275 was
  reviewed while open, in 6532801576, and merged on the commit reviewed, and #1277 in 6533888990, posted just after it
  merged.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
