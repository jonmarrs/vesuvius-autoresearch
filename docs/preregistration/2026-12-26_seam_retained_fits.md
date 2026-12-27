# How many fitted cubes must stay available between jobs?

December 26, 2026 Pacific. Secondary analysis of Villa #2711. The
[full reuse and refit estimates](2026-12-26_seam_refit.md) and
[quality tradeoffs](2026-12-26_seam_priority.md) are known. Freeze the
following policy before computing partial reuse or order effects.

Keep the same highest half by main duplicate share, breaking ties by
ascending cube ID. Start from cached fields. For every permutation of
each of the three groups, reveal only one new share at a time after
the line's initial fit. A job is certain to qualify once half the batch
ranks below it among jobs already seen. Trim it immediately if its fit
is available. Otherwise queue a single refit from cached fields. Release
jobs with half the batch above them. Keep the highest ranked available
undecided fits up to the slot limit. Keep the scores of discarded fits
but never bring them back speculatively. Slots count whole jobs held
between arrivals, excluding the active job. Run queued refits at the end.

For each limit from zero to half the group, count orders with definite
savings and further possible savings versus trimming every cube once.
Report the maximum refit count and worst order time difference with
rounding bounds. Charge every selected job its recorded line total,
plus its initial stage if refitted. Charge only the initial stage for
unselected jobs. Cancel common line totals and allow ±0.05 seconds per
remaining timer. Savings require a strictly negative difference.
Use the same accounting for the opposite rank order, reversing ties
as well to preserve the exact complement. Full retention must match
the earlier reuse calculation. Check the extremes by putting all
selected jobs first or last.

Predict two slots suffice for definite savings in every Scroll 3 order
for the high half, and zero slots suffice for fewer than half the orders.
Report the smallest limit guaranteeing savings under this model in each
group and direction. Retain failures and unresolved results. Orders are
sensitivity checks on fixed timers, not independent measurements.

Allow no credit for better paths from changing execution order. The
selection and its adverse results stay fixed. These estimates omit
ranking, storage and cleanup of skipped or discarded initial runs.
They cannot establish peak bytes, live savings or better surfaces.
