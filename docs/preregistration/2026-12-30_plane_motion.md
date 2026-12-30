# Does moving the grid move fitted positions more than trimming does?

December 30, 2026 Pacific, base 301c4fc5. Secondary CPU comparison for
Villa #2711. The [shifted grids](2026-12-30_grid_origin.md) gave different
directions of change in distance to the same traces. A difference in
two distances does not measure displacement between the projections.

1. Reproduce the shifted grid packet (SHA-256
   `18eac119a0a94dc5afd65496902abef9bdabf02e344091fe212f82d812d79441`)
   and its controls. Keep the three jobs, original traces, 40 then 16
   thinning, side and radius 32, eight origins, paired fallback and
   selective jobs 2 and 0. No fitting changes, inference or timing.
2. Split each original edge at the union of cell faces (side 16).
   On each piece compare orthogonal projections of the same points
   along the edge, integrating squared displacement exactly. Check
   against two-point Gauss integration with the independent SVD fits.
   Reproduce the previous distances and local coverage on this split
   within 1e-6 voxel. Stop on a control mismatch.
3. Compare before versus full trim at each origin. Separately compare
   all 12 origin pairs differing on exactly one axis, within each arm.
   For each job take the length-weighted RMS over pieces, then average
   job RMS values equally. Compare the mean across the 12 pairs with
   the mean across the eight origins. For selective results use before
   on job 1. Report every job and comparison including zeros.
4. Primary set is the seam with fallback. Predict that mean grid motion
   before trimming exceeds five times mean trim motion and that even
   the smallest before grid comparison exceeds the largest trim
   comparison. Predict the latter also on the fixed subset with local
   fits throughout all eight placements in both arms. Report the same
   analyses for whole boxes. Leave empty subsets undefined.
5. Keep tables, misses, nulls and proposed filing language private for
   owner review. This measures sensitivity of estimated positions on
   one cube. Movement cannot identify the correct sheet or establish
   an improvement to a reconstructed surface.
