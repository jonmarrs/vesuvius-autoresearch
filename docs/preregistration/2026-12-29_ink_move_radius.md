# How far would a false ink call need to move?

December 29 Pacific. Secondary analysis for Villa #2933 at ed97e86e.
The [one-cell study](2026-12-29_adjacent_ink_misses.md) has run.
The [previous adjacent ranking analysis](2026-12-29_neighbor_ink_ranking.md)
also limits what that check can tell us. Even pairing every eligible
edge could not change either primary ordering. Preserve those results
and check the two larger distances from the ranking analysis separately.

1. Verify the one-cell rows and the earlier ranking packet. Keep the
   exact same calls and controls. For Manhattan radii 1, 2 and 4 on
   the level-2 grid, verify the number of known ink–bare pairs in each
   region against the earlier counts. Count only endpoints. Intermediate
   cells need not be labeled. The larger distances allow moves across
   gaps, so these are permissive bounds.
2. Keep exact hits fixed and count false calls within each radius of
   missed ink and maximum disjoint matches per region. Check a sparse
   matching against a separately built unit-capacity flow. Reproduce
   the first study at radius one. Require nondecreasing pair counts.
   Stop on mismatch.
3. Primary comparison uses aligned pooled joint calls at the 10% cap.
   Give only the full rebuild credit for moves up to four cells.
   Predict it still falls short of the published input's exact hits
   and retains more false positives than that input without moves.
   Predict at least 10% of its false positives have a miss in range.
   Report all three inputs, regions, totals, shifts and caps as before.
   Record nulls and misses privately. Do not select a best radius.

The asymmetric comparison favors the rebuild. A moved call does not
establish an actual displacement, a better reading or production incidence.
