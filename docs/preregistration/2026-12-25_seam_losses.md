# What did it cost to reduce lost crossings?

December 25, 2026 · Villa #2711 · Secondary analysis for owner review

The [cost table](../../reports/afv_generator_seam_cost.md) at 2129a88b
prices a net gain in whole crossings. A broken crossing can become whole
even when pooled coverage was already at least 80%. The registered
[addendum 10 verdict](2026-11-27_afv_generator_seam_repair.md) separately
limits lost crossings, where even pooled coverage falls below 80%.

The published net reductions in lost windows are already known (17, 7
and 1 in table order). Check whether those gains depend on one cube.
Expect both 512³ groups to retain a reduction after every single omission,
given earlier revisions' results. With only one net loss avoided in the
256³ group, at least one omission must leave no reduction. Keep all ties,
regressions and failed predictions.

## Fixed comparison

Use the frozen record, SHA-256, main and line arms, baseline checks and
three groups of the [matched cost study](2026-12-25_seam_cost.md).
For each cube require nonnegative integer counts of whole, broken and
lost windows with the same sum across main, the addendum 9 gate and
the reviewed line. Stop on inconsistency. The zone lacks these windows.
In scratch copies check that malformed counts prevent a verdict.

For each group report the total windows, broken counts before and after,
and cubes with fewer, equal or more losses. Divide total extra cached
seconds by total main losses minus total line losses. Repeat dropping
each cube in turn, omitting both its time and its counts. Give the range
of defined ratios and the number undefined (net reduction at most zero).
These are alternative ways to describe the same time. Window totals
cannot reveal individual transitions, proofreading costs or surface
quality. No new inference, exclusions or change to the original verdict.
