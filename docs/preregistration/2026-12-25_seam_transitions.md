# Which reference windows changed after trimming?

December 25, 2026 · Secondary check of Villa #2711 for owner review

At c0aee1b1 the [cost report](../../reports/afv_generator_seam_cost.md)
shows 133 more whole and 17 fewer lost crossings on Scroll 3. The
[audit](../REPOSITORY_AUDIT.md#require-matching-reference-windows-for-villa-2711)
points out that the saved counts lack paired window identities.
The group totals and direction of each cube's change are known.
Does the record force any previously lost window to become whole?
Could some windows become lost despite fewer losses overall?

## Fixed before calculation

Use all 18 cubes, the three groups, pinned main and line records and
checks of the [lost crossing analysis](2026-12-25_seam_losses.md).
Keep the default zone out because it has no such reference. Preserve
the registered categories and verdict. No new inference or fitting.

For each cube with N windows, take A windows in a starting category and
B windows in an ending category. At most min(A, B) can be in both.
At least max(0, A + B − N) must be in both because only N − A windows
start outside A. Sum each endpoint across cubes. Report ranges for
lost to whole, broken to whole, whole to non-whole, and non-lost to
lost. Bound each separately using counts alone. Retain zeros. Predict
a zero lower bound for lost to whole and a positive upper bound for
new losses in each group. Report any exceptions.

## Paired check

Use two disjoint synthetic reference windows. Cover just the first
in main and just the second in line. Expect matching totals despite
one new loss and one new whole. An unchanged control should have
neither. Reject missing or extra reference family labels. Compare
both arms on the same windows at the existing 2-voxel radius, 95%
single-output and 80% pooled thresholds. Report only aggregate counts.
The original written paths and reference windows are unavailable here.
Simulation checks the scoring method only. It cannot establish real
transitions, physical joins or surface benefit.
