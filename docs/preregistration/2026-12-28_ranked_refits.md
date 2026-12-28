# Can the ranked trim runner use three pending fits?

December 28, 2026 Pacific. Villa #2711, secondary schedule check on
d6f361fa. The [repeat timing replay](2026-12-28_seam_repeat_cost.md)
left no clear two-slot saving in the worst Scroll 3 order. Three
slots left at least 74.35 seconds before overhead. The
[current runner](2026-12-27_fit_release.md) releases only settled fits.

1. Use the eight frozen Scroll 3 main duplicate shares in the
   [addendum 10 cost analysis](../../repro/fibers/seam_cost.py).
   Use recorded precision, lower cube ID first on ties. Keep the top
   four. Use synthetic paths and trim callbacks keyed by rank. This
   checks the scheduler alone. No model, CT or private paths are used.
2. Compare the default runner with limits of two and three pending
   fits on every permutation. Follow the [existing policy](2026-12-26_seam_retained_fits.md).
   Discard only the lowest ranked available undecided fit when full.
   Queue a discarded winner for one refit after all arrivals. Retain
   first-pass scores and paths. Stop before trimming if a refit changes
   path count, order, family or coordinates.
3. Check live callbacks by weak reference before every preparation,
   after preparation and at return. Require at most the requested
   pending count plus one active fit and no callback held at return.
   Require identical scores, selected jobs, ordered paths and checks,
   including a rejected trim. Compare the exact refit ranks against
   the independent replay for each order and both limits.
4. Predict four pending fits at peak without a limit, at most one
   refit per order at three slots and at most two at two slots.
   Report counts of orders by refit count including zero, observed
   peak counts, and any mismatches or failed predictions. Check zero
   slots, ties, unequal halves and changed refits separately.

This cannot establish byte use, wall time, agreement of real fitted
splines, or downstream quality. Keep the original scores and timings.
