# Does a false positive limit transfer after a depth rebuild?

December 27, 2026 Pacific. Secondary analysis for Villa #2933.
The [ink F1 comparison](2026-12-26_ink_threshold_transfer.md) is
known. Calling every cell ink can score well on that measure. Test
whether the rebuilt predictions identify ink while sparing bare
papyrus on an excluded region.

1. Reproduce the saved F1 record exactly, including checks for input
   identity, refusals, labels, sidecars and previous scores. Stop on
   mismatch or missing classes. Use all eight regions and both
   checkpoints. Preserve published input P, matched prefix F and
   complete rebuild C under the parent reader. Leave refusals unscored.
2. For each checkpoint and input, pool known bare cells in the other
   seven regions. Use the lowest integer cutoff from 0 through 256
   that calls at most 10% of these cells ink. Include scores equal to
   the cutoff and keep ties together. Check against a direct count.
   The limit is illustrative. It does not constrain the excluded region.
3. On that region record confusion counts, ink recall, false positive
   rate and their difference (Youden's J). Compare C with P, F with P
   and C with F at their respective cutoffs. Also apply the earlier
   cutoff to the later input to separate input and cutoff effects.
   Retain the F1 cutoffs and half-width and half-height shifts as
   controls. Shift only the test scores and leave training unchanged.
4. Average rates across the two checkpoints within each region before
   counting signs or taking medians. Predict that C at its own cutoff
   meets the 10% limit in at least six regions, that its median J is
   at least 0.05 and that its J exceeds P at P's own cutoff in at
   least six regions. Report ties, opposite checkpoint signs and all
   null or adverse results. Repeat descriptively at 5% and 20%.

Keep results private for owner review. This reuses one volume and
overlapping training folds. No new inference, deployment threshold,
independent validation or reading claim follows.
