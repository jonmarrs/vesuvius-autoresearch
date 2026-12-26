# What does the trim timer cost per additional whole crossing?

December 25, 2026 Pacific · Villa #2711 · Owner review

The [paired cost](../../reports/afv_generator_seam_cost.md) uses the
difference between two cached runs. On the default zone this difference
was 413.7 s, while the trim stage took 468.7 s. Does this distinction
also matter on cubes where we can count the benefit? The earlier totals,
stage shares and default zone example are known. This is a secondary
analysis of published data. No new timing runs or inference.

## Comparison fixed before calculation

Use the [same pinned inputs and controls](2026-12-25_seam_cost.md)
as the paired table, including identical internal main output and the
earlier main score check. Keep all eight Scroll 3 cubes at 512³, four
Scroll 1 and 5 cubes at 512³ and six at 256³ in their separate groups.
Exclude the default zone from ratios because it lacks crossing counts.
Require positive stage times, the recorded line total and agreement
between the stage sum and total within 0.1 s as in the recorder.

For each group sum main, the candidate's initial fit and stitch, the
candidate's trim stage and the observed increase (line minus main).
Report trim seconds per net additional whole crossing, keeping losses
and leaving nonpositive denominators undefined. Report the signed gap
(trim minus observed increase) with ±0.15 s per cube for rounding three
readings to tenths. Count positive, unresolved and negative gaps with
the same allowance per cube. This bounds rounding alone. The main arm
ran first and the timer boundaries differ, so do not infer a speedup or
replace the paired price.

Given the zone example, expect a strictly positive gap after rounding
for Scroll 3 in aggregate and on at least six of its eight cubes. Report
both checks even if either fails. Describe both other groups without a
directional prediction.
