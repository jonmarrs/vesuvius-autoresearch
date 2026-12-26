# Choosing the next unseen tiles after an input retry

December 26, 2026 Pacific. Register before scoring additional tiles.
Earlier fixed-area and recovery results on these same regions are
known. This is a retrospective study of a new decision on saved maps.

Suppose someone already inspected the first four of sixteen equal
tiles in each region and has time for two more. Should they follow
the replacement map or continue down the original list? Matching a
target ink count requires labels at decision time. This rule uses
only frozen rankings and a record of tiles already seen.

1. Reproduce the saved rankings and previous checks. Stop on any
   mismatch. Use the eight original disjoint regions, equal weights
   on both checkpoints, and native labels on the original common
   support. Keep the original tie order. Freeze selections before
   scoring them.
2. Continue with ranks five and six or take the first two unseen
   tiles of the retry ranking. Exclude the same original four from
   both. Record how many of the retry's first two would repeat work.
3. For each of the full rebuild comparisons against the published
   and rebuilt prefixes, predict less documented ink with the retry,
   pooled over the added area. Separately test for strict losses in
   at least five regions and for a negative pooled upper bound under
   every binary fill of missing labels. Ties fail strict tests.
   Count each pixel once per strategy and cancel shared unknowns.
4. Keep the matched prefix and native fallback controls. Repeat with
   one and four additional tiles, each checkpoint alone, both 2:1
   mixtures, coarse labels, and candidate ranks rolled by half a
   grid vertically or horizontally before excluding seen tiles.
   Also reverse the recorded tied pair at equal weights. Report
   every outcome, including nulls and reversals.

Keep measurements and filing suggestions private for owner review.
Area is a proxy for effort. The depth guard does not choose the
replacement map. This comparison cannot establish reader performance.
