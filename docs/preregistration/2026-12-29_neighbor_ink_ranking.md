# Does a depth rebuild change ranking across neighboring ink labels?

December 28, 2026 Pacific (December 29 UTC), base e58240d9.
Secondary analysis for Villa #2933. The [regional AUC results](2026-12-29_regional_ink_auc.md)
are known. A within-region pair can span the width of a crop. Check
whether a change also reaches immediately adjacent ink and bare cells.

1. Reproduce the regional counts byte for byte, including the prior
   map, label, layer, alignment and refusal checks. Stop on mismatch.
   Reuse the same known cells in eight disjoint regions and the same
   parent predictions for both checkpoints. Leave all refusals
   unscored. No inference, new labels, offsets or threshold selection.
2. In each region compare each known ink cell with every known bare
   cell at Manhattan distance one on the coarse grid. Require both
   endpoints in bounds. Include both axes and either orientation,
   credit ties by half and count each pair once. Report wins, ties,
   losses and pair-weighted credit. With no eligible pairs report
   undefined credit. Check counts independently by enumerating
   neighboring coordinates and reconcile the full within-region
   totals with the near pairs and their complement.
3. Primary comparison is aligned full-depth rebuild C minus published
   P, pooling pairs within the eight regions. Take changes separately
   for checkpoints 42 and 43 and average them equally. Predict an
   absolute mean change below 0.01 and a less negative change than
   the earlier all-distances within-region result. Report both tests
   even if null or reversed. No decision without eligible pairs.
4. Repeat descriptively at cumulative distances two and four. Keep
   aligned prefix F minus P and C minus F, both half-map rolls with
   fixed labels and all three contrasts. Report per-region counts
   and leave out each region in turn for aligned C minus P. Preserve
   ties, undefined results and failures privately for owner review.

Pairs share endpoints, checkpoints share data and training overlap is
unknown. These comparisons cannot show production incidence, establish
label alignment or demonstrate improved reading.
