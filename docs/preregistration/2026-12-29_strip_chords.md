# Do the gaps between retained fiber points stay near one trace?

December 28, 2026 Pacific (December 29 UTC), base 8129ed6d.
Secondary geometry check for Villa #2711. The [point results](2026-12-27_strip_support.md)
are known. Straight chords between retained points are a diagnostic
of what the sparse samples leave open. The unlinked fit does not
assert this interpolation or supply an independent surface.

1. Reproduce the point record byte for byte with its pinned code,
   skeleton, source checks and AFV round trip. Keep the same origins,
   families, 49 strips per arm, full annotation cube and unlinked
   local frame. Stop on mismatch. No inference or new fitting.
2. For each ID supporting every retained point, test each straight
   chord against that ID's finite edges at the same inclusive radius.
   Two ends within radius of one edge certify the intervening segment
   by convexity. Otherwise bisect and test both halves. Any point
   outside every edge of that ID rules it out. After 12 bisections
   per branch keep undecided cases separate. Never pool different IDs.
3. Check candidate IDs independently by dense sampling and point to
   segment projection. A miss rules out coverage. The largest sampled
   distance plus half the largest step bounds the maximum from above.
   Record inconclusive bounds. Stop on contradictory decisions.
4. Count strips supported throughout by at least one ID, strips losing
   all point support candidates, unresolved strips and strips without
   a point candidate. Keep per-box and pooled counts, unchanged strips
   and both unmatched multisets. Require the point totals to match.
   Compare no trim, full trim and the frozen schedule trimming only
   boxes 0 and 2. Do not match different strips by position.
5. At spacing 40 then 16 and radius four, predict at least one loss
   from the point count in the untrimmed arm, equal fully supported
   counts for full trim and no trim, and agreement of the ranked count
   with full trim. Withhold a verdict if unresolved cases could change
   it. Repeat descriptively at radius two and spacings 0 then 16 and
   0 then 0. Keep failures, ties and nulls private for owner review.

The jobs reuse one cube. Geometric proximity cannot establish fiber
identity, a connected annotation, traversal order or surface accuracy.
