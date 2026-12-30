# Design and architecture review — the owner's #750, strict reads refuse undefined missing chunks

Date: 2026-12-16, checked on 2026-12-30. Baseline: `301c4fc` (main after the owner's #1356).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 23:12 UTC firing on 2026-12-16. The firings from 2026-12-17 onward are left for later rounds.
Since round #384's baseline, `2b70b83`, main gained the owner's #1354, round #384's own record and tests, and the
owner's #1356.

It takes **#750** (2026-12-01), the next merge in order. When a Zarr v2 array has no defined fill value
(`fill_value: null`), Zarr can leave the output voxels of a missing chunk untouched, so a strict CT read returned a
patch of the right shape with whatever the buffer held. #750:
- added `src/vesuvius_autoresearch/core/local_zarr.py`. Its `open_local_zarr` opens a local array through a
  `DirectoryStore` subclass whose `getitems` refuses a missing chunk, naming the array and the key, when strict reads
  are asked for and the array's fill is undefined. Otherwise it opens the array as before;
- gave `FastLocalVolume` and `VolumeCartographerVolume` in `volume_cartographer_wrapper/volume.py`, and the loader's
  own copies of them for when the wrapper can't be imported, a `require_defined_chunks` option;
- made `FastVesuviusVolume` pass its `strict_reads` setting as that option;
- added **`test_strict_ct_requires_stored_chunks_when_fill_is_undefined`**, reworded two paragraphs of
  `docs/TRAINING_DATA_IMPORT.md` and added an entry to `docs/REPOSITORY_AUDIT.md`.

Later owner merges built on it. #782 wrapped the opening in `open_local_volume_zarr`, which names the volume when
Zarr can't read its metadata. #954 made strict opening refuse outright, rather than fall back to an unchecked array,
when Zarr has no `DirectoryStore`. The proofreader session and launcher, `scripts/ink_depth_profile.py` and
`scripts/benchmark_volume_cartographer.py` now also open their arrays strictly. None of this code is registered.

## What changed

**One test for #750,** **`test_fallback_readers_refuse_undefined_missing_chunks_when_strict`**, at the end of
`tests/test_volume_read_contracts.py`, with a helper that loads the loader without the wrapper.

Nothing else changed. No defect was found in #750's part.

## #750's part

This round made 19 mutants of #750's part of today's code, on `6b66262`, and ran them against the 34 test modules that
reach the local volume readers, the proofreader session, the file captures or the training promotion. With the
placeholder described at the end, 2,503 passed and 26 skipped, with 115 ids deselected that fail on main in this
container for want of villa. #1356 then merged, and changes none of this code.

Fifteen are killed:
- in `open_local_zarr`, **the strict option ignored**, **the check turned on whatever the fill**, **turned off**, or
  **turned on only for a defined fill**, and **strict opening refused under Zarr 2**;
- in the checked store, **its `getitems` not overriding the default**, **the check's condition inverted**, **the
  `KeyError` left unwrapped**, and **the message without the key** or **without the array's path**;
- **`FastVesuviusVolume` not passing `strict_reads`** to either reader;
- in the wrapper, **`FastLocalVolume` not passing the option on**, **`VolumeCartographerVolume` not passing it on**,
  and **`open_local_volume_zarr` not passing it on**.

#750's own test is the first to fail for three of them, the loader's two and the wrapper's `VolumeCartographerVolume`.
Tests that the harness meets earlier, of the ink depth profile, the proofreader launcher, the read benchmark and the
measurement catalog, fail first for the rest.

One is equivalent: **the check for `.zarray` dropped**. A group then opens with the checked store, but the store's
check stays off, so the group's arrays read as before. A missing path raises the same error either way.

Three survived:
- **the loader's own `FastLocalVolume` not passing the option on**, or **its `VolumeCartographerVolume`**. The loader
  defines these only when it can't import the wrapper, and no test imports it that way;
- **the check for an identifier that isn't local dropped**. A remote identifier then raises `TypeError` rather than
  opening. The wrapper refuses remote identifiers itself, so only the loader's own readers can pass one. See the
  observation below.

The new test kills the first two. It loads a fresh copy of the loader with the wrapper's module blocked, so the loader
defines its own readers. Then it opens an array of undefined fill with one chunk removed through each of them. A
strict read of the whole array must name the missing chunk, a read of a stored chunk must succeed, and a permissive
read must still return the whole shape.

### The owner's #1356

#1356 added `FitBufferTracker` to `repro/fibers/fit_storage.py`. Across successive samples of one batch, it reports
the backing bytes of NumPy owners seen earlier that are still alive but no longer in a sample. It holds them only by
weak reference. It came with three tests in `tests/test_fit_storage.py`, a preregistration and entries in the audit
and the filing draft. #1356 merged before this round saw it open. Review 6560441053, posted just after it merged, made
eight mutants and found seven killed. The survivor is equivalent: updating the table before summing the survivors,
since the update adds only keys that the sum excludes. The review found no defect.

### Round #384's PR

#1355 merged onto `42839df`, where its record's last checks had run. Main had not moved.

### The owner's open #1346 and #1348

Neither has moved since round #382 reviewed them, in 6556842099 and 6557402008.

## Verified, no change needed

- **The audit claim.** This round ran #750's test against the code just before it, `04e4d21`. Its two cases with
  undefined fill fail, because the strict read raises nothing. Read directly, the patch keeps the seeded value 197 in
  the missing chunk, for both chunk-key separators. At #750, all four cases pass.
- **Chunk reads go through `getitems`.** Zarr 2.18 fetches the chunks of a selection through the chunk store's
  `getitems`, which the checked store overrides. A plain item lookup raises `KeyError`, which the store turns into
  the refusal.
- **The docs paragraph** says strict readers of local Zarr v2 reject a missing requested chunk when the fill is
  undefined, and name the array and chunk, while sparse arrays with a declared fill still return it. That is what the
  code does.

## Observations for the owner (not changed)

- **A strict read of a remote array is unchecked in the loader's own readers.** For an identifier that isn't local,
  `open_local_zarr` returns a plain array even when strict reads are asked for. The wrapper refuses remote identifiers
  outright, so normally a strict read of one fails. When the wrapper can't be imported, the loader's own readers open
  it unchecked instead. The docs limit the check to local Zarr v2, so nothing promises otherwise. Refusing a strict
  remote read there too would make the two paths agree.

## Verification

All checks ran on `301c4fc`, compared with main there:
- **The 34 modules** above give the same 261 failing ids as main, all for want of villa, with 2,359 passed against
  main's 2,357 and 26 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` leaves
    `tests/test_volume_read_contracts.py` unchanged, on this branch and on main.
  - Mypy is clean over the worktree's 1,328 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 412 failing ids as main, with 9,169 passed against 9,167.
- **The 377 test modules outside the suite** give the same 23 failing ids as main, with the same 5,846 passed, 138
  skipped and 2 xfailed.
- **The smoke test** gives 8 passed and 3 skipped.
- **The 24 modules that read the docs**, with this record's final text, give the same 48 failing ids as main, with
  the same 919 passed.
- **The doc audit** lists the same unresolved references as main. Only the summary counts differ. A full run leaves
  the LeJEPA launcher's ignored runner script behind, which four dated records cite, so the audit and mypy were run
  without it.

Every failing id is this container's, for want of villa, except the two that the owner's open #1348 mends. This round
ran its mutants for the owner's #1356 outside the harness with `PYTHONDONTWRITEBYTECODE` set, and the branch's
worktree held no bytecode caches when its checks began.

## A note on this round's work

- **No code change.** The mutants were run in worktrees, and each was restored afterwards. No owner line changed.
- **The killing test for each of #750's mutants** is the first failure the harness met, which stops at the first
  failure. The mutants for the owner's #1356, and the survivors against the new test, ran every test in their files,
  and a mutant counts as killed when an id fails that passes at baseline.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so the
  tests among the 34 modules that launch it fail here for that alone. For the mutants only, this round put an empty
  file at the Villa proofreader's path in its own worktree, as round #345 did. The launcher checks only that the file
  exists, and the tests replace the process it starts. The file was removed before the checks above, and nothing
  under villa was committed.
- **Merged since round #232's baseline, and not reviewed:** #751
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
  The owner's #1350, which merged during round #382, and #1351, which merged during round #383, were reviewed after
  they merged, in 6557921806 and 6558252272. Round #383 added three tests for #1350 and one for #1351.
  The owner's #1352 was reviewed while open, in 6558890216, and merged between rounds #383 and #384 on the commit
  reviewed. #1354 was reviewed while open, in 6559441288, and merged during round #384 on the commit reviewed.
  Neither needed a new test.
  The owner's #1356, which merged during round #385, was reviewed just after it merged, in 6560441053, and needed no
  new test.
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
