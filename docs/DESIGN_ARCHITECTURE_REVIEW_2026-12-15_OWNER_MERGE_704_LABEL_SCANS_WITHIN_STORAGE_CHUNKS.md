# Design and architecture review — the owner's #704, regular label scans kept within storage chunks

Date: 2026-12-15, checked on 2026-12-29. Baseline: `bfb5c12` (main after round #359).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 22:12 UTC firing on 2026-12-15. The firings from 23:12 onward are left for later rounds.
Since round #359's baseline, main gained only round #359's own record.

It takes **#704** (2026-11-30), the next merge in order. Before a launch, wide or signed source labels are scanned
for values outside `0..255`. An unrecorded launch read them on a fixed grid of blocks up to 64 voxels a side, which
could straddle storage chunks and decode a chunk more than once. In
`src/vesuvius_autoresearch/core/proofreader_session.py`, #704 adds `_label_scan_spans`, which steps through each
storage chunk along an axis and cuts its reads at the chunk's end, so no read crosses into the next chunk. The read
at the volume's edge keeps the chunk's size, and the reader clips it. `docs/PROOFREADER_SESSION_RECORDS.md` says
the regular launch scans within chunk boundaries, with reads of up to 64 voxels an axis.

Later merges put the three axes into `_label_scan_regions`, read the in-bounds part of an edge chunk at once when it
fits the voxel budget, and subdivide only the chunks that do not.

#704's test: **`test_unrecorded_label_scan_keeps_bounded_reads_within_chunks`** records every read of a 129-voxel
deep label array with 80-voxel chunks, and requires a value of 255 in its last voxel to pass and 256 to be refused.
Later merges made it a table of three chunk shapes.

None of this code is registered.

## What changed

One test, for the owner's #1296, which merged during this round. No code changed, and no defect was found, in #704
or in the four owner merges reviewed during the round.

- **`test_a_later_chord_is_checked_from_its_own_start`**, added to `tests/test_afv_generator_join_identity.py`.
  #1296 added `strip_chord_support` to `scripts/afv_generator_join_identity.py`. It checks that one hand trace stays
  within the radius of each straight chord between retained fitter points. A sub-chord is certified when both of its
  ends lie within the radius of the same edge, and the loop over chords carries each chord's end edges forward as the
  next chord's start. Dropping that step, so every chord starts from the first point's edges, survived #1296's own
  four tests, which have one chord, or miss on a later chord anyway. The new test has three points on two edges of
  one trace. The first and last share the bottom edge, and the second chord's midpoint is on neither edge. Today's
  code rules the trace out. The mutant credits it. The test fails under the mutant and passes on today's code.

For #704, this round made 8 mutants of its part of today's code and ran them against the 15 test modules that
reach the proofreader session, the file captures or the training promotion. With the placeholder described at the
end, 1,414 passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Six
are killed:
- **reads that cross a chunk's end**, **a wider read edge** and **no subdivision at all**, by #704's test;
- **reads starting past the volume's edge**, by the owner's later test of a chunk's in-bounds extent;
- **the depth and height of a read swapped** and **the second axis stepped as the first**, by the owner's later
  test that the scan reads each block before it plans the next.

Two survived, both equivalent:
- **each read cut at the volume's edge instead of the chunk's end**, and
- **each read cut at whichever comes first**.

Each use of the spans either reads whole chunks or is given one chunk's in-bounds extent. Either way, a read cut at
the volume's edge never reaches past the chunk's end, so both mutants change only how far a read at the edge reaches
past it.
`FastLocalVolume.get_chunk` clips every read to the volume before it reads, so the same voxels are read, and no more
memory is used.

## Verified, no change needed

- **No read crosses a storage chunk.** Every span starts inside a chunk and ends at most at its end, so each read
  touches one chunk.
- **The spans tile each chunk.** The spans of an axis cover each chunk from its start to the volume's edge without a
  gap or an overlap, and the three axes are combined in full, so a chunk the scan visits is read once, in full.
- **A read never starts outside the volume.** The starts stop at the volume's edge, and the reader refuses a read
  that begins outside.

## Observations for the owner (not changed)

None this round.

## Verification

- **The 15 modules** above give the same 221 failing ids as on `bfb5c12`, all for want of villa, with 1,269 passed
  and 3 skipped, as on main.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,307 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 277 modules, gives the same 410 failing ids as on `bfb5c12`, with 9,067 passed,
  as on main. One of them is the suite guard noted in round #357's record, which the owner's open #1288 fixes.
- **The 363 test modules outside the suite** give the same 23 failing ids as on `bfb5c12`, with the same
  5,497 passed, 142 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record in place, give the same 48 failing ids as on
  `bfb5c12`, with the same 916 passed.
- **The doc audit**, run on clean worktrees, lists the same unresolved references as on `bfb5c12`. Only the summary
  counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated records cite,
  so the audit and mypy were run without it.
- **The smoke test** gives 8 passed, 3 skipped and none failed.
- **The new test**, added after the runs above, was checked on `ddd7bf8`.
  - `tests/test_afv_generator_join_identity.py` gives 22 passed and 1 skipped here, against 21 passed
    and the same skipped on main, with no failure on either side.
  - Ruff `check` and `format --check` are clean on the file, and mypy is clean over the worktree's 1,307 files.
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
  committed.
- **Main moved during validation.** The owner's #1293 merged as `404be3d` after the full runs above, on `bfb5c12`.
  It adds the exterior mask to the digest the ranked seam runner checks before it trims a refitted winner, in
  `scripts/afv_generator_seam_repair.py`, and touches neither the proofreader session nor the file captures. On
  `404be3d`, the 24 doc modules and the doc audit were run again with this record in place, and the 15 modules
  above with `tests/test_afv_generator_seam_repair.py`. They give the same failing ids as main there and the same
  unresolved references. The doc modules pass the same tests, and the 15 modules with the seam tests pass the same
  number as main there.
- **Main moved three more times.** Each recheck was overtaken by the next merge:
  - the owner's #1294, merged as `d367598`, which adds a leave-one-region-out fit of paired ink cutoffs to
    `repro/sota_data/ink_agreement.py`;
  - #1295, merged as `8129ed6`, which splits the pooled ink AUC there into pairs within and across regions;
  - #1296, merged as `ddd7bf8`, which adds the chord check above to `scripts/afv_generator_join_identity.py`.

  None touches the proofreader session or the file captures. On each, the 24 doc modules and the doc audit were run
  again with this record in place. The 15 modules above were run with the merge's own test module. They give the same
  failing ids as main there and the same unresolved references, and pass the same number of tests as main there.
  The new test was added after the recheck on `ddd7bf8`. On `ddd7bf8`, its module and the doc checks were run again
  with this record's final text, as the Verification section says.
- **Merged since round #232's baseline, and not reviewed:** #706, #708, #710, #712, #714, #716,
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
  6539778880 and 6539837702. Round #360 added a test for #1296.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
