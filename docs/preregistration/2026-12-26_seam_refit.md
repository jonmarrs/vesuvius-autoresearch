# Does screening before a second fit save processing time?

December 26, 2026 Pacific. Secondary comparison for Villa #2711.
The [ranked batches](2026-12-26_seam_priority.md), their timers and
[hand-trace checks](2026-12-26_seam_budget_erl.md) are known. Register
the following change in accounting before scoring it.

Start with cached prediction fields and independent jobs. Compare
running the reviewed line once on every job with running main on all
jobs to screen them, discarding fitted splines and running the full
line on selected jobs. Use the same half ranked by untrimmed duplicate
share, then its complement. As a reuse control, charge the line's
complete timer for selected jobs and only its initial fit, stitch and
write timer for the rest. This assumes the fitted blocks can be held
until selection. It omits any cost of keeping them. Omit ranking time
in both screens and report the remaining time margin before overhead.
If main is already sunk, report the selected line total separately.

For Scroll 3 predict that screening and refitting the high half takes
longer than running the line on all eight jobs. Predict the reuse
control costs less than running all eight. Compare totals by cancelling
the common selected line times. Allow ±0.05 seconds per remaining
timer. A range touching zero gives no definite saving.

Separately predict that **no** subset, even varying the job count,
can definitely save time after screening and refitting while keeping
at least half of both net whole crossings gained and length-weighted
merge-penalized ERL gained at four voxels, with no net increase in
switching paths. Enumerate every subset, including empty and full.
Count definite successes and further possible successes under rounding.
For gain comparisons use the [earlier bounds](2026-12-26_seam_budget_erl.md)
against the remainder. Require positive full-group gains. Include the
least refit overhead among definite quality qualifiers, if any.

Repeat at two voxels, on both Scroll 1 and 5 size groups and with
the earlier gate replacing only the ERL scores. These are sums of
one recorded time per arm and job, not a new timing experiment.
Keep negative and unresolved results. No claims about connected
zones, memory feasibility, live savings or fitted surface quality.
