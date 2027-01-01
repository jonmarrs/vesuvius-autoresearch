# How much trim time buys protection against one rejected result?

December 31, 2026 Pacific. Secondary replay for closed Villa #2711
at 29053fde. The [cost report](../../reports/afv_generator_seam_cost.md#can-we-avoid-adding-merges-on-each-job)
already shows pooled gains can depend on offsetting merge changes.
If inspection rejects one trim, can we keep the gains without a refit?

* Reproduce the pinned addenda, published merge budget and
  [switching share replay](2026-12-31_switch_share_budget.md)
  before measuring. Stop on mismatch. Use the same independent jobs,
  groups, duplicate-share ranks, all-main and all-trim references.
  Exclude the separate default zone.
* Enumerate every subset including none and all. Check the original
  schedule and every way of restoring just one selected job to main.
  Keep every cube in the denominator. Assume main is available and
  charge the entire scheduled trim time even for a rejected result.
  No substitutions, reordering, refunds or retries.
* In every case require at least half the whole crossing gain and
  half the length-weighted merge-penalized ERL gain, with no net
  increase in switching paths or merges. Include ties. Keep the
  original display rounding bounds. Report definite passes and
  additional schedules not ruled out separately. Ambiguous scenarios
  need not be jointly feasible. Repeat with the exact pooled switching
  share also constrained to all-main or lower.
* For each screen report nominal and protected counts with and without
  the half trim-time limit and the lowest recorded trim seconds for
  definite passes without the limit. Independently verify by enumerating
  submasks. For Scroll 3 at four voxels with line scores, show which
  conditions fail for each omission from ranks 1, 5 and 7 and the
  timing control adding rank 8. Predict neither survives all omissions
  and even without the limit no selection protects the pooled gains
  on Scroll 3. Repeat counts at two voxels, with gate ERL alone and
  in both other groups. Retain null and contrary results.

Keep measurements and proposed wording private for owner review.
This tests sensitivity to losing a trim result on known inputs.
It cannot price retaining main, measure failure rates, validate a
surface or establish savings for a connected zone.
