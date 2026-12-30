# Design and architecture review — the owner's #746, CT chunks for approved export checks

Date: 2026-12-16, checked on 2026-12-30. Baseline: `df9ff68` (main after the owner's #1342).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 19:12 UTC firing on 2026-12-16. The firings from 20:12 onward are left for later rounds.
Since round #380's baseline, `5f0e97c`, main gained round #380's own record and tests, three owner merges between the
rounds, #1337, #1335 and #1338, and four during this round, #1339 to #1342.

It takes **#746** (2026-12-01), the next merge in order. When the recorded CT has an undefined fill, a missing chunk
reads as whatever the read buffer held. The approved export check compared such a read with the image TIFF, so a
buffer that happened to hold the TIFF's values let the pair verify. #746 changed
`src/vesuvius_autoresearch/core/proofreader_session.py` in two ways:
- it added `_chunk_key`, which names a chunk from an origin, and `_expected_chunk_files` now uses it;
- in `_ct_crop_matches`, each read of an undefined-fill CT first checks that the chunk file exists, and names the
  chunk if not.

#746 also added a sentence to `docs/PROOFREADER_SESSION_RECORDS.md` and the test
**`test_historical_export_requires_defined_ct_for_approved_crop`**, which later merges extended.

Two later merges built around the check. #749 added `_check_approved_ct_coverage`, which confirms every approved crop's
chunks from the captured inventory before any TIFF or CT voxel is decoded. It moved #746's check into
`_require_ct_chunk`. #752 opened the recorded CT for export checks with #750's strict chunk reads, so the Zarr store
itself refuses a chunk missing at fetch time. Those parts are left to their own rounds.

None of this code is registered.

## What changed

- **Two tests for #1337,** at the end of `tests/test_local_trace_plane.py`:
  - **`test_distance_names_a_bad_edge_even_at_an_unresolved_site`**;
  - **`test_distance_raises_on_an_edge_whose_midpoint_overflows`**.
- **A small change and a test for #1338.** A fragment that relinking leaves unjoined keeps its own mean response
  again. See "The owner's #1338" below.
- **Two tests for #1339,** at the end of `tests/test_fit_storage.py`:
  - **`test_every_trace_of_a_held_block_is_counted`**;
  - **`test_arrays_made_on_access_are_not_merged_by_a_reused_id`**.
- **A test for #1341.** **`test_median_its_is_not_moved_by_one_fast_line`**, at the end of
  `tests/test_analyse_deterministic_flatten.py`.
- **Four tests for #1342,** at the end of `tests/test_detector_metrics.py`:
  - **`test_a_text_label_or_mask_is_refused`**;
  - **`test_a_negative_selected_label_is_refused`**;
  - **`test_a_nan_probability_is_refused_even_without_label_contrast`**;
  - **`test_an_invalid_masked_out_label_is_ignored`**.

Nothing changed for #746, where no defect was found. No owner line changed except the one in #1338's part.

## #746's part

This round made ten mutants of #746's part of today's code, on `3a94a03`, and ran them against the 15 test modules
that reach the proofreader session, the file captures or the training promotion. With the placeholder described at the
end, 1,443 passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa.

Five are killed:
- **the origin not divided by the chunk**, and **a dot separator for every array**, by #763's
  `test_grouped_receipt_checks_ct_coverage_from_the_inventory`;
- **the key's axes reversed**, and **the message without the key**, by #776's
  `test_crop_traversal_plans_only_the_first_intersection_on_early_failure`;
- **the check inverted**, so that it runs only for a defined fill, by the older
  `test_approved_pairs_equal_to_the_recorded_ct_are_verified_and_hashed`, whose in-memory CT has no files to probe.

Five are equivalent today:
- **the chunk named from the read's far corner** names the same chunk, because each read lies inside one chunk;
- **the check dropped**, **only the first chunk checked**, **a directory accepted as the chunk** and **every chunk
  taken as present**. With a current inventory, #749's check refuses first. With a chunk lost after the inventory,
  #752's strict reads refuse the fetch, and the message names the same chunk. This round checked that with a test that
  removes chunk `1.1.0`, or replaces it with a directory, just after #749's check. Every one of the four mutants is
  still refused, so the test was not kept.

Two more mutants show how the layers share the work. Dropping #749's check is killed by #746's test, which requires the
refusal before any TIFF or CT read. Turning #752's strict reads off, with or without #746's check, is killed by #752's
`test_export_refuses_ct_chunk_removed_during_fetch`.

### The owner's #1337

#1337 split `trace_plane_distance` in `repro/fibers/trace_plane.py` into `local_plane`, which fits once at a fixed
site, and `LocalPlane.distance`, which scores any edge against that plane. In 4,000 random trials the composed function
agrees with the one before #1337 within 1e-12 relative, `None` included. In 2,350 resolved random sites,
`LocalPlane.distance` matches a direct Simpson integration of the squared distance to the fitted plane within 1e-9
relative.

Of eleven mutants, nine are killed. Two survived in `trace_plane_distance`:
- **the edge's shape check replaced by `_real`.** `LocalPlane.distance` still checks the shape, but only after a plane
  is found, so at an unresolved site a three-point edge returned `None`;
- **its outer `errstate` dropped.** An edge from z = 1e308 to 1.5e308 then overflowed quietly at its midpoint and was
  refused as non-finite, with `ValueError`, instead of raising `FloatingPointError`.

The two new tests kill both. Review 6555857441 found no defect.

### The owner's #1338

#1338 weights each fragment's mean response by its points when relinking joins fragments, so a short fragment no
longer moves a joined mean as much as a long one. `trace_fibers` takes one response per point, so that is the mean
over the sampled points, and gap-fill points carry no weight. Its test kills four mutants.

It had one side effect. With two or more fragments, `relink_fragments` rebuilds every chain, including chains of one
fragment, and such a chain now got `m * n / n`. In floating point that is not always `m`: two far-apart three-point
fragments with means 0.1 and 0.7 came back as 0.10000000000000002 and 0.6999999999999998. Before #1338 a lone fragment
kept its mean exactly, and a single input fragment still does, by the early return. The docstring says a caller can
score the input and the output and report the difference.

`relink_fragments` now keeps a one-fragment chain's own mean, and joined chains are unchanged. The fiber's
`mean_response` comes from `first.mean_response` when the chain has one fragment.
**`test_an_unjoined_fragment_keeps_its_mean_response_exactly`**, at the end of `tests/test_fiber_relink.py`, fails on
`3a94a03` and passes with the change. A mutant that recomputes the lone mean is killed by it. Review 6555857580 raised
it.

### The owner's #1335 and #1340

#1335 kept the step-2 CLI's launch tests independent of the host, and dropped the only run of `main()` with result
files missing, which used the owner's data path. Without it, two mutants of the `if f.exists():` read in `main()`
survived: a missing arm read anyway, and a missing arm counted as 0, which writes a report with a -100% effect.
Review 6555360552 proposed an in-process test. This round first appended that test itself, but the owner's #1340
carries the same test under the same name, so this branch dropped its copy. On #1340's head the test kills both
mutants, and #1340 merged on that commit. Review 6555975790 found no problem.

### The owner's #1339

#1339 added `fit_storage` in `repro/fibers/fit_storage.py`. It sums the logical bytes of the spline and mask arrays
in deferred seam fits and counts each NumPy-owned buffer once, walking each view's `base`. Of ten mutants, eight are
killed. Two survived:
- **only a held block's first trace counted.** Every test block has one trace;
- **owners not kept alive during the snapshot.** The comment names this case. When a trim builds its arrays on access,
  each temporary is freed after `record`, and the next can reuse its `id`. With 100 trims whose masks are fresh
  8-byte arrays, the mutant reported 8 backing bytes instead of 1,600.

The two new tests kill both, the second in three runs out of three. Review 6555984836 found no defect.

### The owner's #1341

#1341 made `median_its` in `scripts/analyse_deterministic_flatten.py` return `statistics.median`, which averages the
two middle rates of an even count. Of four mutants of the return, three are killed. `statistics.fmean` survived,
because every rate list in the tests is symmetric about its median. The new test, with one fast line among three or
four rates, kills it. Review 6556140969 found no defect.

### The owner's #1342

#1342 made `segmentation_metrics` in `src/vesuvius_autoresearch/detector/metrics.py` refuse non-numeric thresholds and
arrays, a mask with `nan` or negative values, and selected probabilities or labels that are not finite values in
[0, 1]. Every caller passes labels already binarized, or values in [0, 1], so no current caller's normal input is newly
refused. Of 16 mutants, twelve are killed. Four survived:
- **only the probability's dtype checked.** A text label then converts to floats and scores;
- **the finite check on probabilities dropped.** Scikit-learn still refuses a selected `nan` when the labels have
  contrast, but without contrast the function returned the degenerate card;
- **the label's lower bound dropped.** A label of -1 counted as a negative pixel;
- **the label check run on every pixel.** A masked-out `nan` label was then refused.

The four new tests kill all four, and the mutants that skip only the label's or only the mask's dtype. Review
6556337553 found no defect.

## Verified, no change needed

- **The audit claim.** This round reproduced it on `b34e4c67^1` and on main, in-process, with the session from #746's
  test, a CT whose fill was made undefined, and read buffers seeded with the TIFF's value.
  - Before #746, all four cases verified one pair: both check modes, with chunk `1.1.0` missing inside the approved
    crop or chunk `1.1.1` missing outside it.
  - On main, the two cases missing `1.1.0` are refused, naming it, and the two missing `1.1.1` still verify.
- **Three checks for one chunk.** #749's inventory check, #746's check before each read and #752's strict reads can
  each refuse the same missing chunk. `docs/PROOFREADER_SESSION_RECORDS.md` describes all three, and #746's check
  costs one file probe per chunk read, only when the fill is undefined.
- **The docs.** The paragraph #746 added now reads that the checker confirms each approved crop's chunks before
  decoding, checks each chunk before reading it, and that the reader rejects a chunk missing at fetch time. That holds.

## Observations for the owner (not changed)

None this round.

## Verification

The full checks ran on `3a94a03`, before #1339 to #1342 merged. The branch then still held its own copy of the
partial-sample test. That copy was dropped, and the branch was brought up to `df9ff68`. The docs, the doc audit, Ruff,
mypy and the ten test files the round touches, or that the new merges touch, were run again there:
- `tests/test_local_trace_plane.py`, `tests/test_trace_plane.py`, `tests/test_fiber_relink.py`,
  `tests/test_fiber_workflow_contracts.py`, `tests/test_fit_storage.py`, `tests/test_analyse_step2_surfaces.py`,
  `tests/test_analyse_deterministic_flatten.py`, `tests/test_detector_metrics.py`,
  `tests/test_detector_evaluation_inputs.py` and `tests/test_pooled_seg_metrics.py` give 359 passed against main's
  349, with warnings as errors;
- Ruff `check` is clean over the repository, and mypy is clean over 1,321 files;
- `ruff format` leaves the six changed files unchanged, except one line of the owner's in
  `tests/test_detector_metrics.py` from #1342, which it would split the same way on main;
- the docs and the doc audit below were run there.

On `3a94a03`:
- **The 15 modules** above give the same 221 failing ids as main, all for want of villa, with the same 1,298 passed
  and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it. `ruff format` left the four files
    then changed unchanged on this branch and on main.
  - Mypy is clean over the worktree's 1,319 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 409 failing ids as main, with 9,149 passed against main's
  9,148.
- **The 369 test modules outside the suite** give the same 23 failing ids as main, with 5,779 passed against main's
  5,776, 138 skipped and 2 xfailed. Of the three extra, one is the copy since dropped.
- **The smoke test** gives 8 passed and 3 skipped.

On `df9ff68`, with this record's final text:
- **The 24 modules that read the docs** give the same 48 failing ids as main, with the same 919 passed.
- **The doc audit** lists the same unresolved references as main. Only the summary counts differ. A full run leaves
  the LeJEPA launcher's ignored runner script behind, which four dated records cite, so the audit and mypy were run
  without it.

Every failing id is this container's: it has no villa checkout. This round ran its mutants outside the harness with
`PYTHONDONTWRITEBYTECODE` set, and the branch's worktree held no bytecode caches when its checks began.

## A note on this round's work

- **One code change.** The mutants were run in worktrees, and each was restored afterwards. The only code this round
  changed is in `relink_fragments`, as described above.
- **The killing test for each of #746's mutants** is the first failure the harness met, which stops at the first
  failure. The mutants for the owner's other merges ran every test in their files, and a mutant counts as killed when
  an id fails that passes at baseline.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so the
  tests among the 15 modules that launch it fail here for that alone. For the mutants only, this round put an empty
  file at the Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file
  exists, and the tests replace the process it starts. The file was removed before the checks above, and nothing
  under villa was committed.
- **Merged since round #232's baseline, and not reviewed:** #747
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
