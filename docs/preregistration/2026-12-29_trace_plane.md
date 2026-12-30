# Does trimming change agreement with hand-traced directions?

December 29, 2026 Pacific, base 1d0c0a14. Secondary CPU check of Villa
#2711. [Radius loss by trace support](2026-12-29_strip_loss_support.md)
is known. Those artificial frames do not test whether an estimated
plane follows the directions of hand traces in the original volume.

1. Reproduce the private strip loss packet byte for byte, including its
   earlier controls. Use the same three jobs, source order, AFV round
   trips and H and V strips, in original voxel coordinates. Fix selective
   trimming to jobs 2 and 0. No inference, timing or schedule changes.
2. Estimate a single plane orientation per job and arm. Take consecutive
   retained points within each strip only. For nonzero chords with length
   L and unit direction u, form the mean of u uᵀ weighted by L. Use its
   smallest eigenvector as the unsigned normal. Report the gap between
   the two smallest eigenvalues. Withhold choices and affected aggregates
   for gaps at or below 1e-8, or no length. Report normal changes in acute
   degrees. Fit without hand labels.
3. Score against all nonzero annotated edges with both endpoints in the
   original half-open 128 × 128 × 256 box (z, y, x). Use the square root
   of the length-weighted mean squared dot product of the fitted normal
   with each unit edge direction. Lower means closer to tangent. Hold
   the reference fixed across arms and spacings. Report counts, lengths,
   each score, and changes from untrimmed and between schedules. Also
   report scores on the subset with both endpoints within the half-open
   x range [224, 288) in cube coordinates. Leave empty sets unscored.
4. At spacing 40 then 16 predict at least one job rotates by over 0.1
   degree and full trim reduces the equal-job mean whole-box score by
   over 0.0001 versus no trim. Predict selective trim differs from full
   by at most 0.0001 in that mean. Count skipped jobs at baseline.
   Repeat descriptively at 0 then 16 and 0 then 0. Check fitted normal
   projectors against a weighted SVD and scores against direct sums,
   including reversed chords, within 1e-8. Stop on control mismatch.

Keep results, nulls and filing suggestions private. This diagnostic
assumes a common orientation across a box that may contain curved or
multiple sheets. One reused cube cannot establish sheet identity,
surface position, generalization or production fit accuracy.
