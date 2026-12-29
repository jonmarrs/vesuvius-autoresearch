# Design and architecture review — the owner's #700, the export inventory rechecked as it is walked

Date: 2026-12-15, checked on 2026-12-29. Baseline: `1c56eaf` (main after round #357).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 20:12 UTC firing on 2026-12-15. The firings from 21:12 onward are left for later rounds.
Since round #357's baseline, `f2bbd53`, main gained the owner's #1289 and round #357's own record.

It takes **#700** (2026-11-30), the next merge in order. The checker that verifies the proofreader's approved TIFF
pairs inventories the two export directories before it reads them and again after. In
`src/vesuvius_autoresearch/core/proofreader_session.py`, #700 turns `_export_inventory`, which returned a dict of
states, into `_export_entries`, a generator that yields each validated entry. The first inventory is still saved
as a dict. The second is compared entry by entry as it is walked, by `_entries_match`, which the source recheck
now shares. Each walk counts its entries for the entry limit instead of measuring the dict.
`docs/PROOFREADER_SESSION_RECORDS.md` says the final check compares each entry with its saved state during the walk.

Later merges key the entries by their names in the session rather than by paths, as the source walk does.

#700's test: **`test_an_export_changed_while_it_is_read_is_refused`** gained a case that touches a TIFF and then
writes an unlisted file into `labelsTr`. It requires the refusal of an unlisted export, not of a changed one, so the
walk must go on validating after the first mismatch.

None of this code is registered.

## What changed

One test added at the end of `tests/test_proofreader_session.py`. No other file changed, and no owner line changed.

This round made 9 mutants of #700's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,413
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Six are killed:
- **the comparison stopping at the first mismatch**, by #700's case of an unlisted file;
- **the count dropped from the comparison**, by round #355's test of a source that lost an entry;
- **the directories not yielded**, by the owner's test of the inventory's names;
- **the limit made inclusive**, by the owner's test of the budgets;
- **the recheck dropped** and **the recheck by names only**, by #700's touched TIFF.

Three survived:
- **The files not counted.** Equivalent. A file is listed only if some patch is approved, and then every approved
  name must be there and nothing else may be. So the count is exactly two directories and two files a patch, and the
  check before the first walk has already required that to be within the limit.
- **The directories not counted** and **the limit after the walk dropped.** With nothing approved, the check before
  the walk does not run, and the two export directories are then the only entries. The owner's walk counts them, so
  an entry limit of 1 refuses two empty directories. No test had an export with nothing approved.

The new test, **`test_export_directories_count_as_entries_when_nothing_is_approved`**, verifies two empty export
directories with an entry limit of 2, and requires the exact refusal at 1.

With it, 1,414 passed, and eight of the nine are killed. The equivalent one survives.

## Verified, no change needed

- **Validation goes on after a mismatch.** `_entries_match` records a mismatch and keeps walking, so every entry
  of the second walk meets the same name, type and budget checks as in the first.
- **Removals are counted.** A walk that yields fewer entries than were saved fails the count. For the exports, a
  missing approved TIFF is refused by name before the count is reached.
- **The keys cannot collide.** Image names end in `_0000.tif` and label names do not, so no file shares a key with
  another, and neither directory's name ends in `.tif`.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `1c56eaf`, all for want of villa, with 1,269 passed
  and 3 skipped against main's 1,268 and 3. The one more passing is the new test.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,307 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 277 modules, the changed test module among them, gives the same 410 failing ids as
  on `1c56eaf`, with 9,067 passed against main's 9,066. One of them is the suite guard noted in round #357's
  record, which the owner's open #1288 fixes.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `1c56eaf`, with the same
  5,497 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `1c56eaf`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `1c56eaf`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 145 of
  the 15 modules' tests on main fail here for that alone. For the mutants only, this round put an empty file at the
  Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file exists, and
  the tests replace the process it starts. The file was removed before the checks below, and nothing under villa was
  committed. The new test does not launch the proofreader, so it runs either way.
- **Merged since round #232's baseline, and not reviewed:** #702, #704, #706, #708, #710, #712, #714, #716,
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
  just after it merged, in 6538165410.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
