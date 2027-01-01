# Can retuning restore common ink hits after a depth rebuild?

December 31, 2026 Pacific, base b0c44677. Secondary CPU analysis for
closed Villa #2933. The [fixed-cutoff result](2026-12-31_ink_common_cells.md)
is known. A score scale change can defeat a common cutoff even when
the same cells remain recoverable.

1. Replay the previous controls through the common-cell study before
   scoring. Keep all eight regions, known masks, predictions from
   checkpoints 42 and 43 and depth windows unchanged. Exclude refusals.
   Stop on a mismatch or missing class. No new inference or tuning on
   held-out folds.
2. For each region separately, count whether any inclusive cutoff pair
   per input can recover at least 20% of known ink on both inputs at the
   same cells while calling at most 10% of known bare cells across
   their union. Each input still requires checkpoint agreement. Search
   the full 0 through 256 grid, first with identical cutoffs, then with
   independent pairs. Also count regions where each input can meet its
   own targets before requiring common hits and pooled errors.
3. Primary comparison uses aligned published P and full rebuild C.
   Predict zero regions even after retuning. Predict at least two for
   P and the matched prefix F. Preserve F versus C, both half-map shifts
   and caps of 5% and 20% with recall twice the cap. Repeat on the two
   single-checkpoint axes, allowing either checkpoint on either input.
   Report nulls and reversals. Verify against direct calls on synthetic
   cases and an independent search on the saved maps.

This is an optimistic bound with each region's answers visible. Different
regions may need different cutoffs. Keep measurements and follow-up
wording private for owner review. Leave the filed entry unchanged.
