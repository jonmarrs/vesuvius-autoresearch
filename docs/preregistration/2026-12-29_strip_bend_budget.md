# Can the same number of fitter points preserve more bends?

December 28, 2026 Pacific (December 29 UTC), base c9f0db49.
Secondary geometry check for Villa #2711. The [chord comparison](2026-12-29_strip_chords.md)
is known. Turning off thinning can change both the number of points
and the ends of the strip. Test placement alone before proposing a refit.

1. Reproduce the pinned point and chord records byte for byte. Keep
   the same AFV round trips, families, origins and 49 strips per arm.
   Recover the source indices for each spacing by replaying both
   thinning passes. Require exact agreement with the retained points.
   Pair only within the same source line, box, spacing and trim arm.
2. Keep the original first and last retained indices and count on each
   line. Record any omitted tail. Within this span, start with the two
   ends. Repeatedly add the source vertex farthest from its enclosing
   straight segment by squared Euclidean distance in float64. Treat
   coincident ends as a point. Break exact ties by longest index span,
   then nearest its index midpoint, then earliest index. Also compare
   evenly spaced indices rounded down over that same span and count.
   Use no labels for either selection. Neither enforces minimum spacing.
3. Check both alternatives against the original using the same whole
   cube, inclusive radii, single-ID point and chord tests, bisection
   depth and independent bounds. Stop on any control mismatch or
   contradiction. Require identity at 0 then 0. Count point candidates,
   continuous support, losses along chords, unresolved cases and misses.
   For each alternative record paired gains, losses, both and neither,
   keeping unresolved pairs separate. Report by box and pooled for no
   trim, full trim and the frozen schedule trimming boxes 0 and 2.
4. At 40 then 16 and radius four predict a net gain of at least four
   supported strips over untrimmed baseline with bend selection, a
   positive net gain under full trim, and equal bend totals for ranked
   and full trim. Withhold decisions sensitive to unresolved cases.
   Even spacing, radius two and 0 then 16 are descriptive controls.
   Retain nulls, ties and reversals privately for owner review.

One annotated cube cannot establish generalization. No new inference,
fit or change to production sampling. Chord support alone cannot show
fiber identity, fitter cost or surface accuracy.
