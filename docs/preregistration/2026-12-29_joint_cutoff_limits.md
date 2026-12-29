# Can any pair of ink cutoffs meet both regional targets?

December 29, 2026 Pacific, base 3fb4b95a. Secondary CPU analysis of
the closed Villa #2933 branch. The [matched held-out comparison](2026-12-29_matched_ink_labels.md)
is known. Failing to transfer a cutoff does not show that every
cutoff must fail. The [single-map limits](2026-12-27_ink_cutoff_limits.md)
score each map separately, even when the maps disagree about where
the false positives occur.

1. Require byte-identical reproduction of the matched and joint
   comparisons, with the same input checks, eight disjoint regions,
   known ink and bare cells, saved maps and checkpoints 42 then 43.
   Preserve P (published), F (matched prefix) and C (full rebuild).
   Exclude refusals. Stop on a missing class or failed control.
2. On each region's own labels, test all 257 × 257 inclusive byte
   cutoff pairs. A call requires both scores to pass on the same
   cell. Use the original minimum 20% recall and maximum 10% bare
   false positive rate. Include 0 and 256. Verify the complete grid
   independently by a one-dimensional sweep at each first cutoff and
   reproduce each held-out pair's verdict at its grid entry.
3. Report the held-out pass count and two retrospective ceilings.
   Count regions with any feasible pair, then the largest count
   passing at one common pair across all regions. Report the number
   of maximizing pairs and the regions that can pass individually.
   Repeat with at least one cutoff zero so either checkpoint alone
   can be used. Check these boundaries against the single-map limits.
4. On aligned C predict at least one region requires both scores to
   pass even with local tuning, and requiring a common pair costs
   at least one region relative to local joint tuning. Predict C
   has a higher shared joint ceiling than P. Compare with F as well.
   Repeat descriptively at 5% and 20% bare limits with twice those
   recall targets. Recompute ceilings on both original half-map
   shifts with labels fixed. Keep the original aligned held-out
   cutoffs frozen when scoring those controls.

Keep outcomes, including nulls and misses, private for owner review.
No new inference. Do not use test labels to recommend thresholds or
report these ceilings as held-out performance or production incidence.
