# Could removing small ink detections explain the false positive gap?

December 30, 2026 Pacific, base 3458ffa7. Secondary CPU analysis for
Villa #2933. The [placement study](2026-12-29_ink_move_radius.md)
left a false positive excess on the full rebuild at the primary cap.
A local move cannot eliminate isolated noise. Would a common minimum
area reduce that excess without sacrificing many existing hits?

1. Reproduce the previous packet exactly. Freeze its eight level-2
   regions, joint 42/43 calls, pooled held-out cutoffs and known cells
   on P (published), F (matched prefix) and C (full rebuild). No new
   inference, realignment or calibration. No scoring a refused input.
2. Label edge-connected positive components within each region before
   applying the known mask. Unknown calls can connect other calls but
   earn no credit or penalty. No wrapping or joining regions. Count
   components touching any region boundary and their hits and false
   positives separately. Verify areas and boundary membership at every
   cell by independent flood fill. Check original endpoints and all
   controls exactly. Stop on mismatch.
3. Primary comparison uses aligned maps at the 10% calibration cap.
   Predict removing singletons leaves at least 90% of the pooled C
   minus P false positive excess. Test whether **any** shared integer
   minimum component size can halve the original excess while retaining
   at least 95% of each input's original known ink hits on P and C.
   Predict no. Evaluate all distinct outcomes including no removal
   and removing all. Use integer counts, never rounded rates. This
   retrospective bound cannot select a filter for deployment.
4. Report unfiltered and singleton-removed counts for each region
   and totals for all inputs. Repeat the bound with boundary components
   always retained because regions can cut through a larger detection.
   Repeat both analyses for both frozen half-map shifts and the 5%
   and 20% caps. Leave a nonpositive initial excess or a zero original
   hit denominator unassessed for the bound. Report nulls and failed
   predictions privately for owner review.

One volume with overlapping calibration folds cannot establish general
accuracy, production incidence or legibility. A positive component can
include both ink hits and false positives.
