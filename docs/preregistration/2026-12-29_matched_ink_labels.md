# Does using both ink scores help when calibration labels are matched?

December 29, 2026 Pacific, base 20f6f35e. Secondary analysis for
Villa #2933. The [joint study](2026-12-29_joint_ink_cutoffs.md) used
ink and bare labels to fit a pair, but only bare labels to fit each
threshold separately. Its results are known. Separate the effect of
allowing a second score from the effect of giving a rule ink labels.

1. Reproduce the joint record byte for byte. Keep its eight disjoint
   regions, known cells, saved parent maps, checkpoints 42 then 43,
   published depth P, matched prefix F and full rebuild C. Preserve
   the input and refusal checks. Do not score refusals. Stop on any
   mismatch or missing training or test class. No new inference.
2. Hold one region out. Pool the other seven and apply the same 10%
   bare false positive limit. Maximize ink hits, then minimize bare
   errors, then maximize the first and second inclusive byte cutoffs
   in order (0 to 256). Compare the previous unrestricted pair with
   the best single checkpoint selected on those same labels. Restrict
   the latter to pairs with at least one zero, so either checkpoint can
   be ignored. Check all 513 distinct restricted choices independently.
   Require joint training hits at least as high. Check held-out masks
   directly, separating gains and losses in ink and bare calls.
3. For each input count training folds with a strict increase in ink
   hits, test regions with at least 20% recall and at most 10% bare
   errors, empty calls and pooled rates. Compare joint minus single
   on the same regions. Predict that C gains training hits in at least
   four folds but gains no passing regions and raises pooled held-out
   recall by less than five percentage points. Report C minus P and
   C minus F under both rules. Keep any reversals.
4. Repeat descriptively at 5% and 20% bare limits with twice the limit
   as recall target. Score both previous half-map shifts against fixed
   labels at all three limits with aligned cutoffs frozen.

Keep outcomes and failed predictions private for owner review. These
are reused regions on one volume. Neither the prevalence of truncated
inputs nor the quality of a new reading follows from this comparison.
