# Does selecting cutoffs by regional success improve transfer?

December 29, 2026 Pacific, base 7bcb185e. Secondary CPU analysis of
Villa #2933. The [matched comparison](2026-12-29_matched_ink_labels.md)
and [retrospective limits](2026-12-29_joint_cutoff_limits.md) are
known. The earlier rule maximized pooled ink hits. Its evaluation
counted regions meeting two targets. Test that mismatch directly.

1. Replay both previous comparisons byte for byte, retaining the
   input hashes, aligned labels, eight disjoint regions, checkpoints
   42 then 43 and saved byte maps P (published), F (matched prefix)
   and C (full rebuild). No new inference. Exclude refusals. Stop
   on a missing class or failed control.
2. For each omitted region use only the other seven aligned regions
   for calibration. As before require both scores to meet inclusive
   cutoffs in 0 through 256 on the same cell. Keep the pooled cap of
   10% false positives on known bare cells. Among eligible pairs,
   maximize the number of training regions with at most 10% false
   positives and at least 20% recall on known ink. Then maximize
   pooled ink hits, minimize pooled false positives and prefer higher
   first then higher second cutoff. Compare with the original pooled
   rule. Repeat for either single map by requiring a zero cutoff.
3. Check the complete search by independent score sweeps. Confirm
   that replacing the omitted labels leaves its cutoffs unchanged.
   Verify the regional rule never loses training passes or exceeds
   the cap and count training changes and pooled hits forgone.
   Report every held-out cutoff, ink hits, bare errors, separate and
   joint target passes, and pooled rates. Record gains and losses
   relative to the earlier rule. Use integer comparisons throughout
   selection and scoring.
4. For aligned C with both maps predict a strict training pass gain
   in at least one fold, at least one more held-out pass than the
   earlier joint rule and more held-out passes than the new joint
   rule on P. Compare F as well. Repeat descriptively at 5% and 20%
   bare caps with recall floors twice those percentages. Score both
   original half-map shifts with aligned cutoffs fixed.

Keep results and proposed wording private, including nulls and misses.
The same volume and overlapping calibration folds cannot establish
transfer to new volumes, production incidence or reading accuracy.
Do not recommend a deployment cutoff from these labels.
