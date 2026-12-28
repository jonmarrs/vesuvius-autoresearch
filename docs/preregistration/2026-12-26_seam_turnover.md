# How many prediction voxels must have changed?

December 26, 2026 Pacific · Villa #2711 · Secondary analysis

The [existing table](../../reports/afv_generator_seam_cost.md) gives
net changes. For example, adding ten occupied locations and removing
ten others leaves the total unchanged. Can the two precision readings
reveal removals even where the occupied count grew?

Use the [same pinned records and controls](2026-12-25_seam_voxels.md).
Known results include the net gain of 1,558 on the eight Scroll 3
cubes, the separate near and far ranges and individual examples.
No fresh inference or timing. Keep all cubes, separating the two
confirmation sizes. Compare main with the reviewed line and separately
with the earlier gate. Do not assign the line's time to the gate.

For each cube require a common hand-trace target and a single occupied
count per arm. Invert the scorer's rounding and require nested counts
at two and four voxels. Partition occupied locations by distance to
the sampled hand traces into at most two, over two through four, and
over four voxels. A retained location must stay in the same band.
Find the largest possible sum of within-band overlaps over feasible
integer counts. Subtract it from each arm's total to bound removals
and additions from below. Verify against a small exhaustive example.
These are bounds from counts alone. No matching coordinates are saved
in the score rows.

Compare with the minimum removals from each cube's total alone. Sum
both minima over cubes, never allowing overlap across cubes. Count
cubes requiring both additions and removals. Predict that the bands
increase the removal floor over the per-cube totals on Scroll 3 for
the reviewed line, and require both kinds of change on at least four
of its eight cubes. Report ties and failed predictions as well as
all controls. Changes in occupancy cannot identify lost fibers,
false positives, or a better fitted surface.
