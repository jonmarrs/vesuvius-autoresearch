# Can a changed exterior mask alter a refitted seam trim?

December 29 UTC (December 28 Pacific), base bfb5c129. Secondary
fault injection for Villa #2711. The [previous pilot](2026-12-28_seam_refit_identity.md)
established the selections and costs on three small cached Scroll 3 jobs.
This check asks whether matching splines and cleaned ranking paths suffice
when the CT supplied with a cached field changes.

1. Reuse those jobs, input hashes, stitcher, generator and saved results.
   On one CPU thread verify the original immediate runner and both ranked
   runners (base and candidate) with fresh masks. Select two with zero
   pending slots in descending score order, lower ID first on ties. Both
   winners must be refitted. Require the saved scores, selections, ordered
   paths, families and trim checks, with the loser untrimmed. Stop on any
   control failure. No inference, training or performance measurement.
2. For each winner independently, consider four-voxel grid cells on any
   outer face where the CT contains no zeros. Rank cell centres by distance
   to the closest saved untrimmed point minus distance to the closest
   saved trimmed point (Euclidean XYZ, largest first, ZYX ties). Take
   the first three per winner or all if fewer. These thinned points only
   approximate the geometry used at cleanup. Record missing cases.
3. Zero just one such cell on a copy of every overlapping CT block for
   that winner's refit only. Hold the fields fixed. For each runner record
   refusal, whether the affected trim ran, and any change to the returned
   paths or trim checks. Verify unmodified jobs against controls when a
   batch returns. Keep refusals for changed ranking paths separate.
4. Expect at least one changed mask to pass the base guard. Require the
   candidate to stop every changed mask before its trim. Record null
   effects even when a mismatched input passes. Keep job-level evidence
   private for owner review. These deliberately selected faults cannot
   estimate production incidence, surface quality or speed.
