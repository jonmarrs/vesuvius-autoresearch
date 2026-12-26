# Do separate tilts predict a new draw better than one shared tilt?

December 26, 2026 Pacific. Secondary analysis of the saved local
surface fits for Villa #2711. The [transfer study](2026-12-25_tilt_transfer.md)
compared each fit's choice against the other choice. Neither choice
need be the best compromise. Does the extra freedom to fit two slopes
reduce the total loss on points left out of selection?

Reproduce the previous transfer and margin checks before scoring.
Keep the original coarse result, missing patch, unchanged controls
and all five distinct fine draws on the same route. Check the paired
samples, complete slope grid and shared winding loss. Stop on mismatch.

1. Leave out one draw at a time. On the others minimize summed loss
   separately for each arm and jointly over both arms for one common
   slope. Weight draws and arms equally. Keep five times winding plus
   twice strip loss, breaking ties by absolute then signed slope.
2. Freeze all three choices. On the excluded draw subtract the
   separate choice's loss from the common choice's loss on each arm.
   Keep both signed differences, their sum and the mean sum across
   draws. Positive favors separate slopes. Count strict wins, ties
   and losses by the sum. Report training savings per draw separately.
3. Repeat with winding alone and with each arm copied to both sides.
   These controls must give zero savings. Repeat the combined analysis
   with each single training draw against every other draw. Average
   over training choices for each excluded draw before comparing means.
4. Only after freezing choices, look up the recorded median distance
   and count within four voxels for the omitted strip at each selected
   slope. Require identical summaries whenever a slope recurs on this
   geometry. Mark unavailable slopes as missing and do not interpolate.

Keep predictions, measurements and proposed filing language private.
Draws reuse one route and can share points. The omitted strip belongs
to the same grid. Neither check establishes automatic acceptance,
independent sheet identity or a gain on a new surface.
