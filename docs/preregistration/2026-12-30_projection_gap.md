# Do neighboring plane predictions agree where the hand trace crosses?

December 30, 2026 Pacific, base 14d472de. Secondary CPU diagnostic for
Villa #2711. The [split distances](2026-12-29_plane_crossings.md) are
known. Equal distances to two local planes can hide a jump between the
points they predict on opposite sides of a grid boundary.

1. Reproduce the prior packet and controls exactly. Keep the original
   edges, three jobs, 40 then 16 spacing, fixed grid, radius 32, paired
   fallback and selective trimming of jobs 2 and 0. No inference,
   new fitting choices, timing or threshold search.
2. At each interior crossing of an original straight hand edge, project
   its shared boundary point orthogonally onto each incident plane.
   Measure the Euclidean distance between the projections. Count a
   simultaneous crossing once. Exclude original endpoints and never
   connect separately recorded edges. Verify event counts against the
   previous piece and edge totals. Check reversal and independently
   project with the earlier SVD fits and constrained least squares.
   Stop on mismatch.
3. In each job report count, RMS jump, maximum and count strictly over
   four voxels before and after trimming. Track gains and losses across
   that threshold. Separate two local fits, one fallback and two
   fallbacks. Retain zero jumps and undefined empty summaries. Report
   the equal-job mean of RMS jumps and the pooled count above four
   per 1,000 units of original trace length. Four voxels is a descriptive
   scale from the trace checks, not a surface tolerance.
4. Primary comparison uses the seam and grid side 32. Predict more
   than half the untrimmed local-to-local crossings exceed four voxels,
   that switches to or from fallback account for more than half the
   untrimmed sum of squared jumps, and that full trimming reduces
   mean RMS jump by over 0.01 voxel. For the shares pool the crossings.
5. Report selective trimming, whole boxes and sides 16 and 64 without
   choosing a preferred grid. Keep measurements, nulls and proposed
   filing language private. Jumps describe the piecewise plane model.
   They do not identify real sheet breaks or validate a fitted surface.
