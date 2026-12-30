# Do gains along a hand trace persist when the plane grid moves?

December 30, 2026 Pacific. Secondary CPU analysis for closed Villa
#2711 at 46101873. The [direction study](2026-12-30_plane_angle_coverage.md)
and [schedule comparison](2026-12-30_trim_coverage_retention.md) give
totals by placement. The [distance control](2026-12-30_plane_coverage.md)
also checked gains at all eight placements. These results are known.

1. Recover the previous distance and direction records and verify the
   timed schedule totals. Stop on a mismatch. Preserve the original
   assignments, masks, paired fallback, three independent jobs and
   eight origins. No new inference, fitting policy, timing or ranking.
2. Demonstrate with synthetic intervals that equal per-placement gains
   need not occur at the same locations. On each common straight piece,
   count the placements gaining and losing coverage at each location
   relative to no trim. Pool length by those two counts. Count each
   piece once. Use an independent signed-distance calculation and
   recover the original marginal lengths within 1e-6 voxel.
3. Primary comparison uses full trim on seams with paired fallback,
   four voxels and maximum sine 0.25. Of length gained at least once,
   predict under 10% gains at five or more placements with no losses.
   Predict some length switches between gain and loss, and no length
   gains at every placement. Use 1e-6 voxel for zero and leave shares
   with empty denominators undefined.
4. Report the corresponding losses, single-placement changes and the
   full count table. Repeat for the timed schedule, whole boxes, the
   fixed local subset, all five joint settings and the three distance
   controls. Check whether the timed schedule retains any of the
   primary gains meeting the five-placement rule. Keep ties, nulls
   and reversals. Do not treat placements as independent replicates.

Keep measurements and proposed filing text private for owner review.
Persistence of this local criterion cannot establish surface quality.
