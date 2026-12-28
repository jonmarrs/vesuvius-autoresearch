# How much area recovers the original ink locations?

December 25, 2026 Pacific · Villa #2933 · Secondary analysis

[Matching the count](2026-12-25_ink_extra_area.md) allows ink elsewhere
to replace every marked pixel in the baseline selection. For example,
two equally inked tiles can tie on count while sharing no ink locations.

Freeze the same rankings and starting budgets. For each region, extend
the candidate's prefix until it includes at least 90% of the ink inside
the baseline selection. This descriptive threshold allows a small tail
of missed pixels. Repeat at 100% to measure sensitivity to that tail.
Count extra tiles above the starting budget. A target with zero ink
requires no extra area. Also record failures to reach 90% at the earlier
observed count match. Use the same physical label grid within each pair.

Keep all regions, both label grids, checkpoint and weighting controls,
spatial shifts, matched prefix and native fallback. Preserve loader
refusals as separate outcomes. Use known ink for the observed result
and bound the stopping rank over all binary fills of missing labels.
Check against exhaustive small examples and direct pixel counts.
Retain ties, nulls and reversals. Results and numerical predictions
for saved maps stay private for owner review.

This tests whether an alternative ranking revisits the same locations.
It cannot establish which locations are better for reading or predict
actual inspection time. The proposed depth check makes no replacement
choice.
