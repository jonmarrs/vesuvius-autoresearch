# Design and architecture review — the owner's #744, a preflight that prepares the receipt it would publish

Date: 2026-12-16, checked on 2026-12-30. Baseline: `035004a` (main after the owner's #1331).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 17:12 UTC firing on 2026-12-16. The firings from 18:12 onward are left for later rounds.
Since round #378's baseline, `2808a0a`, main gained round #378's own record and test, and the owner's #1331, which
merged during this round.

It takes **#744** (2026-12-01), the next merge in order. It added `--preflight-only` to
`scripts/launch_proofreader.py`, which runs a regular or recorded launch's setup checks and returns 0 without
starting Villa. For a recorded launch, it split `create_record` in
`src/vesuvius_autoresearch/core/proofreader_session.py`.
- `prepare_record` now captures and validates the inputs and returns the receipt's JSON text.
- `create_record` publishes that text.

A recorded preflight calls `prepare_record` and writes nothing. In both modes the preflight prints
"Proofreader preflight passed." after any `--profile-resources` line.

#744's test, **`test_preflight_only_validates_without_launch_or_receipt`** in
`tests/test_proofreader_launcher.py`, runs both modes with a valid and an out-of-range final label. It checks the
fingerprinted sources, the exit status, both streams, and that the output path stays absent.

None of this code is registered.

## What changed

Five tests added, at the ends of three test files. No code changed, and no owner line changed.
- three tests, four cases, in `tests/test_proofreader_session.py` and `tests/test_proofreader_launcher.py`, for #744;
- two tests, four cases, in `tests/test_ink_agreement.py`, for the owner's #1331.

This round made twelve mutants of #744's part of today's code and ran them against the 15 test modules that reach
the proofreader session, the file captures or the training promotion. With the placeholder described at the end,
1,436 passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa.

Seven mutants of the preflight path are killed, six of them by #744's test:
- **the receipt published**, **the recorded checks skipped**, and **the flag ignored when recording**;
- **the GUI launched**, **the pass message dropped**, and **the preflight returning before the profile line**;
- **the preflight exiting 1**, which a denied-listing test that runs a preflight is the first to fail.

One is equivalent: **non-finite numbers allowed in the receipt.** Every value comes from `recorded_config` or
the launcher's generated config, from `limits`, from the array shape or from the source hashes. Those are strings,
integers and booleans.

Four survived. They change code that #744 moved, not code it added:
- **the receipt path no longer printed** by a recorded launch;
- **the receipt written without its final newline**, and **the receipt written without indentation**. No reader
  compares the bytes;
- **the receipt published without the two sources**, so nothing kept it out of them. The launcher checks this path
  itself, but `create_record` is also called directly.

The three new tests:
- **`test_the_published_receipt_holds_the_prepared_bytes`** prepares a receipt and requires the session directory
  to stay empty. It then publishes one and requires the same text, laid out as indented JSON with a final newline.
  It kills the newline and indentation mutants.
- **`test_a_receipt_inside_an_input_source_is_refused`** puts the session directory inside the CT source, then
  inside the label source. In both cases it requires the overlap error and that the directory was not made. Under
  the mutant, `create_record` succeeds and writes the receipt inside the hashed source.
- **`test_a_recorded_launch_names_its_receipt_before_the_child_starts`** runs a recorded launch with `launcher.ROOT`
  pointed at a temporary tree holding a stand-in proofreader. When the stubbed child starts, it requires the receipt
  on disk, and stdout naming it before the launch line. It kills the printing mutant.

All three pass today with and without the placeholder.

### The owner's #1331

#1331 added `ink_call_patterns` to `repro/sota_data/ink_agreement.py`. For two checkpoint stacks of byte maps, it
applies each of two cutoff pairs to both stacks and counts the sixteen paired decisions on the masked cells. The axes
give the original call, the maps changed alone, the cutoffs changed alone, and both changed.

This round made 22 mutants of it in a separate worktree on `035004a` and ran them against
`tests/test_ink_agreement.py`. Twenty are killed. Two survived:
- **the length check on a cutoff pair dropped.** A pair of zero, one or three values still raises `ValueError`, but
  from tuple unpacking rather than with the function's message;
- **the mask check dropped.** The tests' bad masks still fail, through broadcasting or `bincount`, but a `numpy.ma`
  boolean mask is then accepted and its hidden cells are counted. A list mask raises `AttributeError`.

**`test_call_patterns_name_a_cutoff_pair_of_the_wrong_length`** and
**`test_call_patterns_refuse_a_masked_or_listed_mask`** require the function's own refusal messages, and together they
kill both survivors.

The function itself matches direct per-cell calls in 3,000 random trials. Their shapes were up to 6 by 6, with random
masks and cutoffs drawn from 0, 1, 128, 255, 256 or uniformly from 0 to 256. The audit section's example runs as
written. Review 6554574826 found no defect.

## Verified, no change needed

- **The audit claim.** This round repeated the audit's two direct CLI runs on a 65-by-96-by-96 `uint8` CT and
  `uint16` labels, Zlib-compressed in 64-by-96-by-96 chunks, with an empty proofreader script. The regular
  preflight reported 0.172 seconds and 47,038,464 bytes, and the recorded one 0.171 seconds and 47,611,904 bytes.
  Both exited 0 with the pass message and left the output path absent. The audit's figures are single observations
  on another machine.
- **The docs.** `docs/PROOFREADER_SESSION_RECORDS.md` describes the recorded preflight as fingerprinting the sources,
  checking the labels, rechecking the sources and serializing the proposed receipt. It excludes publication from
  the timing and still requires a new or empty output directory. That holds:
  - with a final label of 256, both modes exit 1 with the range error and leave the output path absent;
  - an existing empty directory passes and stays empty;
  - a directory holding a file is refused.

## Observations for the owner (not changed)

None this round.

## Verification

The full checks ran on `2fe2952`, before #1331 merged. The branch was then brought up to `035004a`, where the docs, the
doc audit, Ruff, mypy and `tests/test_ink_agreement.py` were run again:
- `tests/test_ink_agreement.py` gives 122 passed against main's 118;
- Ruff `check` is clean over the repository, `ruff format` leaves the three changed test files unchanged on this
  branch and on main, and mypy is clean over 1,319 files;
- the docs and the doc audit below were run there.

- **The 15 modules** above give the same 221 failing ids as on `2fe2952`, all for want of villa, with 1,295
  passed against main's 1,291 and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the two changed proofreader test files, on this branch or on main.
  - Mypy is clean over the worktree's 1,319 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 409 failing ids as on `2fe2952`, with 9,142
  passed against main's 9,138.
- **The 369 test modules outside the suite** give the same 23 failing ids as on `2fe2952`, with the same
  5,659 passed, 138 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record's final text, give the same 48 failing ids as on
  `035004a`, with the same 916 passed.
- **The doc audit**, run with this record's final text, lists the same unresolved references as on `035004a`. Only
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
- **Merged since round #232's baseline, and not reviewed:** #745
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
  The owner's #1304 was reviewed while open, in 6542604407, and merged during round #368 on the commit reviewed. Round
  #368 added six tests for it.
  The owner's #1287 and #1288 were reviewed while open, in 6537779870 and 6538165526, and merged on the commits
  reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
