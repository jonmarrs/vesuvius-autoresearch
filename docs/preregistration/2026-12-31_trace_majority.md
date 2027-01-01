# Does seam trimming move hand traces across a coverage majority?

December 31, 2026 Pacific. Secondary CPU comparison for closed Villa
#2711, base 71252edc. The [persistence study](2026-12-30_trace_coverage_persistence.md)
measured how many placements changed. Its results are known. A gain
on one grid can still move a location from four covered grids to five.

1. Reproduce the prior controls through persistence, including the
   timed schedule. Stop on a mismatch. Keep the original three jobs,
   eight grid origins, trace assignments, masks, paired fallback,
   local planes and settings. No new inference, timing or ranking.
2. On every common straight piece, measure length by the number of
   placements covering it before and after trimming. Verify against
   the independent SVD planes and midpoint classifications between
   distance crossings. Recover the earlier gain and loss distribution
   and total length within 1e-6 voxel.
3. Primary comparison uses full trim versus no trim on seams with
   paired fallback, four voxels and maximum sine 0.25. Count length
   moving from fewer than five covered placements to five or more
   and the reverse. Predict some length in each direction and a net
   gain. Predict the timed shortcut retains less than half the gross
   gain. Report its losses and net change too. Use 1e-6 voxel for zero.
   Leave shares with zero denominators undefined.
4. Report all thresholds one through eight, both schedules, seams and
   whole boxes, all edges and the fixed local subset, all five joint
   settings and three distance controls. Retain ties, nulls and sign
   reversals. Pool lengths across jobs. The eight placements repeat
   the same traces and cannot be treated as independent samples.

Keep results and suggested follow-up wording private for owner review.
This measures local plane support. Independent surface quality remains
open. Leave the submitted December entry unchanged.
