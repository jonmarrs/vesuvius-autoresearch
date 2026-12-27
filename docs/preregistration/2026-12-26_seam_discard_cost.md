# Can a different eviction rule save a fitted cube slot?

December 26, 2026 Pacific. Secondary analysis of Villa #2711. The
[earlier replay](2026-12-26_seam_retained_fits.md) left at least
40.8 seconds for overhead on Scroll 3 with two slots. It charged
the initial stage for discarded work, which excludes cleanup. The
recorded main and initial times and the selection outcomes are known.

Keep the same eight jobs, high half, ranking, irrevocable evictions
and immediate trim only after a job qualifies by observed rank. A
slot holds one intact fit between arrivals, excluding the active job.
Allow no speculative trim, partial fits, offloading or extra scoring
passes. Compare against trimming all once from cached fields.

1. Reproduce the worst differences from the earlier replay. As a
   sensitivity, charge the same cube's complete untrimmed main run
   for each skipped job and each discarded initial pass that needs
   repeating. Main includes scratch cleanup. It ran first and can
   differ in other ways. Treat it as a proxy, never as an isolated
   cleanup measurement. Keep the complete line timer for every
   selected cube. Cancel common timers and allow ±0.05 seconds per
   remaining timer. No time credit for a tie.
2. For a lower bound on the worst cost under any eviction rule,
   consider all selected jobs arriving first. None has qualified
   at the halfway point. Give the scheduler the most expensive
   selected fits to keep in hindsight. Compare with retaining the
   highest ranked undecided fits under the existing policy. Verify
   that policy's worst case by exhaustive order replay.
3. Predict that even the cheapest possible discards in that order
   with one slot cost more than trimming all, and that the rank
   policy with two slots still saves time in every order. Require
   both results to survive rounding under both accounting methods.
   Report failures and unresolved bounds. Repeat descriptively for
   the reverse half and both Scrolls 1 and 5 groups. Report all slot
   counts from zero through half the jobs, checking full retention
   and no retention against the equivalent batch calculations.

Keep the earlier crossing and adverse switching outcomes. No inference
about peak bytes, live speedup, connected zones or surface quality.
