# How much of the run-length gain survives the merge penalty?

December 25, 2026 Pacific · Villa #2711 · Secondary analysis of finding 140

[Split and merge counts](2026-12-25_seam_splits.md) treat every
merge alike. The [v3 scorer](../../src/vesuvius_autoresearch/fibers/eval_trace.py)
gives no run-length credit to an instance touching multiple hand
traces. The same merge count can therefore cost different amounts
of expected run length (ERL). The earlier cube medians, individual
examples, merge counts and penalized gains and losses are known.

Use the [same timed groups](2026-12-25_seam_cost.md) from the frozen
addenda 9 and 10 at 05607811. Keep all 18 cubes and the two confirmation
sizes separate. Exclude the overlapping zone. Compare the reviewed
0.8 line to untrimmed main. Repeat with the earlier 1.0 gate as a
score control only. No new inference, timing or surface fit.

For each tolerance, weight each paired ERL difference by the cube's
annotated length. Use the full annotated denominator for raw and
penalized ERL. Sum before taking the ratio of penalized to raw gain.
Keep losses. Leave the ratio undefined if a positive raw gain is
uncertain. Allow 0.005 either way per recorded ERL and 0.05 per shared
length. Use conservative bounds and round outwards. Report both
weighted gains in voxels and the ratio. Count definite raw gains
that become definite penalized losses. Report any ambiguous signs.

Predict that on Scroll 3 at four voxels the reviewed line gains raw
ERL and retains at least half of that gain after the penalty even
allowing for rounding. Report misses, the two-voxel sensitivity and
both confirmation groups regardless. This tests the scorer's weighting
of continuity. It cannot estimate correct attachments or surface error.
