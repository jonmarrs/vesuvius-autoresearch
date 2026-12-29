# How much hand-traced length stays near the points used by the fitter?

December 29, 2026 Pacific. Secondary CPU comparison for Villa #2711
at d421c234. The [strip support counts](2026-12-27_strip_support.md)
are known. Even identical counts could represent different stretches
of the same trace. No new inference, timing or surface fit.

1. Require the earlier strip support replay to match byte for byte.
   Keep its three boxes, AFV round trips, H/V tags, source direction,
   cube coordinates, pinned generator, fitter and full annotation.
   Restore each box origin before pooling. Keep the timed choice of
   jobs 2 and 0 fixed. Do not match strips by their order.
2. On each finite hand-traced edge measure Euclidean length within
   radius four of any retained point. Merge overlaps within an arm
   before counting. Pool boxes by union. Count each annotated edge
   separately, regardless of family. Do not connect retained points.
   Include the full edge even at box boundaries. This measures nearby
   length, with no attribution to a specific fiber or claim of identity.
3. At spacing 40 then 16 compare full and selective trimming separately
   with no trim. Also compare selective with full. Report common, lost
   and gained lengths, net change and all box results. Predict full
   trimming both gains and loses more than one voxel of trace length
   and has a positive net change above one voxel. Predict selective
   differs from full by over one voxel of lost plus gained length.
4. Repeat descriptively at radius two and at spacings 0 then 16 and
   0 then 0 for both radii. Check invariance to repeated samples,
   swapped arms and reversed edges. Verify all totals within 0.0001
   voxel by a separate interval calculation. Stop on control failure.
   Keep nulls and missed predictions in the private owner packet.

This is one annotated cube. Different spacings change the number of
points. Do not use the results to select a schedule or to infer surface
accuracy or the cost of the eight larger jobs.
