# Can a single hand trace support the points that reach the fitter?

December 27, 2026 Pacific. Secondary test of Villa #2711 after the
[selective trim replay](2026-12-27_trim_fit.md). We know the default
strip counts, changes in the radius objective and earlier point proximity
and switch scores on the dense paths. None measures whether one manual
fiber is close to all retained training points.

1. Reproduce the pinned AFV round trip and unlinked strip counts for
   all three Scroll 3 pilot boxes. Verify source, path and skeleton
   hashes, box origins, family tags, float32 coordinates and the saved
   strip multiset comparisons. Use all 49 strips per arm. Stop on
   disagreement. Compare no trim, full trim and the timed selection
   (trim boxes 0 and 2, skip 1). Do not rerank.
2. Translate local fitter ZYX by each box's ZYX origin in the annotated
   cube. For every retained point, find all annotated fiber IDs with
   a hand-traced edge within four voxels, inclusive. Use Euclidean
   distance to the finite segment, counting a zero-length edge as a
   point. Check against an independent distance calculation. Use the
   whole cube, without extrapolating edges or connecting training points.
3. Count strips with a missed point, strips covered only by pooling
   traces, strips covered by exactly one ID and strips covered by
   multiple IDs individually. Also report total and covered points.
   Score each box and pool strip counts. Do not match paths across
   arms by row number. Verify unchanged strips have identical results
   and report the two different multisets separately.
4. Primary spacing is 40 then 16 voxels. Predict at least one strip
   needs pooled traces at four voxels in the untrimmed arm and that
   full trim adds at least one strip covered by one or more individual
   IDs over no trim. Predict the ranked schedule matches the full
   count. Repeat descriptively at two voxels and at spacings 0 then
   16 and 0 then 0. Keep ties, losses and failed predictions.

The same jobs are reused. Proximity at sparse points cannot establish
fiber identity, support between points or surface accuracy. Keep
measurements private for owner review.
