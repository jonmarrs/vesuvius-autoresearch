# Does restoring depth lower ink prediction error on labeled cells?

The [rank comparison](2026-12-26_ink_rank_pairs.md) reused regions with
mixed AUC changes. A map can lower squared error just by moving its mean
toward the labeled ink fraction. Test this separately from changes in
spatial agreement. This is a follow-up on the same data.

1. Verify the frozen inputs, masks, loader decisions, prediction hashes,
   sidecars and previous AUC scores. Stop on mismatch or a missing class.
   Retain all eight regions and both checkpoints. Compare saved parent
   maps for published level 2 (P), matched prefix rebuild (F) and full
   rebuild (C). A refusal has no map. No inference, tuning or refitting.
2. On the original known cells score each byte divided by 255 against
   binary ink using mean squared error. For each checkpoint report
   after minus before for C−P, F−P and C−F. Split the change into
   squared mean residual and residual variance. Split the latter into
   prediction variance and minus twice prediction–label covariance.
   Use population moments. Verify against direct errors and the
   [paired bounds](2026-12-26_ink_loss_bounds.md) including unknowns.
3. Take equal checkpoint means within each region before any sign,
   magnitude or median comparison. Predict lower C than P error in at
   least six regions, a larger absolute change for C−P than F−P in at
   least six and a larger absolute contribution from squared mean
   residual than residual variance for C−P in at least five. Ties fail.
4. Repeat all contrasts after rolling both maps half a width or half
   a height against fixed labels. Report regional and checkpoint values,
   medians, disagreements, ties and failed predictions. Record which
   whole-region bounds exclude zero. Keep measurements and proposed
   filing text private for owner review.

These diagnostics describe saved scores on one volume. They cannot
establish calibration, transfer to new regions or reading quality.
