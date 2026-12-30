# Design and architecture review — the owner's #745, CT chunk coverage when fill is undefined

Date: 2026-12-16, checked on 2026-12-30. Baseline: `5f0e97c` (main after the owner's #1334).
Reviewer: Claude (Anthropic), at the owner's request.

This round covers the 18:12 UTC firing on 2026-12-16. The firings from 19:12 onward are left for later rounds.
Since round #379's baseline, `035004a`, main gained round #379's own record and tests and three owner merges during this
round: #1321, on the commit last reviewed, #1333 and #1334.

It takes **#745** (2026-12-01), the next merge in order. A CT Zarr with undefined fill gives no defined values for a
missing chunk, but both launch modes accepted one, and a recorded launch published its receipt. #745 added
`_check_ct_chunk_coverage` to `src/vesuvius_autoresearch/core/proofreader_session.py`, which
`validate_input_arrays` calls before its label coverage and range checks.
- With a defined CT fill, it returns at once.
- With a captured inventory, it requires every logical chunk among the stored chunk files. It uses
  `_has_all_chunks` and a new `_logical_chunk_count`.
- Otherwise it probes each expected chunk file in grid order and names the first one missing.

#745 also renamed the label chunk helpers for both arrays, and `prepare_record` passes the captured CT inventory. Since
#763, a grouped CT is checked from the inventory under its array's prefix, and that part is left to #763's round.

#745's test, **`test_ct_coverage_requires_defined_values`** in `tests/test_proofreader_launcher.py`, runs both
modes with dot and slash keys on a complete CT with undefined fill, a CT missing one chunk with undefined fill, and a
CT missing one chunk with a fill of 0.

None of this code is registered.

## What changed

Four tests, six cases, for two owner merges that landed during this round. Three, five cases, are added at the end of
`tests/test_local_trace_plane.py` for #1333, and one at the end of `tests/test_promote_loop_candidate.py` for #1334.
Nothing changed for #745, where no defect was found. No code changed, and no owner line changed.

This round made twelve mutants of #745's part of today's code and ran them against the 15 test modules that reach the
proofreader session, the file captures or the training promotion. With the placeholder described at the end, 1,440
passed and 3 skipped, with 76 ids deselected that fail on main in this container for want of villa.

Eleven are killed. #745's own test, run alone, kills seven of them:
- **a defined fill checked anyway**, and **the fill check inverted**;
- **the inventory one chunk short**, and **the chunk count floored**;
- **the probes ignored**, **only the first chunk probed**, and **the check never called**.

Other tests kill the other four:
- **the inventory branch skipped**, by round #364's `test_recorded_coverage_ignores_keys_in_other_decimal_digits`;
- **no inventory passed to the check**, and **no CT inventory passed by `prepare_record`**, by #763's
  `test_grouped_receipt_checks_ct_coverage_from_the_inventory`, which requires receipt coverage to probe no file;
- **the chunk count one over**, which the label checks share, by #723's
  `test_recorded_out_of_range_fill_requires_all_label_chunks`. #745's test uses a 9-by-10-by-11 CT in 4-by-8-by-8
  chunks. No extent there is a multiple of its chunk, so the two counts agree.

One is equivalent: **the inventory branch falling through to the probes.** The branch passes only when the stored
origins number the logical chunks. A canonical key without leading zeros names one origin, so then every expected key
is a stored file in the same inventory, and the probes pass without touching the disk.

### The owner's #1321

#1321 made `scripts/analyse_step2_surfaces.py` refuse corrupt ink counts. It was reviewed while open, five times, and
merged on `eaa48dc9`, the head of the last review. It needs no new test. One observation from those reviews stands,
below.

### The owner's #1333

#1333 added `trace_plane_distance` to `repro/fibers/trace_plane.py`. It keeps the normal fitted to the clipped chord
directions and passes the plane through the length-weighted centroid of the clipped pieces, relative to the reference
edge's midpoint. The result is the root of the offset squared plus one twelfth of the rise squared. That is the exact
mean over the edge, because the signed distance is linear along it.

This round checked it against an independent computation in 4,000 random trials. That computation clipped each segment
by solving the quadratic, took the centroid from the clipped endpoints, and integrated with Simpson's rule, which is
exact for the quadratic. It used the module's `fit_plane` for the normal. The distances agree within 1e-7 relative in
1,844 trials, and both give `None` in the other 2,156. The audit section's example returns exactly 3.0.

This round made 17 mutants in a separate worktree on `66bd43d` and ran them against `tests/test_local_trace_plane.py`
and `tests/test_trace_plane.py`. Twelve are killed. One is equivalent: **the midpoints negated** flips the offset's
sign, which `hypot` ignores. Four survived:
- **a clipped piece placed at its near end**, and **at its far end.** The sloping test's two pieces run in opposite
  directions, so either end gives the same mean height, and level pieces have no height to move;
- **the edge's shape check dropped.** A three-point edge is then accepted, with the query centred on the mean of all
  three points and the distance taken over the first two;
- **the outer `errstate` dropped.** An edge from z = -1e308 to 1e308 then returns infinity instead of raising
  `FloatingPointError`, because the endpoint difference overflows.

The three new tests kill all four:
- **`test_distance_places_a_crossing_piece_at_its_middle`** sets two long level pieces and a short vertical one, in
  either direction, which must lift the plane by 1/3;
- **`test_distance_names_an_edge_without_two_endpoints`** requires the edge's own message for one and three points;
- **`test_distance_raises_on_an_edge_too_long_for_floats`** requires the overflow to raise.

Review 6555078230 found no defect.

### The owner's #1334

#1334 refuses a `bool` wherever the promotion gates read a score. Before it, `True` and `False` passed the
`isinstance(x, (int, float))` checks and compared as 1 and 0. It covers the candidate and incumbent F1 and the AP lift
in `scripts/promote_loop_candidate.py`, the incumbent F1 in `scripts/training/promotion.py`, and the scored keys, the
lift and both F1 values in `scripts/training/replicate_rule.py`.

This round made eight mutants in a separate worktree on `5f0e97c`, one for each new refusal. They ran against the
promotion, replicate-rule, measurement and loop tests, with the three ids that fail at baseline in this container set
aside. The PR's own tests kill five. Two are equivalent: both lift refusals, since `LIFT_MARGIN` is 0.02 and `True`
and `False` fail `lift > 1 + LIFT_MARGIN` anyway. One survived:
- **the incumbent's `bool` allowed in `comparison_checks`.** It is reachable: `main` reads the incumbent with
  `checkpoint`, not with `_read_incumbent`, so an incumbent saved with an F1 of `False` would be beaten by any finite
  candidate.

**`test_a_candidate_cannot_beat_a_boolean_incumbent_score`** saves the incumbent that way and requires the "beats the
incumbent" refusal with no file changed. It kills the survivor. Review 6555256238 found no defect.

## Verified, no change needed

- **The audit claim.** This round reproduced it on `7abdcf86^1` and on main, in-process, with a stand-in
  proofreader, a stubbed child and the CT from #745's test.
  - Zarr 2.18.3 left a missing voxel at 17 and at 197 in buffers holding those values.
  - Before #745, all twelve cases launched, and each recorded launch published a receipt.
  - On main, the four incomplete CTs with undefined fill fail before launch with no receipt. Those are both modes
    with dot and slash keys. Regular launches name `2.1.1` or `2/1/1`. The complete CTs and the sparse CTs with a fill
    of 0 still launch.
- **The docs.** `docs/PROOFREADER_SESSION_RECORDS.md` says that a CT with undefined fill needs complete chunk
  coverage before Villa starts, and that a defined CT fill permits missing chunks. That holds.

## Observations for the owner (not changed)

- **An oversized default-step count is accepted by the step-2 summary.** Since #1321,
  `scripts/analyse_step2_surfaces.py` refuses negative, fractional and non-finite counts. Given a `detfit_s4` count of
  10^400 in a summary-only `metrics.json`, it reports an s4 effect of exactly -100%, `all_positive` false, and the
  401-digit count. The same count at `step2_s4` is refused, but only because the division overflows. This round reran
  it on `5c0c336`. Review 6553272573 raised it while the PR was open. The script is registered, so nothing was changed.

## Verification

The full checks ran on `de0f261`, before #1321, #1333 and #1334 merged. The branch was then brought up to `5f0e97c`.
The docs, the doc audit, Ruff, mypy and the six test files those merges touch or that cover them were run again there:
- `tests/test_analyse_step2_surfaces.py`, `tests/test_local_trace_plane.py`, `tests/test_trace_plane.py`,
  `tests/test_promote_loop_candidate.py`, `tests/test_replicate_rule_live.py` and
  `tests/test_autoresearch_measurement.py` give 614 passed against main's 608. Both fail the same three ids, for want
  of villa;
- Ruff `check` is clean over the repository, `ruff format` leaves both changed test files unchanged on this branch and
  on main, and mypy is clean over 1,319 files;
- the docs and the doc audit below were run there.

- **The 15 modules** above give the same 221 failing ids as on `de0f261`, all for want of villa, with the same
  1,295 passed and 3 skipped.
- **Ruff and mypy.**
  - Ruff 0.9.10 `check` is clean over the repository, as the CPU workflow runs it.
  - Mypy is clean over the worktree's 1,319 files with `--python-executable ./.venv/bin/python`.
- **The standard suite**, 278 modules, gives the same 409 failing ids as on `de0f261`, with the same
  9,142 passed.
- **The 369 test modules outside the suite** give the same 23 failing ids as on `de0f261`, with the same
  5,674 passed, 138 skipped and 2 xfailed.
- **The 24 modules that read the docs**, run with this record's final text, give the same 48 failing ids as on
  `5f0e97c`, with the same 919 passed.
- **The doc audit**, run with this record's final text, lists the same unresolved references as on `5f0e97c`. Only
  the summary counts differ. A full run leaves the LeJEPA launcher's ignored runner script behind, which four dated
  records cite, so the audit and mypy were run without it.
- **The smoke test** gives 8 passed and 3 skipped.

Every failing id is this container's: it has no villa checkout. This round ran its mutants outside the harness with
`PYTHONDONTWRITEBYTECODE` set, and the branch's worktree held no bytecode caches when its checks began.

## A note on this round's work

- **The code is unchanged.** Its mutants were run in a worktree, and the harness restored each one.
- **The killing test for each mutant** is the first failure the harness met, which stops at the first failure.
  #1334's mutants instead ran every test, and a mutant counts as killed when an id fails that passes at baseline.
- **A placeholder for the proofreader.** Without villa, the launcher refuses before it records a session, so the
  tests among the 15 modules that launch it fail here for that alone. For the mutants only, this round put an empty
  file at the Villa proofreader's path in its own worktree, as round #345 did: the launcher checks only that the file
  exists, and the tests replace the process it starts. The file was removed before the checks above, and nothing
  under villa was committed.
- **Merged since round #232's baseline, and not reviewed:** #746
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
  The owner's #1304 was reviewed while open, in 6542604407, and merged during round #368 on the commit reviewed. Round
  #368 added six tests for it.
  The owner's #1321 was reviewed while open, in 6549348840, 6549618029, 6550094776, 6553272573 and 6554545746,
  and merged during round #380 on the commit last reviewed. It needed no new test.
  The owner's #1287 and #1288 were reviewed while open, in 6537779870 and 6538165526, and merged on the commits
  reviewed.
- **Still not reviewed from before:** #437 and the rest of #433 (both need villa), #422, #424 and #428, the rest of
  #390, #396 and #411, and the parts of #421 and #423 that rounds #170 and #171 listed.
