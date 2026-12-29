# Design and architecture review — the owner's #712, known fill chunks skipped in recorded label scans

Date: 2026-12-16, checked on 2026-12-29. Baseline: `8145346` (main after the owner's #1308).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 02:12 UTC firing on 2026-12-16. The firings from 03:12 onward are left for later rounds.
Since round #363's baseline, `20f6f35`, main gained round #363's own record and tests, and the owner's #1306, which
merged at the start of this round. The owner's #1308 merged during it.

It takes **#712** (2026-12-01), the next merge in order. Before it, a recorded launch scanned every logical label
chunk of a wide or signed label Zarr, stored or not. #712 lets a recorded scan read only the stored chunks named in
the captured source inventory, when the declared fill is in 0..255. It reads `fill_value` from the opened array in
`volume_cartographer_wrapper/volume.py`, and keeps only inventory names that are canonical chunk keys inside the
array. The final inventory check before the receipt is written catches chunks added during the scan.

Later merges moved the key parsing into `_chunk_axis_origin`, `_chunk_origin` and `_stored_chunk_origins` in
`src/vesuvius_autoresearch/core/proofreader_session.py`. The same parsing now also counts stored chunks when a
recorded launch checks label or CT coverage for an undefined or out-of-range fill, and lists stored chunks in the
regular launch. A later merge also dropped #712's condition that the inventory hold fewer entries than the grid has
chunks: a recorded scan with a fill in range always reads the stored chunks.

#712's tests: **`test_recorded_sparse_label_scan_uses_stored_chunks_when_fill_fits`**, now
**`test_recorded_sparse_label_scan_uses_the_declared_fill`**, and
**`test_recorded_sparse_scan_rechecks_chunks_added_during_validation`**.

None of this code is registered.

## What changed

Two tests, three cases in all, added at the end of `tests/test_proofreader_session.py` with a helper that runs the
recorded check, and one test at the end of `tests/test_seam_cost.py` for the owner's #1308. No code changed, and no
owner line changed.

This round made 13 mutants of #712's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,420
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Nine are killed:
- **the stored-chunk scan never used**, **leading zeros accepted in a key**, **a fill of 256 counted as in range**,
  by `test_recorded_sparse_label_scan_uses_the_declared_fill`;
- **a fill of 0 counted as out of range**, by `test_label_scan_reads_before_planning_later_blocks`;
- **an origin at the array's edge accepted**, **origins left unbounded** and **directories counted as chunks**, by
  `test_recorded_out_of_range_fill_requires_all_label_chunks`;
- **the OME level prefix ignored**, by `test_grouped_receipt_scans_only_stored_level_zero_chunks`;
- **`fill_value` dropped from the volume**, by `test_recorded_range_scan_reads_each_storage_chunk_once`.

Four survived. Two of them are equivalent here:
- **an inventory without `.zarray` accepted**: the project pins Zarr below 3, so an array that opens has a
  `.zarray`, and the inventory of its directory lists it. One added during preflight changes the inventory, which
  the final check refuses;
- **the inventory used outside a recorded launch**: no regular caller passes an inventory.

The other two are not:
- **keys in other decimal digits accepted.** Python counts the Arabic-Indic digit one as decimal, and `int` reads it
  as 1. A file named with it would count as the chunk it spells, though Zarr never opens it. Then a recorded launch
  with an undefined fill and one chunk missing passes its coverage check. For labels, the strict reader still
  refuses the missing chunk when the scan reaches it. For CT, nothing else checks: the missing chunk's voxels are
  undefined. The new **`test_recorded_coverage_ignores_keys_in_other_decimal_digits`** puts such a file in place of
  a missing chunk, for the CT and for the labels, and requires the coverage refusal before any label read;
- **keys of more than three parts passed on.** Under the mutant, the strict `zip` raises on a longer key, and the
  launch is refused. Zarr 2 writes each chunk through a temporary file named after the key with a random hex part
  and `.partial`, so an interrupted write leaves a five-part name. The new
  **`test_recorded_sparse_scan_ignores_a_leftover_partial_write`** leaves one beside a stored chunk, and requires the
  check to pass after reading only that chunk.

Both call `validate_input_arrays` as a recorded launch does, with inventories captured by `_fingerprint_inventory`,
so neither needs the proofreader.

Each new case passes today and fails under its own mutant. With them, 1,423 passed, and only the two equivalent
mutants survive.

### The owner's #1308

#1308 added `trim_response_bounds` to `repro/fibers/seam_cost.py`. It bounds each component of the trim response
when each job's fiber direction can vary. It also moved the finite check on each pair into `_trim_change`. This round
made 13 mutants of them and ran them against their 5 tests. 12 are killed, among them each gap bound computed from
the signed extreme, a gap of zero when the two changes differ in sign, and each check of the batches loosened.

One is not equivalent: the reverse pair left unchecked. An infinite reverse value then raises `OverflowError` from
`Fraction` rather than the `ValueError` the forward one gets, and a NaN raises a `ValueError` with another message.
The new **`test_direction_bounds_reject_a_nonfinite_reverse_change`** requires the finite check's `ValueError` for
both infinities and NaN, and fails under that mutant.

On 2,000 random batches of up to six jobs, each bound equalled the componentwise extreme of `trim_response` over
every direction assignment. The audit section's example runs as written and gives the figures it states.

## Verified, no change needed

- **The docs.** `docs/PROOFREADER_SESSION_RECORDS.md` says the recorded scanner visits only canonical stored chunks
  from the captured inventory, and that coverage needs a canonical stored chunk file for every logical chunk. Both
  hold, and the new tests pin what "canonical" excludes. The receipt's final inventory check is what
  `test_recorded_sparse_scan_rechecks_chunks_added_during_validation` covers.
- **The order of stored reads.** #712 sorted the stored origins; today they follow the inventory's order. Any order
  reads the same chunks, so the verdict is the same.

## Observations for the owner (not changed)

- **Two sentences in #712's dated audit section no longer hold.** It says the recorded scan uses the inventory when
  it has fewer entries than the grid has chunks, and that regular launches use the full scan. Today a recorded scan
  with a fill in range always reads the stored chunks, and a regular launch with a fill in range lists stored chunks
  too. The live text in `docs/PROOFREADER_SESSION_RECORDS.md` describes both. The dated section is left as it is.

## Verification

The full checks ran on `c5804b8`, before #1308 merged. Main was then merged into the branch at `8145346`, and the
checks that #1308 or the test for it could affect were run again there.

- **After #1308**, on `8145346`:
  - the 15 modules above, with `tests/test_seam_cost.py`, give the same 221 failing ids as on main, with 1,377 passed
    against main's 1,373;
  - `tests/test_seam_cost.py` alone gives 99 passed against main's 98;
  - Ruff `check`, `ruff format` on the two changed test files and mypy are clean, as below;
  - the docs and the doc audit below were run there.
- **The 15 modules** above give the same 221 failing ids as on `c5804b8`, all for want of villa, with 1,278
  passed and 3 skipped against main's 1,275 and 3. The three more passing are the new test cases.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the test file, on this branch or on main.
  - Mypy is clean over the worktree's 1,310 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules with `tests/test_proofreader_session.py` among them, gives the same
  409 failing ids as on `c5804b8`, with 9,125 passed against main's 9,122.
- **The 364 test modules outside the suite** give the same 23 failing ids as on `c5804b8`, with 5,533
  passed, 138 skipped and 2 xfailed, as on main.
- **The 24 modules that read the docs**, run with this record's final text, give the same 48 failing ids as on
  `8145346`, with the same 916 passed.
- **The doc audit**, run with this record's final text, lists the same unresolved references as on `8145346`. Only
  the summary counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated
  records cite, so the audit and mypy were run without it.
- **The smoke test** gives 8 passed and 3 skipped.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 145 of
  the 15 modules' tests on main fail here for that alone. For the mutants only, this round put an empty file at the
  Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file exists, and
  the tests replace the process it starts. The file was removed before the checks below, and nothing under villa was
  committed. Neither new test launches the proofreader, so both run either way.
- **The owner's #1306** was checked in a separate worktree at its head, and merged with main, before it merged.
  The mutants of #1308 were run in a separate worktree on `8145346`.
- **Merged since round #232's baseline, and not reviewed:** #714, #716,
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
  The owner's #1302 and #1303, which merged between rounds #362 and #363, were reviewed after they merged, in
  6542544922 and 6542545063, and round #363 added tests for both. The owner's #1305, which merged during round
  #363, was reviewed just after it merged, in 6542658015, and round #363 added a test for it.
  The owner's #1306, which merged during round #364, was reviewed just after it merged, in 6542940556, and
  needed no new test. The owner's #1308, which merged during round #364 too, was reviewed just after it merged, in
  6543723215, and round #364 added a test for it. The owner's #1304 was reviewed while open, in 6542604407.
  The owner's #1287 and #1288 were reviewed while open, in 6537779870 and 6538165526, and merged on the commits
  reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
