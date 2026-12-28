# Does releasing decided fits reduce peak memory?

December 27, 2026 Pacific. Follow-up to the [deferred trim
pilot](2026-12-27_deferred_trim.md) for Villa #2711. Its process
high-water mark covers several schedules together. Earlier ranks,
timings and [fitter sensitivity](2026-12-27_trim_fit.md) are known.
Compare two ways of making exactly the same selection.

1. Reuse the three cached Scroll 3 jobs and pinned inputs. Verify
   hashes and reproduce the original immediate runner's paths and
   checks before measuring. Keep the highest two duplicate shares
   on cleaned untrimmed paths, breaking ties by lower job index.
2. Control holds all three fits before deciding in arrival order.
   Candidate trims each guaranteed winner and releases each definite
   loser as soon as remaining jobs cannot change that decision.
   Use identical scoring and fitting, serial trims, separate masks
   and the same retained untrimmed and final outputs in both arms.
3. Verify six block fits, every score, selection, ordered coordinates,
   families, acceptance, rounds and failures against the controls.
   Count live deferred callables by weak reference before each job
   and after preparation. Require no outstanding callable at return.
   Stop on any disagreement. Keep skipped outputs untrimmed.
4. On one Linux CPU thread, preload the inputs and fork a separate
   child per batch. Capture baseline and peak resident memory in KiB
   with getrusage in the child. Use absolute peak before verification.
   Time fitting through final decisions and cleanup with a monotonic
   clock, including scoring and instrumentation. Exclude process setup,
   input loading, verification, inference and export. Warm each schedule
   once, then pair all six lexicographic arrival orders, control first
   for the first pair and alternating thereafter.
5. Predict that peak live fits fall from three to two in every order,
   median paired peak RSS falls by at least 1 MiB and median paired
   candidate/control wall time is at most 1.05. Record every trial,
   including warmups, ties and regressions, privately for owner review.

A fit count is not a byte budget. The eight larger jobs, refitting
under tighter limits and downstream accuracy remain separate questions.
