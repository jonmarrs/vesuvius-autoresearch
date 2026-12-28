# Do affordable crossing gains carry over to hand traces?

December 26, 2026 Pacific. Secondary analysis of Villa #2711.
The [crossing budgets](2026-12-26_seam_priority.md) and [pooled run
lengths](2026-12-25_seam_merge_penalty.md) are known. Register their
joint check before matching the results.

On the eight Scroll 3 cubes, keep the four-job choices that definitely
met the earlier trim-stage budget, retained at least half the net whole
crossing gain and did not increase the switching path count in total.
There were four such choices. Predict **all four** also retained at
least half the gain in merge-penalized expected run length (ERL)
against the hand traces at four voxels. Separately predict the four
highest duplicate shares from main retained at least half this ERL
gain, despite missing the time budget. Keep the other four as control.

Use the same jobs for both outcomes. For each job multiply the change
from main by hand-traced length, keeping losses. Divide by the same
full-group traced length for any selection, leaving unselected jobs on
main. That denominator cancels when comparing the selected gain with
the remainder. Use ±0.01 for the paired ERL difference and ±0.05 for
the shared length. Require a strictly positive lower bound on the total
gain. Compare selected and remaining bounds directly. Count equality
as passing and retain ambiguous comparisons as unresolved. For the
ranked halves also report their shares of the net gain, rounded out
to whole percentages. Use the same selected gain in the numerator
and the total. A share can be negative or exceed 100%.

Repeat descriptively at two voxels, with the earlier gate as a score
control on the same selections, and on both Scroll 1 and 5 size groups.
Also repeat the subset check for the earlier extra-time budget. Keep
the original rounding rules and report only definite budget qualifiers.
An empty set gives no evidence. No choice uses hand traces to rank jobs.

These separate cached jobs cannot establish live savings, a decision
rule for parts of a connected zone or an improvement to a fitted sheet.
