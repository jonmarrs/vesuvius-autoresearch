# How many false ink calls could a one-cell move explain?

December 29, 2026 Pacific, base df9ff689. Secondary CPU analysis for
Villa #2933. The [earlier comparison](2026-12-29_ink_cutoff_changes.md)
found more false positives and fewer exact ink hits on the full rebuild.
A global [offset](2026-12-27_ink_registration.md) moves exact hits too.
Here give each false positive a chance to move independently.

1. Replay the prior comparison and controls byte for byte. Freeze its
   eight regions, known cells, checkpoints 42 and 43, P (published),
   F (matched prefix) and C (full rebuild). Keep the pooled joint rule
   and the held-out cutoff pairs for each input. Check exact hits,
   false positives and class counts against the earlier endpoints.
   Stop on mismatch. No new tuning, inference or scoring refusals.
2. Within each region lock exact hits. Link each known false positive
   to every missed known ink cell sharing an edge. No wrapping or
   crossing region boundaries. Count false positives with a neighbor,
   then the maximum number of disjoint pairs. Check independently by
   integer maximum flow. Report both counts, exact hits plus matches,
   and remaining false positives and misses for every region and sum.
3. Primary comparison uses aligned maps and the 10% calibration cap.
   Predict C still has at least 2,000 more remaining false positives
   than P in total, that P still has more hits including matches, and
   that on C at least 10% of false positives with a neighbor cannot be
   paired simultaneously. Leave a ratio with no denominator undefined.
4. Record F and both half-map shifts with the frozen aligned cutoffs
   and repeat at 5% and 20% descriptively. Keep results, nulls and
   filing text private for owner review.

This is an optimistic bound for edge moves with fixed exact hits.
A match does not identify a real label error. These regions come
from one volume and do not measure production incidence or legibility.
