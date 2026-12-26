# Which cubes should get the extra stitching pass?

December 26, 2026 Pacific. Secondary analysis for Villa #2711.
The [paired study](../../reports/afv_generator_seam_cost.md) already
reports outcomes and times. Register this selection rule before
computing its results. Treat each cube as a separate cached job.

Rank within each existing scroll and size group by decreasing
`duplicated_share` of **main** (as recorded to four decimals), then by
ascending cube ID. Select the first half. This uses only untrimmed
predictions. No hand traces, crossing counts, candidate output or
timings enter the ranking. The remaining half is the reverse control.

On the eight Scroll 3 cubes predict both of the following for the
four selected jobs compared with trimming all eight.

1. They retain at least half the net additional whole crossings.
2. They use at most half the trim-stage seconds, allowing for rounding.

Report each test separately and require both for success. Compare
selected with remaining sums directly. Allow ±0.05 s per cube on
each timer. If rounding leaves the decision open, count it as
unresolved. Repeat with line total minus main as a sensitivity
(±0.10 s per cube). Require positive full-group gains and costs.
Record net lost windows avoided and the signed change in switching
path counts. Repeat descriptively on Scrolls 1 and 5 at each size.

Enumerate every half-size subset including the reverse control. For
each timer report how many meet both tests, how many more might with
rounding, and how many definite successes also avoid a net increase
in switching paths. Use the earlier 1.0 gate only as a score control
for the selected and remaining halves. Retain failures and ties.

This is a replay on known outcomes. It excludes the cost of calculating
the ranking, inference and final export. It cannot predict live timing,
justify trimming only part of a connected zone, or establish a surface
improvement.
