# Do ink calls survive a rebuild on the same cells?

December 31, 2026 Pacific, base 7e378af7. Secondary CPU comparison
for closed Villa #2933. The [regional transfer results](2026-12-30_ink_cutoff_transfer.md)
are known. Two inputs can each pass in a region on different cells.

1. Reproduce the matched, strict, ceiling, cap and transfer controls
   before scoring. Use the original eight regions, aligned known cells,
   checkpoints 42 and 43, published P, matched prefix F and full rebuild C.
   Exclude refusals. Stop on control mismatch or missing class. No new
   inference, alignment search or held-out selection.
2. Demonstrate the gap with synthetic calls. Apply the same inclusive
   cutoff pair on both inputs. Require both checkpoints to flag a cell
   within an input. Count known ink only if called on both inputs and
   charge each known bare cell called on either input once. Measure
   the two constraints separately as well as together. Verify against
   one-dimensional sweeps and direct calls at the original primary
   maximizing pairs.
3. Primary comparison uses aligned P and C, all 66,049 cutoff pairs,
   a 10% bare false positive cap and 20% ink recall. Predict no pair
   serves a common region under the combined rule. Predict P and F
   retain at least one such region. Report how many pairs retain any
   success and the previous maximum. Separate losses from the common
   ink requirement and the combined bare-cell budget, including overlap.
4. Compare F and C too. Preserve the single-checkpoint axes, both
   half-map shifts and 5% and 20% caps with recall twice the cap.
   Report maxima and ties at every violation budget, including nulls
   and reversals. A violation counts a region over the applicable cap.

This conservative diagnostic uses scored labels. Keep measurements
and follow-up wording private for owner review. Leave the submitted
entry, draft and held-out estimates unchanged.
