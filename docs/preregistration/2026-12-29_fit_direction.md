# Does the direction of thinning change the response to skipping a trim?

December 29, 2026 Pacific. Secondary CPU check for Villa #2711 on
c5804b84. The [three-job response](2026-12-27_trim_fit.md) and
[traversal counts](2026-12-29_strip_traversal.md) are known. A change
in which points survive need not change the direction of a loss contrast.

1. Reproduce the earlier response packet byte for byte, including its
   AFV, source, geometry, score ranking, loss and repeat controls.
   Freeze the timed selection of jobs 2 and 0. No rescoring to choose
   a different schedule. No new inference, surface fitting or timing.
2. Reverse the vertices of every dense line within a job before either
   spacing pass. Always apply the same direction to its trimmed and
   untrimmed arms. Preserve line order and family. Verify AFV round trips,
   retained indices against the traversal diagnostic and point counts
   against the earlier study. Stop on a missing strip or control failure.
3. Use the previous unlinked CPU radius loss and shear derivative on
   both artificial frames. Keep all points by raising the cap as needed.
   Require repeats within 0.0001 and agreement with independent NumPy
   radius calculations within 0.001. Reversing just the retained samples
   must preserve both scalars within 0.001. Require the same at zero
   spacing for dense reversal. Keep seed 42, no distance term and the
   previous crossing checks.
4. Across all eight job direction assignments report mean changes from
   no trim for full and selective trimming and the mean absolute gap.
   Give every job equal weight. Verify component bounds independently
   by enumeration. Report the original assignment, reversing all jobs
   and every mixed case. Never vary direction separately by trim arm.
5. At spacing 40 then 16 predict that reversing all jobs removes the
   original pattern (full radius change below −0.001 and selective above
   +0.001) in at least one frame. Predict that in each frame at least
   one assignment gives both changes the same sign with both magnitudes
   above 0.001. Report the opposite reversal, small values, derivatives,
   spacing 0 then 16 and 0 then 0 descriptively.

Keep the measurements and missed predictions private for owner review.
The eight assignments are sensitivity checks on the same three small
jobs. They establish neither production reversals nor surface accuracy.
