# How sensitive is fit retention to the preparation timer?

December 30, 2026 Pacific. Secondary analysis of Villa #2711 at
06aa7021. We know the [time eviction results](2026-12-30_timed_eviction.md).
That replay varied the charges for discarded work while deciding
retention by a single recorded initial time per cube.

1. Check the previous packet (SHA-256
   `9d0894775c782380d493da65242c99f24bd44832672c9104e83b8adeac0723e7`),
   the two source digests and both controls. Reproduce the previous
   table. Keep the same rankings, two pending fits plus the active
   job, release order, ties favoring the better rank and all arrival
   permutations. Use the same two main charges per job and rounding
   as before. Change only which fit gets discarded.
2. Allow each initial fit, stitch and write timer to move independently
   within a closed interval around its recorded value. Use hundredths
   of a second. A job must have one consistent timer across all its
   comparisons. Replay all feasible eviction choices for each order
   at radii 0, 0.05, 0.50, 1 and 2 seconds. Count orders where the
   refit set can change, where more than two refits are possible and
   where any feasible upper cost difference versus trimming all reaches
   zero or more. Report the worst upper difference and a witness.
3. Primary comparison is Scroll 3 high half. Predict that at 0.05
   seconds all orders still save before overhead, that by 1 second
   at least one order loses that guarantee and that by 2 seconds
   some order can require three refits. Find the first loss of a
   guaranteed saving on the 0.1 second grid through 2 seconds, or
   report none. Repeat the fixed radii on the other five groups
   and rankings. Preserve the nulls and the original time and rank
   controls. No change to the runner.
4. Verify feasible sets against direct enumeration on small synthetic
   batches, check the zero radius against the original decisions on
   every order and replay witnesses using the original algorithm.
   Keep measurements private for owner review. This sensitivity
   analysis models neither the distribution of timer errors nor
   actual runtime, memory or downstream quality.
