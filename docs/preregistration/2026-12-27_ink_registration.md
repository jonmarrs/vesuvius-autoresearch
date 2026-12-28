# Does a small label offset change the apparent effect of rebuilding depth?

December 27, 2026 Pacific. Secondary check for closed Villa #2933.
Earlier aligned AUCs and half-map controls are known. A [separate
study](2026-12-27_displaced_labels.md) found a displacement when
transferring labels between meshes. The published masks here are on
the native grid. There is no evidence for applying that correction
here. Test sensitivity without fitting or changing the alignment.

1. Reproduce the [previous analysis](2026-12-27_ink_cutoff_limits.md)
   including the original aligned and half-map scores, hashes, sidecars
   and refusals. Stop on mismatch. Use the same eight regions, two
   checkpoints, parent predictions P (published), F (rebuilt prefix)
   and C (complete rebuild). Never score a refusal.
2. Hold labels fixed. Compare scores at row and column offsets from
   −2 through +2 level-2 cells, independently, including zero. This
   spans eight native pixels each way. No wrap, interpolation or
   selection of a preferred offset. Retain only originally known labels
   whose entire 5 by 5 neighborhood is inside the map and has full CT,
   supervision and validation coverage. Require both classes in every
   region. Report retained and original class counts. Separate the
   effect of restricting the mask at zero from the effect of moving.
3. Compute ROC AUC with half credit for ties. Check each paired change
   by independently ranking both score vectors. For C minus P, F minus
   P and C minus F average changes over checkpoints within each region,
   then take the median over regions at each common offset. Report both
   checkpoint medians, wins, ties and losses and each region's range.
   Keep the same offset for both arms and checkpoints.
4. Predict no common offset gives C minus P a median gain of at least
   0.03, positive medians at both checkpoints and at least six wins
   together. Expect at least six regions to keep the same strict sign
   across all offsets and at least one to have both signs. Keep every
   result, including nulls and failed predictions, private for owner
   review.

Offsets are correlated diagnostics on one volume. This cannot locate
a true displacement, establish accuracy elsewhere or recommend a retry.
