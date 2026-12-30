# Does the seam comparison hold when the trace cannot locate the fit?

December 29, 2026 Pacific, base 5f0e97ca. Secondary CPU check for Villa
#2711. The [distance results](2026-12-29_trace_plane_position.md) are
known. Centering a neighborhood on each reference edge can favor
nearby planes and requires knowing the traces in advance.

1. Replay the earlier private position comparison and controls exactly.
   Keep the same three jobs, source order, AFV round trips, 40 then 16
   spacing, seam and box edges and selection of jobs 2 and 0. Keep the
   radius at 32 voxels. No inference, timings, tuning or reselection.
2. In each box build all planes before assigning reference edges. Tile
   the box from its lower corner with half-open 32-voxel cubes. Use
   the geometric center of each cube as the query, including cells
   without labels. Keep the fitted normal, clipped-length centroid
   and unresolved rule from the previous study. Record how many grid
   sites resolve in both arms, one only or neither.
3. Score each complete straight hand edge with the plane for the cell
   containing its midpoint. Use the previous paired whole-box fallback
   when either local fit is unresolved. Report coverage by edge count
   and length, the common resolved subset, and all edges with fallback.
   Also compare grid and edge-centered estimates on the subset resolved
   by both methods in both arms. Weight squared distances by length,
   take RMS by job, then average jobs equally. Empty scores stay undefined.
   Verify grid distances with independent clipping, SVD and integration,
   and reproduce prior box and edge-centered scores. Stop on mismatch.
4. Primary comparison is the seam with paired fallback. Predict that
   the untrimmed grid mean is over one voxel higher than with reference
   centers, yet over one voxel lower than using one plane per box.
   Predict that full trim still increases mean distance by over 0.01
   voxel and that skipping job 1 still reduces it by over 0.01 versus
   full trim. These thresholds describe sensitivity only.
5. Repeat descriptively for whole boxes and with grid sides of 16 and
   64 voxels at the same radius. A coarse cell can extend beyond the
   query ball. Keep all results including nulls and proposed filing text
   private. Grid sites do not depend on hand locations, but the same
   annotated cube cannot validate sheet identity or surface accuracy.
