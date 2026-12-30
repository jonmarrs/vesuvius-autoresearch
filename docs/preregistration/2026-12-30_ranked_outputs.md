# Do all returned seam paths still match their ranking inputs?

December 30, 2026 Pacific. Secondary CPU study for Villa #2711 at
e440d3f1. The [previous path check](2026-12-29_ranking_paths.md)
protects discarded winners while they are refitted. A skipped job
can still return different points from those that earned its score.

1. Use synthetic preparations that reuse a coordinate buffer after
   scoring. Test a skipped job and a winner still in memory. Also
   change an earlier winner's original path after its trim. Predict
   that the base runner returns inconsistent paths and the revised
   runner refuses all three. Require refusal before an affected
   pending winner enters trim. Keep the no-refit fast path unchanged.
2. Verify the previous ranking and stitching packets, pinned CT,
   six fields, generator, stitcher and saved outputs. Check the
   original immediate stitcher first. Reuse all three cached jobs,
   fresh masks, zero pending slots and two trims. No new inference.
3. Run the revised runner for all six lexicographic arrival orders
   after one separate warmup on 012. Use one Linux CPU and one
   child per batch. Require exact agreement with the earlier
   zero-slot refit order, block fit counts, rankings, selections,
   families, ordered coordinates, acceptance, rounds and failures.
   Stop on mismatch.
4. Record monotonic wall time around ranked_joins, excluding setup,
   input loading, validation and export. Within it count and time
   the added checks of original paths before a retained winner's
   trim and before returning the batch. Predict unchanged outputs
   and a median added check time below 1% of batch time. Report
   each order and the warmup separately. These timers cannot
   establish a live speedup, peak memory or improved surface.
5. Keep measurements, nulls and proposed filing text private for
   owner review. Retain the earlier measurements and controls.
