# Does the seam trim retain predictions near the hand traces?

December 25, 2026 Pacific · Villa #2711 · Secondary analysis of finding 140

The [paired coverage result](../../reports/afv_generator_seam_cost.md)
asks how much hand-traced length the predictions reach. Reverse the
question. How many occupied prediction voxels lie within tolerance of
a hand trace? A higher fraction can accompany a lower count.

Use the same pinned addendum 10 and 9 records, cube groups and scoring
version as the coverage analysis. No new inference or timing. Compare
the reviewed 0.8 line with untrimmed main. Keep the earlier 1.0 gate
as a score control. The Scroll 3 group at four voxels is primary.
Repeat at two voxels and on both confirmation sizes without pooling.

Use the scorer's integer count of occupied prediction voxels and
invert its four-place precision rounding over all possible integer
near counts. Derive far counts by subtraction. Require agreement on
the denominator between tolerances for each arm. Sum paired changes
over all cubes, including losses. Count cubes with higher recorded
precision and how many of those definitely lost near voxels. Compare
the gate and line on both count denominator and reported precision.

Predict a net reduction in far voxels **without a net loss of near
voxels** on Scroll 3 at four voxels. Require both even at the least
favorable rounding limits. Report both changes, ties and unresolved
results regardless of outcome. A voxel can lie near an unrelated
trace. The counts cannot identify false positives, trace identity,
review time or a fitted surface improvement.
