# One inspection budget across aligned ink predictions

December 25, 2026 Pacific · Villa #2933

A comparison that selects tiles separately for each checkpoint can
count one location twice. Test a different inspection rule. Rank
equal-area tiles by the mean across aligned byte predictions and spend
the budget once per region. Keep the row-major tie rule and report ties
across the cutoff. Use integer sums with no intermediate rounding.

On a two-by-two grid give the first two tiles scores of 100 and 100
in one map, 100 and 101 in another. Set the other scores to zero.
Predict that rounding the pixel mean to the nearest even byte creates
a tie and changes the selected tile with a budget of one. Compare
against direct sums, including duplicate maps, reversed checkpoint
order and a full budget.

For saved maps, compare full depth against both the published input
and a matched prefix reconstruction. Keep prefix versus published,
native fallback and between-checkpoint controls. Record the effect of
rounding separately, including zero changes. Retain refused reads as
refusals. This tests a proposed inspection rule on saved predictions.
It makes no claim about Villa's aggregation or the accuracy of readings.
