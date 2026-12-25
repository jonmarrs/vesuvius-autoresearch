# Stability of fixed-area ink inspection for Villa #2933

December 25, 2026. The [inspection audit](../REPOSITORY_AUDIT.md#check-whether-an-ink-map-redirects-a-fixed-inspection-area)
flags ties when ranking byte predictions. Can a map without a cutoff
tie still redirect the inspection after tiny pixel changes?

Before scoring, fix the existing equal-area grid, budget, exact sums
and row-major ties. Allow independent changes of one grayscale level
in either direction at each pixel, clipped to the byte range. Count
the maximum number of current tiles that could be replaced. Expect
a one-level lead to be vulnerable and a three-level lead to hold on
uniform tiles. Check both tie orders, clipping and zero change.
Verify by enumeration on small maps.

For aligned pairs, subtract the two maxima from the observed replacement
count to get a conservative lower bound, floored at zero. Add them for
an upper bound capped at the budget. Preserve any inconclusive result.
Apply the same rule to reconstruction and checkpoint controls. A refused
group has no prediction. No new inference or label selection. This tests
sensitivity to a specified pixel change, without assuming the change
occurs in practice or inferring reading quality.
