# Does the seam plane move closer to the hand trace?

December 29, 2026 Pacific, base de0f2612. Secondary CPU comparison
for Villa #2711. The [local direction scores](2026-12-29_local_trace_planes.md)
are known. Translating a plane parallel to itself leaves them unchanged.

1. Reproduce the previous private local comparison and controls exactly.
   Keep its three jobs, AFV round trips, source order, default 40 then 16
   spacing, reference edges, box and seam masks, and selection of jobs
   2 and 0. No timing, inference, tuning or schedule changes.
2. Keep the normal fitted to clipped predicted chord directions. Locate
   the plane through the length-weighted centroid of the clipped pieces.
   Use the reference midpoint to center the query only. Do not force
   the plane through that point. For each straight hand edge measure
   the mean squared perpendicular distance along its entire length.
   Verify against independent quadratic clipping, a centroid from
   clipped endpoints and numerical integration exact for quadratics.
3. Use the original paired fallback when either local normal is
   unresolved. In that case use each arm's own whole-box plane, also
   positioned by predicted length. Report both box and local scores
   separately on the shared resolved subset too. Check coverage and
   direction scores against the prior study. Stop on mismatch.
4. Primary comparison is seam edges at radius 32 with paired fallback.
   Report length-weighted RMS distance in voxels by job, then average
   jobs equally. Predict that localization lowers the untrimmed mean
   by over one voxel compared with box planes, that full trimming
   lowers the localized mean by over 0.01 voxel and that skipping job
   1 gives a higher mean than full trimming by over 0.01 voxel.
   These thresholds describe the comparison, not useful accuracy.
5. Repeat descriptively at radii 16 and 64 and over whole boxes.
   Include before, full and selective scores, unresolved lengths and
   null results. Leave empty subsets undefined. Keep measurements
   and proposed filing text private. Trace proximity on one annotated
   cube cannot establish sheet identity or fitted surface quality.
