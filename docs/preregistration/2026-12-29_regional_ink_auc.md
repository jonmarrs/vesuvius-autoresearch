# Does pooling regions change the verdict on ink ranking?

December 28, 2026 Pacific (December 29 UTC), base d3675989. Secondary
check for Villa #2933. The [within-region ranking study](2026-12-26_ink_rank_pairs.md)
and [held-out cutoff comparison](2026-12-29_joint_ink_cutoffs.md) are known.
A pooled score also compares ink in one region with bare papyrus in
another. Such pairs can reward differences in regional score levels.

1. Reproduce the earlier cutoff limits record and its pinned input,
   label, alignment, map, AUC and refusal checks. Stop on mismatch
   or missing classes. Use the same known cells in eight disjoint
   regions, both checkpoints, parent outputs and all three inputs.
   Keep refusals unscored. No inference or threshold selection.
2. For each map split all known ink–bare pairs into same-region and
   different-region pairs. Count wins, ties and losses. Credit ties
   by half. Report both AUCs, pooled AUC and the fraction of pairs
   crossing regions. Within each group weight every pair equally.
   Also report the unweighted mean of the eight regional AUCs.
   Verify all counts by independent sorted searches and check that
   the weighted contributions add to the pooled change.
3. Primary contrast is full-depth rebuild C minus published P, aligned.
   Compute changes per checkpoint, then average the two changes equally.
   Predict that more than 80% of pairs cross regions, that the absolute
   difference between pooled and same-region changes exceeds 0.02, and
   that the two changes have opposite signs. Zero is a tie. Report the
   actual values even if these predictions fail.
4. Repeat for matched prefix F minus P and C minus F and for each
   half-map roll against fixed labels. As a sensitivity check omit
   each region in turn for aligned C minus P. Report the range and
   how often either sign changes relative to all eight. Keep the
   remaining masks fixed. These repeated scores are dependent.

This checks interpretation on one reused volume. It cannot establish
production incidence, reading quality or transfer to a new volume.
Keep measurements, nulls and any proposed filing text private for review.
