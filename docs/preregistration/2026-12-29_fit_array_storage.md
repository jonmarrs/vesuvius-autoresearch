# How many array bytes does a pending fiber fit keep?

December 29, 2026 Pacific, base 3a94a038. Secondary CPU accounting
for Villa #2711. The [earlier pilot](2026-12-28_seam_refit_identity.md)
recorded live callbacks and peak process memory. A slot counts one
fit regardless of how many splines and mask cells it holds.

1. Verify the [ranking packet](2026-12-29_ranking_paths.md), its
   previous trials, pinned generator, CT and six fields. Replay the
   immediate stitcher and compare with recorded coordinates, families
   and trim checks. Keep the three jobs, fresh masks and unchanged
   runner. No new inference, training or speed comparison.
2. Run the six lexicographic job orders, one pending slot then zero,
   selecting two by duplicate share with lower ID first. Check every
   score, selection, order of refits, block fit count, output path,
   family, acceptance, round and failure against the earlier controls.
   Track live callbacks by weak reference. Check counts before and
   after every preparation and at return. Stop on mismatch.
3. At these boundaries record logical NumPy bytes for fitted spline
   coordinates and the two exterior mask grids, and the total unique
   backing array bytes across them. Count a shared allocation once,
   even across fits. Check independently by allocation addresses.
   Exclude saved paths, geometry metadata, Python objects, input fields,
   CT and scratch space. This measures storage referenced by the fits,
   not exclusive ownership or peak resident memory.
4. Compare each batch maximum including the active callback and the
   maximum waiting between preparations. Predict that dropping the
   pending slot lowers the first maximum in all orders, that its median
   reduction is below half the earlier median paired peak RSS reduction,
   and that the two grids account for over half the logical bytes in
   each single fit. Report all jobs, orders, refits and misses.
5. Retain measurements and proposed filing language privately for owner
   review. These small jobs do not establish a memory limit for eight
   large cubes or a surface-quality improvement.
