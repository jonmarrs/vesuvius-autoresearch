# Which ink review choices are possible under a one-level change?

December 25, 2026 Pacific · Villa #2933

The [near-tie audit](../REPOSITORY_AUDIT.md#check-near-ties-in-ink-inspection-choices)
adds the two maximum displacements to bound a change in inspection area.
That can count moves to locations the competing map cannot reach.

Keep the previous [pixel limits and tie order](2026-12-25_ink_tile_stability.md).
Check a synthetic two-by-two grid with a one-tile budget. Give one map
a close contest on the top row and the other a close contest on the
bottom row. Predict that a replacement is unavoidable even if both
maps can switch their top choice. Keep unchanged and zero-radius
controls. Check all budgets on an eight-pixel image against exhaustive
pixel perturbations, including clipping and ties.

For each candidate selection, raise the selected pixels and lower the
rest to their allowed extremes. Keep the set only if it then wins.
Count the minimum and maximum replacements between possible sets on
aligned grids. In a comparison with a shared control, reuse the same
choice for that control. Include all ties and inconclusive comparisons.
No new inference, labels or accuracy claim.
