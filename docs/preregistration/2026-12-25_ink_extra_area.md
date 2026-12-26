# How much extra area matches the original ink count?

December 25, 2026 Pacific · Villa #2933 · Secondary analysis

The [fixed-area comparison](2026-12-25_ink_pooled_yield.md) measures
the difference at one cutoff. Two candidates can have the same
shortfall there but need different amounts of extra inspection.

Freeze each complete ranking before consulting labels. Start with the
same number of equal-area tiles as the baseline. Extend each candidate
in order until its cumulative ink count reaches the baseline count in
that region. Record extra tiles only, with zero for a tie or gain.
Never offset one region's deficit with another region's surplus.

On a row of four one-pixel tiles with ink only at the first position,
take that position as baseline. Try orders starting with the second
position and reaching the first at rank two or four. Expect identical
initial losses and one versus three extra tiles. Check bounds against
exhaustive assignments of missing labels. A location has one label
even when both inspections visit it.

For saved maps keep published and matched prefix baselines, full
reconstruction, native fallback, individual checkpoints and spatial
controls. Preserve row-major ties and all regions. Report nulls and
missing-label limits on both grids. These counts measure ranked area.
They cannot establish whether anyone reads more letters or saves time.
