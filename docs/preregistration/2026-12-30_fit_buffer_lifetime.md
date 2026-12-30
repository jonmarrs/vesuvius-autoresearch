# Do fitted arrays outlive a pending seam callback?

December 30, 2026 Pacific, base 6b662623. Secondary CPU accounting for
Villa #2711. The [storage comparison](2026-12-29_fit_array_storage.md)
measures arrays reachable through active and waiting callbacks. Another
object could keep a large array alive through a small view.

1. Verify the previous storage packet (SHA-256
   `6d5a91c77011ac34760e46dba99aacebae0ed147d9636fb7c5195a758f93a440`)
   and its inputs. Replay its immediate control and all six orders of
   the same three jobs on one CPU thread. Select two as before, with
   one pending slot then zero, fresh grids and unchanged refit checks.
   Require all previous checks and the complete storage record to match.
2. For each batch track the unique NumPy owners of spline coordinates
   and exterior grids by weak reference. At every previous sample
   (before preparation, ready, returned), add the bytes of still living
   owners seen earlier but absent from current callbacks. Cross-check
   with live address ranges. Test a retained view as a positive control.
3. Sample again after validating and dropping the returned paths and
   ranks, then after collecting cycles. Do not force collection during
   ranking. Report surviving bytes at each boundary and compare the
   maximum combined bytes over the original boundaries by paired order.
4. Predict some survival before a later preparation, some at return,
   none after collection and a smaller combined maximum with zero slots
   in all six orders. Report misses and nulls. Stop on control mismatch.
5. This excludes unseen allocations, transient peaks and independent
   path copies. It cannot establish RSS savings, timing or behavior on
   the eight large cubes. No new inference or training. Keep results
   and proposed filing text private for owner review.
