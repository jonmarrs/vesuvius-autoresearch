# Do the half-map controls represent other ink displacements?

December 30, 2026 Pacific, base a4909f47. Secondary analysis for
Villa #2933. The [regional cap study](2026-12-30_ink_regional_cap.md)
already scored alignment and two half-map shifts. Test whether their
results extend to the remaining displacements.

1. Verify and reproduce that packet (SHA-256
   `f13be7ae63ee32c8cbfaf65eb9c44f3b1b07e9bc258e7fb8e6d0620df29a74fa`)
   and earlier controls. Preserve eight disjoint level-2 regions,
   checkpoints 42 and 43, published P, matched prefix F and full
   rebuild C. Reuse saved inference, exclude refusals and freeze
   all aligned leave-one-region-out cutoffs. No new model runs.
2. Roll the full binary decisions within each 128 by 128 map by
   every integer displacement, wrapping both axes. Apply one common
   shift across the eight maps. Keep the label and known masks fixed.
   Count ink hits and bare false positives at each shift. Verify all
   counts independently by bit intersections and reproduce the three
   earlier placements exactly. Stop on any mismatch or missing class.
3. Primary comparison is C with joint cutoffs and a separate 10%
   calibration cap in each region. Count regions with at least 20%
   recall and at most 10% false positives. Predict fewer than 10% of
   the 16,381 previously unscored shifts match or exceed the horizontal
   half-shift's pass count. Predict aligned pooled recall minus pooled
   false positive rate exceeds that of at least 90% of these shifts.
   Keep ties separate and use integer comparisons.
4. Report the full pass-count distribution, per-region passes and
   zero-call counts on known cells, and pooled margin ranks. Repeat
   for P and F, the pooled and regional objectives, single-map fits,
   and 5% and 20% caps with recall floors twice the cap. Preserve all
   nulls and reversals. Keep results and filing text private.
5. This is a localization control on one volume. Shifts overlap,
   wrap across artificial boundaries and are not independent trials.
   Do not select an alignment from them or infer a significance level.
