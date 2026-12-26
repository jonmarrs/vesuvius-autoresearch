# Did longer runs come with fewer breaks along hand traces?

December 25, 2026 Pacific · Villa #2711 · Secondary analysis of finding 140

The [coverage check](../../reports/afv_generator_seam_cost.md) leaves
open how often the scorer breaks a hand trace into separate runs.
The addendum 10 ERL, coverage, switch and two-voxel merge summaries,
older trim results and example rows are known. Use the published
addenda 9 and 10 at `d4a0b6c8`. No new inference or timing.

Keep the [same three groups](2026-12-25_seam_cost.md) and all 18
cubes. The zone timer includes unannotated space and is excluded.
Require matched v3 targets. Test the recorder on scratch copies with
negative splits and impossible merge counts. Require intact data to
reproduce the original verdict and rows before reporting comparisons.

At four voxels, then two, compare untrimmed main with the reviewed
0.8 line. Total splits, merges and the number of predicted instances
covering multiple hand traces. Keep the 1.0 gate as a score control.
Count cubes with fewer, unchanged or more splits. Among cubes with
fewer splits count how many also have no increase in merges, then
how many additionally have no increase in switching paths. Count ties
as unchanged. Divide extra cached seconds by net fewer splits over
all cubes. Repeat dropping each cube in turn. Leave ratios undefined
for zero or negative reductions.

Given higher ERL on every Scroll 3 cube, predict fewer splits on at
least six of eight at each tolerance, with at least six still passing
the merge and switch conditions together. Retain misses, losses and
all confirmation results. These scorer events need not correspond to
individual repairs, work saved or correctly assigned sheets.
