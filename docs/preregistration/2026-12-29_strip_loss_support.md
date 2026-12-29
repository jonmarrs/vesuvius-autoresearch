# Which strips contribute to the change in radius loss?

December 29, 2026 Pacific, base 504d8e44. Secondary CPU study of
Villa #2711. The [fitter changes](2026-12-27_trim_fit.md) and
[hand-trace counts](2026-12-27_strip_support.md) are known, as is
their sensitivity to [traversal](2026-12-29_fit_direction.md).
They do not show how much of each change comes from strips whose
retained points are all near a single hand trace.

1. Require both prior studies to reproduce byte for byte. Preserve
   the three jobs, source order, families, retained coordinates, AFV
   round trips, spacing, point caps, seed 42, both artificial frames,
   no links, no crossings and zero distance loss. Keep jobs 2 and 0
   for selective trimming. No retuning, timing or new inference.
2. Classify strips separately within each arm using the original cube
   offsets and annotation. Distinguish one trace supporting every point,
   all points supported only by pooling traces, and at least one missed
   point. Check all counts. Do not match strips across arms by position.
3. Center shifted radius and its shear derivative within each strip.
   Use the original 0.4 voxel hinge and divide each contribution by
   all retained points in that job and arm. Check the total radius
   loss and derivative against the pinned CPU fitter and the weighted
   contributions against separate runs on the unaltered strips of each
   nonempty class. Require absolute errors below 0.001. Stop on failure.
4. At spacing 40 then 16 and radius four report the contribution of
   each class to the full and selective changes from no trim. Use
   equal job weights, including zero change for a skipped job. Predict
   that in both frames the single-trace component of radius loss falls
   by more than 0.001 under full trim and rises by more than 0.001
   under selective trim. Predict the other two components combined
   change by at most 0.001 in absolute value for both schedules and
   frames. Report derivative changes and all job results.
5. Repeat descriptively for radius two and both earlier spacing controls
   (0 then 16 and 0 then 0). Keep nulls and failed predictions private
   for owner review. A contribution can change through membership,
   point counts or residuals. This cannot establish path identity,
   continuous trace support or independent surface accuracy.
