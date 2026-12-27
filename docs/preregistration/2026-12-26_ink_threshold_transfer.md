# Does an ink threshold transfer after a depth rebuild?

December 26, 2026 Pacific. Secondary analysis for Villa #2933. The
[ranking](2026-12-26_ink_rank_pairs.md) and [squared error](2026-12-26_ink_brier_components.md)
results are known. A reader turning a TIFF into a binary mask may
keep a cutoff selected before rebuilding. Test the effect of that
choice on the saved level 2 maps. No new training or inference.

1. Reproduce the earlier mask, input, refusal, sidecar, AUC and loss
   checks. Stop on mismatch or missing classes. Use all eight regions,
   both checkpoints and the original known cells. P is the published
   input under the parent reader. F rebuilds the same prefix. C is the
   complete rebuild. Refusals produce no mask and receive no score.
2. For each checkpoint and input separately, leave one region out.
   Pool known cells of the other seven. Select the highest integer
   threshold from 0 through 255 maximizing pooled ink F1, with scores
   at or above threshold called ink. Check the selection against a
   direct sweep. Never select on the excluded region.
3. On the excluded region compare C with its own cutoff against C
   with P's cutoff. Also compare C against P at P's cutoff. Repeat
   both comparisons for F against P and C against F. Save thresholds,
   confusion counts, F1, gains, ties, losses and checkpoint disagreement.
   Report the share of known decisions changed by replacing the cutoff.
4. Average the two checkpoint results within each region before
   taking signs or medians. Predict that replacing P's cutoff on C
   changes at least 5% of calls at the regional median and improves
   F1 in at least six regions. Predict C with its own cutoff beats
   calling every known cell ink in at least six regions. Ties fail.
5. Report the fixed byte cutoff 128 for each input. As spatial
   controls roll each excluded map half a width or height against
   fixed labels, keeping the unshifted training thresholds. Retain
   null and adverse results. Keep scores and filing suggestions private.

The same volume and regions have been studied before. This checks
a decision rule on reused data. It cannot establish independent
accuracy, legibility or a deployment threshold.
