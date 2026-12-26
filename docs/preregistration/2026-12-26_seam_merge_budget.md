# Can a trim schedule avoid adding hand-trace merges on every job?

December 26, 2026 Pacific. Secondary analysis for Villa #2711.
The [cost and split results](../../reports/afv_generator_seam_cost.md)
are known. Register this joint screen before computing the overlap.
Keep the same matched groups, including both comparison sizes.

Start from the [refit quality screen](2026-12-26_seam_refit.md).
Enumerate every subset of independent jobs, including none and all.
Keep main on omitted jobs. Require at least half the full net whole
crossing gain, at least half the hand-length-weighted gain in
merge-penalized ERL and no net increase in switching paths.

Compare three nested screens.

1. The existing quality screen alone.
2. Also require no net increase in v3 hand-trace merges.
3. Require no increase in either merges or switching paths on
   **each** selected job. A decrease elsewhere cannot compensate.

For Scroll 3 at four voxels predict at least one choice still meets
the third screen within half the recorded trim seconds. Separately
predict fewer choices meet the third screen than the second when
time is unrestricted. Count definite passes and additional possible
passes under rounding with and without the time constraint. Report
the smallest recorded trim time among definite passes at any budget.
Show merge changes by job for the earlier four-job selections that
definitely passed the first screen within budget.

Compare chosen vs remaining sums before rounding, counting ties as
passes. Retain ±0.05 seconds per trim timer, ±0.01 per paired ERL
change and ±0.05 per annotated length. Repeat at two voxels and
replace only ERL with the earlier gate scores as a sensitivity.
All other outcomes and times stay on the reviewed line. Keep failures
and unresolved results. These hindsight choices exclude screening
and fit costs and cannot show how to select jobs before annotation,
identify individual joins or establish a better fitted surface.
