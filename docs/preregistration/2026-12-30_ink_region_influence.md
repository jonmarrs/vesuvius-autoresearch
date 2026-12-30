# Can one region change the ink comparison through calibration?

December 30, 2026 Pacific, base 8c488d66. Secondary CPU analysis of
the saved predictions for Villa #2933. The [matched comparison](2026-12-29_matched_ink_labels.md)
used eight disjoint regions. Each contributes to seven calibration
folds. Simply removing its test counts leaves those labels in use.

1. Reproduce the matched packet (SHA-256
   `093c27e7e5cfaa85e0819dbc2574d347554beda0929889e1ae440d15ebc3a90f`)
   and prior records. Keep the same known cells, checkpoints 42 and 43,
   level 2, published P, matched prefix F and full rebuild C. No inference,
   retraining or score for refused inputs.
2. Primary comparison is aligned C minus P with the pooled joint
   cutoffs at the 10% bare false positive cap. For each of eight
   deletions, first subtract that region's test counts with cutoffs
   frozen. Then also exclude it from calibration. Score each remaining
   region using only the other six, keeping the inclusive joint rule,
   pooled budget and all previous tie breaks. Check every fitted pair
   against independent one-dimensional sweeps. Stop on mismatch.
3. Pool hits over known ink and errors over known bare cells separately
   on the remaining seven regions. Compare percentages without rounding.
   Report all deletions, changed cutoff counts, regional counts and
   passes at recall at least twice the cap and false positive rate at
   most the cap. Keep F as a depth control. Repeat at 5% and 20% and
   on both half-map shifts using the aligned fits. Leave missing rates
   undefined. No selection by the observed outcomes.
4. Predict C has higher false positive rate than P after all eight
   recalibrated deletions, but lower recall after fewer than eight.
   Predict at least one deletion changes the C minus P false positive
   difference by over two percentage points through recalibration
   alone versus frozen cutoffs. Report ties, counterexamples and nulls.
5. Overlapping folds on one volume are a sensitivity check. They cannot
   establish independent reader quality, population effects or a
   deployment cutoff. Keep results and filing text private for review.
