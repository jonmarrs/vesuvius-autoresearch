# Which ink calls change because of the rebuild under either cutoff pair?

December 29, 2026 Pacific, base 2fe29522. Secondary CPU analysis of
Villa #2933. The [held-out totals](2026-12-29_regional_ink_targets.md)
and [single-map transfer](2026-12-27_ink_false_positives.md) are known.
Those totals cannot show which joint decisions survive recalibration.

1. Reproduce the regional study and earlier controls byte for byte.
   Use the same eight disjoint regions, known cells, byte maps and
   checkpoints 42 then 43. Keep P (published), F (matched prefix) and
   C (full depth), and all leave-one-region-out cutoff pairs frozen.
   No inference, new tuning or scoring refusals.
2. For each earlier and later input, evaluate both pairs on both
   inputs. Both checkpoints must meet their inclusive cutoffs on the
   same cell. Record all sixteen binary patterns separately on known
   ink and bare cells in every region. In order, record the original
   call, changing only the map, changing only the cutoffs, and changing
   both. Check the first and last counts against the previous records
   and every pattern against independent direct calls. Stop on mismatch.
3. Among cells whose final call differs from the original, count
   additions and removals separately. If changing the map alone gives
   the final decision and changing cutoffs alone does not, the map
   changes the decision under both pairs. Count the converse, either
   change alone sufficient, and both required. Also count changes
   under the original pair that recalibration undoes. Report totals
   and every region. Leave ratios with zero denominators undefined.
4. Primary comparison is aligned P to C with the pooled joint rule
   and 10% training bare cap. Predict that more than half of changed
   calls are map changes under both pairs in each class. Predict
   recalibration undoes at least 10% of changes under the original
   pair across known cells. Predict more changes under the original
   pair for P to C than P to F in at least six of eight regions.
5. Report P to F and F to C, the regional rule and the matched
   single-map searches, both half-map shifts with aligned cutoffs,
   and caps of 5% and 20% descriptively. Retain the original regional
   recall floors of twice the cap. In the single search a cutoff
   change can also switch checkpoint.

Keep all results including nulls and filing suggestions private. The
two orders describe the saved maps and two specific cutoff choices.
They do not establish a causal effect of the depth guard, independent
validation, production incidence or improved reading.
