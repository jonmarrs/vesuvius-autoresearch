# How much time do the ranked refit checks take?

December 29, 2026 Pacific. Secondary CPU study for Villa #2711, base
90495b6a. The [refit pilot](2026-12-28_seam_refit_identity.md) measured
a schedule change including extra fits. The mask check came later.
Neither isolates time spent verifying the inputs to a refitted trim.

1. Reproduce a delayed overwrite on synthetic paths. Between scoring
   and refitting a discarded winner, let a later preparation overwrite
   the saved coordinates. Make the replacement match the overwritten
   path. Expect the old guard to trim and the new guard to refuse.
   Also test an overwrite before eviction. Keep the existing check
   for overwrites during the refit itself.
2. Reuse the earlier pilot's three small cached Scroll 3 jobs. Verify
   its pinned CT, six fields, generator and stitcher, original immediate
   runner, saved families, ordered points and trim checks first. Use
   fresh exterior masks and no new inference or training.
3. Compare base and revised runners with zero pending slots, selecting
   two jobs by duplicate share with lower ID first. Verify each batch
   against saved scores, selected jobs 2 and 0, outputs, acceptance,
   rounds and failures. Require the same refits in order as the earlier
   zero-slot run and two block fits per preparation. Stop on mismatch.
4. Preload once on one Linux CPU, then fork once per batch. Warm both
   arms on 012. Pair the six lexicographic arrival orders, base first
   on the first, alternating thereafter. Use monotonic wall time around
   ranked_joins, excluding process setup, input loading, output validation
   and export. Within it time path hashes, fitted input hashes (including
   masks) and the elementwise path comparison separately. Include initial
   checks on discarded losers. Report calls and time per order, sum the
   three nonoverlapping timers and divide by batch time. Record absolute
   child peak RSS before validation. Keep warmups separate.
5. Expect identical results, a median revised verification share below
   1% and a revised share below 1% even in order 201 with two refits.
   Report paired total time changes descriptively. One pair per order
   cannot isolate small speed differences. These are instrumented costs
   on three jobs, not a test of eight-cube savings or surface quality.

Keep the measurements, missed predictions and nulls private for owner
review. Do not change the schedule or use the timings to tune the checks.
