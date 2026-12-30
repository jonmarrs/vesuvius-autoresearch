# How much newly covered length does the timed shortcut retain?

December 30, 2026 Pacific. Secondary analysis of closed Villa #2711 at
edabf36f. The [three-job timing](2026-12-27_deferred_trim.md), the
[fitter comparison](2026-12-27_trim_fit.md) and the [plane results](2026-12-30_plane_angle_coverage.md)
are known, including signs of net changes. This is a retrospective
accounting of gains and losses on the same jobs. No new timing,
inference, fitting or selection.

1. Verify the saved timing, plane coverage and direction packets,
   their tables and registrations. Check the three ordered path files
   against the timing pins and the fitter inputs. Match all measured
   orders, warmup, ranking and skipped job. Preserve the original
   median of six paired time ratios, excluding warmup. Stop on mismatch.
2. Demonstrate on synthetic transitions how equal net changes can
   conceal a loss of newly covered length. For each independent job
   keep lengths entering and leaving coverage relative to no trim.
   For skipped jobs, foregone gains and avoided losses are disjoint.
   Their sum is the length classified differently from full trim.
   Verify all transitions against the stored selective tables and
   check the signed differences against the old scalar comparison.
3. Primary comparison pools the three seams at four voxels, maximum
   sine 0.25 and paired fallback. Sum lengths across the eight grid
   placements before dividing. Predict the timed pair retains under
   25% of full trim's gains, avoids more than half its losses and
   disagrees on over 90% of the length whose classification changed
   with full trimming. Report each placement separately. Keep empty
   ratios undefined. Use 1e-6 voxel for absolute length checks.
4. Compare all other pairs, no trim and full trim descriptively, with
   no timings assigned to unmeasured schedules. Repeat for whole boxes,
   the fixed local subset, all five distance and direction settings,
   and the original distance-only controls at two, four and eight voxels.
   Placements reuse the same traces. Timing orders do not correspond
   to grid origins. Keep ties, nulls and proposed filing text private
   for owner review. No quality or policy conclusion follows from a
   local plane crossing a hand trace.
