# Design and architecture review — the owner's #710, label scan regions generated as needed

Date: 2026-12-16, checked on 2026-12-29. Baseline: `20f6f35` (main after the owner's #1305).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 01:12 UTC firing on 2026-12-16. The firings from 02:12 onward are left for later rounds.
Since round #362's baseline, `8da17fb`, main gained round #362's own record and tests, and the owner's #1302 and
#1303. The owner's #1305 merged during this round.

It takes **#710** (2026-12-01), the next merge in order. In `src/vesuvius_autoresearch/core/proofreader_session.py`,
the launch's label range scan took the product of each axis's span list, so every span of every axis was planned
before the first read. #710 adds `_label_scan_regions`, which yields one region at a time in the same order, and the
scan reads each region as it is planned. `docs/PROOFREADER_SESSION_RECORDS.md` says that both launch modes generate
scan requests as needed. Later merges also plan the expected chunk files, the CT coverage check and the regular
launch's grid and subdivisions with `_label_scan_regions`.

#710's test: **`test_label_scan_reads_before_planning_later_blocks`** writes one out-of-range value in the first
block, and fails if any span after the first is planned before the scan rejects it. Today it has a regular case and
a recorded one.

None of this code is registered.

## What changed

Tests were added at the end of four test modules. No code changed, and no owner line changed:
- one in `tests/test_proofreader_session.py`, for #710;
- one in `tests/test_ink_agreement.py`, for the owner's #1302;
- three in `tests/test_afv_generator_join_identity.py`, for the owner's #1303;
- one in `tests/test_afv_generator_seam_repair.py`, for the owner's #1305.

This round made 10 mutants of #710's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,418
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa. Six are killed:
- **the z, y or x spans planned first**, **every axis planned first**, as before #710, and **the sizes swapped**,
  by the recorded case of #710's test;
- **the recorded launch's regions planned first**, by its regular case, as the eager list is built before the
  regular launch replaces it.

Four survived. Two of them are equivalent, or not worth a test:
- **the regions in another order, x outermost**, reads the same regions, so it reaches the same verdict;
- **one storage chunk's subdivisions planned first** in the regular launch plans at most one chunk's reads at a
  time, so its cost does not grow with the volume.

The other two are not. A later merge has the regular launch list the stored chunks when a missing one would read as
an in-range fill, and otherwise plan the whole grid after checking that every chunk exists. Neither path calls
`_label_scan_spans` for a chunk that fits the regular read budget. So the regular case of #710's test no longer
reaches the planner it watches: run today, it plans no span at all. **The stored chunks listed first** and **the
whole grid planned first** both pass it.

The new test, **`test_regular_label_scan_reads_before_planning_later_chunks`**, makes every stored chunk out of
range and runs a regular launch's check twice: with an in-range fill, which lists stored chunks, and with no fill,
which plans the grid. It counts what the scan's planner yields and requires the first read to reject the labels
after one chunk. It does not need the proofreader.

With it, 1,420 passed, and only the two above survive.

### The owner's #1302

#1302 added `nearby_ink_pairs` to `repro/sota_data/ink_agreement.py`. It ranks known ink against known bare cells
within a Manhattan radius on one region's score map, and moved the pair counting of `regional_ink_auc` into
`_count_ink_pairs`. This round made 21 mutants of it and ran them against its 6 tests. 17 are killed. Three
survivors are equivalent:
- the early return for no ink or no bare cells dropped, and the whole-map shortcut taken one step late, since the
  loop gives the same counts;
- the zero offset kept, since no cell is both ink and bare.

One is not: the ink mask left unchecked. The new test, **`test_nearby_pairs_reject_a_mismatched_ink_mask`**, passes
a transposed and a non-Boolean ink mask, and fails under that mutant.

### The owner's #1303

#1303 added `strip_traversal_indices` to `scripts/afv_generator_join_identity.py`. It replays the fitter's two
greedy thinning passes from either end of a dense unlinked line. It also moved the spacing checks into
`_strip_frames` and `_meets_spacing`, which skips the distance when a pass is disabled. This round made 19 mutants
of them and ran them against their 14 tests. 14 are killed. Two survivors are equivalent on this NumPy: the first
pass measured in ZYX order, alone or with both frames, since a float32 norm of a 3-vector did not depend on the axis
order here. Three are not, and each new test fails under its own mutant and passes on today's code:
- **`test_traversal_second_pass_measures_from_the_last_retained_point`**: a line on which a second pass measured
  from the first point keeps one vertex more;
- **`test_traversal_marks_a_dropped_line_with_empty_indices`**: the empty result is an integer index array, so it
  selects no points rather than raising;
- **`test_traversal_refuses_float32_overflow_without_a_warning`**: an overflowing coordinate is refused with its own
  message, and the cast's overflow warning stays silenced.

### The owner's #1305

#1305 has `ranked_joins` save a digest of each job's paths when it scores them, if the slot limit can force a refit.
`_refit_join` checks the saved paths against that digest before and after it prepares the refit. Before, it compared
them only across the refit, which missed an overwrite by an earlier job. This round made 10 mutants of the two
functions and ran them against the 33 ranked tests. 9 are killed:
- hashing never, always, at the limit or one below it, or bounded by the trim count alone;
- the check before the refit dropped, or the digest in the check after it;
- the digest taken just before the refit, or at eviction.

One survives: the hashing bounded by the loser count alone. It hashes paths when there are fewer trims than losers
and the slots cover the trims, though no refit can happen then. #1305's own test of that case has two trims among
three jobs, so it tells only the trim side apart. The new test,
**`test_ranked_slots_covering_fewer_trims_need_no_path_hash`**, has one trim among four jobs, with one and two
slots. It passes today and fails under the mutant.

On 7,140 random batches of up to seven jobs, over every trim count and slot limit, 662 refitted a job, and each of
those had saved the digests. None raised.

## Verified, no change needed

- **The regions are the same, in the same order.** For 3,000 random shapes, chunk sizes and block sizes,
  `_label_scan_regions` yields what the product of the span lists yielded before #710, in the same order.
- **Each region is read as before.** `get_chunk(*region)` passes the origin and then the size, as the old
  `get_chunk(*origin, *size)` did.
- **The docs.** The records' sentence that both launch modes generate scan requests as needed still holds, with the
  new test covering the regular mode. The audit section's link to the regular launch's alignment section resolves.

## Observations for the owner (not changed)

- **One sentence in #710's audit section no longer holds for every case.** It says both modes reject an
  out-of-range first block before enumerating later spans. A regular launch whose label Zarr has no fill, or an
  out-of-range one, now checks that every chunk file exists before its scan. That check enumerates the whole grid,
  without keeping it, before the first read. The order is needed, as a missing chunk must be refused first. The
  dated section is left as it is.

## Verification

The full checks ran on `90495b6`, before #1305 merged. The worktrees were then moved onto `20f6f35`, and the checks
that #1305 or the test for it could affect were run again there.

- **The 15 modules** above, with `tests/test_afv_generator_seam_repair.py`, give the same 221 failing ids as on
  `20f6f35`, all for want of villa. They give 1,428 passed and 8 skipped against main's 1,424 and 8. The four more
  passing are the new tests' cases. On `90495b6`, without the seam repair module, they gave the same 221 failing ids,
  with 1,275 passed against main's 1,273.
- **Ruff and mypy**, on `20f6f35`:
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` changes nothing in
    the four test files, on this branch or on main.
  - Mypy is clean over the worktree's 1,310 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules with `tests/test_proofreader_session.py` among them, gives the same 409 failing
  ids as on `90495b6`, with 9,122 passed against main's 9,120.
- **The 364 test modules outside the suite**, with the other three changed test modules among them, give the same 23
  failing ids as on `90495b6`. They give 5,521 passed against main's 5,517, and the same 138 skipped and 2 xfailed.
  These and the suite ran before the test for #1305 was added. Its module alone gives 153 passed and 5 skipped on
  `20f6f35`, against main's 151 and 5.
- **The 24 modules that read the docs**, run with this record's final text, give the same 48 failing ids as on
  `20f6f35`, with the same 916 passed.
- **The doc audit**, run with this record's final text, lists the same unresolved references as on `20f6f35`. Only
  the summary counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated
  records cite, so the audit and mypy were run without it.
- **The smoke test** gives 8 passed and 3 skipped, on `90495b6`.

Every other failing id is this container's: it has no villa checkout.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so 145 of
  the 15 modules' tests on main fail here for that alone. For the mutants only, this round put an empty file at the
  Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file exists, and
  the tests replace the process it starts. The file was removed before the checks below, and nothing under villa was
  committed. Neither #710's test nor the new one launches the proofreader, so both run either way.
- **The mutants of #1302 and #1303** were run in a separate worktree on `90495b6`, and those of #1305 in one on
  `20f6f35`, against their own test modules.
- **The owner's open #1304** was reviewed in 6542604407, comment only.
- **Merged since round #232's baseline, and not reviewed:** #712, #714, #716,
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
  The owner's #1287 and #1288 were reviewed while open, in 6537779870 and 6538165526, and merged on the commits
  reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
