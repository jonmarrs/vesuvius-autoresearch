# Could perfect review of whole ink detections close the gap?

December 30, 2026 Pacific, base 7f93325f. Secondary CPU check for
Villa #2933. The [area study](2026-12-30_ink_components.md) is known.
A minimum size cannot distinguish two equal-sized detections even
if only one contains ink. Would arbitrary decisions per detection
suffice, or must a correction separate cells inside a detection?

1. Replay the earlier packet exactly. Keep the eight regions, level-2
   predictions P (published), F (matched prefix) and C (full rebuild),
   joint 42/43 calls, pooled held-out cutoffs and known cells. No new
   inference or cutoff selection. Reconcile component counts by area
   and boundary contact and all known hits and false positives.
2. Keep or drop each edge-connected detection as a whole, even at a
   boundary. No wrapping or joining regions. Give the decision maker
   perfect knowledge of the scored labels. Pool the hit budget across
   regions. Compute the maximum known false positives removable while
   retaining at least 95% of original known ink hits. Report hit loss
   at that maximum, breaking ties toward fewer lost hits. Also report
   the maximum at zero loss. Check against an independent calculation
   and use integer counts throughout. Stop on disagreement.
3. Primary case uses aligned maps with the 10% calibration cap. Compare
   pruned C with unchanged P, deliberately favoring C. Predict C cannot
   halve the original false positive excess at 95% retention and that
   eliminating the excess costs more than a quarter of C's hits. Report
   the minimum loss to halve and eliminate the excess. Use the same
   unfiltered P reference for F. Leave nonpositive excess unassessed
   and rates with zero denominator undefined.
4. As a separate optimistic bound, disconnect every unlabeled cell
   before grouping, keeping all known calls. Removing these connectors
   can split a group but cannot merge groups. Predict C still cannot
   halve the primary excess at 95% retention. Check that this relaxation
   never worsens the attainable tradeoff. It uses label availability
   and must not be substituted for the primary grouping.
5. Report both groupings for all inputs, the two previous half-map
   shifts and caps 5%, 10% and 20%. Preserve nulls and failed predictions
   privately for owner review. These are retrospective limits on deletion
   within regions of one volume, not estimates of generalization,
   legibility, production incidence or actual reviewer performance.
