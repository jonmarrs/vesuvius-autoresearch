# Does the seam gain need repeated whole-box support?

December 31, 2026 Pacific. Secondary CPU comparison for closed Villa
#2711 at 57653240. The [earlier majority](2026-12-31_trace_majority.md)
is known. Each missing pair of local planes used the same whole-box
pair. The complete-edge subset drops even well-resolved parts of an
edge if one placement fails elsewhere. Keep those parts here.

1. Reproduce the earlier private majority replay and its controls.
   Hold fixed the three jobs, reference assignments, grid splits,
   eight placements, paired missingness, masks, schedules, thresholds
   and scoring settings. Stop on mismatch. No new fits or timings
   beyond control reproduction, inference or changes to the ranking.
2. Count how much length has at least two missing placements. Compare
   the original fallback with allowing at most one whole-box vote per
   point and with counting only resolved local votes. Always require
   five of the original eight for a majority. Missing votes do not
   reduce the threshold. Pool lengths across jobs.
3. Bound the change when missing votes are unknown. For a lower bound,
   credit every absent vote before and none after. Reverse for the
   upper bound. Tie unknown votes across arms for the unchanged job 0
   and skipped job 1 in the timed schedule. Report gains, losses and
   net changes. These pointwise extremes can exceed what any coherent
   plane could achieve. Check ordering, reproduce original transitions
   and compare with independent SVD midpoint tests to 1e-6 voxel.
4. Primary comparison uses all seam edges at four voxels and maximum
   sine 0.25. Predict a positive full-trim net even without whole-box
   votes, but a lower bound at or below zero. Predict the timed net
   remains below the full net without fallback. Use 1e-6 for zero.
   Repeat for all eight thresholds, both schedules, whole boxes,
   the complete local subset, all five joint settings and three
   distance controls. Keep all nulls and reversals.

Keep results and wording private for owner review. The submitted entry
stays unchanged. Local plane support does not establish physical sheet
identity, independent surface accuracy or a reading gain.
