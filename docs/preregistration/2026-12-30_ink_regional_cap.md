# Does a separate false positive cap in every region transfer?

December 30, 2026 Pacific, base 3fd97a52. Secondary analysis of saved
ink predictions for Villa #2933. The [regional objective](2026-12-29_regional_ink_targets.md)
still allowed the pooled cap to hide high false positive rates within
some calibration regions. Test the constraint separately from the
objective. The earlier regional and deletion results are known.

1. Verify and reproduce the regional packet (SHA-256
   `4afc5cdfeb5f285fb77680471f13e15ab549efb6e6c00bf34bbd2aef6746040b`)
   and prior controls. Keep the eight disjoint regions, known cells,
   level 2, checkpoints 42 and 43, published P, matched prefix F and
   full rebuild C. Exclude refusals. No new model runs.
2. For each held-out region require a single pair of inclusive cutoffs
   to meet the bare-cell false positive cap in each of the other seven
   aligned regions. Maximize pooled ink hits, minimize pooled false
   positives, then prefer higher first and second cutoffs in order.
   Keep the same cutoff space including reject-all. Compare with the
   original pooled rule and retain the earlier regional objective as
   a separate control. Repeat for either single map with one cutoff zero.
3. Verify all selections by independent one-dimensional sweeps and
   confirm invariance to replacing held-out labels. Stop on mismatch
   or a missing class. Report training cap violations and hits forgone,
   all cutoffs, held-out hits, false positives, zero-call regions,
   pooled rates and region counts meeting the cap, the recall floor
   of twice the cap, and both. Keep all ties, nulls and reversals.
4. Primary comparison is aligned C with both scores at the 10% cap.
   Relative to pooled calibration predict fewer held-out regions over
   the cap, at least half as many total held-out ink hits retained,
   and no increase in regions passing both targets. Repeat at 5% and
   20% and for the two half-map shifts with aligned cutoffs frozen.
5. Calibration folds overlap on one volume. A training constraint
   cannot guarantee new-region performance. Keep results and proposed
   filing language private for owner review.
