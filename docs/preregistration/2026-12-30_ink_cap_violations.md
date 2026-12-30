# What does a shared ink cutoff cost in other regions?

December 30, 2026 Pacific, base 39f29748. Secondary CPU analysis for
closed Villa #2933. The [shared ceiling](2026-12-29_joint_cutoff_limits.md)
counts regions passing both targets. The [strict calibration](2026-12-30_ink_regional_cap.md)
caps false positives in the training regions. Neither tells us how
many regions must exceed the cap to attain that ceiling.

1. Verify the prior strict, matched and shared ceiling records, labels,
   masks and saved predictions. Preserve the eight regions, known cells,
   checkpoints 42 and 43, P (published), F (matched prefix) and C (full
   rebuild). Exclude refusals. No new inference. Stop for a missing
   class or failed control.
2. Demonstrate with synthetic scores how a cutoff serving one region
   can force excess bare calls in another. For each inclusive byte
   cutoff pair including 0 and 256, count regions exceeding the bare
   false positive cap and regions meeting both that cap and the ink
   recall floor. Keep the full histogram of these two counts. Check
   it independently by sweeping one score at each first cutoff.
3. For every allowed number of violations from zero to eight report
   the maximum regions meeting both targets and the number of pairs
   reaching it within that budget. Recover the earlier unrestricted
   ceiling and its tie count. Report the fewest violations needed for
   one success and for the unrestricted ceiling. Distinguish an
   unreachable success from a zero cost.
4. Primary comparison uses aligned C with both scores, 10% cap and
   20% recall. Predict zero successes with no violations, at least
   two violations required to attain the unrestricted ceiling and a
   higher cost to attain it than on aligned F. Compare P as well.
   Repeat with either score alone (one cutoff zero), both original
   half-map shifts and 5% and 20% caps with recall twice the cap.
   Record all ties, nulls and reversals.

Use each setting's own labels for retrospective bounds only. Preserve
held-out results unchanged. Keep measurements and suggested filing text
private for owner review. Do not infer transfer or reading quality.
