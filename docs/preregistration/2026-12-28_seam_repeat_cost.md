# Does the two-slot saving survive a second untrimmed timing?

December 28, 2026 Pacific. Secondary analysis for owner review of Villa
#2711, based on main at 0a3122d5. The [discard replay](2026-12-26_seam_discard_cost.md)
leaves at least 23.70 seconds for overhead with two slots on Scroll 3.
Its inputs, outcomes and both studies are public in the repository.
The replay used one complete untrimmed timing per cube. This check
is specified before computing the sensitivity. There are no new jobs.

[Addendum 9](../../scripts/afv_generator_join_identity_gate.py) and
[addendum 10](../../scripts/afv_generator_join_line.py) timed the same
first operation, untrimmed stitching from cached fields through cleanup.
Use the two records pinned by [seam_cost.py](../../repro/fibers/seam_cost.py).
Require complete records and match every cube by group, ID, size, block
and exact main row, with successful reproduction and positive finite
main times. Stop on a mismatch. Do not use the gate or guard timers.

Keep the addendum 10 ranking, line times, scores and all eight Scroll 3
jobs. Retain the highest ranked available undecided fits. When all four
winners arrive first, every winner below the slot limit in priority must
be refitted. This realizes the worst order. Charge each skipped cube and
each discarded winner one complete main run on top of selected line times.
Cancel common line totals against trimming all once. Use ±0.05 seconds
per remaining timer and treat ties as no saving.

1. Reproduce the published main accounting. Substitute addendum 9 main
   for the complete set of charges as a separate timing scenario.
2. Allow either main timing independently on each charged cube.
   Bound the worst order with all lower and all higher charges. Check
   against enumeration of all timing choices. Report both scenarios
   and the full range for each slot count from zero to half the group.
3. Predict the Scroll 3 high half still saves time with two slots even at
   the upper bound, and loses time with one slot even at the lower bound.
   Report nulls and ambiguous signs. Include the reversed ranking and both
   confirmation groups (512³ and 256³) descriptively, without pooling.

Keep the earlier gain and switching cost. Do not change any original
paired comparison. Only the discarded and skipped work is repriced.
Differences between runs can include machine load and cache state.
This range cannot bound future runtimes or establish input provenance,
live savings, memory use or downstream surface quality.
