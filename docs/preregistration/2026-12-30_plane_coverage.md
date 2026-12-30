# How much hand-traced length moves within reach of a fitted plane?

December 30, 2026 Pacific. Secondary analysis for Villa #2711 on
53695d33. Earlier RMS distance and displacement results are known.
Equal distances can hide a complete exchange of covered segments.

1. Reproduce the [motion comparison](2026-12-30_plane_motion.md)
   (packet SHA-256
   `5d0ded455f757c6f290b3e4e9f38a714aede0cc897deee2b3e6267c6aabb3175`)
   and controls. Retain the three jobs, 40 then 16 thinning, side and
   radius 32, eight origins, side-16 subdivision, paired fallback and
   fixed subset local throughout. No new inference, timing or fitting
   changes. Selective trimming still changes only jobs 2 and 0.
2. For each piece solve where absolute perpendicular distance is at
   most four voxels, borrowing the trace coverage tolerance. Compare
   the same positions before and after full trimming at each origin.
   Count lengths covered in both, only after (gain), only before
   (loss) and neither. Separately measure length gained or lost at
   any origin, at all eight, and gained at some but lost at others.
   Check intervals against independent SVD fits and a partition at
   both planes' boundary crossings. Stop on control mismatch or
   length disagreement above 1e-6 voxel per piece.
3. Pool lengths over jobs within each region and subset. Report all
   jobs, full and selective schedules, and both seams and whole boxes.
   Use a 1e-6 voxel tie tolerance for pooled length differences.
   Leave fractions undefined for zero denominators.
4. Primary comparison is full trim on seams with paired fallback.
   Predict net gain at some origins and net loss at others, and
   that less than 10% of the length gained anywhere is gained at all eight origins.
   Predict both signs of net change also on the fixed seam subset.
   Report the same measures at two and eight voxels for sensitivity.
5. Retain all zeros, ties, failed predictions and reversals in private
   tables for owner review. The placements reuse the same traces on
   one cube. Nearness to an infinite plane cannot establish sheet
   identity, accuracy of a reconstructed surface or a trimming policy.
