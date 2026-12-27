# Does the native ink retry localize ink within a coarse cell?

December 26, 2026 Pacific. The [earlier loss study](2026-12-26_ink_brier_components.md)
and [patch boundary results](2026-12-26_ink_transitions.md) are known.
Scoring a cell average discards any variation within its footprint.
Measure what that variation contributes on the same eight regions and
two checkpoints. Use saved outputs only.

1. Replay the pinned label and loader checks, prediction hashes,
   layer choices, refusals and guard parity. Stop on mismatch. Use
   native v2 ink labels on aligned 4×4 cells with all 16 pixels
   supervised, in validation and supported by the original CT checks.
   Retain mixed cells even with only one ink pixel. Report all, mixed
   (1–15 ink pixels) and uniform (0 or 16) separately. A missing
   stratum gives no score. Withhold summaries requiring missing data.
2. Compare native level 0 with the full-depth level 2 rebuild repeated
   across each footprint. Both use the same 17 central planes. Score
   squared error against each binary pixel label after dividing the
   bytes by 255. Split the native minus rebuild change at the unrounded
   native mean repeated within each cell. The first term changes the
   mean prediction. The second restores the original detail. Check
   their sum against direct pixel errors. No interpolation or refitting.
3. Primary comparison uses default native overlap and Hann blending.
   Predict that restoring detail lowers error on mixed cells in at
   least six regions and that the original beats a 180-degree rotation
   within each cell in at least six. The rotation preserves each cell's
   mean and spread. Predict a nonnegative median detail contribution
   over all eligible cells. Report all tests separately. Ties do not
   count as wins.
4. Repeat with disjoint native patches and constant blending. Repeat
   both settings with the published coarse parent map as the baseline.
   Never score a guard refusal. Average pixel losses within each region
   and checkpoint, then weight checkpoints equally before counting
   signs and taking regional medians. Report support, each checkpoint,
   ties, reversals and failed predictions. Verify that uniform labels
   cannot benefit from within-cell variation.

These labels and regions are reused. This checks alignment to recorded
labels, not independent reading performance. Keep input data, results
and proposed filing language private for owner review.
