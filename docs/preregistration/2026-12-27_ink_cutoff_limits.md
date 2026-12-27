# Could any cutoff meet both ink targets after a depth rebuild?

December 27, 2026 Pacific. Secondary study for Villa #2933. The
[held-out false positive results](2026-12-27_ink_false_positives.md)
are known. A transferred cutoff can fail even when another cutoff
would work. Test the limit of changing the cutoff alone.

1. Reproduce the full prior record before scoring. Stop on mismatch
   or a missing class. Keep all eight regions, both checkpoints,
   known cells, parent reader, published input P, matched prefix F
   and complete rebuild C. Keep refusals unscored.
2. Use an illustrative target of at least 20% ink recall at no more
   than 10% false positives among known bare cells. This asks for
   at least twice the recovery of a random 10% selection in expectation.
   For each region, checkpoint and input, use its own labels to find
   the lowest cutoff meeting the false positive limit and the highest
   meeting the recall target. Include scores equal to the cutoff.
   Check both endpoints by direct counts at all integers 0 through
   256. Record the maximum attainable recall under the limit.
3. Count regions meeting both targets **at each checkpoint**. Compare
   three rules separately. First use the prior held-out cutoffs.
   Then allow a separate cutoff per checkpoint and region with full
   label access. Finally find the largest count achievable with one
   cutoff per checkpoint shared across regions, searching all pairs.
   Record ties for the maximum. Only the first rule is held out.
4. Predict that C can meet both targets locally in at least four
   regions, that it gains at least two regions over its held-out
   rule and that requiring shared cutoffs costs at least one of
   those locally feasible regions. Compare local feasibility for
   C versus P, F versus P and C versus F on the same regions.
   Report gains, losses, ties and checkpoint disagreements.
5. Keep both half-map spatial shifts against fixed labels. Recompute
   ceilings on each shift but retain the unshifted held-out cutoffs.
   Repeat descriptively at 5% and 20% false positive limits with
   recall targets of 10% and 40% respectively. Keep every result,
   including failures and ties, private for owner review.

These are upper bounds for inclusive byte cutoffs on reused scores
from one volume. No new inference or operational threshold follows.
