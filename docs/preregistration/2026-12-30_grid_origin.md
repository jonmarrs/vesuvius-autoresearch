# Does moving the plane grid alone reverse the seam comparison?

December 30, 2026 Pacific, base 2b70b83f. Secondary CPU analysis for
Villa #2711. The [split-edge study](2026-12-29_plane_crossings.md)
found a different sign at side 16 than at 32. Changing spacing also
changes how many planes are fitted. Test sensitivity to placement
at the original spacing without selecting a preferred grid.

1. Replay the split-edge packet and its controls exactly. Keep all three
   jobs on the same cube, 40 then 16 spacing of retained fiber points,
   original box and seam edges, selective trimming of jobs 2 and 0,
   radius 32 and paired whole-box fallback. No new inference, timing,
   changes to the fitter or reselection.
2. Use side 32 throughout. Relative to each lower box corner, place
   the grid origin at all eight combinations of 0 and 16 voxels on
   the three axes in array order. Fit at the geometric center of every
   cell intersecting the box with positive volume before assigning
   hand edges. At the boundary keep the original chords and full cell
   center even for partial cells. No wrap, padding or extrapolated data.
   Record site counts and resolution in both, one or neither arm.
3. Split each original edge at cell faces. Check pieces by independent
   slab clipping and scores with the earlier independent SVD fits and
   integration. Match unshifted counts and RMS to the prior split
   results. Stop on mismatch. For each job and origin record assigned
   pieces, local length and length-weighted RMS distance over all
   edges with paired fallback. Also report the fixed subset of original
   edges resolved locally on every piece in both arms at all eight
   origins. Keep empty scores undefined.
4. Primary comparison is the seam with paired fallback. Average job
   RMS values equally. Predict at least one shifted origin increases
   mean distance after full trimming by over 0.01 voxel and at least
   one shifted origin decreases it by over 0.01 voxel. Predict a
   reversal of sign across the eight origins on the fixed subset too.
   Report all origins, selective results and whole boxes. Differences
   within 1e-6 voxel count as ties for direction. Retain nulls and
   failed predictions privately for owner review.

Origins reuse traces and are not independent replicates. Partial cells
can change coverage. This is a plane approximation, not validation of
sheet identity or improvement of a reconstructed surface.
