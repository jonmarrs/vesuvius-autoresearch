# Can we discard the last pending fit and reproduce the trim?

December 28, 2026 Pacific. Secondary CPU pilot for Villa #2711, based
on f2bbd53d. The [earlier pilot](2026-12-27_fit_release.md) left one
pending fit. Scores and outcomes on three small Scroll 3 jobs are known.
The [eight-job schedule test](2026-12-28_ranked_refits.md) used synthetic
paths. Equal cleaned paths can hide changes in the splines used by trim.

1. Reuse the earlier pilot's three jobs, pinned CT, six fields, generator,
   reviewed stitcher, original immediate runner and saved outputs. Verify
   input hashes, original paths, families and trim checks before timing.
   Stop on control failure. No new inference or training.
2. Verify on a constructed example that a changed fitted spline behind
   unchanged paths can reach trim. Require the revised runner to refuse
   before trim. Compare the ordered fitted families and coordinates,
   block geometry and reach across actual refits, alongside cleaned paths.
3. Select the same top two by untrimmed duplicate share, lower ID first.
   Control uses the default early release. Candidate allows no pending
   fits and refits discarded winners after arrivals. Use fresh masks.
   Keep both outputs for all jobs. Check scores, selections, ordered
   coordinates, families, acceptance, rounds and failures against the
   saved controls. Require six block fits in control and exactly two
   extra block fits per refitted winner. Stop on disagreement.
4. Preload once on one Linux CPU thread and fork a child per batch.
   Warm both arms once, then pair all six lexicographic orders, control
   first in the first pair and alternating thereafter. Use monotonic
   time from preparation through decisions, scoring, cleanup and refit
   verification. Record absolute child peak RSS before output checks
   and live callbacks by weak reference. Exclude input loading, process
   setup, final checks and export. Require no callbacks held at return.
5. Expect identical results, four of six orders with one refit, peak
   live fits falling from two to one, and median paired wall time
   increasing by at least 10%. Test for a median paired peak RSS fall
   of at least 1 MiB. Report every trial, null and regression privately
   for owner review. These jobs cannot establish performance on the
   larger cubes, source provenance or downstream surface quality.
