# Do affordable seam schedules keep the switching share from rising?

December 31, 2026 Pacific. Secondary CPU comparison for closed Villa
#2711 at 71f6768b. The [merge screen](2026-12-26_seam_merge_budget.md)
and [per-output comparison](2026-12-25_seam_switches.md) are known.
The former caps counts. A smaller output can raise the share at the
same count. Check this on mixed schedules before drawing cost conclusions.

1. Verify the pinned addenda, the published switch shares and merge
   budget table before scoring. Stop on mismatches or empty pooled
   denominators. Keep the default zone separate. No inference, refits,
   new labels, timing or reordering.
2. Enumerate every subset of independent jobs in each original group,
   including none and all. Keep main on skipped jobs. Reuse the pooled
   merge screen with both half-gain requirements, no extra switching
   paths and no extra merges in total. Preserve the original rounding
   bounds and include ties. Report definite and additional possible
   passes separately with and without the half trim-time limit.
3. Compare the group's total switching paths divided by total written
   paths under the schedule with the same fraction under all-main.
   Compare exact fractions. Add the condition that this share cannot
   increase. For each budget report survivors and the minimum signed
   change per 10,000 paths among definite count passes, including ties.
   Verify every share comparison independently by cross multiplication.
4. Primary comparison uses the Scroll 3 cubes, four voxels and line
   scores. Predict the one definite half-budget pass fails the added
   test and no definite pass survives even without a time limit. Report
   the original three-job schedule's denominators and its four-job
   timing control. Repeat for two voxels, gate ERL only, and both other
   groups. Retain nulls, unresolved cases and reversals.

Keep results and follow-up wording private for owner review. These
hindsight subsets exclude selection and fit overhead. Switching share
cannot identify a physical sheet change or validate a surface.
