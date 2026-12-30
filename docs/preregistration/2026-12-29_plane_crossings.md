# Does a hand edge cross more than one predicted plane?

December 29, 2026 Pacific, base a66383d1. Secondary CPU analysis for
Villa #2711. The [fixed grid study](2026-12-29_fixed_plane_grid.md)
assigned whole hand edges by midpoint. A collinear vertex can change
that assignment without moving the trace.

1. Reproduce the earlier results and controls byte for byte. Freeze
   the three jobs, AFV round trips, 40 then 16 spacing, radius 32,
   lower-corner grid, original seam and box edge eligibility, and
   selection of jobs 2 and 0. No inference, timing or tuning.
2. Split each eligible straight hand edge at every interior grid
   face crossing. Assign positive-length pieces to half-open cells.
   Keep each fitted plane fixed. When either arm lacks a local fit,
   use each arm's whole-box plane on that piece. Record crossed edges,
   length scored in a different cell from the original midpoint and
   length changing between paired local and fallback scoring.
3. Compare the original midpoint assignment, the same assignment
   after bisecting every reference edge, and the split score. Check
   that bisection leaves the split score unchanged. Verify lengths
   and distances independently by clipping against cells and integrating
   signed distances squared, including the fallback. Stop on mismatch.
   Take the length-weighted RMS within each job and average jobs equally.
   Report local coverage, all-edge results and the subset resolved
   in both arms along the whole edge. Empty scores stay undefined.
4. Primary comparison uses the seam at side 32 with paired fallback.
   Predict at least 5% of edges cross cells, bisection changes the
   untrimmed midpoint mean by over 0.01 voxel in absolute value,
   and full trim still reduces the split mean by over 0.01 voxel.
   Predict skipping job 1 still raises that mean versus full trim.
5. Report sides 16 and 64 and whole boxes descriptively. Retain every
   result and proposed filing text privately, including nulls. These
   reused traces do not establish sheet identity or surface accuracy.
