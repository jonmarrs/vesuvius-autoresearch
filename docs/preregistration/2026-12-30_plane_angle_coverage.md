# Does a nearby hand trace also run along the fitted plane?

December 30, 2026 Pacific. Secondary CPU analysis of Villa #2711
on f97d11a3. The [distance-only comparison](2026-12-30_plane_coverage.md)
is known. A transverse crossing can contribute length within four
voxels even when the hand trace is perpendicular to the fitted plane.

1. Verify the previous coverage packet and reproduce the distance
   results and controls byte for byte. Keep the three Scroll 3 jobs,
   thinning at 40 then 16, side and radius 32, eight origins, side-16
   subdivision, paired fallback, locally resolved subset and schedules.
   No new inference or tuning. Demonstrate the gap on synthetic edges.
2. Keep each piece's distance interval only if the absolute dot product
   of its unit direction with the fitted unit normal is at most 0.25
   (about 14.5 degrees to the plane). This diagnostic permits one voxel
   of perpendicular travel per four along the trace. It is not a known
   error bound. Check intervals against independent SVD fits and a split
   at distance crossings. Stop for control mismatch or discrepancies
   above 1e-6 voxel per piece.
3. At each origin count lengths passing in both arms, only after,
   only before and neither. Report how much distance-only length each
   arm loses. Of the original distance gains, count how much still
   passes after trimming. Repeat for losses before trimming. Count
   gains and losses from direction alone where both arms are near.
   Check that these parts reproduce the joint gains and losses.
4. Primary comparison pools seam lengths with paired fallback, full
   trimming, distance at most four voxels. Predict that the direction
   check removes at least 10% of original gain length over all eight
   placements, that at least one positive net change becomes zero or
   negative, and that both signs occur on the fixed local subset.
   Use 1e-6 voxel for ties and leave empty fractions undefined.
5. Repeat with sine limits 0.125 and 0.5 at four voxels. At 0.25 also
   use distances two and eight. Report all jobs, origins, full and
   selective schedules, whole boxes and seams, with both subsets.
   Keep nulls, ties and reversals private for owner review. These
   placements reuse one cube. This cannot establish sheet identity,
   runtime benefit or accuracy of a reconstructed surface.
