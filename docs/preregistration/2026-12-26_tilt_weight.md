# Can changing the strip weight reproduce the edited tilt?

December 26, 2026 Pacific. Secondary analysis of Villa #2711. The
[paired tilt results](2026-12-26_tilt_components.md) are known. On
the edited route every draw reused the same fiber strip within each
arm. Check whether the change in the selected tilt distinguishes the
edit from changing the influence of that strip.

1. Verify both frozen loss records, matched winding curves, earlier
   selections, five distinct patch draws and unchanged controls. Stop
   on mismatch. Use the original fine and coarse slope grids. Keep the
   missing patch unscored. Do not use hidden vertex scores to set or
   assess weights.
2. On each draw take the edited winner at weights 5 for winding and 2
   for strip. On the original curve hold winding at 5. Find every
   nonnegative strip weight that selects that same slope. Compare with
   every alternative using exact recorded numbers. Break loss ties by
   smaller absolute slope then smaller signed slope. Intersect intervals
   across draws, respecting open ends. Independently verify the ranges
   by direct scoring at target crossings and between crossings.
3. Predict a single weight within 10% of 2 (inclusive) can match all
   five edited fine choices. Predict a weight in that band can also
   preserve all six coarse choices together with those fine choices.
   Report the unrestricted ranges, a 25% sensitivity and both bands
   for the reverse direction. Report individual ranges, unchanged
   coarse controls and both same-arm controls. A same-arm intersection
   must include 2. Retain empty ranges and failures.
4. Separately leave each fine draw out. Take the midpoint of the
   common range on the four remaining fine draws intersected with
   [1.5, 2.5]. Do not consult coarse controls for this selection.
   If empty, record no prediction. Predict at least four exact matches
   on the five excluded draws in the forward direction. Report the
   reverse check and the unchanged weight of 2 as controls.

These are conditional local fits using supplied contacts. Matching a
grid choice does not equate the losses or establish an accepted link
or better surface. Keep results and proposed filing notes private.
