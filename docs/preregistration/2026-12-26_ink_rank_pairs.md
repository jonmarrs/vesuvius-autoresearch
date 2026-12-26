# How many ink rankings change when a refused level is rebuilt?

The earlier net AUC changes are known. Gains and losses on distinct
ink–bare pairs can cancel even within one checkpoint. Use the saved
parent predictions from the flat depth study. Never score a refusal.

1. Verify the pinned inputs, label masks, maps, layer and loader
   controls and reproduce the earlier AUC values. Keep all eight
   regions and both checkpoints. Stop on mismatch.
2. Compare the complete rebuild with the published level on every
   pair of known ink and known bare cells within each region. Credit
   an ink win as one, a tie as half and a loss as zero. Accumulate
   positive and negative movements separately. Report their sum
   (gross change), difference (net AUC change), strict reversals and
   moves involving ties, all divided by the number of pairs.
3. Predict median gross change of at least 0.25 and at least 0.10
   each way in six or more regions. For the latter take the smaller
   direction **within each checkpoint** before averaging checkpoints.
   Predict median gross change at least 0.15 above the prefix-only
   rebuild versus published. Compare within region before taking
   medians. Use equal checkpoint and region weights throughout.
4. Repeat for complete versus prefix and both half-map shifts of
   the two maps together against fixed labels. Report each checkpoint,
   ties, nulls and reversals. Verify counts independently. Leave
   missing-class scores undefined and withhold any summary that
   needs one. No new inference or threshold selection.

This measures changes to pair ordering on reused labels. Pairs
share pixels and do not constitute independent observations. Keep
the measurements and suggested filing language private for review.
