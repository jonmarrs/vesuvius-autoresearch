# Can each job decide whether to trim before releasing its fitted blocks?

December 26, 2026 Pacific. Secondary analysis of Villa #2711. The
[ranked halves](2026-12-26_seam_priority.md), [hand-trace scores](2026-12-26_seam_budget_erl.md)
and [refit costs](2026-12-26_seam_refit.md) are known. Register this
transfer check before computing the new selections.

Use the median untrimmed duplicate share of the 512³ jobs on Scrolls
1 and 5 as a fixed cutoff for Scroll 3. Average the middle two recorded
four-place shares exactly. Trim a job if its own main share is at least
the cutoff. This uses neither the other test jobs nor their labels or
timings. Decide after the reviewed line's initial pass, which reproduced
main, while the current job's fitted blocks are still available.

Predict the selected Scroll 3 jobs meet all four tests together.

1. Use at most half the recorded trim-stage seconds.
2. Keep at least half the net gain in whole crossings.
3. Keep at least half the hand-length-weighted gain in merge-penalized
   expected run length at four voxels.
4. Do not increase the switching path count in total.

Compare the selected jobs with the rest directly for tests 1–3.
Keep losses. Use the earlier rounding bounds (±0.05 s per trim timer,
±0.01 per paired score change and ±0.05 per traced length). Require
positive full-group time and gains. Count equality as passing. Report
failed and unresolved tests separately. Report selected job count,
trim time, net whole gain, share of ERL gain and switch change. Also
report the margin against trimming all jobs using the reuse accounting
from the refit check. A margin excludes computing the share and scratch
cleanup on skipped jobs.

Keep the opposite selection (< cutoff) as a control. Transfer the
Scroll 3 median to the 512³ comparison jobs and separately to the
256³ jobs as a size sensitivity. Repeat at two voxels and with the
earlier gate replacing only the ERL scores. For each group enumerate
all distinct selections possible with a high-share cutoff, including
none and all, never splitting equal recorded shares. Report definite
joint passes and additional possible passes under rounding. This is
a hindsight feasibility check only. Do not pick a replacement cutoff.

Keep nulls. These independent cached jobs cannot establish a live
saving, a memory bound, a connected-zone rule or a better surface.
