# Can any placement keep both the fitter spacing and continuous support?

December 28, 2026 Pacific (December 29 UTC), base 3bfe16c8.
The [fixed-count results](2026-12-29_strip_bend_budget.md) are known.
This follow-up to Villa #2711 asks whether those gains are feasible
under the default minimum distances. No new fits or inference.

1. Reproduce the previous packet byte for byte, including the point
   and chord checks. Use its three boxes, AFV round trips, origins,
   families and 49 strips per schedule at 40 then 16 only. Pair within
   each source line and schedule. Preserve the original first and last
   retained source indices and count. Keep the omitted tail out.
2. Consider every increasing sequence of those source vertices that
   meets both spacing minima. Use the original float32 XYZ norm at
   40 on every step, including the last, and the ZYX norm at 16 on
   all but the forced last step. Check equality inclusively. Require
   the original selection to qualify. This relaxes the greedy choice
   of the first eligible vertex. It leaves both distances intact.
3. Count feasible sequences by dynamic programming. Cross-check against
   an independent search using the pinned thinning passes on pairs.
   Count strips admitting more than one sequence. For both bend and
   even-index placement count violations and measure gains and losses
   with fallback to the original on each violating strip.
4. For each strip bound the best possible continuous support using
   annotations only as an oracle. Require a complete feasible sequence
   covered by one ID. Test its chords against that same ID throughout,
   using the registered bisection and independent distance bounds.
   Compute a lower count with certified chords alone and an upper
   count including undecided chords. Stop on a contradictory bound,
   missing baseline or control mismatch. Never join different IDs.
5. At radius four predict that fewer than four of the seven untrimmed
   bend gains survive and even the oracle adds fewer than five strips
   to the untrimmed baseline. Withhold a decision if bounds straddle
   a threshold. Report per box and pooled, including nulls and losses,
   for no trim, full trim and trimming only boxes 0 and 2. Radius two
   is descriptive. Keep measurements private for owner review.

A label-assisted ceiling on one cube cannot validate a sampling policy,
surface accuracy, a runtime gain or the effect of changing the endpoints.
